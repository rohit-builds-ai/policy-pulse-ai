"""Text normalisation and tokenization shared by ingestion, retrieval and evaluation."""
from __future__ import annotations

import re
import unicodedata

WS = re.compile(r"\s+")
TOKEN = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9'’_-]*")
NON_WORD = re.compile(r"[^\w\s]", re.UNICODE)

STOPWORDS = frozenset(
    """
    a about above after again against all am an and any are aren't as at be because been
    before being below between both but by can't cannot could couldn't did didn't do does
    doesn't doing don't down during each few for from further had hadn't has hasn't have
    haven't having he he'd he'll he's her here here's hers herself him himself his how how's
    i i'd i'll i'm i've if in into is isn't it it's its itself let's me more most mustn't
    my myself no nor not of off on once only or other ought our ours ourselves out over own
    same shan't she she'd she'll she's should shouldn't so some such than that that's the
    their theirs them themselves then there there's these they they'd they'll they're they've
    this those through to too under until up very was wasn't we we'd we'll we're we've were
    weren't what what's when when's where where's which while who who's whom why why's with
    won't would wouldn't you you'd you'll you're you've your yours yourself yourselves
    """.split()
)


def normalize_text(text: str) -> str:
    """Collapse whitespace and strip BOM/control noise without destroying meaning."""
    if not text:
        return ""
    text = text.replace("\ufeff", " ")
    text = unicodedata.normalize("NFKC", text)
    text = WS.sub(" ", text)
    return text.strip()


def normalize_for_search(text: str) -> str:
    return WS.sub(" ", normalize_text(text)).lower()


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens with a small, documented stopword list."""
    tokens = TOKEN.findall(text.lower())
    return [t for t in tokens if len(t) > 1 and t not in STOPWORDS]


def content_terms(text: str) -> set[str]:
    """Content words used for overlap scoring (no stopword filtering of digits)."""
    return {t for t in tokenize(text) if len(t) > 2}


# Words that frame a question rather than name its subject. "How many days of
# sabbatical can I get?" is about "days" and "sabbatical".
QUESTION_FRAME = frozenset(
    """
    many much get gets can may might must will shall far long often soon quickly fast early late
    say says said tell offer offers amount number percentage percent rate value kind type
    need needs want take takes give given like please exactly currently new
    """.split()
)

_SUFFIXES = ("ements", "ement", "ments", "ment", "ations", "ation", "ings", "ing", "ies", "ied", "es", "ed", "s", "e", "y")


def stem(token: str) -> str:
    """Light suffix stripping so "reimburse" matches "reimbursement"."""
    token = re.sub(r"['’]s?$", "", token)
    for suffix in _SUFFIXES:
        if token.endswith(suffix) and len(token) - len(suffix) >= 4:
            return token[: -len(suffix)]
    return token


# What employees say -> what policies say. One direction only: the policy's word
# is accepted as evidence for the employee's word, never the reverse.
_EVERYDAY_WORDS = {
    "pto": "vacation annual",
    "vacation": "annual holiday",
    "holiday": "annual vacation",
    "holidays": "annual vacation",
    "unused": "used",
    "doctor": "medical",
    "doctors": "medical",
    "note": "certificate",
    "wfh": "remote",
    "boss": "manager",
    "supervisor": "manager",
    "quit": "resign termination",
    "fired": "termination dismissal",
    "paternity": "parental",
    "maternity": "parental",
    "baby": "parental birth",
    "pregnant": "maternity parental",
    "funeral": "bereavement compassionate",
    "bereavement": "compassionate",
    "reimburse": "assistance expenses",
    "reimbursed": "assistance expenses",
    "course": "coursework tuition training",
    "courses": "coursework tuition training",
    "laptop": "device equipment",
    "hacked": "breach incident",
    "pension": "retirement",
    "401k": "retirement",
    "therapy": "counselling counseling",
    "counseling": "counselling",
    "timings": "hours",
    "timing": "hours",
    "address": "floor road street",
    "stolen": "lost",
    "settlement": "final wages gratuity",
    "credited": "paid",
}


def everyday_synonyms(question: str) -> list[str]:
    """Policy words to search for alongside the words the employee used."""
    return [w for t in tokenize(question) for w in _EVERYDAY_WORDS.get(re.sub(r"['’]s$", "", t), "").split()]


_SYNONYM_STEMS: dict[str, set[str]] = {}
for _word, _others in _EVERYDAY_WORDS.items():
    _SYNONYM_STEMS.setdefault(stem(_word), set()).update(stem(o) for o in _others.split())


def mentions(term: str, terms: set[str]) -> bool:
    """True when stemmed ``term``, or a policy word for it, is among ``terms``."""
    return term in terms or not _SYNONYM_STEMS.get(term, set()).isdisjoint(terms)


def subject_terms(question: str) -> set[str]:
    """Stemmed words that name what the question is about."""
    return {stem(t) for t in tokenize(question) if len(t) > 2 and t not in QUESTION_FRAME}


def token_estimate(text: str) -> int:
    """Cheap, deterministic token estimate (word count + punctuation splits)."""
    if not text:
        return 0
    return len(re.findall(r"\S+\s*[\s]*", text)) or len(text.split())


def sentences(text: str) -> list[str]:
    """Sentence splitting that respects common abbreviations well enough for HR prose."""
    pieces = re.split(r'(?<=[.!?])(?<!\bPvt\.)(?<!\bMr\.)(?<!\bMrs\.)(?<!\bMs\.)(?<!\bDr\.)(?<!\bNo\.)(?<!\bSt\.)(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bvs\.)\s+(?=[A-Z0-9“"(])', text.strip())
    return [p.strip() for p in pieces if p and p.strip()]


def truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 1)].rsplit(" ", 1)[0] + "…"


def stable_hash(*parts: object) -> str:
    import hashlib

    h = hashlib.sha256()
    for part in parts:
        h.update(str(part).encode("utf-8"))
        h.update(b"\x1f")
    return h.hexdigest()
