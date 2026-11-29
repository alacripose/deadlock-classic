import os
import shutil
import subprocess
import time
from pathlib import Path, PurePosixPath

from . import config
from .errors import Refusal
from .payload import stage as stage_payload

COMPILERS = (
    "game/bin/win64/resourcecompiler.exe",
    "game/bin/linuxsteamrt64/resourcecompiler",
)
GAMEINFO = "game/citadel/gameinfo.gi"
CLIENT_BINARY = "game/bin/win64/deadlock.exe"
COMPILE_SUFFIXES = (".vmap", ".vmdl", ".vdata", ".xml", ".js", ".css")


def find(explicit=None):
    roots = []
    if explicit:
        roots.append(Path(explicit))
    else:
        env = os.environ.get("CSDK13_ROOT")
        if env:
            roots.append(Path(env))
        try:
            configured = config.load().get("csdk_root")
        except FileNotFoundError:
            configured = None
        if configured:
            roots.append(Path(configured))
        for base in (Path.home() / "Downloads", Path.home() / "Desktop"):
            if base.is_dir():
                for pattern in ("*CSDK*", "*csdk*", "*Deadlock*", "*deadlock*"):
                    roots.extend(path for path in sorted(base.glob(pattern)) if path.is_dir())
    for root in roots:
        for relative in COMPILERS:
            compiler = root / relative
            if compiler.is_file():
                gameinfo = root / GAMEINFO
                if not gameinfo.is_file():
                    raise Refusal("csdk-gameinfo-absent", "gameinfo is missing", root=str(root))
                return {"root": root, "compiler": compiler, "gameinfo": gameinfo}
    raise Refusal("csdk-absent", "no CSDK13 tree with a resource compiler", searched=[str(root) for root in roots])


def stage(csdk, addon, payload, catalog_path=None, replace=False):
    content = Path(csdk["root"]) / "content" / "citadel_addons" / addon
    result = stage_payload(payload, content, replace=replace)
    if catalog_path:
        target = content / "catalog.json"
        shutil.copy2(catalog_path, target)
        result["catalog"] = str(target)
    result["content"] = str(content)
    return result


def sources(csdk, addon):
    content = Path(csdk["root"]) / "content" / "citadel_addons" / addon
    if not content.is_dir():
        raise Refusal("addon-absent", "staged addon is missing", path=str(content))
    found = []
    for suffix in COMPILE_SUFFIXES:
        found.extend(content.rglob("*" + suffix))
    return sorted(path for path in found if path.is_file())


def compile(csdk, addon, timeout=900):
    root = Path(csdk["root"])
    content = root / "content"
    game = root / "game" / "citadel"
    found = sources(csdk, addon)
    if not found:
        return {"sources": [], "compiled": 0, "log": None}
    commands = []
    output = root / "game" / "citadel_addons" / addon
    for source in found:
        relative = PurePosixPath("citadel_addons") / addon / source.relative_to(content / "citadel_addons" / addon)
        command = [
            str(csdk["compiler"]),
            "-nop4",
            "-f",
            "-game",
            str(game),
            "-i",
            str(relative),
        ]
        result = subprocess.run(
            command,
            cwd=str(content),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
        )
        commands.append({"source": str(relative), "command": command, "returncode": result.returncode})
        if result.returncode != 0:
            log_dir = config.ROOT / "artifacts" / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            log = log_dir / ("compile-" + addon + ".log")
            log.write_text(
                "$ " + " ".join(command) + "\n\n" + result.stdout + "\n" + result.stderr,
                encoding="utf-8",
            )
            raise Refusal(
                "compile-failed",
                "resource compiler returned " + str(result.returncode),
                source=str(relative),
                log=str(log),
                output=(result.stdout + result.stderr)[-2000:],
            )
    compiled = [
        path
        for path in output.rglob("*")
        if path.is_file() and path.name.endswith("_c")
    ] if output.is_dir() else []
    if not compiled:
        raise Refusal("compile-empty", "compiler returned zero and wrote no _c file", addon=addon)
    log_dir = config.ROOT / "artifacts" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log = log_dir / ("compile-" + addon + ".log")
    log.write_text(
        "".join("$ " + " ".join(row["command"]) + "\n" for row in commands),
        encoding="utf-8",
    )
    return {"sources": [str(path) for path in found], "compiled": len(compiled), "log": str(log)}


def install(csdk, strip, addon, replace=True):
    strip = Path(strip)
    if not (strip / CLIENT_BINARY).is_file():
        raise Refusal("strip-absent", "client binary is missing", root=str(strip))
    csdk_root = Path(csdk["root"])
    if strip.resolve() == csdk_root.resolve():
        raise Refusal("same-tree", "strip root and CSDK root are the same tree")
    compiled = csdk_root / "game" / "citadel_addons" / addon
    if not compiled.is_dir():
        raise Refusal("compiled-absent", "compiled addon is missing", path=str(compiled))
    game_target = strip / "game" / "citadel_addons" / addon
    content_target = strip / "content" / "citadel_addons" / addon
    if game_target.exists():
        if not replace:
            raise Refusal("client-addon-exists", "client addon folder already exists", path=str(game_target))
        shutil.rmtree(game_target)
    shutil.copytree(compiled, game_target)
    content_source = csdk_root / "content" / "citadel_addons" / addon
    if content_source.is_dir():
        if content_target.exists():
            shutil.rmtree(content_target)
        shutil.copytree(content_source, content_target)
    count = sum(1 for path in game_target.rglob("*") if path.is_file())
    return {
        "game": str(game_target),
        "content": str(content_target) if content_target.is_dir() else None,
        "files": count,
        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
