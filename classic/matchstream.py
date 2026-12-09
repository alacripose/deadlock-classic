import hashlib
import json
import re
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import signing
from .errors import Refusal
from .match import iso, parse_iso

SCHEMA = "deadlock-classic.matchmaker/1"
SERVER_SCHEMA = "deadlock-classic.server/1"
EVENT_SCHEMA = "deadlock-classic.matchmaker-event/1"
SNAPSHOT_SCHEMA = "deadlock-classic.matchmaker-snapshot/1"
SIGNED = ("schema", "server_id", "name", "region", "host", "port", "connect", "intake",
          "map", "mode", "format", "teams", "players", "tags", "addon", "version",
          "state", "issued_at", "expires_at", "nonce")
REQUIRED_SIGNERS = ("popit-publisher", "restore-stream")
MAX_AGE_SECONDS = 900
MAX_SKEW_SECONDS = 120
MAX_TTL_SECONDS = 900
MAX_BODY = 65536
SERVER_ID = re.compile(r"^[a-z0-9][a-z0-9-]{2,48}$")
REGION = re.compile(r"^[a-z0-9][a-z0-9-]{1,23}$")


def stamp():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def identity(record):
    return signing.digest_record(record, SIGNED)


def payload_bytes(record):
    return signing.canonical({field: record[field] for field in SIGNED})


def build(server_id, name, host="127.0.0.1", port=27115, map_name="dl_midtown",
          mode="custom", format_name="4v4", teams=None, players=0, tags=None,
          addon="deadlock_classic", version="0.1.0", region="local", intake=None,
          connect=None, state="open", ttl_s=600, nonce=None):
    if not SERVER_ID.match(str(server_id or "")):
        raise Refusal("server-id", f"{server_id} is not a server id", server_id=server_id)
    if not str(name or "").strip():
        raise Refusal("server-name", "a server registration needs a name")
    if not REGION.match(str(region or "")):
        raise Refusal("server-region", f"{region} is not a region name", region=region)
    if state not in ("open", "closed"):
        raise Refusal("server-state", f"{state} is not open or closed", state=state)
    if mode not in ("custom", "dedicated", "practice"):
        raise Refusal("server-mode", f"{mode} is not a match mode", mode=mode)
    if teams is None:
        teams = [{"name": "amber", "size": 4}, {"name": "sapphire", "size": 4}]
    if not isinstance(teams, list) or not 2 <= len(teams) <= 4:
        raise Refusal("server-teams", "a registration carries two to four teams", teams=teams)
    seen = []
    max_players = 0
    for team in teams:
        team_name = str((team or {}).get("name") or "")
        size = (team or {}).get("size")
        if not team_name or not isinstance(size, int) or not 1 <= size <= 6:
            raise Refusal("server-team-invalid", "each team names a size from 1 to 6", team=team)
        if team_name in seen:
            raise Refusal("server-team-duplicate", f"{team_name} is named twice", team=team_name)
        seen.append(team_name)
        max_players += size
    players = int(players or 0)
    if not 0 <= players <= max_players:
        raise Refusal("server-players", f"{players} players do not fit {max_players} slots",
                      players=players, max_players=max_players)
    address = str(connect or f"{host}:{int(port)}").strip()
    if not address:
        raise Refusal("server-connect", "a registration needs a connect address")
    if intake and not str(intake).startswith("https://"):
        raise Refusal("server-intake-insecure", "the intake endpoint is https", intake=intake)
    tags = [str(tag).strip() for tag in (tags or []) if str(tag).strip()]
    if len(tags) > 8:
        raise Refusal("server-tags", "a registration carries at most eight tags", tags=len(tags))
    record = {
        "schema": SERVER_SCHEMA,
        "server_id": str(server_id),
        "name": str(name).strip()[:64],
        "region": str(region),
        "host": str(host),
        "port": int(port),
        "connect": address[:120],
        "intake": str(intake) if intake else "",
        "map": str(map_name),
        "mode": mode,
        "format": str(format_name),
        "teams": [{"name": str(team["name"]), "size": int(team["size"])} for team in teams],
        "players": players,
        "max_players": max_players,
        "tags": tags,
        "addon": str(addon),
        "version": str(version),
        "state": state,
        "issued_at": iso(),
        "expires_at": iso(time.time() + min(int(ttl_s), MAX_TTL_SECONDS)),
        "nonce": nonce or signing.digest_bytes(str(time.time_ns()).encode("ascii")).split(":")[1][:32],
        "signatures": [],
    }
    record["identity"] = identity(record)
    return record


