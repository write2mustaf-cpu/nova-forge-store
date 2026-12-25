import contextlib
import io
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from pyaxmlparser import APK


class APKParseError(ValueError):
    pass


@dataclass
class APKMetadata:
    package: str
    version_name: str
    version_code: int
    app_name: str = ""
    min_sdk: int | None = None
    permissions: list[str] = field(default_factory=list)
    icon_entry: str | None = None


def extract_apk_metadata(path: Path) -> APKMetadata:
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            apk = APK(str(path))
            package = (apk.get_package() or "").strip()
            version_name = (apk.get_androidversion_name() or "").strip()
            version_code = int(apk.get_androidversion_code() or 0)
            if not package or not version_name:
                raise APKParseError("APK is missing package name or version")
            min_sdk_raw = apk.get_min_sdk_version()
            metadata = APKMetadata(
                package=package,
                version_name=version_name,
                version_code=version_code,
                app_name=(apk.get_app_name() or "").strip(),
                min_sdk=int(min_sdk_raw) if min_sdk_raw else None,
                permissions=sorted(set(apk.get_permissions() or [])),
                icon_entry=apk.get_app_icon() or None,
            )
        return metadata
    except APKParseError:
        raise
    except Exception as exc:  # pyaxmlparser raises many low-level exception types
        raise APKParseError(f"Could not read APK metadata: {exc}") from exc


def extract_icon(apk_path: Path, entry: str | None, destination: Path) -> Path | None:
    if not entry:
        return None
    try:
        with zipfile.ZipFile(apk_path) as archive:
            data = archive.read(entry)
    except (KeyError, OSError, zipfile.BadZipFile):
        return None
    suffix = Path(entry).suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
        return None
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    return destination
