"""The setup assistant: gets a new workspace ready, and asks only for what it cannot find.

It works towards goals rather than through fixed pages. ``_next`` looks at the
workspace as it is now and picks either a task the assistant can do alone (read
the policies, test itself) or the one thing it needs a person for. Adding a file
or inviting someone elsewhere in the app therefore changes what it does next.

Reading and testing need no permission. Everything that changes what employees
see (names, published answers, invitations) happens only when the admin acts.
"""
from __future__ import annotations

import json
import re
import threading
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import func, select

from policy_ai.core.config import Settings
from policy_ai.core.http import post_json
from policy_ai.core.logging import get_logger
from policy_ai.db.models import Document, User, Workspace
from policy_ai.generate.answer import GroqAnswerProvider
from policy_ai.ingest.extractors import detect_injection_flags, extract
from policy_ai.workspace.accounts import AccountError

logger = get_logger("policy_ai.workspace.assistant")

# What people ask HR most places, in everyday words. The assistant asks these itself.
COMMON_QUESTIONS = [
    "How many days of annual leave do I get?",
    "Can I carry over unused annual leave?",
    "When do I need a doctor's note?",
    "How many weeks of parental leave do I get?",
    "How many days of bereavement leave do I get?",
    "Can I work from home?",
    "How do I claim expenses?",
    "Which public holidays do we get?",
    "What health insurance do we have?",
    "How long is the probation period?",
    "How much notice do I give if I resign?",
    "How do I report harassment?",
]
TESTS_PER_STEP = 3
MAX_LOG = 200

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_HR_MAILBOX = re.compile(r"^(hr|people|human|personnel|benefits)", re.I)
_PERSONAL_MAIL = {"gmail", "googlemail", "outlook", "hotmail", "live", "yahoo", "icloud", "proton", "protonmail", "aol"}


# ------------------------------------------------------------- reading policies
@dataclass(frozen=True)
class Source:
    """One uploaded document, as lines, without text aimed at an AI."""

    title: str
    lines: tuple[str, ...]


_DOCUMENT_WORD = re.compile(r"\b(handbook|polic(y|ies)|guide|guidelines|manual|procedures?|benefits|code of conduct|sop)\b", re.I)
_NAME = r"([A-Z][\w&'’-]*(?:[ ](?:of|and|&|[A-Z][\w&'’-]*)){0,4})"
_INTRODUCES_COMPANY = re.compile(rf"\b(?:[Ww]elcome to|employees of|employed by|[Pp]olicies of|working (?:at|for))\s+{_NAME}")
_LEGAL_NAME = re.compile(rf"\b{_NAME},?\s+(Inc|Ltd|LLC|Limited|GmbH|PLC|plc|Corp|Corporation|LLP|Pvt)\b")
_NOT_A_NAME = {"the", "our", "this", "all", "employee", "employees", "company", "hr", "human resources", "human", "welcome"} | {
    "confidential", "internal", "internal use only", "draft", "final", "approved", "introduction", "overview", "contents"
}


def _tidy(name: str) -> str:
    name = re.sub(r"\s*\([^)]*\)", "", name).strip(" .,:;-—–'’")
    return name.title() if name.isupper() and len(name) > 4 else name


def _company_mentions(line: str, heading: bool) -> list[str]:
    found = [m.group(1) for m in _INTRODUCES_COMPANY.finditer(line)] + [m.group(1) for m in _LEGAL_NAME.finditer(line)]
    if heading:  # "LARKFIELD — EMPLOYEE HANDBOOK" or "Leave policy | Larkfield"
        parts = [p for p in re.split(r"\s+[—–|-]\s+", line) if p.strip()]
        names = [p for p in parts if not _DOCUMENT_WORD.search(p) and p.strip()[0].isupper() and len(p) <= 60]
        # Two parts and one of them names the document, so the other can be the company.
        if len(parts) == 2 and len(names) == 1 and _DOCUMENT_WORD.search(line) and not re.search(r"\d", names[0]):
            found += names
    return [n for n in map(_tidy, found) if len(n) > 1 and n.lower() not in _NOT_A_NAME]


def company_from_email(email: str) -> str:
    domain = email.rsplit("@", 1)[-1].split(".")[0]
    return "" if domain in _PERSONAL_MAIL else domain.replace("-", " ").title()


