from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHELL = ROOT.parent / "popit-shell"


def _kit():
    if not (SHELL / "tools" / "cua_devkit" / "debian.py").is_file():
        raise SystemExit("devkit-absent: the family kit is not in the sibling popit-shell checkout")
    if str(SHELL) not in sys.path:
        sys.path.insert(0, str(SHELL))
    from tools.cua_devkit.debian import Debian
    from tools.cua_devkit.ledger import Ledger
    return Ledger, Debian


@contextlib.contextmanager
def _quiet():
    held = io.StringIO()
    with contextlib.redirect_stdout(held):
        yield held


def status() -> dict:
    Ledger, Debian = _kit()
    ledger = Ledger(ROOT)
    transport = Debian(ledger).transport()
    return {"schema": "deadlock-classic.devkit/1", "ledger": ledger.chain(),
            "transport": transport, "kit": (SHELL / "tools" / "cua_devkit").as_posix()}


def probe() -> dict:
    Ledger, Debian = _kit()
    with _quiet():
        return Debian(Ledger(ROOT)).probe()


def _landing():
    path = ROOT / "tools" / "landing.py"
    spec = importlib.util.spec_from_file_location("deadlock_landing", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def page() -> dict:
    Ledger, Debian = _kit()
    ledger = Ledger(ROOT)
    with _quiet():
        machine = Debian(ledger).probe()
    if machine.get("state") != "held":
        with _quiet():
            ledger.record("refusal", code="landing-machine-absent",
                          detail=json.dumps(machine.get("refusals", []))[:300])
        return {"state": "refused", "code": "landing-machine-absent", "machine": machine}
    landing = _landing()
    built = landing.write(machine)
    if landing.check() != 0:
        with _quiet():
            ledger.record("failure", code="landing-check-refused", build=built.get("build"))
        return {"state": "refused", "code": "landing-check-refused", "build": built}
    with _quiet():
        row = ledger.record("act", code="site-page-built", authority="non-authoritative",
                            digest="blake3:" + built["build"], page=built["page"],
                            prose=built["prose"], tests=built["tests"], host=built["host"],
                            axis=built["axis"], tls=built["tls"], task=built["task"],
                            state="held")
    return {"state": "held", "build": built, "ledger": row["digest"],
            "machine": {"hostname": machine.get("hostname"), "virt": machine.get("virt"),
                        "axis_http": machine.get("axis_http"), "display": machine.get("display"),
                        "tls": machine.get("tls"), "driver_task": machine.get("driver_task")}}
