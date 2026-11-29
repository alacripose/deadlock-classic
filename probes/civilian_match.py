import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from classic import civilian


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="/var/lib/deadlock-classic")
    parser.add_argument("--resident", default="civ01")
    parser.add_argument("--session", required=True)
    args = parser.parse_args()
    status = civilian.status(args.root, args.resident)
    ledger = civilian.ledger_path(args.root, args.resident)
    rows = civilian._read_rows(ledger)
    facts = [row for row in rows if row.get("kind") == "localization.fact"]
    chats = [row for row in rows if row.get("kind") == "chat"]
    player_chats = [row for row in chats if row.get("speaker") == "player"]
    session = json.loads(Path(args.session).read_text(encoding="utf-8"))
    residents = session.get("residents") or []
    resident = next((item for item in residents if item.get("resident_id") == args.resident), None)
    checks = {
        "identity_present": bool(status.get("identity")),
        "hero_present": bool(status.get("identity", {}).get("hero")),
        "localization_facts": len(facts),
        "localization_facts_present": len(facts) > 0,
        "player_chat": len(player_chats),
        "player_chat_present": len(player_chats) > 0,
        "resident_in_session": resident is not None,
        "match_id": session.get("match_id"),
        "status": session.get("status"),
        "store_present": bool(status.get("store_present")),
    }
    ok = (
        checks["identity_present"]
        and checks["hero_present"]
        and checks["localization_facts_present"]
        and checks["player_chat_present"]
        and checks["resident_in_session"]
        and checks["store_present"]
    )
    body = {
        "schema": "deadlock-classic.civilian-match/1",
        "ok": ok,
        "resident": args.resident,
        "status": {
            key: status.get(key)
            for key in ("records", "facts", "chat", "speakers", "digest", "state_dir")
        },
        "resident_session": resident,
        "checks": checks,
        "player_chat_rows": player_chats[-3:],
        "fact_rows": facts[:3],
    }
    print(json.dumps(body, indent=2, ensure_ascii=False))
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
