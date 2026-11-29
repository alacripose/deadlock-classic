import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .errors import Refusal

ROOT = Path(__file__).resolve().parent.parent
FLEET = ROOT / "artifacts" / "bots"
MATCH_BODY_LIMIT = 1_048_576
RECEIPT_LOCK = threading.Lock()

CLIENT_LAUNCHER = Path("game") / "bin" / "win64" / "deadlock with Tools.bat"
SERVER_LAUNCHER = Path("game") / "bin" / "win64" / "deadlock with Tools - server.bat"

HEADLESS = ["-novid", "-nosound", "-nojoy", "-console", "-condebug", "-windowed",
            "-noborder", "-w", "640", "-h", "360"]
OFFSCREEN = (-32000, -32000)
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
WM_CHAR = 0x0102
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
VK_RETURN = 0x0D

GROUPS = {"client": CLIENT_LAUNCHER, "server": SERVER_LAUNCHER}


def launcher(root, group="client"):
    root = Path(root)
    relative = GROUPS.get(group)
    if relative is None:
        raise Refusal("bot-group-unknown", f"unknown bot group {group}", groups=sorted(GROUPS))
    script = root / relative
    if not script.is_file():
        raise Refusal("launcher-absent", f"the SDK launcher is missing: {script}", path=str(script))
    environment = {}
    for line in script.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("set "):
            pair = stripped[4:].strip()
            if "=" in pair:
                key, value = pair.split("=", 1)
                if key.strip():
                    environment[key.strip()] = value.strip()
            continue
        if "deadlock.exe" not in stripped.lower():
            continue
        command = stripped[2:] if stripped.startswith(".\\") else stripped
        parts = shlex.split(command, posix=False)
        exe = parts[0].strip('"')
        args = [part.strip('"') for part in parts[1:]]
        resolved = root / "game" / "bin" / "win64" / Path(exe).name
        if not resolved.is_file():
            raise Refusal("client-absent", f"the launcher names a binary that is missing: {resolved}", path=str(resolved))
        return {"exe": str(resolved), "args": args, "source": str(script), "group": group,
                "env": environment}
    raise Refusal("launcher-args-absent", f"no deadlock.exe line in {script}", path=str(script))


def bot_arguments(base, name, headless=True, extra=None):
    args = list(base["args"])
    lowered = " ".join(args).lower()
    if headless:
        if "-windowed" in lowered or "-w " in lowered:
            args += [flag for flag in ("-novid", "-nosound", "-nojoy", "-condebug", "-console")
                     if flag not in lowered]
        else:
            args += HEADLESS
        if "-insecure" not in lowered:
            args.append("-insecure")
    if name:
        args += ["+name", name]
    for item in extra or []:
        args.append(item)
    return args


def plan(root, count=1, out=None, prefix="civ", group="client", map_name=None, extra=None, net_base=None):
    if count < 1:
        raise Refusal("bot-count-invalid", f"a fleet needs at least one bot, got {count}")
    base = launcher(root, group)
    destination = Path(out) if out else FLEET
    bots = []
    for index in range(count):
        name = f"{prefix}{index + 1:02d}"
        instance = destination / name
        args = bot_arguments(base, name, extra=extra)
        port = int(net_base) + index if net_base else None
        if port:
            args += ["-netconport", str(port)]
        bots.append({
            "bot_id": name,
            "exe": base["exe"],
            "args": args,
            "cwd": str(instance),
            "env": base.get("env", {}),
            "log": str(instance / "console.log"),
            "instance": str(instance),
            "net_port": port,
            "hidden": "offscreen",
        })
    if map_name:
        for bot in bots:
            bot["args"] += ["+map", map_name]
    return {"schema": "deadlock-classic.bot-plan/2", "root": str(Path(root)), "source": base["source"],
            "env": base.get("env", {}), "group": group, "headless": True, "count": count, "bots": bots,
            "account_note": "one Steam account per concurrent client; the plan does not hold credentials"}


