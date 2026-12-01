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


def _fact_sources(reference):
    """Map every localization token to the English file that defines it."""
    path = Path(reference)
    files = [path] if path.is_file() else localization.english_files(path)[1]
    index = {}
    for file in sorted(files, key=lambda item: item.name):
        for token in localization.tokens(file):
            index.setdefault(token, file.name)
    return index


def _fact_source(sources, token, reference):
    name = sources.get(token) or Path(reference).name
    return f"localization/{name}"


def _hero_facts(values, hero):
    needle = str(hero).casefold()
    rows = []
    for token, text in sorted(values.items()):
        if needle in token.casefold() or needle in str(text).casefold():
            rows.append({"token": token, "text": text})
    return rows


def _row_digest(row):
    keys = ["kind", "resident_id", "hero", "speaker", "source", "token", "text", "statement", "match_id"]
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
    sources = _fact_sources(reference)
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
                     "hero": hero, "speaker": "localization",
                     "source": _fact_source(sources, fact["token"], reference),
                     "token": fact["token"], "text": fact["text"], "match_id": match_id})
    evidence = [fact["token"] for fact in facts]
    statement = f"I am {hero_title}, a civilian resident of Deadlock Classic. My hero is {hero_title}."
    rows.append({"schema": KNOWLEDGE_SCHEMA, "kind": "civilian.self", "resident_id": resident_id,
                 "hero": hero, "speaker": "self", "source": "localization/identity",
                 "statement": statement, "evidence": evidence, "match_id": match_id})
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


CLAIM_PREFIXES = (
    ("my name is ", "name"), ("my name's ", "name"),
    ("i am ", "self"), ("i'm ", "self"),
    ("i like ", "likes"), ("i love ", "likes"),
    ("i main ", "mains"), ("i play ", "plays"),
    ("remember that ", "memory"), ("remember ", "memory"),
)
CLAUSE_SPLIT = re.compile(r"\s+(?:and|but)\s+|[,;]\s*", re.IGNORECASE)


def _clauses(text):
    parts = [part.strip() for part in CLAUSE_SPLIT.split(str(text).strip())]
    return [part for part in parts if part]


def _claims(text):
    """Every assertion the speaker made, each still owned by that speaker."""
    found = []
    for clause in _clauses(text) or [str(text).strip()]:
        lowered = clause.casefold()
        for prefix, predicate in CLAIM_PREFIXES:
            if not lowered.startswith(prefix):
                continue
            value = clause[len(prefix):].strip().rstrip(".")
            if value:
                found.append({"predicate": predicate, "value": value})
            break
    return found or [{"predicate": "heard", "value": str(text).strip()}]


def _claim(text):
    return _claims(text)[0]


def _spoken(identity, speaker_name, claims):
    """Answer in the second person: the claim belongs to the speaker, not the civilian."""
    title = identity.get("hero_title")
    heard = []
    remembered = []
    for claim in claims:
        predicate, value = claim["predicate"], claim["value"]
        if predicate == "heard":
            heard.append(f"I heard {speaker_name} say {value}")
        elif predicate == "memory":
            remembered.append(f"that {value}")
        elif predicate == "name":
            remembered.append(f"your name is {value}")
        elif predicate == "likes":
            remembered.append(f"that you like {value}")
        elif predicate == "mains":
            remembered.append(f"that you main {value}")
        elif predicate == "plays":
            remembered.append(f"that you play {value}")
        elif predicate == "self":
            remembered.append(f"that you are {value}")
        else:
            remembered.append(f"that {value}")
    sentences = []
    if remembered:
        if len(remembered) == 1:
            sentences.append(f"I will remember {remembered[0]}")
        else:
            sentences.append("I will remember " + ", ".join(remembered[:-1]) + " and " + remembered[-1])
    sentences.extend(heard)
    return f"I am {title}. " + ". ".join(sentences) + "."


