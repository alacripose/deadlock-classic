import hashlib
import json
import re
import shutil
from pathlib import Path, PurePosixPath

from .errors import Refusal

SCHEMA = "deadlock-classic.payload/1"
ADDON = re.compile(r"^[a-z0-9][a-z0-9_]{1,40}$")
VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
DIGEST = re.compile(r"^[0-9a-f]{64}$")
DRIVE = re.compile(r"^[A-Za-z]:")
REFUSED_SUFFIX = (".vpk", ".exe", ".dll", ".so", ".dylib")
REFUSED_PREFIX = ("game/",)


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def path_error(relative):
    if not isinstance(relative, str) or not relative:
        return "path must be a non-empty string"
    if "\\" in relative:
        return "path must use forward slashes"
    if DRIVE.match(relative) or relative.startswith("/"):
        return "path must be relative"
    parts = PurePosixPath(relative).parts
    if not parts or any(part in ("..", ".") for part in parts):
        return "path must not contain . or .."
    if relative.endswith("/"):
        return "path must name a file"
    low = relative.lower()
    for suffix in REFUSED_SUFFIX:
        if low.endswith(suffix):
            return "file type is refused: " + suffix
    if low.startswith(REFUSED_PREFIX):
        return "game/ paths are refused"
    return None


def validate(data):
    errors = []
    if not isinstance(data, dict):
        return ["manifest must be a JSON object"]
    if data.get("schema") != SCHEMA:
        errors.append("schema must be " + SCHEMA)
    addon = data.get("addon")
    if not isinstance(addon, str) or not ADDON.fullmatch(addon):
        errors.append("addon must be a lowercase name")
    version = data.get("version")
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        errors.append("version must be x.y.z")
    notes = data.get("notes")
    if notes is not None and not isinstance(notes, str):
        errors.append("notes must be a string")
    files = data.get("files")
    if not isinstance(files, list):
        errors.append("files must be an array")
        return errors
    seen = set()
    for index, entry in enumerate(files):
        label = "files[%d]" % index
        if not isinstance(entry, dict):
            errors.append(label + " must be an object")
            continue
        relative = entry.get("path")
        problem = path_error(relative)
        if problem:
            errors.append(label + ": " + problem)
        elif relative in seen:
            errors.append(label + ": path is duplicated")
        else:
            seen.add(relative)
        size = entry.get("bytes")
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            errors.append(label + ".bytes must be a non-negative integer")
        digest = entry.get("sha256")
        if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
            errors.append(label + ".sha256 must be a sha256 hex string")
        if not isinstance(entry.get("redistributable"), bool):
            errors.append(label + ".redistributable must be true or false")
    return errors


def load(root, verify=True):
    root = Path(root)
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        raise Refusal("payload-manifest-absent", "manifest.json is missing", root=str(root))
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise Refusal("payload-json", str(error), path=str(manifest_path)) from None
    errors = validate(data)
    if errors:
        raise Refusal("payload-invalid", errors[0], errors=errors)
    resolved_root = root.resolve()
    files = []
    for entry in data["files"]:
        relative = entry["path"]
        target = root / PurePosixPath(relative)
        if target.is_symlink():
            raise Refusal("payload-symlink", relative)
        try:
            target.resolve().relative_to(resolved_root)
        except ValueError:
            raise Refusal("payload-escape", relative) from None
        if not target.is_file():
            raise Refusal("payload-file-absent", relative)
        size = target.stat().st_size
        if size != entry["bytes"]:
            raise Refusal("payload-size", relative, expected=entry["bytes"], found=size)
        if verify:
            digest = sha256_file(target)
            if digest != entry["sha256"]:
                raise Refusal("payload-digest", relative, expected=entry["sha256"], found=digest)
        files.append({**entry, "source": target})
    return {"root": root, "manifest": data, "files": files}


def stage(payload, target, replace=False):
    target = Path(target)
    if target.exists():
        if not replace:
            raise Refusal("addon-exists", "addon folder already exists", path=str(target))
        shutil.rmtree(target)
    target.mkdir(parents=True)
    for entry in payload["files"]:
        destination = target / PurePosixPath(entry["path"])
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(entry["source"], destination)
    return {"target": str(target), "files": len(payload["files"])}


def summary(payload):
    return {
        "addon": payload["manifest"]["addon"],
        "version": payload["manifest"]["version"],
        "root": str(payload["root"]),
        "files": len(payload["files"]),
        "bytes": sum(entry["bytes"] for entry in payload["files"]),
        "redistributable": sum(1 for entry in payload["files"] if entry["redistributable"]),
    }
