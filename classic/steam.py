import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import config
from .config import APP_ID
from .errors import Refusal
from .vdf import parse

MANIFEST = "appmanifest_%d.acf" % APP_ID


def roots():
    candidates = []
    env = os.environ.get("STEAM_ROOT")
    if env:
        candidates.append(Path(env))
    if sys.platform == "win32":
        try:
            import winreg
            for hive, key in (
                (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam"),
            ):
                try:
                    with winreg.OpenKey(hive, key) as handle:
                        value, _ = winreg.QueryValueEx(handle, "SteamPath")
                    candidates.append(Path(value))
                except OSError:
                    continue
        except ImportError:
            pass
        for base in (os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES")):
            if base:
                candidates.append(Path(base) / "Steam")
    else:
        candidates.append(Path.home() / ".steam" / "steam")
        candidates.append(Path.home() / ".local" / "share" / "Steam")
    found = []
    seen = set()
    for candidate in candidates:
        try:
            real = candidate.expanduser().resolve()
        except OSError:
            continue
        if real in seen:
            continue
        seen.add(real)
        if (real / "steamapps").is_dir():
            found.append(real)
    return found


def libraries(root):
    root = Path(root)
    paths = [root]
    index = root / "steamapps" / "libraryfolders.vdf"
    if index.is_file():
        data = parse(index.read_text(encoding="utf-8", errors="replace"))
        folders = data.get("libraryfolders") or data.get("LibraryFolders") or {}
        for key, entry in folders.items():
            folder = entry.get("path") if isinstance(entry, dict) else entry
            if isinstance(folder, str) and folder:
                paths.append(Path(folder))
            elif key.isdigit() and isinstance(folder, str):
                paths.append(Path(folder))
    found = []
    seen = set()
    for candidate in paths:
        try:
            real = candidate.expanduser().resolve()
        except OSError:
            continue
        if real in seen:
            continue
        seen.add(real)
        found.append(real)
    return found


def app(libs):
    for library in libs:
        manifest = Path(library) / "steamapps" / MANIFEST
        if not manifest.is_file():
            continue
        data = parse(manifest.read_text(encoding="utf-8", errors="replace"))
        state = data.get("AppState") or data.get("appstate") or {}
        install = state.get("installdir")
        if not install:
            continue
        return {
            "library": str(library),
            "manifest": str(manifest),
            "installdir": install,
            "game": str(Path(library) / "steamapps" / "common" / install),
            "buildid": state.get("buildid"),
            "stateflags": state.get("StateFlags"),
        }
    return None


def inventory(game):
    game = Path(game)
    citadel = game / "game" / "citadel"
    if not citadel.is_dir():
        raise Refusal("game-absent", "no game/citadel under the install", game=str(game))
    vpks = sorted(citadel.glob("*.vpk"))
    return {
        "citadel": str(citadel),
        "vpks": [{"name": path.name, "bytes": path.stat().st_size} for path in vpks],
        "steam_inf": (citadel / "steam.inf").is_file(),
    }


def find_steamcmd(explicit=None):
    if explicit:
        path = Path(explicit)
        if path.is_file():
            return path
        raise Refusal("steamcmd-absent", "configured steamcmd does not exist", path=str(path))
    try:
        configured = config.load().get("steamcmd")
    except FileNotFoundError:
        configured = None
    if configured:
        path = Path(configured)
        if path.is_file():
            return path
        raise Refusal("steamcmd-absent", "configured steamcmd does not exist", path=str(path))
    for name in ("steamcmd", "steamcmd.exe"):
        found = shutil.which(name)
        if found:
            return Path(found)
    candidates = [Path.home() / "steamcmd" / "steamcmd.exe", Path("C:/steamcmd/steamcmd.exe")]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.insert(0, Path(local) / "SteamCMD" / "steamcmd.exe")
    for path in candidates:
        if path.is_file():
            return path
    return None


def install_url():
    return "steam://install/%d" % APP_ID


def open_install_page():
    url = install_url()
    if sys.platform == "win32":
        os.startfile(url)
        return url
    if sys.platform == "darwin":
        subprocess.run(["open", url], check=False)
        return url
    subprocess.run(["xdg-open", url], check=False)
    return url


def plan(game, login, steamcmd=None):
    if not isinstance(login, str) or not login.strip() or login.startswith("-"):
        raise Refusal("login-required", "a Steam account name is required")
    binary = steamcmd or find_steamcmd()
    if binary is None:
        raise Refusal("steamcmd-absent", "steamcmd is not on PATH")
    return [
        str(binary),
        "+force_install_dir",
        str(game),
        "+login",
        login.strip(),
        "+app_update",
        str(APP_ID),
        "validate",
        "+quit",
    ]


def run_plan(command, timeout=3600):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
    )
    return {
        "returncode": result.returncode,
        "stdout": result.stdout[-8000:],
        "stderr": result.stderr[-8000:],
    }