def learn(root, resident_id, speaker, text, match_id=None, source=None):
    identity = _identity(root, resident_id)
    if not SPEAKER.match(str(speaker)):
        raise Refusal("civilian-speaker-unknown", f"not a player or bot speaker: {speaker}", speaker=speaker)
    stripped = str(text or "").strip()
    if not stripped:
        raise Refusal("civilian-utterance-absent", "an empty utterance teaches nothing")
    if len(stripped) > 2000:
        raise Refusal("civilian-utterance-long", "an utterance is at most 2000 characters", characters=len(stripped))
    claims = _claims(stripped)
    claim = claims[0]
    row = {"schema": KNOWLEDGE_SCHEMA, "kind": "chat", "resident_id": resident_id,
           "hero": identity.get("hero"), "speaker": speaker, "source": source or speaker,
           "text": stripped, "claim": claim, "claims": claims, "match_id": match_id}
    ledger = ledger_path(root, resident_id)
    added = _append(ledger, [row])
    if not added:
        return {"ok": True, "resident_id": resident_id, "learned": None, "reply": reply(root, resident_id),
                "duplicate": True, "digest": _digest(ledger)}
    speaker_name = source or speaker
    response = _spoken(identity, speaker_name, claims)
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
    keys = [_row_key(row) for row in rows]
    claims = {}
    for row in chats:
        for claim in row.get("claims") or [row.get("claim") or {}]:
            if not (claim.get("predicate") and claim.get("value")):
                continue
            claims[f"{row.get('speaker')}|{claim['predicate']}"] = {
                "speaker": row.get("speaker"), "source": row.get("source") or row.get("speaker"),
                "predicate": claim["predicate"], "value": claim["value"],
                "at": row.get("at"), "digest": row.get("digest")}
    return {"schema": SCHEMA, "resident_id": resident_id, "state_dir": str(state_dir(root, resident_id)),
            "identity": identity, "records": len(rows), "facts": len(facts), "chat": len(chats),
            "speakers": sorted({row.get("speaker") for row in chats}),
            "sources": sorted({row.get("source") or row.get("speaker") for row in chats}),
            "claims": [claims[key] for key in sorted(claims)],
            "fact_sources": sorted({row.get("source") for row in facts if row.get("source")}),
            "duplicates": len(keys) - len(set(keys)),
            "fact_rows": facts[:3], "learned_chat": chats[-5:],
            "digest": _digest(ledger), "store_present": ledger.is_file()}


def _row_key(row):
    kind = row.get("kind")
    if kind == "localization.fact":
        return (kind, row.get("token"))
    if kind == "chat":
        return (kind, row.get("speaker"), row.get("text"), row.get("match_id"))
    if kind == "civilian.self":
        return (kind, row.get("hero"))
    return (kind, row.get("digest"))


def reconcile(root, resident_id, reference=None, apply=False):
    """Drop superseded rows and facts the given localization does not define."""
    _identity(root, resident_id)
    ledger = ledger_path(root, resident_id)
    rows = _read_rows(ledger)
    latest = {}
    for position, row in enumerate(rows):
        latest[_row_key(row)] = position
    kept = [row for position, row in enumerate(rows) if latest[_row_key(row)] == position]
    unsourced = []
    if reference:
        defined = set(localization.tokens(reference))
        retained = []
        for row in kept:
            if row.get("kind") == "localization.fact" and row.get("token") not in defined:
                unsourced.append(row.get("token"))
                continue
            retained.append(row)
        kept = retained
    before = _digest(ledger)
    body = {"schema": "deadlock-classic.store-reconcile/1", "resident_id": resident_id,
            "records_before": len(rows), "records_after": len(kept),
            "dropped": len(rows) - len(kept), "undefined_tokens": unsourced,
            "digest_before": before, "applied": bool(apply)}
    if not apply:
        return body
    if body["dropped"]:
        staged = ledger.with_name("knowledge.jsonl.reconcile")
        staged.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in kept),
                          encoding="utf-8")
        staged.replace(ledger)
    body["digest_after"] = _digest(ledger)
    receipt = state_dir(root, resident_id) / "store-reconcile.json"
    receipt.write_text(json.dumps({**body, "at": stamp()}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    body["receipt"] = str(receipt)
    return body


def recall(root, resident_id, kind=None, query=None, limit=20):
    identity = _identity(root, resident_id)
    rows = _read_rows(ledger_path(root, resident_id))
    if kind:
        rows = [row for row in rows if row.get("kind") == kind]
    if query:
        needle = str(query).casefold()
        rows = [row for row in rows
                if needle in str(row.get("text") or row.get("statement") or row.get("token") or "").casefold()
                or needle in str(row.get("source") or "").casefold()
                or needle in str(row.get("speaker") or "").casefold()]
    selected = rows[-max(1, int(limit)):]
    return {"schema": SCHEMA, "resident_id": resident_id, "hero": identity.get("hero"),
            "kind": kind, "query": query, "count": len(rows), "rows": selected,
            "digest": _digest(ledger_path(root, resident_id))}


def seed_slots(slots, localization_reference, root, match_id=None):
    seeded = []
    for slot in slots:
        seeded.append(seed(root, slot["resident_id"], slot["hero"], localization_reference,
                           body_id=slot.get("body_id") or "debian-wine", match_id=match_id))
    return seeded