def _user32():
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.EnumWindows.argtypes = [ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM), wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, wintypes.UINT]
    return ctypes, wintypes, user32


def windows_for(pid):
    if os.name != "nt":
        raise Refusal("platform-unsupported", "window enumeration is Windows only", host=os.name)
    ctypes, wintypes, user32 = _user32()
    found = []

    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def collect(hwnd, _param):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.GetWindowTextLengthW(hwnd) > 0:
            found.append(int(hwnd))
        return True

    user32.EnumWindows(callback_type(collect), 0)
    return found


def hide(hwnd):
    ctypes, _wintypes, user32 = _user32()
    flags = SWP_NOZORDER | SWP_NOACTIVATE
    ok = user32.SetWindowPos(hwnd, None, OFFSCREEN[0], OFFSCREEN[1], 0, 0, flags | SWP_NOSIZE)
    return {"hwnd": hwnd, "offscreen": bool(ok), "at": time.strftime("%Y-%m-%dT%H:%M:%S")}


def send_console(hwnd, text):
    if not hwnd:
        raise Refusal("window-absent", "a console command needs a client window handle")
    ctypes, _wintypes, user32 = _user32()
    sent = 0
    for character in text:
        if user32.PostMessageW(hwnd, WM_CHAR, ord(character), 1):
            sent += 1
    user32.PostMessageW(hwnd, WM_KEYDOWN, VK_RETURN, 1)
    user32.PostMessageW(hwnd, WM_KEYUP, VK_RETURN, 1)
    if sent != len(text):
        raise Refusal("input-dropped", "the client window did not accept every character",
                      sent=sent, expected=len(text), hwnd=hwnd)
    return {"hwnd": hwnd, "characters": sent, "command": text}


def _record(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def registry(out=None):
    return (Path(out) if out else FLEET) / "fleet.jsonl"


def rows(out=None):
    path = registry(out)
    if not path.is_file():
        return []
    body = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            body.append(json.loads(line))
    return body


def fleet_state(out=None):
    latest = {}
    for row in rows(out):
        latest[row["bot_id"]] = row
    return latest


def netconsole(port, text, timeout_s=5, read_s=1.5):
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=timeout_s) as link:
            link.sendall((text + "\n").encode("utf-8"))
            link.settimeout(read_s)
            chunks = []
            while True:
                try:
                    data = link.recv(4096)
                except socket.timeout:
                    break
                if not data:
                    break
                chunks.append(data)
    except OSError as error:
        raise Refusal("netconsole-absent", f"no netconsole on port {port}: {error}", port=port)
    return {"port": int(port), "reply": b"".join(chunks).decode("utf-8", "replace")[:4000]}


