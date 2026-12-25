import hashlib
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

from app.config import Settings


class UploadTooLarge(ValueError):
    pass


@dataclass
class StoredFile:
    path: Path
    relative: str
    filename: str
    size: int
    sha256: str


def safe_name(value: str, fallback: str = "file") -> str:
    value = value.strip().replace("\\", "-").replace("/", "-")
    value = re.sub(r"[^A-Za-z0-9._\-\u0600-\u06FF]+", "-", value)
    value = value.strip(".-")
    return value[:180] or fallback


def save_upload(
    upload: UploadFile,
    destination: Path,
    max_bytes: int,
    *,
    storage_root: Path,
    filename: str | None = None,
) -> StoredFile:
    destination.mkdir(parents=True, exist_ok=True)
    name = safe_name(filename or upload.filename or "file")
    if not Path(name).suffix and upload.filename:
        name += Path(upload.filename).suffix
    path = destination / f"{uuid.uuid4().hex[:12]}-{name}"
    digest = hashlib.sha256()
    size = 0
    try:
        with path.open("wb") as handle:
            while chunk := upload.file.read(1024 * 1024):
                size += len(chunk)
                if size > max_bytes:
                    raise UploadTooLarge(f"File exceeds {max_bytes // (1024 * 1024)} MB")
                digest.update(chunk)
                handle.write(chunk)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    if size == 0:
        path.unlink(missing_ok=True)
        raise ValueError("Empty upload")
    return StoredFile(
        path=path,
        relative=relative_path(path, storage_root),
        filename=name,
        size=size,
        sha256=digest.hexdigest(),
    )


def relative_path(path: Path, storage_root: Path) -> str:
    return path.resolve().relative_to(storage_root.resolve()).as_posix()


def resolve_media(settings: Settings, relative: str) -> Path:
    root = settings.storage_dir.resolve()
    candidate = (root / relative).resolve()
    if not candidate.is_relative_to(root):
        raise ValueError("Invalid media path")
    return candidate


def delete_tree(path: Path) -> None:
    if path.is_dir():
        for child in path.iterdir():
            delete_tree(child)
        path.rmdir()
    elif path.exists():
        path.unlink()
