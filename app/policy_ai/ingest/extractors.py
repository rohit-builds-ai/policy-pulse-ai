"""Document parsing: PDF, DOCX and TXT extraction with page/section metadata."""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import docx  # python-docx
from docx.table import Table
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from policy_ai.core.config import Settings
from policy_ai.core.logging import get_logger
from policy_ai.core.text import sentences

logger = get_logger("policy_ai.ingest.extractors")

SUPPORTED_TYPES = ("application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "text/plain")
EXTENSION_MAP = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain",
}
# A small DOCX (a zip) can unpack to gigabytes.
MAX_EXPANDED_BYTES = 200 * 1024 * 1024
EXT_BY_MIME = {v: k for k, v in EXTENSION_MAP.items()}


class ExtractionError(Exception):
    """Raised when a document cannot be parsed or yields no usable text."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class Block:
    """A contiguous piece of extracted text with its location metadata."""

    text: str
    page: int | None = None
    section: str | None = None


@dataclass
class ExtractionResult:
    blocks: list[Block]
    page_count: int | None
    stats: dict[str, Any] = field(default_factory=dict)
    method: str = ""


def detect_extension(filename: str) -> str | None:
    suffix = Path(filename or "").suffix.lower().lstrip(".")
    return suffix or None


def sniff_mime(data: bytes, filename: str) -> str:
    """Lightweight magic-byte check to avoid trusting the client's content type."""
    ext = detect_extension(filename) or ""
    if data[:4] == b"%PDF":
        return "application/pdf"
    if data[:2] == b"PK" and len(data) > 4:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                names = set(archive.namelist())
                # zipfile stops reading at the declared size, so this bound holds.
                expanded = sum(entry.file_size for entry in archive.infolist())
            if expanded > MAX_EXPANDED_BYTES:
                raise ExtractionError("file_too_large", "The .docx file is too large once unpacked.")
            if "word/document.xml" in names:
                return EXTENSION_MAP["docx"]
        except zipfile.BadZipFile:
            pass
    if ext == "txt" and _looks_like_text(data):
        return "text/plain"
    if ext == "pdf" and data[:4] != b"%PDF":
        raise ExtractionError("invalid_file_signature", "The file is not a valid PDF.")
    if ext == "docx":
        raise ExtractionError("invalid_file_signature", "The .docx file is corrupt or is not a Word document.")
    return "application/octet-stream"


def _looks_like_text(data: bytes) -> bool:
    if not data:
        return False
    sample = data[:4096]
    if b"\x00" in sample:
        return False
    try:
        sample.decode("utf-8")
        return True
    except UnicodeDecodeError:
        try:
            sample.decode("latin-1")
            return True
        except UnicodeDecodeError:
            return False


# Bullet glyphs from Word's Symbol font come out of PDFs as private-use or
# replacement characters ("\uf0b7", "\ufffd"); people would see them in quotes.
_BULLET = re.compile(r"(?m)^[ \t]*[\ufffd\uf0a7\uf0a8\uf0b7\uf076\uf0d8\uf0fc\u2022\u2023\u2043\u2219\u25aa\u25cf\u25e6\u00b7][ \t]*")
_STRAY_GLYPH = re.compile(r"[\ufffd\ue000-\uf8ff]")


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _STRAY_GLYPH.sub(" ", _BULLET.sub("• ", text))
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _paragraph_chunks(text: str, max_len: int = 900) -> list[str]:
    """Split a long line into coherent pieces at sentence boundaries."""
    if len(text) <= max_len:
        return [text]
    pieces: list[str] = []
    current = ""
    for sentence in sentences(text):
        if len(current) + len(sentence) + 1 > max_len and current:
            pieces.append(current.strip())
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current.strip():
        pieces.append(current.strip())
    return [p for p in pieces if p]


