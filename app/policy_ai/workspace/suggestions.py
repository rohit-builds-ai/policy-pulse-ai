"""The questions the Ask page offers, picked from the policies that are uploaded now.

A question is offered only if two things hold: its topic is mentioned in the policies, and
searching them gives a quoted answer. The check uses the quoting answerer, so it never calls an
AI model and costs nothing. HR can write their own questions in Settings instead; those are kept
until HR clears them.
"""

from __future__ import annotations

import re
import threading
from collections.abc import Callable
from typing import Any

from sqlalchemy import select

from policy_ai.core.config import Settings
from policy_ai.core.logging import get_logger
from policy_ai.db.models import Chunk, Document, Workspace
from policy_ai.demo.seed import STARTER_QUESTIONS

logger = get_logger("policy_ai.workspace.suggestions")

SHOWN = 4
MAX_CHECKS = 12  # previews per refresh, so a long handbook can't make it slow

# Everyday questions, each with the words a policy uses when it covers that topic.
TOPICS: list[tuple[str, str]] = [
    ("How many days of annual leave do I get?", r"annual leave|vacation|paid time off|\bPTO\b|earned leave|privilege leave"),
    ("Can I carry over unused leave?", r"carr(y|ied) (over|forward)|unused (leave|vacation|days)|encash"),
    ("How many days of sick leave do I get?", r"sick leave|medical leave"),
    ("When do I need a doctor's note?", r"doctor'?s note|medical certificate|fit note"),
    ("How many weeks of parental leave do I get?", r"parental leave|maternity|paternity|adoption leave"),
    ("How many days of bereavement leave do I get?", r"bereavement|compassionate leave"),
    ("Which public holidays do we get?", r"public holiday|bank holiday|restricted holiday|gazetted holiday"),
    ("Can I work from home?", r"remote work|work(ing)? from home|hybrid work|telework"),
    ("What are the working hours?", r"working hours|hours of work|office hours|core hours"),
    ("How is overtime paid?", r"overtime"),
    ("How do I claim expenses?", r"expense claim|reimburse|claim (for|the) expenses"),
    ("What is the travel policy?", r"business travel|travel (policy|allowance|expenses)|daily allowance"),
    ("What health insurance do we have?", r"health insurance|medical insurance|medi-?claim|health cover|health plan"),
    ("How does the retirement plan work?", r"pension|provident fund|401\(?k\)?|gratuity|retirement plan|superannuation"),
    ("How long is the probation period?", r"probation"),
    ("How much notice do I give if I resign?", r"notice period|resign"),
    ("What is the dress code?", r"dress code|attire|uniform"),
    ("How are performance reviews done?", r"performance (review|appraisal|management)|appraisal"),
    ("Can I accept a gift from a supplier?", r"\bgifts?\b|hospitality"),
    ("What counts as a conflict of interest?", r"conflicts? of interest"),
    ("Can I take a second job?", r"outside employment|second job|working outside|moonlighting"),
    ("How do I report harassment?", r"harassment|POSH|internal (complaints )?committee"),
    ("How do I raise an ethics concern?", r"whistle-?blow|raising concerns|ethics (counsellor|helpline|officer)|speak up"),
    ("What are the rules on bribery?", r"briber|corruption|kickback|facilitation payment"),
    ("Can I share confidential information?", r"confidential information|confidentiality|trade secret"),
    ("What are the rules on insider trading?", r"insider trading|price.sensitive"),
    ("Can I share company information on social media?", r"social media"),
    ("What is the policy on drugs and alcohol?", r"\bdrugs?\b|alcohol|prohibited substances"),
    ("Who can speak to the media?", r"\bmedia\b|\bpress\b|journalist"),
    ("What happens if I break the code of conduct?", r"disciplinary|misconduct"),
    ("How do I keep personal data safe?", r"personal data|data (protection|privacy)|\bGDPR\b"),
    ("Can I use company equipment for personal use?", r"company (assets|equipment|property)|laptop|acceptable use"),
    ("Can I make political donations?", r"political"),
    ("How do I report a safety issue?", r"health and safety|safety (incident|hazard|issue)|unsafe"),
]
_PATTERNS = [(question, re.compile(words, re.I)) for question, words in TOPICS]


def candidates(text: str) -> list[str]:
    """Topics the text covers, most mentioned first; ties keep the list's order."""
    counts = [(len(pattern.findall(text)), index, question) for index, (question, pattern) in enumerate(_PATTERNS)]
    return [question for count, _index, question in sorted(counts, key=lambda c: (-c[0], c[1])) if count]


def pick(text: str, answers: Callable[[str], bool], shown: int = SHOWN) -> list[str]:
    """Up to ``shown`` questions about these policies that really get an answer."""
    chosen: list[str] = []
    for question in candidates(text)[:MAX_CHECKS]:
        if answers(question):
            chosen.append(question)
            if len(chosen) == shown:
                break
    return chosen


class SuggestionService:
    """Keeps the Ask page's questions in step with the documents."""

    def __init__(self, settings: Settings, session_factory, queries) -> None:
        self.session_factory = session_factory
        self.queries = queries
        # Quoting only: no AI model calls, no cost, same result every time.
        self._check_settings = settings.model_copy(update={"llm_provider": "mock"})
        self._lock = threading.Lock()  # one refresh at a time
        self._queue = threading.Lock()  # guards the two fields below
        self._pending = False
        self._worker: threading.Thread | None = None

    def refresh(self) -> list[str] | None:
        """Pick again now. Returns the new questions, or None when HR wrote their own."""
        with self._lock:
            with self.session_factory() as db:
                workspace = db.get(Workspace, "default")
                if workspace is None or workspace.suggestions_pinned:
                    return None
                documents = list(
                    db.scalars(select(Document).where(Document.status == "indexed", Document.superseded.is_(False)))
                )
                if documents and all(d.source == "sample" for d in documents):
                    chosen = list(STARTER_QUESTIONS)
                else:
                    ids = [d.id for d in documents if d.source != "sample"]
                    text = "\n".join(db.scalars(select(Chunk.content).where(Chunk.document_id.in_(ids)))) if ids else ""
                    chosen = pick(text, self._answers)
                if chosen != (workspace.suggestions or []):
                    workspace.suggestions = chosen
                    db.commit()
                    logger.info("suggestions_refreshed", extra={"count": len(chosen)})
                return chosen

    def _answers(self, question: str) -> bool:
        result: dict[str, Any] = self.queries.preview(question, settings=self._check_settings)
        return bool(result["answered"])

    def schedule(self) -> None:
        """Refresh in the background, after a document change. Changes close together share one refresh."""
        with self._queue:
            self._pending = True
            if self._worker is not None:
                return  # the running worker will see it
            self._worker = threading.Thread(target=self._run, name="suggestions", daemon=True)
            self._worker.start()

    def _run(self) -> None:
        while True:
            with self._queue:
                if not self._pending:
                    self._worker = None
                    return
                self._pending = False
            try:
                self.refresh()
            except Exception as exc:  # noqa: BLE001 - the old questions stay; nothing else depends on this
                logger.warning("suggestions_refresh_failed", extra={"error": type(exc).__name__})

    def wait(self, timeout: float = 30) -> None:
        """For tests and shutdown: let a scheduled refresh finish."""
        with self._queue:
            worker = self._worker
        if worker is not None:
            worker.join(timeout)
