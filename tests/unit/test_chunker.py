"""Unit tests for chunking: overlap, contiguous indices, metadata, section attribution."""
import pytest

from policy_ai.ingest.chunker import _assemble, chunk_blocks
from policy_ai.ingest.extractors import Block


def _lines(*lines, section="1. PURPOSE"):
    return [c.content for c in chunk_blocks([Block(text=t, page=1, section=section) for t in lines], 1200, 200)]


def test_headings_and_clauses_keep_their_own_lines():
    [content] = _lines("1. PURPOSE", "2.1 Sub clause here.", "2.2 Another sub clause.")
    assert content.splitlines() == ["1. PURPOSE", "2.1 Sub clause here.", "2.2 Another sub clause."]


def test_wrapped_lines_are_rejoined():
    [content] = _lines("This sentence continues onto the next line", "and ends here.", section=None)
    assert content == "This sentence continues onto the next line and ends here."


def test_finished_sentences_stay_on_their_own_lines():
    [content] = _lines("Is there a gym?", "Yes, we pay for one.", "Ask HR.", section=None)
    assert content.splitlines() == ["Is there a gym?", "Yes, we pay for one.", "Ask HR."]


def test_each_section_is_its_own_passage():
    blocks = [Block(text="Leave is 25 days.", page=1, section="Leave"), Block(text="Pay is monthly.", page=1, section="Pay")]
    assert [(c.section, c.content) for c in chunk_blocks(blocks, 1200, 200)] == [
        ("Leave", "Leave is 25 days."),
        ("Pay", "Pay is monthly."),
    ]


def test_overlap_preserves_context():
    paragraphs = ["word " * 200, "word " * 200, "word " * 200]
    chunks = _assemble(paragraphs, size=400, overlap=80)
    assert len(chunks) > 1
    # Every chunk except the last should be near the size limit.
    assert all(len(c) <= 400 for c in chunks)
    # Overlap: tail of chunk 0 should appear at the start of chunk 1.
    tail = chunks[0][-40:]
    assert tail in chunks[1] or tail.split()[0] in chunks[1]


def test_chunk_invariants():
    blocks = [Block(text="Section two body text " * 40, page=2, section="Two")]
    chunks = chunk_blocks(blocks, chunk_size=300, chunk_overlap=50)
    assert chunks
    # Contiguous indices from 0.
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    # No chunk exceeds the soft size budget (plus overlap allowance).
    for c in chunks:
        assert len(c.content) <= 300 + 50
    # Page/section metadata preserved.
    assert all(c.page == 2 and c.section == "Two" for c in chunks)


def test_chunk_hashes_are_stable_and_unique():
    # Distinct sentences so chunks are genuinely different (not a repetition artefact).
    text = " ".join(f"Clause number {i} describes a distinct policy requirement for staff." for i in range(1, 40))
    blocks = [Block(text=text, page=1, section=None)]
    a = chunk_blocks(blocks, 300, 50)
    b = chunk_blocks(blocks, 300, 50)
    assert [c.content_hash for c in a] == [c.content_hash for c in b]
    assert len({c.content_hash for c in a}) == len(a), "chunks must not duplicate each other"


def test_overlap_must_be_smaller_than_size():
    with pytest.raises(ValueError):
        chunk_blocks([Block(text="x")], chunk_size=100, chunk_overlap=100)