def extract_pdf(data: bytes) -> ExtractionResult:
    try:
        reader = PdfReader(io.BytesIO(data))
    except (PdfReadError, ValueError) as exc:
        raise ExtractionError("invalid_pdf", f"Could not read the PDF: {exc}") from exc

    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:  # pragma: no cover - defensive
            raise ExtractionError("encrypted_pdf", "Encrypted PDFs are not supported.") from exc

    pages: list[Block] = []
    empty_pages = 0
    for index, page in enumerate(reader.pages, start=1):
        try:
            raw = page.extract_text() or ""
        except Exception as exc:  # pragma: no cover - parser dependent
            logger.warning("pdf_page_extract_failed", extra={"page": index, "error": type(exc).__name__})
            raw = ""
        text = _clean(raw)
        if len(text) < 2:
            empty_pages += 1
            continue
        pages.append(Block(text=text, page=index))

    if not pages:
        raise ExtractionError(
            "extraction_too_little_text",
            "This PDF has no text to read. It looks like a scan, a picture of the pages. "
            "Upload the original Word file, or save it as a PDF from Word or Google Docs.",
        )

    # One block per line; the chunker rejoins wrapped lines. A section carries
    # over a page break, and every line is kept: an earlier version treated any
    # short numbered clause ("6.2 Managers must reply within 3 days.") as a
    # heading and dropped it from the index.
    blocks: list[Block] = []
    section: str | None = None
    previous = ""
    for block in pages:
        for line in block.text.splitlines():
            stripped = line.strip()
            if not stripped:
                previous = ""
                continue
            if is_heading(stripped) or _is_plain_heading(stripped, previous):
                section = stripped.rstrip(":. ")
            for paragraph in _paragraph_chunks(stripped):
                blocks.append(Block(text=paragraph, page=block.page, section=section))
            previous = stripped

    if not blocks:
        raise ExtractionError("extraction_too_little_text", "The PDF contains no usable text blocks.")

    return ExtractionResult(
        blocks=blocks,
        page_count=len(reader.pages),
        stats={"pages_total": len(reader.pages), "pages_with_text": len(pages), "empty_pages": empty_pages, "blocks": len(blocks), "method": "pypdf"},
        method="pypdf",
    )


def extract_docx(data: bytes) -> ExtractionResult:
    try:
        document = docx.Document(io.BytesIO(data))
    except Exception as exc:
        raise ExtractionError("invalid_docx", f"Could not read the DOCX file: {exc}") from exc

    blocks: list[Block] = []
    section: str | None = None
    for item in document.iter_inner_content():  # paragraphs and tables in reading order
        if isinstance(item, Table):
            blocks.extend(Block(text=line, section=section) for line in _table_lines(item))
            continue
        text = _clean(item.text)
        if not text:
            continue
        style = (item.style.name or "").lower() if item.style else ""
        if "heading" in style or style in {"title", "subtitle"} or is_heading(text):
            section = text.rstrip(":. ")
        blocks.append(Block(text=text, section=section))

    if not blocks:
        raise ExtractionError("extraction_too_little_text", "The DOCX contains no readable text.")

    return ExtractionResult(
        blocks=blocks,
        page_count=None,
        stats={"paragraphs": len(document.paragraphs), "tables": len(document.tables), "method": "python-docx"},
        method="python-docx",
    )


def _table_lines(table: Table) -> list[str]:
    """One line per row, each value named by its column.

    "Casual leave | 8 | For personal work" does not say what 8 counts; with the
    header row it reads "Leave: Casual leave; Days a year: 8; Rules: For personal work."
    """
    rows: list[list[str]] = []
    for row in table.rows:
        cells = [_clean(cell.text).replace("\n", " ") for cell in row.cells]
        # Merged cells repeat; keep each value once.
        deduped = [c for i, c in enumerate(cells) if c and (i == 0 or c != cells[i - 1])]
        if deduped:
            rows.append(cells)
    if not rows:
        return []
    header = rows[0]
    named = len(rows) > 1 and all(header) and all(len(h) <= 40 for h in header) and len(set(header)) == len(header)
    lines: list[str] = []
    if not named:
        for cells in rows:
            values = list(dict.fromkeys(c for c in cells if c))
            lines.append(" | ".join(values).rstrip(".") + ".")
        return lines
    for cells in rows[1:]:
        pairs = [f"{h}: {c.rstrip('.')}" for h, c in zip(header, cells, strict=False) if c and c != h]
        if pairs:
            lines.append("; ".join(pairs) + ".")
    return lines


