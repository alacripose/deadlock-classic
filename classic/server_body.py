import re
import time
from pathlib import Path

from . import bots

COMMANDS = ("dw_civ_spawn", "dw_civ_status", "dw_civ_move", "dw_civ_walk", "dw_civ_stop",
            "dw_civ_action", "dw_civ_ai", "dw_civ_kick", "dw_civ_list")
STATUS = re.compile(
    r"civilian (?P<resident>\S+) slot=(?P<slot>\d+) hero=(?P<hero>\S+) "
    r"pawn=(?P<pawn>\S+) health=(?P<health>\S+) goal=(?P<goal>\S+) brain=(?P<brain>\S+)"
)


class ServerBody:
    def __init__(self, host="127.0.0.1", port=27118, timeout_s=5.0):
        self.host = host
        self.port = int(port)
        self.timeout_s = timeout_s

    def command(self, text):
        reply = bots.netconsole(self.port, text, timeout_s=self.timeout_s)
        raw = reply.get("reply") or ""
        refused = "Unknown command" in raw or "unknown command" in raw
        return {"ok": bool(raw.strip()) and not refused, "command": text,
                "reply": raw.strip(), "port": self.port, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

    def spawn(self, resident="civ01", hero="viscous", team=2):
        return self.command(f"dw_civ_spawn {resident} {hero} {int(team)}")

    def status(self, resident="civ01"):
        result = self.command(f"dw_civ_status {resident}")
        found = STATUS.search(result["reply"])
        result["body"] = found.groupdict() if found else None
        return result

    def move(self, resident, x, y, z):
        return self.command(f"dw_civ_move {resident} {float(x)} {float(y)} {float(z)}")

    def walk(self, resident, x, y, z):
        return self.command(f"dw_civ_walk {resident} {float(x)} {float(y)} {float(z)}")

    def action(self, resident, action):
        return self.command(f"dw_civ_action {resident} {action}")

    def stop(self, resident):
        return self.command(f"dw_civ_stop {resident}")

    def ai(self, enabled):
        return self.command(f"dw_civ_ai {1 if enabled else 0}")

    def kick(self, resident):
        return self.command(f"dw_civ_kick {resident}")

    def list(self):
        return self.command("dw_civ_list")

    def ready(self):
        result = self.status()
        return result["ok"] and result["body"] is not None

    def capabilities(self):
        return {"body": "deadlock-server-civilian", "transport": "netconport",
                "host": self.host, "port": self.port, "commands": list(COMMANDS),
                "refusals": ["netconsole-absent", "plugin-absent", "body-absent"]}


def from_session(path, resident="civ01"):
    import json
    session = json.loads(Path(path).read_text(encoding="utf-8"))
    engine = session.get("engine") or {}
    port = engine.get("netcon_port") or 27118
    return ServerBody(port=port)
