import json
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from backend.app.config import get_settings
from backend.app.errors import FileValidationError, ResourceNotFoundError


ALLOWED_EXTENSIONS = {".csv", ".xlsx"}


@dataclass
class StoredFileMeta:
    file_id: str
    filename: str
    file_type: str
    size_bytes: int
    path: Path


def _upload_dir(custom_dir: Optional[str] = None) -> Path:
    settings = get_settings()
    path = Path(custom_dir or settings.upload_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_uploaded_bytes(
    filename: str,
    content: bytes,
    upload_dir: Optional[str] = None,
    max_bytes: Optional[int] = None,
) -> StoredFileMeta:
    settings = get_settings()
    limit = max_bytes if max_bytes is not None else settings.max_upload_bytes

    safe_name = Path(filename or "upload").name
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise FileValidationError(
            code="UNSUPPORTED_FILE_TYPE",
            message=f"Unsupported file type '{ext or 'unknown'}'. Please upload a .csv or .xlsx file.",
            details={"filename": safe_name, "allowed_extensions": sorted(ALLOWED_EXTENSIONS)},
            status_code=400,
        )

    size_bytes = len(content)
    if size_bytes == 0:
        raise FileValidationError(
            code="EMPTY_FILE",
            message=f"The uploaded file '{safe_name}' is empty (0 bytes).",
            details={"filename": safe_name},
            status_code=400,
        )

    if size_bytes > limit:
        raise FileValidationError(
            code="FILE_TOO_LARGE",
            message=f"File '{safe_name}' ({size_bytes / (1024 * 1024):.2f} MB) exceeds the {limit // (1024 * 1024)} MB limit.",
            details={"filename": safe_name, "size_bytes": size_bytes, "max_bytes": limit},
            status_code=413,
        )

    file_id = uuid.uuid4().hex[:12]
    target_dir = _upload_dir(upload_dir)
    data_path = target_dir / f"{file_id}{ext}"
    meta_path = target_dir / f"{file_id}.meta.json"

    data_path.write_bytes(content)
    meta_payload = {
        "file_id": file_id,
        "filename": safe_name,
        "file_type": ext.lstrip("."),
        "size_bytes": size_bytes,
        "data_path": str(data_path),
    }
    meta_path.write_text(json.dumps(meta_payload), encoding="utf-8")

    return StoredFileMeta(
        file_id=file_id,
        filename=safe_name,
        file_type=ext.lstrip("."),
        size_bytes=size_bytes,
        path=data_path,
    )


def get_stored_file(file_id: str, upload_dir: Optional[str] = None) -> StoredFileMeta:
    target_dir = _upload_dir(upload_dir)
    meta_path = target_dir / f"{file_id}.meta.json"
    if not meta_path.exists():
        raise ResourceNotFoundError(
            code="FILE_NOT_FOUND",
            message=f"Uploaded file '{file_id}' was not found. Please upload the spreadsheet again.",
            details={"file_id": file_id},
        )
    raw = json.loads(meta_path.read_text(encoding="utf-8"))
    data_path = Path(raw["data_path"])
    if not data_path.exists():
        raise ResourceNotFoundError(
            code="FILE_NOT_FOUND",
            message=f"Stored data for file '{file_id}' is missing on disk.",
            details={"file_id": file_id},
        )
    return StoredFileMeta(
        file_id=raw["file_id"],
        filename=raw["filename"],
        file_type=raw["file_type"],
        size_bytes=raw["size_bytes"],
        path=data_path,
    )
