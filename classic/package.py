import hashlib
import json
import zipfile
from pathlib import Path, PurePosixPath

from . import __version__, config
from .errors import Refusal
from .payload import sha256_file

STAMP = (1980, 1, 1, 0, 0, 0)


def _add(zf, source, arcname):
    info = zipfile.ZipInfo(str(PurePosixPath(arcname)), date_time=STAMP)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    zf.writestr(info, Path(source).read_bytes())


def _add_bytes(zf, data, arcname):
    info = zipfile.ZipInfo(str(PurePosixPath(arcname)), date_time=STAMP)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    zf.writestr(info, data)


def build_tool(dest, root=None):
    root = Path(root or config.ROOT)
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / ("deadlock-classic-tool-" + __version__ + ".zip")
    entries = []
    with zipfile.ZipFile(target, "w") as zf:
        for path in sorted((root / "classic").rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            arcname = path.relative_to(root).as_posix()
            _add(zf, path, arcname)
            entries.append(arcname)
        for pattern in ("schemas/*.json", "docs/*.md"):
            for path in sorted(root.glob(pattern)):
                arcname = path.relative_to(root).as_posix()
                _add(zf, path, arcname)
                entries.append(arcname)
        for name in ("README.md", "LICENSE", "AGENTS.md", "run.bat", "run.sh"):
            path = root / name
            if path.is_file():
                _add(zf, path, name)
                entries.append(name)
    return {"path": str(target), "entries": len(entries), "bytes": target.stat().st_size, "sha256": sha256_file(target)}


def build_addon(dest, payload, catalog_path):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    manifest = payload["manifest"]
    addon = manifest["addon"]
    blocked = [entry["path"] for entry in payload["files"] if not entry["redistributable"]]
    if blocked:
        raise Refusal("payload-not-redistributable", "payload has files that may not be published", files=blocked)
    target = dest / ("deadlock-classic-addon-" + manifest["version"] + ".zip")
    sums = []
    entries = []
    with zipfile.ZipFile(target, "w") as zf:
        for entry in payload["files"]:
            arcname = PurePosixPath(addon) / entry["path"]
            _add(zf, entry["source"], arcname)
            sums.append(entry["sha256"] + "  " + str(arcname))
            entries.append(str(arcname))
        catalog = Path(catalog_path)
        if catalog.is_file():
            _add(zf, catalog, PurePosixPath(addon) / "catalog.json")
            sums.append(sha256_file(catalog) + "  " + str(PurePosixPath(addon) / "catalog.json"))
            entries.append(str(PurePosixPath(addon) / "catalog.json"))
        _add_bytes(zf, json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8"), PurePosixPath(addon) / "manifest.json")
        _add_bytes(zf, ("\n".join(sums) + "\n").encode("utf-8"), "SHA256SUMS")
    return {
        "path": str(target),
        "entries": len(entries) + 1,
        "bytes": target.stat().st_size,
        "sha256": sha256_file(target),
        "addon": addon,
        "version": manifest["version"],
    }


def receipt(body):
    return {
        "schema": "deadlock-classic.package-receipt/1",
        "at": __import__("time").strftime("%Y-%m-%dT%H:%M:%SZ", __import__("time").gmtime()),
        **body,
    }
