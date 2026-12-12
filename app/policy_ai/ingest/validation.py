"""Validation of uploads: type, signature, size and content limits."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from policy_ai.core.config import Settings
from policy_ai.ingest.extractors import EXTENSION_MAP, ExtractionError, detect_extension, sniff_mime


class ValidationError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class Upload:
    filename: str
    content_type: str
    data: bytes

    @property
    def extension(self) -> str:
        return detect_extension(self.filename) or ""

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.data).hexdigest()


def validate_upload(filename: str, data: bytes, settings: Settings) -> Upload:
    if not filename or not filename.strip():
        raise ValidationError("missing_filename", "A file name is required.", 400)

    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) == 0:
        raise ValidationError("empty_file", "The uploaded file is empty.", 422)
    if len(data) > max_bytes:
        raise ValidationError(
            "file_too_large",
            f"File is too large. The limit is {settings.max_upload_mb} MB.",
            413,
        )

    extension = detect_extension(filename)
    if extension not in EXTENSION_MAP:
        raise ValidationError(
            "unsupported_type",
            f"Unsupported file type '.{extension or 'none'}'. Upload a PDF, DOCX or TXT file.",
            415,
        )

    try:
        sniffed = sniff_mime(data, filename)
    except ExtractionError as exc:
        raise ValidationError(exc.code, exc.message, 422) from exc
    if sniffed not in EXTENSION_MAP.values():
        raise ValidationError("invalid_file_signature", "The file content does not match its extension.", 422)

    # Ensure the extractor can also parse it, so a corrupt PDF fails at upload
    # with a clean error rather than mid-ingestion.
    try:
        from policy_ai.ingest.extractors import extract

        extract(data, filename, settings)
    except ExtractionError as exc:
        raise ValidationError(exc.code, exc.message, 422) from exc

    return Upload(filename=display_name(filename), content_type=sniffed, data=data)


def display_name(filename: str) -> str:
    """The last part of an uploaded name, with folders written either way removed.

    The file is stored under its document id; this name is only shown. Splitting on both
    separators gives the same result on Linux, where a backslash is not one.
    """
    name = re.split(r"[\\/]", filename)[-1].strip()
    return "upload" if name in {"", ".", ".."} else name[:255]
