#!/usr/bin/env python3
"""Consume the Popit toast Steam handoff on Debian and sign in with SteamCMD.

The receiver writes /run/popit-steam-login.json with mode 0600.  This watcher
never prints or records the password or guard code; it passes them to SteamCMD
on stdin and writes only a redacted receipt.
"""

import json
import subprocess
import time
from pathlib import Path

LOGIN = Path("/run/popit-steam-login.json")
RECEIPT = Path("/run/popit-steam-login.receipt.json")
STEAMCMD = Path("/opt/steamcmd/steamcmd.sh")
SCHEMA = "popit.steam-login-receipt/1"


def read_login():
    try:
        return json.loads(LOGIN.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None


def write_receipt(body):
    temporary = RECEIPT.with_suffix(RECEIPT.suffix + ".tmp")
    temporary.write_text(json.dumps(body, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(RECEIPT)


def login(record):
    account = str(record.get("account") or "").strip()
    password = str(record.get("password") or "")
    guard = str(record.get("guard") or "").strip()
    if not account or not password:
        body = {"schema": SCHEMA, "ok": False, "refusal": "steam-login-incomplete",
                "source_at": record.get("at")}
        write_receipt(body)
        return body
    if not STEAMCMD.is_file():
        body = {"schema": SCHEMA, "ok": False, "refusal": "steamcmd-absent",
                "source_at": record.get("at")}
        write_receipt(body)
        return body
    stdin = (password + "\n" + guard + "\n").encode("utf-8")
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try:
        completed = subprocess.run(
            [str(STEAMCMD), "+login", account, "+quit"],
            input=stdin, capture_output=True, timeout=180,
        )
        raw = (completed.stdout or b"") + (completed.stderr or b"")
        output = raw.decode("utf-8", errors="replace")
        rc = completed.returncode
    except subprocess.TimeoutExpired as error:
        output = ((error.stdout or b"") + (error.stderr or b"")).decode("utf-8", errors="replace")
        rc = -1
    except OSError as error:
        body = {"schema": SCHEMA, "ok": False, "refusal": "steamcmd-not-runnable",
                "detail": str(error)[:300], "source_at": record.get("at")}
        write_receipt(body)
        return body
    if password:
        output = output.replace(password, "[redacted]")
    if guard:
        output = output.replace(guard, "[redacted]")
    if account:
        output = output.replace(account, "[account]")
    lowered = output.casefold()
    failed = any(marker in lowered for marker in
                 ("invalid password", "steam guard code is invalid", "account login denied",
                  "rate limit exceeded", "failed", "error (", "login failure"))
    ok = rc == 0 and "logging in user" in lowered and not failed
    body = {
        "schema": SCHEMA,
        "ok": ok,
        "source_at": record.get("at"),
        "started_at": started,
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "steamcmd_rc": rc,
        "account_chars": len(account),
        "guard_present": bool(guard),
        "detail": output[-1200:],
    }
    write_receipt(body)
    return body


def main():
    seen = None
    while True:
        record = read_login()
        if record and record.get("at") != seen:
            seen = record.get("at")
            body = login(record)
            current = read_login()
            if current and current.get("at") == seen:
                try:
                    LOGIN.unlink()
                except OSError:
                    pass
            print(json.dumps({"at": body.get("source_at"), "ok": body.get("ok"),
                              "refusal": body.get("refusal"),
                              "steamcmd_rc": body.get("steamcmd_rc")}), flush=True)
        time.sleep(1)


if __name__ == "__main__":
    main()
