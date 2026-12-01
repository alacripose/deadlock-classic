import os
import re
import shutil
import subprocess
from pathlib import Path

from . import config
from .errors import Refusal
from .payload import sha256_file

NAME = re.compile(r"^[a-z0-9][a-z0-9_]{1,40}$")
TOOLS = ("Source2Viewer-CLI.exe", "Source2Viewer-CLI")


def find(explicit=None):
    roots = []
    if explicit:
        roots.append(Path(explicit))
    env = os.environ.get("SOURCE2VIEWER")
    if env:
        roots.append(Path(env))
    try:
        configured = config.load().get("s2v")
    except FileNotFoundError:
        configured = None
    if configured:
        roots.append(Path(configured))
    for base in (Path.home() / "Downloads", Path.home() / "Downloads" / "cli-windows-x64"):
        for name in TOOLS:
            roots.append(base / name)
    for root in roots:
        root = root.expanduser()
        if root.is_file():
            return root
        if root.is_dir():
            for name in TOOLS:
                candidate = root / name
                if candidate.is_file():
                    return candidate
    raise Refusal("vpk-tool-absent", "no Source2Viewer CLI was found", searched=[str(root) for root in roots])


def create(source, dest, name=None, tool=None, replace=False):
    source = Path(source)
    dest = Path(dest)
    if not source.is_dir():
        raise Refusal("vpk-source-absent", "compiled addon folder is missing", path=str(source))
    addon = name or source.name
    if not NAME.fullmatch(addon):
        raise Refusal("vpk-name", "addon name must be lowercase", name=addon)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / (addon + "_dir.vpk")
    if target.exists():
        if not replace:
            raise Refusal("vpk-exists", "VPK already exists", path=str(target))
        target.unlink()
    entries = sum(1 for path in source.rglob("*") if path.is_file())
    command = [str(find(tool)), "-i", str(source), "--vpk_create", str(target)]
    result = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=300)
    if result.returncode != 0:
        raise Refusal(
            "vpk-create-failed",
            "Source2Viewer returned " + str(result.returncode),
            output=(result.stdout + result.stderr)[-2000:],
        )
    if not target.is_file():
        raise Refusal("vpk-empty", "Source2Viewer wrote no VPK", path=str(target))
    return {
        "path": str(target),
        "name": addon,
        "entries": entries,
        "bytes": target.stat().st_size,
        "sha256": sha256_file(target),
    }


def install(source, game, name="pak03", replace=False):
    source = Path(source)
    game = Path(game)
    if not source.is_file():
        raise Refusal("vpk-absent", "VPK is missing", path=str(source))
    if not NAME.fullmatch(name):
        raise Refusal("vpk-name", "addon name must be lowercase", name=name)
    addons = game / "game" / "citadel" / "addons"
    if not addons.is_dir():
        raise Refusal("game-addons-absent", "game addon root is missing", path=str(addons))
    target = addons / (name + "_dir.vpk")
    if target.exists():
        if not replace:
            raise Refusal("vpk-target-exists", "installed VPK already exists", path=str(target))
        target.unlink()
    shutil.copy2(source, target)
    return {
        "path": str(target),
        "bytes": target.stat().st_size,
        "sha256": sha256_file(target),
    }
