from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.config import get_settings
from app.services.input_defense import sanitize_filename


class FileStorage:
    def __init__(self) -> None:
        self.settings = get_settings()

    async def save_upload(self, file: UploadFile) -> Path:
        safe_filename = sanitize_filename(file.filename or "")
        extension = Path(safe_filename).suffix.lower()
        target_dir = self.settings.storage_dir / "uploads"
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"{uuid4()}{extension}"

        content = await file.read()
        target.write_bytes(content)
        await file.seek(0)
        return target
