"""Deterministic chunker with page/section attribution and overlap."""
from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass

from policy_ai.core.text import normalize_text, token_estimate, truncate
from policy_ai.ingest.extractors import Block, is_heading


@dataclass(frozen=True)
class Chunk:
    chunk_index: int
    content: str
    page: int | None
    section: str | None
    char_start: int
    char_end: int
    token_estimate: int
    content_hash: str


def _split_long(text: str, size: int) -> list[str]:
    """Hard-split a paragraph that exceeds the chunk budget on word boundaries."""
    pieces: list[str] = []
    remaining = text
    while len(remaining) > size:
        window = remaining[:size]
        cut = max(window.rfind(" "), window.rfind("\n"))
        if cut <= 0:
            cut = size
        pieces.append(remaining[:cut].strip())
        remaining = remaining[cut:].lstrip()
    if remaining:
        pieces.append(remaining.strip())
    return [p for p in pieces if p]


_TERMINAL = (".", "!", "?", "…", '"')


def _looks_continued(previous: str, nxt: str) -> bool:
    """True when `nxt` is a continuation of `previous`, not a new item."""
    if len(nxt) > 400 or re.match(r"^([-•*▪]|\(?[a-z0-9]{1,3}\))\s", nxt):
        return False
    # A new section heading starts fresh.
    if re.match(r"^\d+(\.\d+)+\s+[A-Z]|^\d+[.)]\s+\S", nxt):
        return False
    # Continuation: previous does not end a sentence, or nxt is a short fragment.
    if not previous.rstrip().endswith(_TERMINAL):
        return True
    # Short fragment following a complete sentence: only merge if it lacks a cap
    # start (i.e. it is clearly a same-thought fragment).
    return len(nxt) < 60 and nxt[0].islower()


def _assemble(paragraphs: Sequence[str], size: int, overlap: int) -> list[str]:
    """Fill chunks up to `size`; a single oversized paragraph is hard-split."""
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if len(paragraph) > size:
            if current.strip():
                chunks.append(current.strip())
                current = ""
            pieces = _split_long(paragraph, size)
            chunks.extend(pieces[:-1])
            current = pieces[-1]
            continue

        candidate = f"{current}\n{paragraph}".strip() if current else paragraph
        if len(candidate) <= size:
            current = candidate
            continue

        chunks.append(current.strip())
        # Start the next chunk from the current chunk's tail to preserve context.
        if overlap > 0 and len(current) > overlap:
            tail = current[-overlap:]
            split_at = tail.find(" ")
            current = (tail[split_at + 1 :] if split_at > 0 else tail) + "\n" + paragraph
        else:
            current = paragraph
        while len(current) > size:
            pieces = _split_long(current, size)
            chunks.append(pieces[0])
            current = " ".join(pieces[1:]) if len(pieces) > 1 else ""
    if current.strip():
        chunks.append(current.strip())
    return chunks


def chunk_blocks(blocks: Sequence[Block], chunk_size: int, chunk_overlap: int) -> list[Chunk]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if not (0 <= chunk_overlap < chunk_size):
        raise ValueError("chunk_overlap must be >= 0 and smaller than chunk_size")

    # One passage per section (split further when long), so a passage reads as a
    # unit and its page and section are exact.
    chunks: list[Chunk] = []
    cursor = 0
    for paragraphs, page, section in _sections(blocks):
        for text in _assemble(paragraphs, chunk_size, chunk_overlap):
            content = truncate(text, chunk_size + chunk_overlap)
            chunks.append(
                Chunk(
                    chunk_index=len(chunks),
                    content=content,
                    page=page,
                    section=section[:250] if section else None,
                    char_start=cursor,
                    char_end=cursor + len(content),
                    token_estimate=token_estimate(content),
                    content_hash=hashlib.sha256(content.encode("utf-8")).hexdigest(),
                )
            )
            cursor += max(1, len(content))
    return chunks


def _sections(blocks: Sequence[Block]) -> list[tuple[list[str], int | None, str | None]]:
    """Group blocks by section and page, rejoining lines wrapped by the layout."""
    groups: list[tuple[list[str], int | None, str | None]] = []
    for block in blocks:
        text = normalize_text(block.text)
        if not text:
            continue
        heading = is_heading(text) or text.rstrip(":. ") == block.section
        if groups and groups[-1][1:] == (block.page, block.section):
            lines = groups[-1][0]
            previous_is_heading = is_heading(lines[-1]) or lines[-1].rstrip(":. ") == block.section
            if not heading and not previous_is_heading and _looks_continued(lines[-1], text):
                lines[-1] = f"{lines[-1]} {text}"
            else:
                lines.append(text)
        else:
            groups.append(([text], block.page, block.section))
    # A heading with nothing under it (usually the document title) joins the next section.
    merged: list[tuple[list[str], int | None, str | None]] = []
    pending: list[str] = []
    for lines, page, section in groups:
        if len(lines) == 1 and lines[0].rstrip(":. ") == section:
            pending += lines
            continue
        merged.append((pending + lines, page, section))
        pending = []
    if pending:
        merged.append((pending, groups[-1][1], groups[-1][2]))
    return merged
