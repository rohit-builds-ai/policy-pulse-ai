"""Upgrading an older database, and document layouts that used to lose text."""
from __future__ import annotations

import io
import sqlite3

import docx

from policy_ai.app import build_app
from policy_ai.core.config import Settings
from policy_ai.demo.content import make_pdf_text
from policy_ai.ingest.extractors import extract
from policy_ai.ingest.service import title_from


def test_database_from_an_earlier_version_is_upgraded_in_place(tmp_path):
    settings = Settings(data_dir=tmp_path / "data", qdrant_url="http://127.0.0.1:1")
    app = build_app(settings)
    app.ingestion.ingest("leave_policy.txt", b"Annual leave\nEmployees receive 25 days of annual leave each year.\n" * 6)
    app.suggestions.wait()  # its background refresh must not overlap the edits below
    with sqlite3.connect(settings.data_dir / "policy_pulse.db") as db:
        for table in ("user_sessions", "hr_requests", "users", "workspace"):
            db.execute(f"DROP TABLE {table}")
        for table, column in (
            ("documents", "title"), ("documents", "review_on"),
            ("queries", "user_id"), ("queries", "sensitive"), ("queries", "gap_closed"),
        ):
            db.execute(f"ALTER TABLE {table} DROP COLUMN {column}")

    upgraded = build_app(settings)
    answer = upgraded.queries.ask("How many days of annual leave do employees receive?")
    assert "25 days" in answer["answer"]
    assert answer["citations"][0]["title"]
    assert upgraded.accounts.workspace() is None


def _text(data: bytes, name: str) -> str:
    return "\n".join(block.text for block in extract(data, name, Settings()).blocks)


def test_short_numbered_pdf_clauses_are_kept():
    body = "LEAVE POLICY\n1. Annual leave\n1.1 Staff receive 25 days.\n1.2 Carry over 5 days.\n" + "Filler sentence for length. " * 12
    text = _text(make_pdf_text(body), "leave.pdf")
    assert "25 days" in text and "Carry over 5 days" in text


def test_word_tables_are_read_in_place():
    document = docx.Document()
    document.add_heading("Allowances", 1)
    document.add_paragraph("The table below lists what the company pays. " * 6)
    table = document.add_table(rows=2, cols=2)
    for cell, value in zip([c for r in table.rows for c in r.cells], ["Item", "Amount", "Home office", "$500"], strict=True):
        cell.text = value
    document.add_paragraph("Claims close at the end of the month.")
    buffer = io.BytesIO()
    document.save(buffer)
    text = _text(buffer.getvalue(), "allowances.docx")
    assert text.index("Home office") < text.index("$500") < text.index("Claims close")


def test_titles_from_filenames():
    assert title_from("leave_policy.pdf") == "Leave policy"
    assert title_from("HR-014_leave_policy.pdf") == "HR-014 leave policy"
    assert title_from("travel-and-expenses-policy.docx") == "Travel and expenses policy"
