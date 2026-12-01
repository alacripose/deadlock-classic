import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import civilian, match as match_module, relay
from .errors import Refusal

SCHEMA = "deadlock-classic.scratch-session/1"
ASSIGNMENT = "deadlock-classic.match-assignment/2"
HOST_SCHEMA = "deadlock-classic.match-host/1"
DEFAULT_PORT = 8797
DEFAULT_GAME_PORT = 27115
MAX_BODY = 1_048_576
LOCK = threading.Lock()
TUNNELS = []


def stamp():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _digest(row):
    raw = json.dumps(row, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _write(path, body):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(body, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def _append(path, row):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    row = dict(row)
    row.setdefault("at", stamp())
    row["digest"] = _digest(row)
    with LOCK, open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return row


def _read(path):
    target = Path(path)
    return json.loads(target.read_text(encoding="utf-8")) if target.is_file() else None


def _tunnel_url(text):
    found = re.findall(r"https://[A-Za-z0-9.-]+\.trycloudflare\.com", str(text or ""))
    return found[-1] if found else None


def start_tunnel(binary, port, out, timeout_s=60):
    executable = binary or shutil.which("cloudflared")
    if not executable:
        raise Refusal("tunnel-absent", "cloudflared is not available")
    command = [executable, "tunnel", "--url", f"http://127.0.0.1:{int(port)}", "--no-autoupdate"]
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                               errors="replace", start_new_session=True)
    lines = []

    def collect():
        for line in process.stdout:
            lines.append(line)

    threading.Thread(target=collect, daemon=True).start()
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
                      output="".join(lines)[-1200:])
    TUNNELS.append(process)
    record = {"url": url, "port": int(port), "pid": process.pid, "started_at": stamp(),
              "command": command, "binary": executable}
    target = Path(out)
    target.mkdir(parents=True, exist_ok=True)
    (target / "tunnel.log").write_text("".join(lines), encoding="utf-8")
    _write(target / "tunnel.json", record)
    return record


def server_arguments(game_root, map_name, port, cfg="citadel_botmatch_practice_6v6"):
    return [
        "-noassert", "-insecure", "-DANGER_MODE_ignore_schema_mismatches", "-game", "citadel",
        "-allow-no-lobby-connect", "-condebug", "-netconport", "27118",
        "+tv_citadel_auto_record", "0", "+spec_replay_enable", "0",
        "+tv_enable", "0", "+citadel_upload_replay_enabled", "0", "-dedicated",
        "-convars_visible_by_default", "-allow_no_lobby_connect", "-noassert",
        "+map", map_name, "+sv_cheats", "1", "+net_showudp", "1",
        "+exec", cfg, "+citadel_solo_bot_match", "0", "-port", str(int(port)),
    ]


def client_arguments(address, name="player", netcon_port=None):
    arguments = [
        "-game", "citadel", "-insecure", "-allow-no-lobby-connect", "-allowmultiple",
        "-novid", "-nosound", "-nojoy", "-console", "-condebug", "-windowed", "-noborder",
        "-w", "640", "-h", "360",
    ]
    if netcon_port:
        arguments += ["-netconport", str(int(netcon_port))]
    return arguments + ["+name", name, "+connect", address]


