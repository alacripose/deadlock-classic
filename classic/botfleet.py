import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import civilian
from .errors import Refusal

SCHEMA = "deadlock-classic.bot-assignment/1"
ROOT = Path("/var/lib/deadlock-classic")
HEADLESS = ["-novid", "-nosound", "-nojoy", "-console", "-condebug", "-windowed",
            "-noborder", "-w", "640", "-h", "360", "-insecure", "-clientonly",
            "-allowmultiple", "-multiple_tools_instances"]
RUNTIMES = ("wine", "wine64")
XVFB = ("Xvfb", "xvfb-run")


def _which(*names):
    return {name: shutil.which(name) for name in names}


def host_report(root=None, client=None):
    binaries = _which(*XVFB, *RUNTIMES, "cloudflared", "vulkaninfo")
    report = {
        "host": sys.platform,
        "is_linux": sys.platform.startswith("linux"),
        "root": str(Path(root) if root else ROOT),
        "client": str(client) if client else None,
        "client_present": bool(client and Path(client).is_file()),
        "binaries": binaries,
        "xvfb_present": all(binaries.get(name) for name in XVFB),
        "runtime_present": any(binaries.get(name) for name in RUNTIMES),
        "tunnel_present": bool(binaries.get("cloudflared")),
        "vulkan_present": bool(binaries.get("vulkaninfo")),
        "display_present": bool(os.environ.get("DISPLAY")),
    }
    report["refusals"] = []
    for code, passed, detail in (
        ("host-not-linux", report["is_linux"], f"this host is {sys.platform}"),
        ("xvfb-absent", report["xvfb_present"], "a bot needs a virtual display"),
        ("runtime-absent", report["runtime_present"], "the client is a Windows binary and needs wine"),
        ("client-absent", report["client_present"], "no client binary was named or found"),
        ("tunnel-absent", report["tunnel_present"], "matchmaking reaches this host over cloudflared"),
    ):
        if not passed:
            report["refusals"].append({"code": code, "detail": detail})
    report["ok"] = not report["refusals"]
    return report


def assignment(manifest, client, root=None, base_display=99, net_base=28001, xvfb_screen="640x360x24"):
    base = Path(root) if root else ROOT
    client_path = Path(client)
    if not client_path.is_file():
        raise Refusal("client-absent", f"no client binary at {client_path}")
    residents = manifest.get("residents") or []
    if not residents:
        raise Refusal("match-residents-absent", "the manifest carries no resident slots")
    if manifest.get("identity") is None:
        raise Refusal("match-unverified", "assign a verified manifest, not raw request data")
    slots = []
    for index, resident in enumerate(residents):
        resident_id = resident["resident_id"]
        state = base / "residents" / resident_id
        display = base_display + index
        port = net_base + index
        slots.append({
            "resident_id": resident_id,
            "hero": resident.get("hero"),
            "body_id": resident.get("body_id"),
            "persistent": bool(resident.get("persistent", True)),
            "state_dir": str(state),
            "display": f":{display}",
            "net_port": port,
            "cwd": str(base / "bots" / resident_id),
            "client": str(client_path),
            "distribution": os.environ.get("WINEARCH", "win64"),
            "args": [*HEADLESS, "-netconport", str(port), "+name", resident_id],
            "launch": ["xvfb-run", "-a", "-n", str(display), "-s", f"-screen 0 {xvfb_screen}",
                       "wine", str(client_path)],
            "hidden": "virtual-display",
        })
    return {"schema": SCHEMA, "root": str(base), "match_id": manifest.get("match_id"),
            "match_identity": manifest.get("identity"), "host": manifest.get("host"),
            "count": len(slots), "slots": slots,
            "persistence": "each resident keeps its state_dir across matches"}


def state_of(root, resident_id):
    base = Path(root) if root else ROOT
    return {"resident_id": resident_id, "state_dir": str(base / "residents" / resident_id)}


def materialise(slots, localization_reference=None, root=None, match_id=None):
    created = []
    for slot in slots:
        for key in ("state_dir", "cwd"):
            folder = Path(slot[key])
            folder.mkdir(parents=True, exist_ok=True)
            created.append(str(folder))
        record = Path(slot["state_dir"]) / "resident.json"
        if not record.is_file():
            record.write_text(json.dumps({"resident_id": slot["resident_id"], "hero": slot["hero"],
                                          "body_id": slot["body_id"], "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},
                                         indent=2, sort_keys=True) + "\n", encoding="utf-8")
    seeded = []
    if localization_reference:
        base = Path(root) if root else (Path(slots[0]["state_dir"]).parent.parent if slots else ROOT)
        seeded = civilian.seed_slots(slots, localization_reference, base, match_id=match_id)
    return {"created": created, "residents": len(slots), "civilians": seeded}


def launch(slots, settle_s=20):
    problems = host_problems()
    if problems:
        raise Refusal("host-refused", "this host cannot run bot clients", problems=problems)
    started = []
    for slot in slots:
        launched = time.time()
        process = subprocess.Popen(slot["launch"], cwd=slot["cwd"], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   start_new_session=True)
        time.sleep(0.2)
        alive = process.poll() is None
        started.append({"resident_id": slot["resident_id"], "pid": process.pid, "display": slot["display"],
                        "net_port": slot["net_port"], "alive": alive, "returncode": process.poll(),
                        "launched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(launched))})
    if settle_s:
        time.sleep(settle_s)
    for row in started:
        row["alive"] = _pid_alive(row["pid"])
    return {"ok": all(row["alive"] for row in started), "count": len(started), "bots": started}


def host_problems():
    report = host_report(client=os.environ.get("DEADLOCK_CLASSIC_CLIENT"))
    return [item for item in report["refusals"] if item["code"] != "client-absent"]


def _pid_alive(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def stop(pid, timeout_s=10):
    try:
        os.kill(pid, 15)
    except OSError as error:
        raise Refusal("bot-not-recorded", f"pid {pid} is not running: {error}", pid=pid)
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if not _pid_alive(pid):
            return {"pid": pid, "state": "stopped"}
        time.sleep(0.5)
    os.kill(pid, 9)
    return {"pid": pid, "state": "killed"}