def sign(record, signer, private_key, public_key):
    if signer not in REQUIRED_SIGNERS:
        raise Refusal("signer-unknown", f"{signer} is not one of {REQUIRED_SIGNERS}", signer=signer)
    existing = [item for item in record.get("signatures", []) if item.get("signer") == signer]
    if existing:
        raise Refusal("signature-duplicate", f"{signer} already signed this registration", signer=signer)
    signature = signing.sign(payload_bytes(record), private_key)
    record.setdefault("signatures", []).append({
        "signer": signer,
        "algorithm": signing.ALGORITHM,
        "public_key": public_key,
        "fingerprint": signing.fingerprint(public_key),
        "signature": signature,
        "signed_at": iso(),
    })
    return record


def verify(record, trust, now=None):
    now = now if now is not None else time.time()
    registry = trust if isinstance(trust, dict) and all(isinstance(v, dict) for v in trust.values()) else signing.trust_load(trust)
    if record.get("schema") != SERVER_SCHEMA:
        raise Refusal("server-schema", f"expected {SERVER_SCHEMA}, got {record.get('schema')}")
    if identity(record) != record.get("identity"):
        raise Refusal("server-identity", "the registration bytes changed after it was identified")
    expires = parse_iso(record.get("expires_at"))
    issued = parse_iso(record.get("issued_at"))
    if expires < now:
        raise Refusal("server-expired", f"expired at {record.get('expires_at')}")
    if issued > now + MAX_SKEW_SECONDS:
        raise Refusal("server-not-yet", f"issued in the future: {record.get('issued_at')}")
    if now - issued > MAX_AGE_SECONDS:
        raise Refusal("server-stale", f"issued {int(now - issued)} s ago")
    seen = {}
    for item in record.get("signatures") or []:
        signer = item.get("signer")
        if signer not in registry:
            raise Refusal("signature-unknown-signer", f"{signer} is not in the trust registry", signer=signer)
        if signer in seen:
            raise Refusal("signature-duplicate", f"{signer} signed twice", signer=signer)
        if item.get("algorithm") != signing.ALGORITHM:
            raise Refusal("signature-algorithm", f"{item.get('algorithm')} is not {signing.ALGORITHM}")
        trusted = registry[signer]
        if item.get("fingerprint") != trusted["fingerprint"]:
            raise Refusal("signature-key-mismatch", f"{signer} signed with a key the registry does not hold",
                          signer=signer, presented=item.get("fingerprint"), trusted=trusted["fingerprint"])
        ok, detail = signing.verify(payload_bytes(record), item.get("signature", ""), trusted["public_key"])
        if not ok:
            raise Refusal("signature-invalid", detail or "the signature does not verify", signer=signer)
        seen[signer] = item["fingerprint"]
    missing = [signer for signer in REQUIRED_SIGNERS if signer not in seen]
    if missing:
        raise Refusal("signature-absent", f"missing signers: {', '.join(missing)}", missing=missing)
    if len(set(seen.values())) < len(REQUIRED_SIGNERS):
        raise Refusal("signature-not-dual", "the two signers used one key")
    return {"ok": True, "identity": record["identity"], "signers": sorted(seen),
            "server_id": record.get("server_id"), "expires_at": record.get("expires_at")}


def load(path):
    target = Path(path)
    if not target.is_file():
        raise Refusal("server-record-absent", str(target))
    body = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(body, dict):
        raise Refusal("server-record-invalid", "a registration is a JSON object", path=str(target))
    return body


def save(record, path):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"path": str(target), "identity": record.get("identity"), "bytes": target.stat().st_size}