def find_company(sources: Sequence[Source], email: str) -> dict[str, Any]:
    """The name most documents agree on, with the line it was read from."""
    votes: Counter[str] = Counter()
    evidence: dict[str, tuple[str, str, str]] = {}
    for source in sources:
        seen: dict[str, None] = {}  # ordered, so a tie always goes to the name read first
        for number, line in enumerate(source.lines):
            for name in _company_mentions(line, heading=number < 3):
                evidence.setdefault(name.lower(), (name, line, source.title))
                seen[name.lower()] = None
        votes.update(list(seen))
    guess = company_from_email(email)
    if votes:
        squash = re.compile(r"\W")
        best = max(votes, key=lambda n: votes[n] + (3 if guess and squash.sub("", n) == squash.sub("", guess.lower()) else 0))
        name, line, title = evidence[best]
        return {"value": name[:120], "quote": line[:200], "source": title}
    return {"value": guess, "quote": None, "source": "your email address" if guess else None}


def find_hr_contact(sources: Sequence[Source], email: str) -> dict[str, Any]:
    for source in sources:
        for line in source.lines:
            for match in EMAIL.findall(line):
                if _HR_MAILBOX.match(match):
                    return {"value": match.lower(), "quote": line[:200], "source": source.title}
    return {"value": email, "quote": None, "source": "your account"}


_DATE = r"(\d{4}-\d{2}-\d{2}|\d{1,2} [A-Z][a-z]+ \d{4}|[A-Z][a-z]+ \d{1,2},? \d{4})"
_REVIEW = re.compile(rf"(?i:next review|review date|review due|due for review|to be reviewed|review by)\D{{0,12}}{_DATE}")


def find_review_date(source: Source) -> str | None:
    """The next review date a policy states for itself."""
    for line in source.lines:
        match = _REVIEW.search(line)
        for pattern in ("%Y-%m-%d", "%d %B %Y", "%B %d %Y", "%d %b %Y", "%b %d %Y") if match else ():
            try:
                return datetime.strptime(match.group(1).replace(",", ""), pattern).date().isoformat()  # type: ignore[union-attr]
            except ValueError:
                continue
    return None


# --------------------------------------------------------- understanding messages
@dataclass(frozen=True)
class Wish:
    """What a typed message asks for: yes, skip, company, contact, invite, ask, answer or unclear."""

    kind: str
    value: str = ""
    emails: tuple[str, ...] = ()


_YES = re.compile(r"^(yes|yep|yeah|ok(ay)?|sure|looks (good|right|fine)|correct|go ahead|approved?|use (these|this))\W*$", re.I)
_SKIP = re.compile(r"^(no|nope|skip|later|not now|next|no thanks?|maybe later|leave (it|them))( (it|this|them|for now))?\W*$", re.I)
_COMPANY = re.compile(
    r".*(?:company(?:'s|’s)? (?:name )?(?:is|to)|call (?:us|it)|rename (?:it|us|the company) to|we(?:'re|’re| are) called)\s+(.+)", re.I
)


def read_wish(text: str, waiting: str) -> Wish:
    """Plain rules. They always run for yes and skip, and for everything when no model is connected."""
    emails = tuple(dict.fromkeys(e.lower().rstrip(".") for e in EMAIL.findall(text)))
    if _YES.match(text):
        return Wish("yes")
    if _SKIP.match(text):
        return Wish("skip")
    if emails and len(emails) == 1 and re.search(r"\b(contact|hr|human resources)\b", EMAIL.sub("", text), re.I):
        return Wish("contact", emails[0])
    if emails:
        return Wish("invite", emails=emails)
    if match := _COMPANY.search(text):
        return Wish("company", match.group(1).strip(" .\"'“”")[:120])
    if text.rstrip().endswith("?") or re.match(r"(how|what|when|who|where|which|can|do|does|is|are)\b", text, re.I):
        return Wish("ask", text)
    return Wish("answer", text) if waiting == "gaps" and len(text.split()) > 2 else Wish("unclear")


_MODEL_KINDS = {"company", "contact", "invite", "ask", "answer", "unclear"}
_MODEL_PROMPT = (
    "You sort messages an HR admin types while setting up a policy assistant. Reply with one JSON object and nothing "
    'else: {"kind": ..., "value": ..., "emails": [...]}. Kinds: "company" (value: the company name they want), '
    '"contact" (value: the email address employees should write to), "invite" (emails: people to invite), "ask" (value: '
    'a policy question they want to try), "answer" (value: their answer to the policy question they were shown), '
    '"unclear". Copy values exactly from the message. Never invent one.'
)