def extract_txt(data: bytes) -> ExtractionResult:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = data.decode("latin-1")
        except UnicodeDecodeError as exc:
            raise ExtractionError("decoding_failed", "The TXT file could not be decoded as text.") from exc

    text = _clean(text)
    if not text:
        raise ExtractionError("extraction_too_little_text", "The TXT file is empty.")

    blocks: list[Block] = []
    section: str | None = None
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        # Only top-level section headings ("1. PURPOSE", "2. DATA CLASSIFICATION")
        # change the section. Numbered sub-clauses ("2.1 Public: ...") are content,
        # not headings -- treating them as headings fragmented the document and
        # mixed unrelated sentences into the same chunk.
        if is_heading(stripped):
            section = stripped.rstrip(":.")
        blocks.append(Block(text=stripped, page=None, section=section))

    return ExtractionResult(
        blocks=blocks,
        page_count=None,
        stats={"chars": len(text), "method": "utf8/latin1"},
        method="txt",
    )


def is_heading(line: str) -> bool:
    """True for top-level headings, not numbered sub-clauses.

    Accepts a short all-caps line, a numbered section ("1", "1.2", "1.2.3")
    followed by a short title, or a bare "1. PURPOSE" style line. Rejects
    sub-clauses that end with a period and run longer than a typical heading.
    """
    if len(line) > 90:
        return False
    # All-caps heading (the document title style)
    if line.isupper() and len(line) >= 3:
        return True
    match = re.match(r"^(\d+(?:\.\d+)*)\.?\s+(.+)$", line)
    if not match:
        return False
    numbering, title = match.group(1), match.group(2).strip()
    if title.endswith(".") and len(title) > 40:
        return False
    # Three or more levels ("1.2.3") are sub-clauses, never a section heading.
    if len(numbering.split(".")) > 2:
        return False
    # Two levels ("2.1") are sub-clauses in HR policy documents: a section is
    # the top-level number. Require a single numeric component.
    if "." in numbering:
        return False
    # "3. Send the form to payroll before Friday" is a list item, not a title.
    return title.isupper() or (len(title.split()) <= 6 and title[-1] not in ".;,")


def _is_plain_heading(line: str, previous: str) -> bool:
    """An unnumbered title such as "Parental leave" that starts a new thought."""
    starts_fresh = not previous or previous[-1] in ".!?:"
    return (
        starts_fresh
        and 3 <= len(line) <= 60
        and line[0].isupper()
        and len(line.split()) <= 6
        and line[-1] not in ".,;:!?|"
        and not any(ch.isdigit() for ch in line)
    )


def extract(data: bytes, filename: str, settings: Settings | None = None) -> ExtractionResult:
    """Dispatch to the correct extractor by sniffed content, not client claims."""
    from policy_ai.core.config import get_settings

    settings = settings or get_settings()
    mime = sniff_mime(data, filename)
    if mime == "application/pdf":
        result = extract_pdf(data)
    elif mime == EXTENSION_MAP["docx"]:
        result = extract_docx(data)
    elif mime == "text/plain":
        result = extract_txt(data)
    else:
        raise ExtractionError("unsupported_type", f"Unsupported file type: {mime}")

    total_chars = sum(len(block.text) for block in result.blocks)
    result.stats["total_chars"] = total_chars
    result.stats["blocks"] = len(result.blocks)
    if total_chars < settings.min_extract_chars:
        raise ExtractionError(
            "extraction_too_little_text",
            f"Only {total_chars} characters of text were found. If this is a scan, upload the original "
            "Word file, or save it as a PDF from Word or Google Docs.",
        )
    return result


def detect_injection_flags(text: str) -> int:
    """Count obvious instruction-like patterns in document text (logged as a count only)."""
    patterns = (
        r"ignore (all )?previous instructions",
        r"disregard (the )?above",
        r"you are now",
        r"system\s*:",
        r"new instructions",
    )
    return sum(len(re.findall(pattern, text, flags=re.I)) for pattern in patterns)


_SUPERSEDED = re.compile(
    r"\bstatus\s*:\s*(superseded|deprecated|obsolete|withdrawn)\b"
    r"|^\W*(superseded|deprecated|obsolete|withdrawn)\b"
    r"|\bthis (policy|document|version|guide|handbook) (is|was|has been) (now )?"
    r"(superseded|deprecated|obsolete|withdrawn|replaced|no longer in effect)\b",
    re.I | re.M,
)


def detect_superseded(text: str) -> bool:
    """True when a document says, near the top, that it has been replaced.

    Only the opening counts, and only a statement about the document itself: a
    security policy that says "do not use personal email" is still in force.
    """
    return bool(_SUPERSEDED.search(text[:600]))
