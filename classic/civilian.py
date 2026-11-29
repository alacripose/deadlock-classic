import json
import re
import time
from pathlib import Path

from . import localization, signing
from .errors import Refusal

SCHEMA = "deadlock-classic.civilian/1"
KNOWLEDGE_SCHEMA = "deadlock-classic.civilian-knowledge/1"
RESIDENT_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{1,31}$")
SPEAKER = re.compile(r"^(player|bot:[a-z0-9_-]{1,32})$")


def stamp():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def state_dir(root, resident_id):
    if not RESIDENT_ID.match(str(resident_id)):
        raise Refusal("resident-id-invalid", f"not a resident id: {resident_id}", resident_id=resident_id)
    return Path(root) / "residents" / resident_id


def identity_path(root, resident_id):
    return state_dir(root, resident_id) / "civilian.json"


def ledger_path(root, resident_id):
    return state_dir(root, resident_id) / "knowledge.jsonl"


def _files(reference):
    path = Path(reference)
    if path.is_file():
        return [path]
    _, files = localization.english_files(path)
    return files


def _source(reference):
    path = Path(reference)
    return path.name if path.is_file() else path.name


def _localization_digest(files):
    raw = bytearray()
    for path in sorted(files, key=lambda item: item.as_posix()):
        raw.extend(path.name.encode("utf-8"))
        raw.extend(b"\0")
        raw.extend(path.read_bytes())
        raw.extend(b"\0")
    return signing.digest_bytes(bytes(raw))


def _hero_facts(values, hero):
    needle = str(hero).casefold()
    rows = []
    for token, text in sorted(values.items()):
        if needle in token.casefold() or needle in str(text).casefold():
            rows.append({"token": token, "text": text})
    return rows


def _row_digest(row):
    keys = ["kind", "resident_id", "hero", "speaker", "token", "text", "statement", "match_id"]
    if row.get("kind") in ("localization.fact", "civilian.self"):
        keys.remove("match_id")
    return signing.digest_bytes(signing.canonical({key: row.get(key) for key in keys}))