def ask_model(text: str, question: str | None, settings: Settings) -> Wish | None:
    """Let the connected model sort a free-form message. None means: use the rules.

    It sees only the message and the question on screen, never a policy. It cannot
    approve, skip or finish, and every value must be present in what was typed.
    """
    provider = GroqAnswerProvider(settings)
    shown = f"Question on screen: {question}\n" if question else ""
    try:
        data = post_json(
            f"{provider.base_url}/chat/completions",
            {
                "model": provider.model,
                "messages": [
                    {"role": "system", "content": _MODEL_PROMPT},
                    {"role": "user", "content": f"{shown}Message: {text}"},
                ],
                "temperature": 0.0,
                "max_tokens": 600,
            },
            api_key=provider.api_key,
            timeout_s=provider.timeout_s,
            max_retries=settings.llm_max_retries,
        )
        content = data["choices"][0]["message"]["content"]
        reply = json.loads(content[content.index("{") : content.rindex("}") + 1])
        kind, value = reply["kind"], str(reply.get("value") or "").strip()
        emails = tuple(dict.fromkeys(str(e).lower() for e in reply.get("emails") or []))
    except Exception as exc:  # noqa: BLE001 - any failure falls back to the rules
        logger.warning("assistant_model_failed", extra={"error": type(exc).__name__})
        return None
    typed = text.lower()
    copied = value.lower() in typed and all(e in typed and EMAIL.fullmatch(e) for e in emails)
    needs_value = kind in {"company", "contact", "ask", "answer"}
    if kind not in _MODEL_KINDS or not copied or (needs_value and not value) or (kind == "invite" and not emails):
        return None
    if kind == "contact" and not EMAIL.fullmatch(value):
        return None
    return Wish(kind, value[:120] if kind == "company" else value, emails)


# ------------------------------------------------------------------ the assistant
_ASK_FOR = {
    "policies": "Give me your HR policies and I’ll take it from there. I’ll read them, fill in what I can, and test myself on "
    "the questions employees usually ask.",
    "people": "Who should have access? Paste email addresses in any format. I’ll make a private link for each person, and you send them.",
    "done": "Your workspace is ready. You can change anything later in Settings, Documents and People.",
}


def _plural(count: int, one: str, many: str = "") -> str:
    return f"{count} {one if count == 1 else many or one + 's'}"


