import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path, PurePosixPath

from .errors import Refusal

SCHEMA = "deadlock-classic.payload/1"
ADDON = re.compile(r"^[a-z0-9][a-z0-9_]{1,40}$")
VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
DIGEST = re.compile(r"^[0-9a-f]{64}$")
DRIVE = re.compile(r"^[A-Za-z]:")
REFUSED_SUFFIX = (".vpk", ".exe", ".dll", ".so", ".dylib")
REFUSED_PREFIX = ("game/",)
# **An entry either comes from this repository or it does not.** The pack record names the
# origin of each entry, and only `payload source` can be rebuilt from a clone. The vocabulary
# is closed, so a new origin is refused until someone declares it here.
REBUILDABLE = "payload source"
ORIGINS = (REBUILDABLE, "local data build", "May 2024 reference")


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


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          errors="replace", timeout=120)


def checkout(root):
    found = git(root, "rev-parse", "--show-toplevel")
    if found.returncode != 0:
        raise Refusal("payload-no-checkout",
                      "the payload is not in a git checkout, so no clone can be tested",
                      path=str(root))
    return Path(found.stdout.strip()).resolve()


def pack_errors(pack, files=None):
    if not isinstance(pack, dict):
        return ["vpk must be an object"]
    entries = pack.get("entries")
    if not isinstance(entries, list) or not entries:
        return ["vpk.entries must be a non-empty array"]
    errors = []
    names = []
    for index, row in enumerate(entries):
        label = "vpk.entries[%d]" % index
        if not isinstance(row, dict):
            errors.append(label + " must be an object")
            continue
        name = row.get("path")
        if not isinstance(name, str) or not name:
            errors.append(label + ".path must be a name")
        else:
            names.append(name)
        size = row.get("bytes")
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            errors.append(label + ".bytes must be a non-negative integer")
        if row.get("origin") not in ORIGINS:
            errors.append(label + ".origin must be one of " + ", ".join(ORIGINS))
    if len(set(names)) != len(names):
        errors.append("a vpk entry path is repeated")
    if pack.get("entry_count") != len(entries):
        errors.append("vpk.entry_count must be %d" % len(entries))
    total = sum(row["bytes"] for row in entries
                if isinstance(row, dict) and isinstance(row.get("bytes"), int))
    if pack.get("entry_bytes") != total:
        errors.append("vpk.entry_bytes must be %d" % total)
    digest = pack.get("sha256")
    if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
        errors.append("vpk.sha256 must be a sha256 hex string")
    size = pack.get("bytes")
    if not isinstance(size, int) or isinstance(size, bool) or size < 0:
        errors.append("vpk.bytes must be a non-negative integer")
    name = pack.get("file")
    if (not isinstance(name, str) or not name or "/" in name or "\\" in name
            or name in (".", "..")):
        errors.append("vpk.file must be a file name, not a path")
    if files is not None:
        # **A source entry has to name the file it came from.** The label alone is free text,
        # so before this a pack could call every entry a payload source and the check agreed.
        # Now each such entry carries `from`, and the name must be one of the manifest's files.
        for row in entries:
            if not isinstance(row, dict):
                continue
            source = row.get("from")
            if row.get("origin") == REBUILDABLE:
                if source not in files:
                    errors.append("%s is called a payload source but names no listed file"
                                  % row.get("path"))
            elif source is not None:
                errors.append("%s is not a payload source but names one" % row.get("path"))
    return errors


def verify(root, vpk=None):
    body = load(root)
    root = Path(root).resolve()
    base = checkout(root)
    sources = []
    for entry in body["files"]:
        target = Path(entry["source"]).resolve()
        try:
            sources.append(target.relative_to(base).as_posix())
        except ValueError:
            raise Refusal("payload-outside-checkout",
                          "a manifest file sits outside the git checkout",
                          path=entry["path"]) from None
    # **The pathspec is relative to the checkout root, not to the payload folder.** Measured
    # before this: `git -C payload ls-files -- payload/...` looked for `payload/payload/...`
    # and called all six files untracked on the commit that added them.
    tracked = {line.strip() for line in git(base, "ls-files", "--", *sources).stdout.splitlines()
               if line.strip()}
    untracked = [name for name in sources if name not in tracked]
    if untracked:
        raise Refusal("payload-untracked",
                      "a clone would not have a file the manifest names", files=untracked)
    pack = body["manifest"].get("vpk")
    problems = pack_errors(pack, [entry["path"] for entry in body["files"]])
    if problems:
        raise Refusal("payload-pack-inventory", problems[0], errors=problems)
    entries = pack["entries"]
    total = sum(row["bytes"] for row in entries)
    from_sources = sum(1 for row in entries if row["origin"] == REBUILDABLE)
    external = len(entries) - from_sources
    record = {"file": pack["file"], "bytes": pack["bytes"], "sha256": pack["sha256"],
              "entries": len(entries), "entry_bytes": total,
              "from_sources": from_sources, "external": external,
              "reproducible": "yes" if not external else "no"}
    if external:
        record["refusal"] = ("payload-pack-unreproducible: %d of %d entries are not in this "
                             "repository" % (external, len(entries)))
    target = Path(vpk) if vpk else None
    if target is not None and not target.is_file():
        raise Refusal("payload-pack-absent", "the VPK named for the check is not on disk",
                      path=str(target))
    if target is None:
        candidate = root.parent / "dist" / pack["file"]
        target = candidate if candidate.is_file() else None
    if target is None:
        record["vpk"] = "absent"
    else:
        size = target.stat().st_size
        if size != pack["bytes"]:
            raise Refusal("payload-pack-size", "the VPK is not the size the manifest records",
                          expected=pack["bytes"], found=size, path=str(target))
        digest = sha256_file(target)
        if digest != pack["sha256"]:
            raise Refusal("payload-pack-digest", "the VPK is not the file the manifest records",
                          expected=pack["sha256"], found=digest, path=str(target))
        record["vpk"] = "matched"
    return {"root": str(root), "checkout": str(base), "addon": body["manifest"]["addon"],
            "version": body["manifest"]["version"], "files": len(body["files"]),
            "bytes": sum(entry["bytes"] for entry in body["files"]), "vpk": record}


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


def load(root, check=True):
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
        if check:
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