def _read_rows(path):
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _append(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = {row.get("digest") for row in _read_rows(path)}
    added = []
    with open(path, "a", encoding="utf-8") as handle:
        for row in rows:
            row["at"] = row.get("at") or stamp()
            row["digest"] = _row_digest(row)
            if row["digest"] in existing:
                continue
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            existing.add(row["digest"])
            added.append(row)
    return added


def _digest(path):
    if not path.is_file():
        return None
    return signing.digest_bytes(path.read_bytes())


def seed(root, resident_id, hero, reference, body_id="debian-wine", match_id=None, title=None):
    if not hero:
        raise Refusal("civilian-hero-absent", "a civilian needs a hero")
    files = _files(reference)
    values = localization.tokens(reference)
    facts = _hero_facts(values, hero)
    if not facts:
        raise Refusal("civilian-hero-facts-absent", "the localization reference names no fact for this hero",
                      hero=hero, tokens=len(values))
    folder = state_dir(root, resident_id)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "civilian.json"
    previous = json.loads(target.read_text(encoding="utf-8")) if target.is_file() else {}
    hero_title = title or previous.get("hero_title") or str(hero).replace("_", " ").title()
    identity = {
        "schema": SCHEMA,
        "resident_id": resident_id,
        "hero": hero,
        "hero_title": hero_title,
        "body_id": body_id,
        "seeded_at": previous.get("seeded_at") or stamp(),
        "localization": {
            "source": _source(reference),
            "files": len(files),
            "tokens": len(values),
            "hero_facts": len(facts),
            "digest": _localization_digest(files),
        },
        "knowledge": "knowledge.jsonl",
        "store": str(folder / "knowledge.jsonl"),
    }
    target.write_text(json.dumps(identity, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    rows = []
    for fact in facts:
        rows.append({"schema": KNOWLEDGE_SCHEMA, "kind": "localization.fact", "resident_id": resident_id,
                     "hero": hero, "speaker": "localization", "token": fact["token"], "text": fact["text"],
                     "match_id": match_id})
    evidence = [fact["token"] for fact in facts]
    statement = f"I am {hero_title}, a civilian resident of Deadlock Classic. My hero is {hero_title}."
    rows.append({"schema": KNOWLEDGE_SCHEMA, "kind": "civilian.self", "resident_id": resident_id,
                 "hero": hero, "speaker": "self", "statement": statement, "evidence": evidence,
                 "match_id": match_id})
    ledger = ledger_path(root, resident_id)
    added = _append(ledger, rows)
    return {"ok": True, "resident_id": resident_id, "hero": hero, "hero_title": hero_title,
            "state_dir": str(folder), "created": not bool(previous), "facts": len(facts),
            "records": len(_read_rows(ledger)), "added": len(added), "digest": _digest(ledger),
            "localization": identity["localization"], "statement": statement}


def _identity(root, resident_id):
    target = identity_path(root, resident_id)
    if not target.is_file():
        raise Refusal("civilian-absent", f"no seeded civilian for {resident_id}", resident_id=resident_id)
    return json.loads(target.read_text(encoding="utf-8"))


def _claim(text):
    stripped = str(text).strip()
    lowered = stripped.casefold()
    for prefix, predicate in (("my name is ", "name"), ("i am ", "self"), ("i like ", "likes"),
                              ("i love ", "likes"), ("remember that ", "memory"), ("remember ", "memory")):
        if lowered.startswith(prefix):
            value = stripped[len(prefix):].strip().rstrip(".")
            if value:
                return {"predicate": predicate, "value": value}
    return {"predicate": "heard", "value": stripped}


def learn(root, resident_id, speaker, text, match_id=None):
    identity = _identity(root, resident_id)
    if not SPEAKER.match(str(speaker)):
        raise Refusal("civilian-speaker-unknown", f"not a player or bot speaker: {speaker}", speaker=speaker)
    stripped = str(text or "").strip()
    if not stripped:
        raise Refusal("civilian-utterance-absent", "an empty utterance teaches nothing")
    if len(stripped) > 2000:
        raise Refusal("civilian-utterance-long", "an utterance is at most 2000 characters", characters=len(stripped))
    claim = _claim(stripped)
    row = {"schema": KNOWLEDGE_SCHEMA, "kind": "chat", "resident_id": resident_id,
           "hero": identity.get("hero"), "speaker": speaker, "text": stripped, "claim": claim,
           "match_id": match_id}
    ledger = ledger_path(root, resident_id)
    added = _append(ledger, [row])
    if not added:
        return {"ok": True, "resident_id": resident_id, "learned": None, "reply": reply(root, resident_id),
                "duplicate": True, "digest": _digest(ledger)}
    if claim["predicate"] == "heard":
        response = f"I am {identity.get('hero_title')}. I heard {speaker}: {claim['value']}"
    else:
        response = f"I am {identity.get('hero_title')}. I will remember that {claim['predicate']} is {claim['value']}."
    return {"ok": True, "resident_id": resident_id, "learned": added[0], "reply": response,
            "duplicate": False, "digest": _digest(ledger)}


def reply(root, resident_id):
    identity = _identity(root, resident_id)
    rows = _read_rows(ledger_path(root, resident_id))
    chats = [row for row in rows if row.get("kind") == "chat"]
    if not chats:
        return f"I am {identity.get('hero_title')}. I have no conversation yet."
    last = chats[-1]
    return (f"I am {identity.get('hero_title')}. Last from {last.get('speaker')}: "
            f"{last.get('claim', {}).get('value')}")


def status(root, resident_id):
    identity = _identity(root, resident_id)
    ledger = ledger_path(root, resident_id)
    rows = _read_rows(ledger)
    facts = [row for row in rows if row.get("kind") == "localization.fact"]
    chats = [row for row in rows if row.get("kind") == "chat"]
    claims = {}
    for row in chats:
        claim = row.get("claim") or {}
        if claim.get("predicate") and claim.get("value"):
            claims[f"{row.get('speaker')}|{claim['predicate']}"] = {
                "speaker": row.get("speaker"), "predicate": claim["predicate"], "value": claim["value"],
                "at": row.get("at"), "digest": row.get("digest")}
    return {"schema": SCHEMA, "resident_id": resident_id, "state_dir": str(state_dir(root, resident_id)),
            "identity": identity, "records": len(rows), "facts": len(facts), "chat": len(chats),
            "speakers": sorted({row.get("speaker") for row in chats}),
            "claims": [claims[key] for key in sorted(claims)],
            "digest": _digest(ledger), "store_present": ledger.is_file()}


def seed_slots(slots, localization_reference, root, match_id=None):
    seeded = []
    for slot in slots:
        seeded.append(seed(root, slot["resident_id"], slot["hero"], localization_reference,
                           body_id=slot.get("body_id") or "debian-wine", match_id=match_id))
    return seeded