class SetupAssistant:
    def __init__(self, settings: Settings, session_factory, accounts, ingestion, queries, knowledge, suggestions) -> None:
        self.settings = settings
        self.session_factory = session_factory
        self.accounts = accounts
        self.ingestion = ingestion
        self.queries = queries
        self.knowledge = knowledge
        self.suggestions = suggestions
        self._lock = threading.Lock()  # one action at a time, so a double click cannot run a step twice

    # ------------------------------------------------------------------- state
    def begin(self, user: User, company: str = "") -> None:
        state = {"status": "active", "user_id": user.id, "company": company.strip(), "log": []}
        self._settle(state)
        self._save(state)

    def status_for(self, user_id: str | None) -> str | None:
        """active, paused or done for the person setting up; None for everyone else."""
        workspace = self.accounts.workspace()
        state = workspace.onboarding if workspace else None
        return state["status"] if state and user_id and state["user_id"] == user_id else None

    def _load(self) -> dict[str, Any]:
        workspace = self.accounts.workspace()
        if workspace is None or not workspace.onboarding:
            raise AccountError("no_setup", "There is no setup in progress.", 404)
        return json.loads(json.dumps(workspace.onboarding))  # a copy: the stored value is replaced whole

    def _save(self, state: dict[str, Any]) -> None:
        state["log"] = state["log"][-MAX_LOG:]
        with self.session_factory() as db:
            db.get(Workspace, "default").onboarding = state
            db.commit()

    def _documents(self) -> list[Document]:
        """Policies in use. Answers written by HR are not something to read and test."""
        with self.session_factory() as db:
            return list(
                db.scalars(
                    select(Document)
                    .where(Document.deleted_at.is_(None), Document.status == "indexed", Document.source != "answer")
                    .order_by(Document.created_at, Document.id)
                )
            )

    def _people(self) -> int:
        with self.session_factory() as db:
            return db.scalar(select(func.count()).select_from(User)) or 0

    @staticmethod
    def _open_gaps(state: dict[str, Any]) -> list[dict[str, Any]]:
        return [t for t in state.get("tests", []) if not t["answered"]]

    # ---------------------------------------------------------------- deciding
    def _next(self, state: dict[str, Any]) -> tuple[str, bool]:
        """The first goal not met yet, and whether the assistant can work on it alone."""
        skipped = state.get("skipped", [])
        ids = [d.id for d in self._documents()]
        if not ids and "policies" not in skipped:
            return "policies", False
        if ids and ids != state.get("read"):
            return "read", True
        if ids and not state.get("test_error") and len(state.get("tests", [])) < len(COMMON_QUESTIONS):
            return "test", True
        if not state.get("plan_done"):
            return "plan", False
        if ids and self._open_gaps(state) and "gaps" not in skipped:
            return "gaps", False
        if self._people() < 2 and "people" not in skipped:
            return "people", False
        return "done", False

    def _settle(self, state: dict[str, Any]) -> None:
        """Note what is needed now and, when that has changed, say so."""
        goal, alone = self._next(state)
        if goal == "plan" and not state.get("plan"):
            state["plan"] = self._draft_plan(state, [])
        if goal == state.get("waiting"):
            return
        state["waiting"] = "" if alone else goal
        if alone:
            return
        if goal == "plan":
            self._say(state, "Here is what I would set up. Check it, change anything that’s wrong, and I’ll apply it.")
        elif goal == "gaps":
            count = len(self._open_gaps(state))
            self._say(
                state,
                f"I couldn’t answer {_plural(count, 'common question')}. Write a short answer and I’ll use it for everyone, "
                "or add a policy that covers it. Anything you leave will go to HR when someone asks.",
            )
        else:
            self._say(state, _ASK_FOR[goal])

    @staticmethod
    def _say(state: dict[str, Any], text: str) -> None:
        state["log"].append({"kind": "say", "text": text})

    @staticmethod
    def _did(state: dict[str, Any], text: str, detail: str = "") -> None:
        state["log"].append({"kind": "did", "text": text, "detail": detail})

    # ------------------------------------------------------------ working alone
    def step(self) -> dict[str, Any]:
        """Do one piece of work, if there is any the assistant can do alone."""
        with self._lock:
            state = self._load()
            goal, _ = self._next(state)
            if goal == "read":
                self._read(state)
            elif goal == "test":
                self._test(state)
            return self._finish_turn(state)

    def _finish_turn(self, state: dict[str, Any]) -> dict[str, Any]:
        self._settle(state)
        self._save(state)
        return self._view(state)

    def _read(self, state: dict[str, Any]) -> None:
        documents = self._documents()
        known = set(state.get("read") or [])
        for document in documents:
            if document.id in known:
                continue
            notes = [_plural(document.chunk_count, "section")]
            if document.superseded:
                notes.append("says it has been replaced, so I won’t use it")
            if document.injection_flags:
                notes.append("contains text aimed at AI tools, which I’ll ignore")
            self._did(state, f"Read {document.title or document.filename}", ", ".join(notes))
        if not state.get("plan_done"):
            state["plan"] = self._draft_plan(state, documents)
        state["read"] = [d.id for d in documents]
        # What was answerable may have changed, so test again from the start.
        state["tests"], state["test_error"] = [], False
        state["skipped"] = [s for s in state.get("skipped", []) if s != "gaps"]

    def _sources(self, documents: Sequence[Document]) -> list[Source]:
        """The original lines. Search passages join wrapped lines, which would blur a title."""
        sources = []
        for document in documents:
            try:
                data = self.ingestion.original_path(document.id).read_bytes()
                blocks = extract(data, document.filename, self.settings).blocks
            except Exception as exc:  # noqa: BLE001 - a lost file only means fewer facts
                logger.warning("assistant_read_failed", extra={"document_id": document.id, "error": type(exc).__name__})
                blocks = []
            lines = [line.strip() for block in blocks for line in block.text.splitlines() if line.strip()]
            # Planted instructions taint the lines around them too.
            clean = [x for i, x in enumerate(lines) if not detect_injection_flags(" ".join(lines[max(0, i - 1) : i + 2]))]
            sources.append(Source(document.title or document.filename, tuple(clean)))
        return sources

    def _draft_plan(self, state: dict[str, Any], documents: Sequence[Document]) -> dict[str, Any]:
        """Facts for the workspace. The samples describe a fictional company, so they are not read for this."""
        with self.session_factory() as db:
            owner = db.get(User, state["user_id"])
        own = [d for d in documents if d.source == "uploaded" and not d.superseded]
        sources = self._sources(own)
        earlier = state.get("plan") or {}
        company = find_company(sources, owner.email)
        if state.get("company"):
            company = {"value": state["company"], "quote": None, "source": "you"}
        contact = find_hr_contact(sources, owner.email)
        # Something the admin typed wins over anything found later.
        for key, found in (("company", company), ("hr_contact", contact)):
            if earlier.get(key, {}).get("source") == "you":
                found.update(earlier[key])
        for label, found in (("your company name", company), ("who employees should contact", contact)):
            if found["quote"] and found not in earlier.values():  # say it once, not after every upload
                self._did(state, f"Found {label}", f"{found['value']}, in {found['source']}")
        dates = {d.id: stated for d, s in zip(own, sources, strict=True) if (stated := find_review_date(s))}
        if dates and dates != earlier.get("stated_reviews"):
            self._did(state, "Found review dates", _plural(len(dates), "policy", "policies"))
        name_source = "your Google account" if owner.google_sub else "your email address"
        return {"name": owner.name, "name_source": name_source, "company": company, "hr_contact": contact, "stated_reviews": dates}

    def _test(self, state: dict[str, Any]) -> None:
        tests = state["tests"]
        for question in COMMON_QUESTIONS[len(tests) : len(tests) + TESTS_PER_STEP]:
            result = self.queries.preview(question)
            if (result["reason"] or "").startswith("llm_"):
                state["tests"], state["test_error"] = [], True
                self._say(state, "The AI model didn’t respond, so I couldn’t test myself. Check its settings on the server. We can carry on without the test.")
                return
            tests.append({"question": question, **result})
        if len(tests) == len(COMMON_QUESTIONS):
            answered = sum(t["answered"] for t in tests)
            self._did(state, "Tested myself on common questions", f"Found an answer to {answered} of {len(tests)}")

    # ---------------------------------------------------- acting on the admin's word
    def approve(self, name: str, company: str, hr_contact: str, reminders: bool) -> dict[str, Any]:
        with self._lock:
            return self._approve(self._load(), name, company, hr_contact, reminders)

    def _approve(self, state: dict[str, Any], name: str, company: str, hr_contact: str, reminders: bool) -> dict[str, Any]:
        if not state.get("plan"):
            raise AccountError("not_ready", "There is no plan to approve yet.", 409)
        self.accounts.update_workspace(company, hr_contact)
        suggestions = self.suggestions.refresh() or []
        self.accounts.rename(state["user_id"], name)
        plan = state["plan"]
        plan["name"] = name.strip()
        for key, value in (("company", company.strip()), ("hr_contact", hr_contact)):
            if plan[key]["value"] != value:
                plan[key] = {"value": value, "quote": None, "source": "you"}
        done = ["names", "HR contact"]
        if suggestions:
            done.append(_plural(len(suggestions), "suggested question"))
        if reminders and self._set_reviews(plan["stated_reviews"]):
            done.append("review reminders")
        self._did(state, "Set up the workspace", ", ".join(done))
        state["plan_done"] = True
        return self._finish_turn(state)

    def _set_reviews(self, stated: dict[str, str]) -> int:
        """Use the date a policy states, or a year from now. Dates already set are kept."""
        in_a_year = (date.today() + timedelta(days=365)).isoformat()
        with self.session_factory() as db:
            rows = db.scalars(
                select(Document).where(
                    Document.source == "uploaded", Document.status == "indexed", Document.superseded.is_(False), Document.review_on.is_(None)
                )
            ).all()
            for document in rows:
                document.review_on = stated.get(document.id, in_a_year)
            db.commit()
        return len(rows)

    def answer(self, question: str, answer: str) -> dict[str, Any]:
        """Publish the admin's answer, then ask the question again to see that it works."""
        with self._lock:
            state = self._load()
            test = next((t for t in state.get("tests", []) if t["question"] == question), None)
            if test is None:
                raise AccountError("not_found", "That question is not part of the test.", 404)
            self.knowledge.publish(question, answer)
            state.pop("draft_answer", None)
            test.update(self.queries.preview(question))
            if test["answered"]:
                self._did(state, "Published your answer and checked it", question)
            else:
                self._say(state, f"I published that, but still can’t find it when I ask “{question}” Try using the question’s own words in the answer.")
            return self._finish_turn(state)

    def invited(self, count: int) -> dict[str, Any]:
        with self._lock:
            state = self._load()
            state.pop("draft_emails", None)
            self._did(state, f"Made {_plural(count, 'private link')}", "Each works once, for 7 days")
            # No _settle yet: the links are never stored, so stay here until they are copied.
            self._save(state)
            return self._view(state)

    def skip(self) -> dict[str, Any]:
        with self._lock:
            return self._skip(self._load())

    def _skip(self, state: dict[str, Any]) -> dict[str, Any]:
        if state["waiting"] in {"policies", "gaps", "people"}:
            state["skipped"] = [*state.get("skipped", []), state["waiting"]]
        return self._finish_turn(state)

    def set_status(self, status: str) -> None:
        with self._lock:
            state = self._load()
            state["status"] = status
            self._save(state)

    def say(self, text: str) -> dict[str, Any]:
        """Act on something the admin typed."""
        with self._lock:
            state = self._load()
            text = text.strip()
            waiting = state["waiting"]
            state["log"].append({"kind": "user", "text": text})
            gap = next((t["question"] for t in self._open_gaps(state)), None) if waiting == "gaps" else None
            wish = read_wish(text, waiting)
            if self.settings.llm_provider not in {"mock", "demo"} and wish.kind not in {"yes", "skip"}:
                wish = ask_model(text, gap, self.settings) or wish
            return self._act(state, wish, gap)

    def _act(self, state: dict[str, Any], wish: Wish, gap: str | None) -> dict[str, Any]:
        waiting = state["waiting"]
        if wish.kind == "yes" and waiting == "plan":
            plan = state["plan"]
            if plan["company"]["value"]:
                return self._approve(state, plan["name"], plan["company"]["value"], plan["hr_contact"]["value"], True)
            self._say(state, "I still need your company name. Type it here, for example “Our company is Larkfield”.")
        elif wish.kind == "skip" and waiting in {"policies", "gaps", "people"}:
            return self._skip(state)
        elif wish.kind in {"company", "contact"}:
            self._correct(state, "company" if wish.kind == "company" else "hr_contact", wish.value)
        elif wish.kind == "invite":
            state["draft_emails"] = list(wish.emails)
            later = "" if waiting == "people" else " I’ll bring them up when we get to inviting people."
            self._say(state, f"I have {_plural(len(wish.emails), 'address', 'addresses')}." + (later or " Create the links when you’re ready."))
        elif wish.kind == "ask":
            result = self.queries.preview(wish.value[: self.settings.max_query_chars])
            if result["answered"]:
                state["log"].append({"kind": "answer", "text": result["answer"], "detail": result["title"]})
            else:
                self._say(state, "I can’t find that in your policies. An employee who asks this can send it to HR.")
        elif wish.kind == "answer" and gap:
            state["draft_answer"] = {"question": gap, "answer": wish.value}
            self._say(state, f"I’ve put that under “{gap}” Publish it if it’s right.")
        else:
            self._say(
                state,
                "I didn’t follow that. You can ask a policy question, tell me your company name or HR contact, or paste email addresses to invite.",
            )
        return self._finish_turn(state)

    def _correct(self, state: dict[str, Any], key: str, value: str) -> None:
        if not state.get("plan"):
            state["plan"] = self._draft_plan(state, [])
        state["plan"][key] = {"value": value, "quote": None, "source": "you"}
        label = "Company name" if key == "company" else "HR contact"
        if state.get("plan_done"):
            workspace = self.accounts.workspace()
            company = value if key == "company" else workspace.name
            contact = value if key == "hr_contact" else workspace.hr_contact or ""
            self.accounts.update_workspace(company, contact)
        self._did(state, f"{label} changed", value)

    # --------------------------------------------------------------------- view
    def view(self) -> dict[str, Any]:
        """Where things stand now, including changes made elsewhere in the app."""
        with self._lock:
            return self._finish_turn(self._load())

    def _view(self, state: dict[str, Any]) -> dict[str, Any]:
        _, alone = self._next(state)
        documents = self._documents()
        return {
            "status": state["status"],
            "running": alone,
            "waiting": state["waiting"],
            "log": state["log"],
            "plan": {**state["plan"], "stated_reviews": len(state["plan"]["stated_reviews"])} if state.get("plan") else None,
            "plan_done": bool(state.get("plan_done")),
            "suggestions": (self.accounts.workspace().suggestions or []) if self.accounts.workspace() else [],
            "tests": state.get("tests", []),
            "test_count": len(COMMON_QUESTIONS),
            "documents": [{"id": d.id, "title": d.title or d.filename, "source": d.source, "in_use": not d.superseded} for d in documents],
            "people": self._people(),
            "draft_emails": state.get("draft_emails", []),
            "draft_answer": state.get("draft_answer"),
            "model": self.settings.llm_provider not in {"mock", "demo"},
        }