def public(record, signers=None, state=None):
    return {
        "server_id": record.get("server_id"),
        "name": record.get("name"),
        "region": record.get("region"),
        "connect": record.get("connect"),
        "intake": record.get("intake") or "",
        "map": record.get("map"),
        "mode": record.get("mode"),
        "format": record.get("format"),
        "teams": record.get("teams") or [],
        "players": record.get("players", 0),
        "max_players": record.get("max_players", 0),
        "tags": record.get("tags") or [],
        "addon": record.get("addon"),
        "version": record.get("version"),
        "state": state or record.get("state", "open"),
        "issued_at": record.get("issued_at"),
        "expires_at": record.get("expires_at"),
        "identity": record.get("identity"),
        "signers": sorted(signers if signers is not None else []),
        "verified": True,
    }


def _digest(row):
    raw = json.dumps(row, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


class Registry:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.events_path = self.root / "events.jsonl"
        self.snapshot_path = self.root / "servers.json"
        self.nonces_path = self.root / "nonces.json"
        self.receipts_path = self.root / "receipts.jsonl"
        self.lock = threading.RLock()
        self.records = {}
        self.events = []
        self.sequence = 0
        self.nonces = set()
        self._load()

    def _load(self):
        if self.nonces_path.is_file():
            try:
                self.nonces = set(json.loads(self.nonces_path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                self.nonces = set()
        if not self.events_path.is_file():
            return
        for line in self.events_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict) or not isinstance(event.get("sequence"), int):
                continue
            self.events.append(event)
            self.sequence = max(self.sequence, event["sequence"])
            view = event.get("server")
            if isinstance(view, dict) and view.get("server_id"):
                self.records[view["server_id"]] = view

    def _save_nonces(self):
        self.nonces_path.write_text(json.dumps(sorted(self.nonces), indent=2) + "\n", encoding="utf-8")

    def _snapshot_file(self):
        body = {"schema": SNAPSHOT_SCHEMA, "sequence": self.sequence, "at": stamp(),
                "servers": sorted(self.records.values(),
                                  key=lambda row: (str(row.get("name", "")).lower(),
                                                   str(row.get("server_id"))))}
        target = self.snapshot_path
        temporary = target.with_suffix(target.suffix + ".tmp")
        temporary.write_text(json.dumps(body, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temporary.replace(target)

    def _emit(self, kind, view):
        self.sequence += 1
        event = {"schema": EVENT_SCHEMA, "sequence": self.sequence, "kind": kind,
                 "at": stamp(), "server_id": view["server_id"],
                 "identity": view.get("identity"), "signers": view.get("signers") or [],
                 "server": view}
        with open(self.events_path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, sort_keys=True) + "\n")
        self.events.append(event)
        self.records[view["server_id"]] = view
        self._snapshot_file()
        return event

    def _receipt(self, kind, row):
        row = dict(row)
        row.setdefault("at", stamp())
        row["kind"] = kind
        row["digest"] = _digest(row)
        with open(self.receipts_path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
        return row

    def register(self, record, trust, remote=None):
        verified = verify(record, trust)
        nonce = record.get("nonce")
        with self.lock:
            if nonce in self.nonces:
                self._receipt("register.refused", {"code": "nonce-replayed",
                                                   "server_id": record.get("server_id"),
                                                   "identity": verified["identity"], "remote": remote})
                raise Refusal("nonce-replayed", f"nonce {nonce} was already used")
            existing = self.records.get(record["server_id"])
            self.nonces.add(nonce)
            self._save_nonces()
            state = record.get("state", "open")
            if state == "closed":
                kind = "server.closed"
            elif existing is None or existing.get("state") != "open":
                kind = "server.registered"
            else:
                kind = "server.updated"
            event = self._emit(kind, public(record, verified["signers"], state=state))
            receipt = self._receipt("register.accepted",
                                    {"code": kind, "server_id": record["server_id"],
                                     "identity": verified["identity"], "sequence": event["sequence"],
                                     "signers": verified["signers"], "remote": remote})
            return {"ok": True, "schema": SCHEMA, "sequence": event["sequence"], "event": event,
                    "verified": verified, "receipt": receipt}

    def sweep(self, now=None):
        now = now if now is not None else time.time()
        with self.lock:
            for _server_id, view in list(self.records.items()):
                if view.get("state") != "open":
                    continue
                if parse_iso(view.get("expires_at")) < now:
                    expired = dict(view)
                    expired["state"] = "expired"
                    self._emit("server.expired", expired)

    def snapshot(self):
        with self.lock:
            self.sweep()
            servers = [dict(view) for view in self.records.values() if view.get("state") == "open"]
            servers.sort(key=lambda row: (str(row.get("name", "")).lower(), str(row.get("server_id"))))
            return {"schema": SNAPSHOT_SCHEMA, "sequence": self.sequence, "at": stamp(),
                    "count": len(servers), "servers": servers}

    def events_since(self, since=0, limit=200):
        with self.lock:
            try:
                cursor = int(since or 0)
            except (TypeError, ValueError):
                cursor = 0
            rows = [event for event in self.events if event["sequence"] > cursor]
            return rows[:max(1, min(int(limit or 200), 1000))]

    def server(self, server_id):
        with self.lock:
            return self.records.get(server_id)


def _origin(origin):
    base = str(origin).rstrip("/")
    if not base.startswith("https://") and not base.startswith("http://127.0.0.1"):
        raise Refusal("stream-origin-insecure", "the matchmaker is reached over https or loopback",
                      origin=base)
    return base


def request(origin, path, body=None, timeout_s=30):
    base = _origin(origin)
    raw = None if body is None else json.dumps(body, sort_keys=True).encode("utf-8")
    ask = urllib.request.Request(base + path, data=raw, method="POST" if raw is not None else "GET")
    ask.add_header("Accept", "application/json")
    if raw is not None:
        ask.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(ask, timeout=timeout_s) as answer:
            return answer.status, json.loads(answer.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:400]
        raise Refusal(f"stream-http-{error.code}", detail or error.reason, origin=base, path=path)
    except (urllib.error.URLError, OSError) as error:
        raise Refusal("stream-unreachable", str(error)[:300], origin=base, path=path)


def register(origin, record_path, trust, timeout_s=30):
    record = load(record_path)
    verified = verify(record, trust)
    status, body = request(origin, "/register", record, timeout_s=timeout_s)
    return {"ok": True, "origin": _origin(origin), "status": status, "verified": verified,
            "answer": body}


def snapshot(origin, timeout_s=30):
    status, body = request(origin, "/servers.json", timeout_s=timeout_s)
    return {"ok": True, "origin": _origin(origin), "status": status, "snapshot": body}


def events(origin, since=0, limit=200, timeout_s=30):
    status, body = request(origin, f"/events.json?since={int(since)}&limit={int(limit)}",
                           timeout_s=timeout_s)
    return {"ok": True, "origin": _origin(origin), "status": status,
            "events": body.get("events", []), "sequence": body.get("sequence", 0)}


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Deadlock Classic matchmaker</title><style>
body{background:#0b0906;color:#d9c9a6;font:14px/1.6 Consolas,monospace;margin:0;padding:24px}
h1{font:600 16px "Segoe UI",sans-serif;letter-spacing:.16em;text-transform:uppercase;color:#e2c188}
table{border-collapse:collapse;width:100%;margin-top:16px}
th,td{text-align:left;padding:7px 10px;border-bottom:1px solid rgba(176,141,87,.28)}
th{color:#b08d57;font-size:11px;letter-spacing:.14em;text-transform:uppercase}
.ok{color:#c9ef63}.dim{color:#857257}
</style></head><body data-popit="deadlock-matchmaker">
<h1>Deadlock Classic matchmaker</h1>
<p>sequence <b id="seq">0</b> Â· <span class="ok" id="count">0</span> open server(s) Â· tls <span id="tls">false</span></p>
<table><thead><tr><th>server</th><th>region</th><th>map</th><th>format</th><th>players</th><th>connect</th></tr></thead><tbody id="rows"></tbody></table>
<script>
fetch('servers.json').then(r=>r.json()).then(d=>{
  document.getElementById('seq').textContent=d.sequence;
  document.getElementById('count').textContent=d.count;
  const body=document.getElementById('rows');
  d.servers.forEach(s=>{
    const tr=document.createElement('tr');
    [s.name,s.region,s.map,s.format,s.players+'/'+s.max_players,s.connect].forEach(v=>{
      const td=document.createElement('td');td.textContent=String(v);tr.appendChild(td);
    });
    body.appendChild(tr);
  });
});
fetch('health.json').then(r=>r.json()).then(d=>{document.getElementById('tls').textContent=String(d.tls);});
</script></body></html>"""


def start(port=8797, root="var/matchmaker", trust=None, host="127.0.0.1", cert=None, key=None,
          origin=None):
    if not trust:
        raise Refusal("trust-absent", "the matchmaker needs the two-signer trust file")
    loopback = host in ("127.0.0.1", "::1", "localhost")
    if not loopback and not (cert and key):
        raise Refusal("matchmaker-tls-required",
                      "a public matchmaker binds with TLS or a tunnel to loopback", host=host)
    registry = Registry(root)

    class Handler(BaseHTTPRequestHandler):
        server_version = "deadlock-classic-matchmaker/1"

        def _send(self, status, payload, kind="application/json"):
            raw = payload if isinstance(payload, bytes) else json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(raw)

        def _refuse(self, status, code, detail):
            self._send(status, {"ok": False, "refusal": code, "detail": str(detail)[:600]})

        def _stream(self, since):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            last = since
            deadline = time.time() + 1800
            ticks = 0
            try:
                while time.time() < deadline:
                    rows = registry.events_since(last, limit=200)
                    if rows:
                        for event in rows:
                            raw = json.dumps(event, sort_keys=True)
                            frame = f"id: {event['sequence']}\nevent: {event['kind']}\ndata: {raw}\n\n"
                            self.wfile.write(frame.encode("utf-8"))
                            last = event["sequence"]
                        self.wfile.flush()
                        ticks = 0
                    else:
                        ticks += 1
                        if ticks >= 6:
                            self.wfile.write(b": keepalive\n\n")
                            self.wfile.flush()
                            ticks = 0
                    time.sleep(2)
            except (BrokenPipeError, ConnectionResetError, OSError):
                return

        def do_GET(self):
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path.rstrip("/") or "/"
            query = urllib.parse.parse_qs(parsed.query)
            if path == "/health.json":
                self._send(200, {"ok": True, "schema": SCHEMA, "at": stamp(),
                                 "sequence": registry.sequence,
                                 "count": len(registry.snapshot()["servers"]),
                                 "tls": bool(cert and key)})
                return
            if path == "/servers.json":
                self._send(200, registry.snapshot())
                return
            if path == "/events.json":
                since = query.get("since", ["0"])[0]
                limit = query.get("limit", ["200"])[0]
                self._send(200, {"schema": SCHEMA, "sequence": registry.sequence,
                                 "events": registry.events_since(since, limit)})
                return
            if path == "/stream":
                since = query.get("since", [self.headers.get("Last-Event-ID") or 0])[0] or 0
                self._stream(int(since))
                return
            if path.startswith("/server/") and path.endswith(".json"):
                view = registry.server(path[len("/server/"):-5])
                if not view:
                    self._refuse(404, "server-absent", path)
                    return
                self._send(200, view)
                return
            if path == "/":
                self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
                return
            self._refuse(404, "route-absent", path)

        def do_POST(self):
            path = urllib.parse.urlsplit(self.path).path.rstrip("/") or "/"
            if path != "/register":
                self._refuse(404, "route-absent", path)
                return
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
                record = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                self._refuse(400, "json-invalid", str(error))
                return
            if not isinstance(record, dict):
                self._refuse(400, "server-record-invalid", "a registration is a JSON object")
                return
            try:
                answer = registry.register(record, trust, remote=self.client_address[0])
            except Refusal as error:
                self._refuse(403, error.code, error)
                return
            self._send(200, answer)

        def log_message(self, *_args):
            return

    server = ThreadingHTTPServer((host, int(port)), Handler)
    actual = server.server_address[1]
    if cert and key:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(str(cert), str(key))
        server.socket = context.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    body = {"ok": True, "schema": SCHEMA, "host": host, "port": actual,
            "origin": origin or f"http://{host}:{actual}", "store": str(registry.root),
            "tls": bool(cert and key), "thread": thread}
    return server, body


def serve(port=8797, root="var/matchmaker", trust=None, host="127.0.0.1", cert=None, key=None,
          origin=None):
    server, body = start(port=port, root=root, trust=trust, host=host, cert=cert, key=key,
                         origin=origin)
    print(json.dumps({"ok": True, "serving": body["origin"], "store": body["store"],
                      "tls": body["tls"]}, indent=2), flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()
    return 0
