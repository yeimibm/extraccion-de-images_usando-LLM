import re
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status


FILENAME_SAFE_PATTERN = re.compile(r"[^A-Za-z0-9._ -]")
TEXT_SUSPICIOUS_PATTERN = re.compile(
    r"(\bunion\b\s+\bselect\b|\bdrop\b\s+\btable\b|;|--|/\*|\*/|\bxp_|\bor\b\s+1=1)",
    re.IGNORECASE,
)


def validate_job_id(job_id: str) -> str:
    try:
        return str(UUID(job_id))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid analysis job id.") from exc


def sanitize_filename(filename: str) -> str:
    cleaned = Path(filename).name.strip()
    cleaned = FILENAME_SAFE_PATTERN.sub("_", cleaned)
    if not cleaned or cleaned in {".", ".."}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid file name.")
    if len(cleaned) > 200:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File name is too long.")
    return cleaned


def validate_upload_metadata(filename: str, mime_type: str, allowed_extensions: tuple[str, ...], allowed_mime_types: tuple[str, ...]) -> tuple[str, str]:
    sanitized = sanitize_filename(filename)
    suffix = Path(sanitized).suffix.lower()
    if suffix not in allowed_extensions:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported file extension.")
    if mime_type not in allowed_mime_types:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported MIME type.")
    return sanitized, suffix


def assert_text_is_not_suspicious(value: str, field_name: str) -> str:
    if TEXT_SUSPICIOUS_PATTERN.search(value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Suspicious input detected in {field_name}.",
        )
    return value