def _alive(pid):
    if not pid:
        return False
    try:
        completed = subprocess.run(["tasklist", "/FI", f"PID eq {int(pid)}", "/FO", "CSV", "/NH"],
                                   capture_output=True, text=True, timeout=15,
                                   encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return False
    return str(pid) in (completed.stdout or "")


def _dumps(cwd, since):
    folder = Path(cwd)
    if not folder.is_dir():
        return []
    return [str(path) for path in sorted(folder.glob("*.mdmp")) if path.stat().st_mtime >= since]


def up(root=None, count=1, out=None, prefix="civ", group="client", map_name=None,
       extra=None, wait_s=90, hide_window=True, settle_s=8, net_base=None,
       host="debian", allow_local_dev=False):
    if host != "local-dev":
        raise Refusal("bot-host-player-machine",
                      "bot clients run on the Debian system behind the match tunnel; this machine requests slots",
                      host=host, use="python -m classic.cli bots request --origin <tunnel> --manifest <file> --trust <file>")
    if not allow_local_dev:
        raise Refusal("local-dev-not-authorized",
                      "a local client is a development harness, not a host; pass --allow-local-dev to accept that")
    if not root:
        raise Refusal("client-root-absent", "a local development host still needs --root")
    body = plan(root, count=count, out=out, prefix=prefix, group=group, map_name=map_name,
                extra=extra, net_base=net_base)
    started = []
    for bot in body["bots"]:
        instance = Path(bot["instance"])
        instance.mkdir(parents=True, exist_ok=True)
        command = [bot["exe"], *bot["args"]]
        environment = {**os.environ, **{str(k): str(v) for k, v in (bot.get("env") or {}).items()}}
        launched_at = time.time()
        try:
            process = subprocess.Popen(
                command, cwd=bot["cwd"], env=environment, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "DETACHED_PROCESS", 0),
            )
        except OSError as error:
            raise Refusal("bot-launch-failed", str(error), bot=bot["bot_id"], exe=bot["exe"])
        _record(registry(out), {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": "bot.started",
                                "bot_id": bot["bot_id"], "pid": process.pid, "exe": bot["exe"],
                                "args": bot["args"], "cwd": bot["cwd"], "env": bot.get("env"),
                                "log": bot["log"], "instance": bot["instance"], "headless": True})
        handle = None
        deadline = time.time() + wait_s
        while time.time() < deadline:
            if process.poll() is not None:
                break
            handles = windows_for(process.pid)
            if handles:
                handle = handles[0]
                break
            time.sleep(1)
        hidden = hide(handle) if (handle and hide_window) else None
        if handle and settle_s:
            time.sleep(settle_s)
        alive = process.poll() is None
        log = Path(bot["log"])
        net = bot.get("net_port")
        net_open = False
        net_reply = ""
        if net and alive:
            try:
                answer = netconsole(net, "echo deadlock_classic_bot_online", timeout_s=3, read_s=2)
                net_open = True
                net_reply = answer["reply"]
                log.parent.mkdir(parents=True, exist_ok=True)
                with open(log, "a", encoding="utf-8") as handle_out:
                    handle_out.write(net_reply)
            except Refusal:
                net_open = False
        entry = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": "bot.ready" if alive else "bot.exited",
                 "bot_id": bot["bot_id"], "pid": process.pid, "hwnd": handle, "hidden": hidden,
                 "returncode": process.poll(), "settled_s": settle_s, "net_port": net,
                 "net_open": net_open, "net_reply": net_reply[:600],
                 "log": str(log), "log_present": log.is_file(),
                 "log_bytes": log.stat().st_size if log.is_file() else 0,
                 "dumps": _dumps(bot["cwd"], launched_at)}
        _record(registry(out), entry)
        started.append(entry)
    return {"schema": "deadlock-classic.bot-fleet/2", "ok": all(item["kind"] == "bot.ready" for item in started),
            "root": body["root"], "count": len(started), "bots": started}


def command(bot_id, text, out=None):
    state = fleet_state(out).get(bot_id)
    if not state:
        raise Refusal("bot-not-recorded", f"no fleet row for {bot_id}", bot=bot_id)
    entry = state
    if entry.get("kind") == "bot.exited":
        raise Refusal("bot-exited", f"{bot_id} is not running", bot=bot_id)
    pid = entry.get("pid")
    if not _alive(pid):
        raise Refusal("pid-stale", f"{bot_id} recorded pid {pid} is gone", bot=bot_id, pid=pid)
    port = entry.get("net_port")
    if port:
        answer = netconsole(port, text)
        _record(registry(out), {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": "bot.command",
                                "bot_id": bot_id, "pid": pid, "transport": "netconport",
                                "port": port, "command": text, "reply": answer["reply"][:600]})
        return {"ok": True, "bot": bot_id, "transport": "netconport", "result": answer}
    handles = windows_for(pid)
    if not handles:
        raise Refusal("window-absent", f"{bot_id} has no console window to address", bot=bot_id, pid=pid)
    result = send_console(handles[0], text)
    _record(registry(out), {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": "bot.command",
                            "bot_id": bot_id, "pid": pid, "transport": "window", **result})
    return {"ok": True, "bot": bot_id, "transport": "window", "result": result}


