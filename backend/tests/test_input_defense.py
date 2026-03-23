import pytest
from fastapi import HTTPException

from app.services.input_defense import sanitize_filename, validate_job_id, validate_upload_metadata


def test_sanitize_filename_removes_unsafe_characters():
    assert sanitize_filename("../paciente';drop table?.pdf") == "paciente__drop table_.pdf"


def test_validate_job_id_accepts_uuid():
    value = "123e4567-e89b-12d3-a456-426614174000"
    assert validate_job_id(value) == value


def test_validate_upload_metadata_rejects_bad_mime():
    with pytest.raises(HTTPException) as exc:
        validate_upload_metadata(
            filename="resultado.pdf",
            mime_type="text/plain",
            allowed_extensions=(".pdf",),
            allowed_mime_types=("application/pdf",),
        )

    assert exc.value.status_code == 400
    assert exc.value.detail == "Unsupported MIME type."