def _udp_open(port):
    if os.name != "nt":
        try:
            completed = subprocess.run(["ss", "-H", "-lun"], capture_output=True, text=True,
                                       encoding="utf-8", errors="replace", timeout=15)
        except (OSError, subprocess.TimeoutExpired):
            return False
        return any(f":{int(port)}" in line for line in completed.stdout.splitlines())
    try:
        completed = subprocess.run(["netstat", "-ano", "-p", "UDP"], capture_output=True,
                                   text=True, encoding="utf-8", errors="replace", timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return any(f":{int(port)}" in line for line in completed.stdout.splitlines())


def _alive(pid):
    if not pid:
        return False
    if os.name != "nt":
        try:
            os.kill(int(pid), 0)
        except OSError:
            return False
        return True
    try:
        completed = subprocess.run(["tasklist", "/FI", f"PID eq {int(pid)}", "/FO", "CSV", "/NH"],
                                   capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return str(int(pid)) in (completed.stdout or "")


def _ge_protons(root=None):
    base = Path(root or os.environ.get("DEADLOCK_CLASSIC_PROTON_ROOT") or "/opt/ge")
    if not base.is_dir():
        return []
    found = [path for path in base.glob("*/proton") if path.is_file()]
    def version(path):
        return tuple(int(part) for part in re.findall(r"[0-9]+", path.parent.name))
    return sorted(found, key=version, reverse=True)


def _proton():
    if os.name == "nt":
        return None
    explicit = os.environ.get("DEADLOCK_CLASSIC_PROTON")
    if explicit:
        path = Path(explicit)
        if path.is_file():
            return path
    for path in (Path("/opt/proton/proton"), Path.home() / ".local" / "share" / "Steam" / "steam" / "ubuntu12_64" / "proton"):
        if path.is_file():
            return path
    for path in _ge_protons():
        return path
    found = shutil.which("proton")
    return Path(found) if found else None


def _launch(executable, arguments):
    proton = _proton()
    if os.name == "nt" or proton is None:
        return [str(executable), *arguments], dict(os.environ)
    environment = dict(os.environ)
    environment.setdefault("STEAM_COMPAT_CLIENT_INSTALL_PATH", str(Path.home() / ".steam" / "debian-installation"))
    environment.setdefault("STEAM_COMPAT_DATA_PATH", str(Path.home() / ".proton" / "deadlock-classic"))
    environment.setdefault("STEAM_COMPAT_MOUNTS", "/mnt/d")
    environment.setdefault("DISPLAY", os.environ.get("DISPLAY", ":101"))
    environment.setdefault("PROTON_USE_XALIA", "0")
    dotnet = os.environ.get("DEADLOCK_CLASSIC_DOTNET_ROOT")
    if dotnet:
        environment.setdefault("DOTNET_ROOT", dotnet)
    environment.setdefault("SteamAppId", "1422450")
    environment.setdefault("SteamGameId", "1422450")
    environment.setdefault("SteamAppUser", "alacriprime")
    return [str(proton), "run", str(executable), *arguments], environment


def launch_server(game_root, port, map_name, log_path, timeout_s=300):
    root = Path(game_root)
    executable = root / "game" / "bin" / "win64" / "deadworks.exe"
    if not executable.is_file():
        raise Refusal("deadworks-absent", f"no Deadworks server at {executable}", path=str(executable))
    if not (root / "game" / "citadel" / "maps" / f"{map_name}.vpk").is_file():
        raise Refusal("map-absent", f"the client carries no {map_name} map", map=map_name)
    if _udp_open(port):
        raise Refusal("port-busy", f"UDP {port} already has a listener", port=int(port))
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log = open(log_path, "w", encoding="utf-8", errors="replace")
    command, environment = _launch(executable, server_arguments(root, map_name, port))
    process = subprocess.Popen(command, cwd=str(root), env=environment, stdin=subprocess.DEVNULL, stdout=log,
                               stderr=subprocess.STDOUT, start_new_session=os.name != "nt",
                               creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    deadline = time.time() + timeout_s
    udp = False
    while time.time() < deadline:
        if process.poll() is not None:
            log.close()
            tail = log_path.read_text(encoding="utf-8", errors="replace")[-1500:]
            raise Refusal("server-exited", f"the scratch server exited with {process.returncode}",
                          returncode=process.returncode, tail=tail)
        if _udp_open(port):
            udp = True
            break
        time.sleep(1)
    if not udp:
        process.kill()
        log.close()
        raise Refusal("server-not-listening", f"UDP {port} did not open in {timeout_s}s", port=int(port))
    return {"pid": process.pid, "port": int(port), "udp": f"UDP 0.0.0.0:{int(port)}",
            "command": command, "log": str(log_path), "process": process, "handle": log,
            "started_at": stamp(), "alive": _alive(process.pid)}


def client_plan(game_root, address, name="player", platform="windows"):
    executable = Path(game_root) / "game" / "bin" / "win64" / "deadlock.exe"
    arguments = client_arguments(address, name)
    if platform == "windows":
        command = [str(executable), *arguments]
        return {"ok": executable.is_file(), "platform": "windows", "kind": "native",
                "executable": str(executable), "address": address,
                "command": command, "command_line": subprocess.list2cmdline(command)}
    proton = _proton()
    if proton is not None:
        command = [str(proton), "run", str(executable), *arguments]
        return {"ok": executable.is_file(), "platform": "linux", "kind": "proton",
                "executable": str(executable), "address": address,
                "command": command, "command_line": subprocess.list2cmdline(command)}
    command = [str(executable), *arguments]
    return {"ok": executable.is_file(), "platform": "linux", "kind": "native",
            "executable": str(executable), "address": address,
            "command": command, "command_line": subprocess.list2cmdline(command)}


def launch_client(game_root, address, log_path, name="player", netcon_port=None):
    root = Path(game_root)
    executable = root / "game" / "bin" / "win64" / "deadlock.exe"
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log = open(log_path, "w", encoding="utf-8", errors="replace")
    command, environment = _launch(executable, client_arguments(address, name, netcon_port=netcon_port))
    process = subprocess.Popen(command, cwd=str(root), env=environment, stdin=subprocess.DEVNULL, stdout=log,
                               stderr=subprocess.STDOUT, start_new_session=os.name != "nt",
                               creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    return {"pid": process.pid, "command": command, "log": str(log_path), "process": process,
            "handle": log, "started_at": stamp()}


def _console_path(game_root):
    return Path(game_root) / "game" / "citadel" / "console.log"


def _console_size(game_root):
    path = _console_path(game_root)
    return path.stat().st_size if path.is_file() else 0


def _console_since(game_root, offset):
    path = _console_path(game_root)
    if not path.is_file():
        return ""
    size = path.stat().st_size
    if size < offset:
        offset = 0
    with open(path, "rb") as handle:
        handle.seek(min(offset, size))
        return handle.read().decode("utf-8", errors="replace")


def _console_stamp(line):
    match = re.match(r"(\d{2})/(\d{2})\s+(\d{2}):(\d{2}):(\d{2})", line)
    if not match:
        return None
    now = time.localtime()
    month, day, hour, minute, second = (int(value) for value in match.groups())
    try:
        stamp = time.mktime((now.tm_year, month, day, hour, minute, second, 0, 0, -1))
    except (OverflowError, ValueError):
        return None
    if stamp > time.time() + 86400:
        stamp = time.mktime((now.tm_year - 1, month, day, hour, minute, second, 0, 0, -1))
    elif stamp < time.time() - 300 * 86400:
        stamp = time.mktime((now.tm_year + 1, month, day, hour, minute, second, 0, 0, -1))
    return stamp


def wait_for_connection(game_root, offset, timeout_s=180, since=None):
    pattern = re.compile(
        r"remoteconnect\s*:\s*success|Received\s+S2C_CONNECTION|Connected to\s+127\.0\.0\.1",
        re.IGNORECASE,
    )
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        text = _console_since(game_root, offset)
        for line in text.splitlines():
            if pattern.search(line):
                stamp = _console_stamp(line)
                if since is not None and (stamp is None or stamp < since - 5):
                    continue
                return line.strip(), text[-4000:]
        time.sleep(2)
    return None, _console_since(game_root, offset)[-4000:]


def _http(origin, path, body=None, headers=None, timeout_s=60):
    base = str(origin).rstrip("/")
    if not base.startswith("https://") and not base.startswith("http://127.0.0.1"):
        raise Refusal("tunnel-origin-insecure", "matchmaking is https or loopback", origin=base)
    raw = None if body is None else json.dumps(body, sort_keys=True).encode("utf-8")
    request = urllib.request.Request(base + path, data=raw, method="POST" if raw is not None else "GET")
    request.add_header("Accept", "application/json")
    if raw is not None:
        request.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        request.add_header(key, value)
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as answer:
            payload = json.loads(answer.read().decode("utf-8"))
            return answer.status, dict(answer.headers), payload
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:600]
        raise Refusal(f"match-http-{error.code}", detail or error.reason, origin=base, path=path)
    except (urllib.error.URLError, OSError) as error:
        raise Refusal("match-unreachable", str(error)[:300], origin=base, path=path)


def host(port=DEFAULT_PORT, out="artifacts/session", store="/var/lib/deadlock-classic",
         localization=None, trust=None, map_name="dl_midtown", server_host="127.0.0.1",
         server_port=DEFAULT_GAME_PORT, tunnel=False, cloudflared=None, host_address="127.0.0.1",
         relay_port=8798):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if not trust:
        raise Refusal("trust-absent", "the match host needs the two-signer trust file")
    tunnel_record = None
    if tunnel:
        tunnel_record = start_tunnel(cloudflared, port, out)
    game_tunnel = None
    if tunnel:
        game_tunnel = start_tunnel(cloudflared, relay_port, out / "game-tunnel")
    relay_record = relay.serve(relay_port, game_host=server_host, game_port=server_port, out=out)
    state = {"sessions": {}, "nonces": set()}
    nonce_path = out / "nonces.json"
    if nonce_path.is_file():
        state["nonces"] = set(json.loads(nonce_path.read_text(encoding="utf-8")))

    def receipt(kind, body, headers=None):
        row = {"kind": kind, **body}
        if headers:
            row["cf_ray"] = headers.get("CF-Ray")
            row["cf_connecting_ip"] = headers.get("CF-Connecting-IP")
            row["via"] = headers.get("Via")
            row["forwarded_host"] = headers.get("Host")
        return _append(out / "receipts.jsonl", row)

    def session_file(session_id):
        return out / "sessions" / f"{session_id}.json"

    def save(session):
        _write(session_file(session["session_id"]), session)

    def load_sessions():
        folder = out / "sessions"
        if not folder.is_dir():
            return
        for path in sorted(folder.glob("*.json")):
            try:
                session = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            session_id = session.get("session_id")
            if not session_id:
                continue
            engine = session.setdefault("engine", {})
            engine["address"] = f"{server_host}:{int(server_port)}"
            if game_tunnel:
                engine["game_tunnel"] = game_tunnel["url"]
                engine["relay"] = f"{host_address}:{int(relay_port)}"
                engine["transport"] = "udp-over-wss"
            matchmaking = session.setdefault("matchmaking", {})
            matchmaking["origin"] = tunnel_record["url"] if tunnel_record else None
            matchmaking["tunnel"] = bool(tunnel_record)
            if session.get("status") == "join-failed":
                session.setdefault("history", []).append({
                    "at": stamp(), "status": "join-failed",
                    "note": "prior failed join preserved; session reset to assigned for the Windows join",
                })
                session["status"] = "assigned"
                session["join"] = None
            save(session)
            state["sessions"][session_id] = session

    load_sessions()

    def new_session(manifest, verified, headers):
        match_id = manifest.get("match_id")
        session_id = f"scratch-{match_id}"
        if session_file(session_id).is_file():
            session_id = f"{session_id}-{int(time.time())}"
        residents = []
        for slot in manifest.get("residents") or []:
            seeded = civilian.seed(store, slot["resident_id"], slot["hero"], localization,
                                   body_id=slot.get("body_id") or "d-drive-client",
                                   match_id=session_id, title=slot.get("title"))
            identity = _read(Path(seeded["state_dir"]) / "civilian.json") or {}
            residents.append({
                "resident_id": slot["resident_id"], "hero": slot["hero"],
                "hero_title": seeded["hero_title"], "state_dir": seeded["state_dir"],
                "knowledge": str(Path(seeded["state_dir"]) / "knowledge.jsonl"),
                "seeded_facts": seeded["facts"], "localization": seeded["localization"],
                "identity_digest": identity.get("localization", {}).get("digest"),
            })
        session = {
            "schema": SCHEMA, "session_id": session_id, "match_id": match_id,
            "identity": verified["identity"], "signers": verified["signers"],
            "map": map_name, "status": "assigned", "created_at": stamp(),
            "engine": {"mode": "scratch", "host": "debian-proton",
                       "transport": "udp-over-wss" if game_tunnel else "udp",
                       "address": f"{server_host}:{int(server_port)}",
                       "relay": f"{host_address}:{int(relay_port)}" if game_tunnel else None,
                       "game_tunnel": game_tunnel["url"] if game_tunnel else None,
                       "reason": "Debian Proton scratch engine with the signed-in alacriprime Steam client"},
            "residents": residents, "join": None, "transcript": [],
            "matchmaking": {"origin": tunnel_record["url"] if tunnel_record else None,
                            "host_route": "/match", "tunnel": bool(tunnel_record)},
        }
        save(session)
        state["sessions"][session_id] = session
        return session

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, payload, kind="application/json"):
            raw = payload if isinstance(payload, bytes) else json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _refuse(self, status, code, detail):
            receipt("match.refused", {"code": code, "detail": str(detail)[:400],
                                      "remote": self.client_address[0]}, self.headers)
            self._send(status, {"ok": False, "refusal": code, "detail": str(detail)[:600]})

        def do_GET(self):
            path = self.path.split("?", 1)[0].rstrip("/") or "/"
            if path in ("/health.json", "/health"):
                self._send(200, {"ok": True, "schema": HOST_SCHEMA, "at": stamp(),
                                 "port": port, "url": tunnel_record["url"] if tunnel_record else None,
                                 "map": map_name, "store": str(store), "localization": str(localization),
                                 "sessions": len(state["sessions"])})
                return
            if path.startswith("/session/") and path.endswith(".json"):
                session = state["sessions"].get(path[len("/session/"):-5])
                if not session:
                    self._send(404, {"ok": False, "refusal": "session-absent"})
                    return
                self._send(200, session)
                return
            if path.startswith("/session/") and path.count("/") == 2:
                session = state["sessions"].get(path[len("/session/"):])
                if not session:
                    self._send(404, {"ok": False, "refusal": "session-absent"})
                    return
                self._send(200, {
                    "ok": True, "schema": "deadlock-classic.session-ready/1",
                    "session_id": session["session_id"], "match_id": session.get("match_id"),
                    "status": session.get("status"),
                    "ready": session.get("status") in ("assigned", "connected"),
                    "engine": session.get("engine"),
                    "residents": [{"resident_id": item["resident_id"], "hero": item["hero"],
                                   "seeded_facts": item.get("seeded_facts")}
                                  for item in session.get("residents") or []],
                    "matchmaking": session.get("matchmaking"),
                })
                return
            if path == "/":
                rows = "".join(
                    f"<tr><td>{item['session_id']}</td><td>{item['match_id']}</td>"
                    f"<td>{item['status']}</td><td>{len(item['residents'])}</td>"
                    f"<td>{item['residents'][0]['seeded_facts'] if item['residents'] else 0}</td></tr>"
                    for item in state["sessions"].values())
                page = ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
                        "<title>Deadlock Classic scratch match host</title><style>"
                        "body{background:#0c0e11;color:#e8e6e1;font:14px/1.5 monospace;padding:24px}"
                        "table{border-collapse:collapse}th,td{border:1px solid #26303a;padding:6px 10px}"
                        "</style></head><body data-popit=\"deadlock-scratch-host\">"
                        "<h1>Deadlock Classic — Debian scratch match host</h1>"
                        f"<p>map {map_name} · tunnel {tunnel_record['url'] if tunnel_record else 'none'}</p>"
                        "<table><thead><tr><th>session</th><th>match</th><th>state</th>"
                        "<th>residents</th><th>seeded facts</th></tr></thead><tbody>"
                        f"{rows}</tbody></table></body></html>")
                self._send(200, page, "text/html; charset=utf-8")
                return
            self._send(404, {"ok": False, "refusal": "route-absent", "path": path})

        def do_POST(self):
            path = self.path.split("?", 1)[0].rstrip("/") or "/"
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                self._refuse(400, "body-length-invalid", "Content-Length is not a number")
                return
            if length <= 0 or length > MAX_BODY:
                self._refuse(413, "body-invalid", f"body must be 1 to {MAX_BODY} bytes")
                return
            raw = self.rfile.read(length)
            try:
                body = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                self._refuse(400, "json-invalid", str(error))
                return
            if path == "/match":
                try:
                    verified = match_module.verify(body, trust)
                except Refusal as error:
                    self._refuse(403, error.code, error)
                    return
                nonce = body.get("nonce")
                if nonce in state["nonces"]:
                    self._refuse(409, "match-nonce-replayed", f"nonce {nonce} was already used")
                    return
                state["nonces"].add(nonce)
                nonce_path.write_text(json.dumps(sorted(state["nonces"]), indent=2) + "\n",
                                      encoding="utf-8")
                try:
                    session = new_session(body, verified, self.headers)
                except Refusal as error:
                    self._refuse(409, error.code, error)
                    return
                row = receipt("match.assigned", {
                    "session_id": session["session_id"], "match_id": session["match_id"],
                    "identity": session["identity"], "map": session["map"],
                    "remote": self.client_address[0],
                    "residents": [{"resident_id": item["resident_id"], "hero": item["hero"],
                                   "seeded_facts": item["seeded_facts"]} for item in session["residents"]],
                    "engine": session["engine"]}, self.headers)
                self._send(200, {"ok": True, "schema": ASSIGNMENT, "session": session,
                                 "receipt": row})
                return
            parts = path.strip("/").split("/")
            if len(parts) == 3 and parts[0] == "session" and parts[2] == "ready":
                session = state["sessions"].get(parts[1])
                if not session:
                    self._refuse(404, "session-absent", parts[1])
                    return
                session["status"] = "assigned"
                session["join"] = None
                save(session)
                row = receipt("session.ready", {"session_id": session["session_id"],
                                                "match_id": session.get("match_id"),
                                                "ready": True}, self.headers)
                self._send(200, {"ok": True, "session_id": session["session_id"],
                                 "status": "assigned", "receipt": row})
                return
            if len(parts) == 3 and parts[0] == "session" and parts[2] in ("joined", "say"):
                session = state["sessions"].get(parts[1])
                if not session:
                    self._refuse(404, "session-absent", parts[1])
                    return
                if parts[2] == "joined":
                    session["join"] = body
                    session["status"] = "connected" if body.get("connected") else "join-failed"
                    save(session)
                    row = receipt("session.joined", {"session_id": session["session_id"],
                                                     "connected": bool(body.get("connected")),
                                                     "client_pid": body.get("client_pid"),
                                                     "server_pid": body.get("server_pid"),
                                                     "line": body.get("line"),
                                                     "cf_ray": self.headers.get("CF-Ray")}, self.headers)
                    self._send(200, {"ok": True, "session_id": session["session_id"], "receipt": row})
                    return
                resident = session["residents"][0]
                try:
                    learned = civilian.learn(store, resident["resident_id"], body.get("speaker"),
                                             body.get("text"), match_id=session["session_id"])
                except Refusal as error:
                    self._refuse(409, error.code, error)
                    return
                entry = {"speaker": body.get("speaker"), "text": body.get("text"),
                         "reply": learned["reply"], "duplicate": learned["duplicate"],
                         "record": (learned.get("learned") or {}).get("digest"),
                         "at": stamp()}
                session["transcript"].append(entry)
                save(session)
                row = receipt("civilian.chat", {"session_id": session["session_id"],
                                                "resident_id": resident["resident_id"],
                                                **entry}, self.headers)
                self._send(200, {"ok": True, "session_id": session["session_id"], "learned": learned,
                                 "receipt": row})
                return
            self._send(404, {"ok": False, "refusal": "route-absent", "path": path})

        def log_message(self, *_args):
            return

    server = ThreadingHTTPServer((host_address, int(port)), Handler)
    _write(out / "host.json", {"schema": HOST_SCHEMA, "at": stamp(), "port": int(port),
                               "pid": os.getpid(), "url": tunnel_record["url"] if tunnel_record else None,
                               "tunnel": tunnel_record, "map": map_name, "store": str(store),
                               "localization": str(localization), "server_host": server_host,
                               "server_port": int(server_port), "relay_port": int(relay_port),
                               "relay": relay_record, "game_tunnel": game_tunnel})
    print(json.dumps({"ok": True, "serving": f"http://{host_address}:{port}",
                      "tunnel": tunnel_record, "map": map_name}, indent=2), flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()


def join(origin, manifest_path, trust_path, game_root, out="artifacts/session", name="player",
         server_port=DEFAULT_GAME_PORT, map_name=None, dialogue=None, connect_timeout=180,
         connect_address=None, relay_port=27116):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    manifest = match_module.load(manifest_path)
    verified = match_module.verify(manifest, trust_path)
    status, headers, assignment = _http(origin, "/match", manifest,
                                        {"X-Match-Identity": verified["identity"]})
    session = assignment.get("session") or {}
    session_id = session.get("session_id") or f"scratch-{manifest.get('match_id')}"
    game_tunnel = (session.get("engine") or {}).get("game_tunnel")
    log_path = out / f"connection-{session_id}.jsonl"
    evidence = []

    def record(kind, **body):
        row = _append(log_path, {"kind": kind, **body})
        evidence.append(row)
        return row

    record("match.request", origin=str(origin).rstrip("/"), status=status,
           cf_ray=headers.get("CF-Ray"), server=headers.get("Server"),
           identity=verified["identity"], match_id=manifest.get("match_id"))
    record("match.assigned", session_id=session_id, map=session.get("map"),
           engine=session.get("engine"), receipt=(assignment.get("receipt") or {}).get("digest"),
           residents=[{"resident_id": item["resident_id"], "hero": item["hero"],
                       "seeded_facts": item["seeded_facts"]} for item in session.get("residents", [])])
    target_map = map_name or session.get("map") or "dl_midtown"
    target = connect_address or f"127.0.0.1:{server_port}"
    relay_record = None
    server = None
    client = None
    line = None
    tail = ""
    failure = None
    offset = 0
    try:
        server = launch_server(game_root, server_port, target_map, out / f"server-{session_id}.log")
        record("engine.server", pid=server["pid"], port=server_port, udp=server["udp"],
               log=server["log"], command=server["command"])
        if game_tunnel and not connect_address:
            relay_record = relay.client(game_tunnel, listen_port=relay_port, out=out)
            target = f"127.0.0.1:{int(relay_port)}"
            record("relay.client", **relay_record, game_tunnel=game_tunnel)
        launched_at = time.time()
        client = launch_client(game_root, target, out / f"client-{session_id}.log", name=name)
        record("engine.client", pid=client["pid"], command=client["command"], log=client["log"],
               address=target, relay=relay_record)
        line, tail = wait_for_connection(game_root, offset, timeout_s=connect_timeout,
                                         since=launched_at)
    except Refusal as error:
        failure = error.as_dict()
        record("engine.failure", **failure)
    joined = None
    if line:
        record("engine.connected", line=line, console_log=str(_console_path(game_root)))
        try:
            _, _, joined = _http(origin, f"/session/{session_id}/joined", {
                "connected": True, "client_pid": client["pid"], "server_pid": server["pid"],
                "line": line, "console_log": str(_console_path(game_root)),
                "client_log": client["log"], "server_log": server["log"],
                "udp": server["udp"], "reported_at": stamp()})
            record("session.joined", receipt=(joined.get("receipt") or {}).get("digest"),
                   cf_ray=joined.get("receipt", {}).get("cf_ray"))
        except Refusal as error:
            failure = error.as_dict()
            record("session.join-failed", **failure)
    else:
        try:
            _http(origin, f"/session/{session_id}/joined", {
                "connected": False, "client_pid": client["pid"] if client else None,
                "server_pid": server["pid"] if server else None, "line": None,
                "tail": tail[-2500:], "reported_at": stamp()})
        except Refusal:
            pass
        record("engine.not-connected", tail=tail[-2500:])
    chats = []
    for speaker, text in (dialogue or []):
        try:
            _, _, answer = _http(origin, f"/session/{session_id}/say",
                                 {"speaker": speaker, "text": text})
            learned = answer.get("learned") or {}
            chats.append({"speaker": speaker, "text": text, "reply": learned.get("reply"),
                          "record": (learned.get("learned") or {}).get("digest")})
            record("civilian.chat", speaker=speaker, text=text, reply=learned.get("reply"),
                   record=(learned.get("learned") or {}).get("digest"),
                   receipt=(answer.get("receipt") or {}).get("digest"))
        except Refusal as error:
            failure = error.as_dict()
            record("civilian.chat-failed", speaker=speaker, **failure)
    summary = {"ok": bool(line) and not failure, "session_id": session_id,
               "match_id": manifest.get("match_id"), "origin": str(origin).rstrip("/"),
               "first_connection_line": line, "engine": session.get("engine"),
               "client_pid": client["pid"] if client else None,
               "server_pid": server["pid"] if server else None,
               "server_udp": server["udp"] if server else None,
               "client_address": target, "relay": relay_record, "game_tunnel": game_tunnel,
               "cf_ray": headers.get("CF-Ray"), "connection_log": str(log_path),
               "dialogue": chats, "refusal": failure,
               "residents": session.get("residents", [])}
    record("done", ok=summary["ok"], line=line, refusal=failure)
    return summary


def serve(game_root, port=DEFAULT_GAME_PORT, map_name="dl_midtown", out="artifacts/session", timeout_s=300):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    record = launch_server(game_root, port, map_name, out / f"server-{int(port)}.log", timeout_s=timeout_s)
    body = {key: value for key, value in record.items() if key not in ("process", "handle")}
    body["schema"] = "deadlock-classic.server-only/1"
    _write(out / "server.json", body)
    print(json.dumps({"ok": True, "server": body}, indent=2), flush=True)
    return body


def connect(origin, session_id, game_root, relay_port=27116, name="player",
            out="artifacts/session", connect_timeout=180, dry_run=False, client_netcon=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    log_path = out / f"connection-{session_id}.jsonl"
    evidence = []

    def record(kind, **body):
        row = _append(log_path, {"kind": kind, **body})
        evidence.append(row)
        return row

    status, headers, session = _http(origin, f"/session/{session_id}.json")
    engine = session.get("engine") or {}
    game_tunnel = engine.get("game_tunnel")
    if not game_tunnel:
        raise Refusal("game-tunnel-absent", "the host session has no game tunnel", session_id=session_id)
    record("session.read", origin=str(origin).rstrip("/"), status=status,
           session_id=session_id, engine=engine, cf_ray=headers.get("CF-Ray"))
    if dry_run:
        plan = client_plan(game_root, f"127.0.0.1:{int(relay_port)}", name=name, platform="windows")
        relay_record = relay.client(game_tunnel, listen_port=relay_port, out=out)
        time.sleep(1.5)
        bound = _udp_open(relay_port)
        record("dry-run.relay", **relay_record)
        record("dry-run.bind", port=int(relay_port), bound=bound)
        record("dry-run.command", command=plan["command"], command_line=plan["command_line"])
        summary = {"ok": bool(bound and plan.get("ok")), "dry_run": True,
                   "session_id": session_id, "origin": str(origin).rstrip("/"),
                   "engine": engine, "game_tunnel": game_tunnel,
                   "relay": relay_record, "relay_bound": bound,
                   "client_command": plan["command"],
                   "client_command_line": plan["command_line"],
                   "client_executable": plan["executable"],
                   "connection_log": str(log_path), "history": evidence}
        record("done", ok=summary["ok"], dry_run=True)
        return summary
    relay_record = relay.client(game_tunnel, listen_port=relay_port, out=out)
    record("relay.client", **relay_record)
    offset = 0
    launched_at = time.time()
    client = launch_client(game_root, f"127.0.0.1:{int(relay_port)}",
                           out / f"client-{session_id}.log", name=name,
                           netcon_port=client_netcon)
    record("engine.client", pid=client["pid"], command=client["command"], log=client["log"],
           address=f"127.0.0.1:{int(relay_port)}", relay=relay_record,
           netcon_port=client_netcon)
    line, tail = wait_for_connection(game_root, offset, timeout_s=connect_timeout,
                                     since=launched_at)
    joined = None
    failure = None
    if line:
        record("engine.connected", line=line, console_log=str(_console_path(game_root)))
        try:
            _, _, joined = _http(origin, f"/session/{session_id}/joined", {
                "connected": True, "client_pid": client["pid"], "line": line,
                "console_log": str(_console_path(game_root)), "client_log": client["log"],
                "relay": relay_record, "reported_at": stamp()})
            record("session.joined", receipt=(joined.get("receipt") or {}).get("digest"),
                   cf_ray=joined.get("receipt", {}).get("cf_ray"))
        except Refusal as error:
            failure = error.as_dict()
            record("session.join-failed", **failure)
    else:
        record("engine.not-connected", tail=tail[-2500:])
    summary = {"ok": bool(line) and not failure, "session_id": session_id,
               "origin": str(origin).rstrip("/"), "first_connection_line": line,
               "client_pid": client["pid"], "client_address": f"127.0.0.1:{int(relay_port)}",
               "relay": relay_record, "game_tunnel": game_tunnel,
               "client_netcon": client_netcon,
               "connection_log": str(log_path), "refusal": failure}
    record("done", ok=summary["ok"], line=line, refusal=failure)
    return summary


def status(out="artifacts/session"):
    out = Path(out)
    host_body = _read(out / "host.json") or {}
    sessions = []
    for path in sorted((out / "sessions").glob("*.json")) if (out / "sessions").is_dir() else []:
        body = _read(path) or {}
        sessions.append({"session_id": body.get("session_id"), "status": body.get("status"),
                         "match_id": body.get("match_id"),
                         "residents": [item.get("resident_id") for item in body.get("residents", [])]})
    return {"schema": HOST_SCHEMA, "host": host_body, "sessions": sessions,
            "receipts": len(list((out / "receipts.jsonl").read_text(encoding="utf-8").splitlines()))
            if (out / "receipts.jsonl").is_file() else 0}