def down(bot_id=None, out=None):
    state = fleet_state(out)
    targets = [bot_id] if bot_id else [key for key, row in state.items() if row.get("kind") != "bot.exited"]
    stopped = []
    for name in targets:
        entry = state.get(name)
        if not entry:
            raise Refusal("bot-not-recorded", f"no fleet row for {name}", bot=name)
        pid = entry.get("pid")
        if not _alive(pid):
            stopped.append({"bot_id": name, "pid": pid, "state": "already-gone"})
            continue
        completed = subprocess.run(["taskkill", "/PID", str(pid), "/T"], capture_output=True, text=True,
                                   timeout=30, encoding="utf-8", errors="replace")
        row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": "bot.exited", "bot_id": name,
               "pid": pid, "returncode": completed.returncode, "signal": "taskkill /T"}
        _record(registry(out), row)
        stopped.append({"bot_id": name, "pid": pid, "state": "stopped" if completed.returncode == 0 else "refused",
                        "detail": (completed.stderr or completed.stdout or "").strip()[:200]})
    return {"ok": all(item["state"] != "refused" for item in stopped), "stopped": stopped}


def request(origin, manifest_path, trust_path, timeout_s=25, token=None):
    from . import match as match_module
    manifest = match_module.load(manifest_path)
    verified = match_module.verify(manifest, trust_path)
    base = str(origin).rstrip("/")
    if not base.startswith("https://") and not base.startswith("http://127.0.0.1"):
        raise Refusal("tunnel-origin-insecure", "matchmaking is reached over https, or loopback in development",
                      origin=base)
    payload = json.dumps(manifest, ensure_ascii=False, sort_keys=True).encode("utf-8")
    headers = {"Content-Type": "application/json", "Accept": "application/json",
               "X-Match-Identity": verified["identity"]}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    import urllib.error
    import urllib.request
    ask = urllib.request.Request(base + "/match", data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(ask, timeout=timeout_s) as answer:
            status = answer.status
            body = json.loads(answer.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:400]
        raise Refusal(f"tunnel-http-{error.code}", detail or error.reason, origin=base)
    except (urllib.error.URLError, OSError) as error:
        raise Refusal("tunnel-unreachable", str(error)[:300], origin=base)
    if not isinstance(body, dict) or not body.get("schema"):
        raise Refusal("assignment-invalid", "the host answered without an assignment document", origin=base)
    return {"ok": True, "origin": base, "status": status, "verified": verified, "assignment": body}


def report(out=None):
    state = fleet_state(out)
    bots = []
    for name, row in sorted(state.items()):
        alive = _alive(row.get("pid"))
        handles = windows_for(row["pid"]) if alive else []
        log = Path(row["log"]) if row.get("log") else None
        port = row.get("net_port")
        reachable = False
        if port and alive:
            try:
                with socket.create_connection(("127.0.0.1", int(port)), timeout=1.5):
                    reachable = True
            except OSError:
                reachable = False
        bots.append({"bot_id": name, "kind": row.get("kind"), "pid": row.get("pid"), "alive": alive,
                     "net_port": port, "net_open": reachable,
                     "hwnd": handles[0] if handles else row.get("hwnd"),
                     "log": str(log) if log else None,
                     "log_present": bool(log and log.is_file()),
                     "log_bytes": log.stat().st_size if log and log.is_file() else 0,
                     "headless": bool(row.get("headless"))})
    return {"schema": "deadlock-classic.bot-report/2", "ok": bool(bots) and all(bot["alive"] for bot in bots),
            "count": len(bots), "running": sum(1 for bot in bots if bot["alive"]), "bots": bots}


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Deadlock Classic bots</title><style>
body{background:#0c0e11;color:#e8e6e1;font:14px/1.5 "IBM Plex Mono",monospace;margin:0;padding:24px}
h1{font:600 18px Archivo,sans-serif;letter-spacing:.02em}
table{border-collapse:collapse;width:100%;margin-top:16px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid #23272d}
th{color:#8d8b86;font-weight:500}
.ok{color:#f0c454}.bad{color:#d8695a}
</style></head><body data-popit="deadlock-bots">
<h1>Deadlock Classic — headless bot fleet</h1>
<p id="state">reading…</p>
<table id="bots"><thead><tr><th>bot</th><th>state</th><th>pid</th><th>window</th><th>log bytes</th></tr></thead><tbody></tbody></table>
<script>
fetch('/report.json').then(r=>r.json()).then(d=>{
  document.getElementById('state').textContent = d.count ? (d.running + ' of ' + d.count + ' running') : 'no bots recorded';
  document.getElementById('state').className = d.ok ? 'ok' : 'bad';
  const body = document.querySelector('#bots tbody');
  d.bots.forEach(b=>{
    const tr = document.createElement('tr');
    [b.bot_id, b.alive ? 'running' : 'stopped', b.pid, b.hwnd || '—', b.log_bytes].forEach(v=>{
      const td = document.createElement('td'); td.textContent = String(v); tr.appendChild(td);
    });
    body.appendChild(tr);
  });
});
</script></body></html>"""


def _match_receipt(out, row):
    import hashlib
    row = dict(row)
    row["at"] = row.get("at") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    row["digest"] = "sha256:" + hashlib.sha256(json.dumps(row, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    target = Path(out) / "match-receipts.jsonl" if out else FLEET / "match-receipts.jsonl"
    with RECEIPT_LOCK:
        _record(target, row)
    return row


def serve(port=8797, out=None, background=True, trust=None, client=None, root=None,
          localization_reference=None, receipts=None, base_display=99, net_base=28001):
    body = report(out)

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, payload, kind="application/json"):
            raw = payload if isinstance(payload, bytes) else json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _refuse(self, status, code, detail):
            self._send(status, {"ok": False, "refusal": code, "detail": detail})

        def do_GET(self):
            if self.path.startswith("/report.json"):
                self._send(200, json.dumps(report(out), indent=2).encode("utf-8"))
                return
            self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")

        def do_POST(self):
            if self.path.split("?", 1)[0] != "/match":
                self._refuse(404, "endpoint-absent", "only /match accepts a manifest")
                return
            if not trust or not client:
                self._refuse(503, "match-endpoint-unconfigured", "serve needs a trust file and a client binary")
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                self._refuse(400, "match-length-invalid", "Content-Length is not a number")
                return
            if length <= 0 or length > MATCH_BODY_LIMIT:
                self._refuse(413, "match-body-invalid", f"body must be 1 to {MATCH_BODY_LIMIT} bytes")
                return
            raw = self.rfile.read(length)
            try:
                manifest = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                self._refuse(400, "match-json-invalid", str(error)[:200])
                return
            if not isinstance(manifest, dict):
                self._refuse(400, "match-invalid", "a manifest is a JSON object")
                return
            from . import match as match_module
            from .errors import Refusal
            try:
                verified = match_module.verify(manifest, trust)
            except Refusal as error:
                _match_receipt(receipts or out, {"kind": "match.refused", "code": error.code,
                                                "detail": str(error)[:300], "remote": self.client_address[0]})
                self._refuse(403, error.code, str(error))
                return
            header = self.headers.get("X-Match-Identity")
            if header and header != verified["identity"]:
                _match_receipt(receipts or out, {"kind": "match.refused", "code": "match-identity-header",
                                                "remote": self.client_address[0]})
                self._refuse(409, "match-identity-header", "the identity header is not the verified identity")
                return
            try:
                assigned = botfleet_assignment(manifest, client, root=root, base_display=base_display,
                                               net_base=net_base)
                materialised = botfleet_materialise(assigned["slots"], localization_reference=localization_reference,
                                                    root=root, match_id=manifest.get("match_id"))
            except Refusal as error:
                _match_receipt(receipts or out, {"kind": "match.refused", "code": error.code,
                                                "detail": str(error)[:300], "remote": self.client_address[0]})
                self._refuse(409, error.code, str(error))
                return
            receipt = _match_receipt(receipts or out, {"kind": "match.assigned", "match_id": manifest.get("match_id"),
                                                       "identity": verified["identity"], "remote": self.client_address[0],
                                                       "signers": verified["signers"], "residents": [
                                                           {"resident_id": item["resident_id"], "hero": item["hero"],
                                                            "state_dir": item["state_dir"]} for item in assigned["slots"]],
                                                       "civilians": materialised.get("civilians", [])})
            payload = dict(assigned)
            payload.update({"ok": True, "schema": "deadlock-classic.match-assignment/1",
                            "verified": verified, "materialised": materialised, "receipt": receipt})
            self._send(200, payload)

        def log_message(self, *_args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    if background:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
    else:
        server.serve_forever()
    return server, body


def botfleet_assignment(manifest, client, root=None, base_display=99, net_base=28001):
    from . import botfleet
    return botfleet.assignment(manifest, client, root=root, base_display=base_display, net_base=net_base)


def botfleet_materialise(slots, localization_reference=None, root=None, match_id=None):
    from . import botfleet
    return botfleet.materialise(slots, localization_reference=localization_reference, root=root, match_id=match_id)


def wait():
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        return


def _tunnel_url(text):
    found = re.findall(r"https://[A-Za-z0-9.-]+\.trycloudflare\.com", str(text or ""))
    return found[-1] if found else None


def tunnel(port=8797, binary=None, timeout_s=45, out=None):
    executable = binary or shutil.which("cloudflared")
    if not executable:
        raise Refusal("tunnel-absent", "cloudflared is not on PATH", port=port)
    command = [executable, "tunnel", "--url", f"http://127.0.0.1:{int(port)}", "--no-autoupdate"]
    try:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                   start_new_session=True)
    except OSError as error:
        raise Refusal("tunnel-start-failed", str(error)[:300], port=port)
    lines = []

    def collect():
        for line in process.stdout:
            lines.append(line)

    reader = threading.Thread(target=collect, daemon=True)
    reader.start()
    deadline = time.time() + timeout_s
    url = None
    while time.time() < deadline and process.poll() is None:
        url = _tunnel_url("".join(lines))
        if url:
            break
        time.sleep(0.2)
    url = url or _tunnel_url("".join(lines))
    if not url:
        process.terminate()
        raise Refusal("tunnel-url-absent", "cloudflared printed no quick tunnel URL",
                      port=port, output="".join(lines)[-1200:])
    record = {"ok": True, "url": url, "port": int(port), "pid": process.pid, "command": command,
              "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    target = Path(out) if out else FLEET
    target.mkdir(parents=True, exist_ok=True)
    log = target / "tunnel.log"
    log.write_text("".join(lines), encoding="utf-8")
    (target / "tunnel.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    record["log"] = str(log)
    return record


def probe(port=8797, out=None, timeout_s=20):
    server, body = serve(port=port, out=out)
    checks = []
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=timeout_s) as response:
            page = response.read().decode("utf-8")
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/report.json", timeout=timeout_s) as response:
            served = json.loads(response.read().decode("utf-8"))
        checks.append({"name": "page carries the popit marker", "passed": 'data-popit="deadlock-bots"' in page})
        checks.append({"name": "page carries the fleet table", "passed": 'id="bots"' in page})
        checks.append({"name": "report schema", "passed": served.get("schema") == "deadlock-classic.bot-report/2"})
        checks.append({"name": "report matches the local reading",
                       "passed": served.get("count") == body.get("count") and served.get("running") == body.get("running")})
        checks.append({"name": "every surfaced bot carries a live-or-named state",
                       "passed": all("alive" in bot and "bot_id" in bot for bot in served.get("bots", []))})
    finally:
        server.shutdown()
    return {"ok": all(check["passed"] for check in checks), "checks": checks, "port": port, "count": body.get("count")}
