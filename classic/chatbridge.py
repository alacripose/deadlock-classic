import json
import time
from pathlib import Path

from . import civilian

INBOX_SCHEMA = "deadlock-classic.chat-inbox/1"


def ingest_rows(root, resident_id, rows, match_id=None):
    """Turn plugin inbox rows into attributed knowledge rows."""
    learned = []
    refused = []
    for raw in rows:
        if not isinstance(raw, dict):
            continue
        text = str(raw.get("text") or raw.get("ChatText") or "").strip()
        if not text:
            continue
        speaker = str(raw.get("speaker") or "").strip()
        source = str(raw.get("source_name") or raw.get("source") or speaker).strip()
        if not speaker:
            speaker = "player"
        try:
            result = civilian.learn(root, resident_id, speaker, text,
                                    match_id=raw.get("match_id") or match_id,
                                    source=source or speaker)
        except Exception as error:
            refused.append({"speaker": speaker, "source": source, "text": text,
                            "error": getattr(error, "code", type(error).__name__)})
            continue
        learned.append({"speaker": speaker, "source": source or speaker, "text": text,
                        "reply": result.get("reply"),
                        "record": (result.get("learned") or {}).get("digest"),
                        "duplicate": result.get("duplicate")})
    return {"schema": "deadlock-classic.chat-ingest/1", "learned": learned, "refused": refused,
            "count": len(learned), "refused_count": len(refused)}


def read_rows(path):
    path = Path(path)
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def ingest_inbox(path, root, resident_id, match_id=None):
    return ingest_rows(root, resident_id, read_rows(path), match_id=match_id)


def follow(path, root, resident_id, match_id=None, poll_s=1.0, on_batch=None):
    """Watch a plugin inbox and ingest complete JSONL lines as they arrive."""
    path = Path(path)
    offset = 0
    while True:
        if path.is_file():
            raw = path.read_text(encoding="utf-8")
            lines = raw.splitlines()
            pending = lines[offset:]
            if pending:
                rows = []
                for line in pending:
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
                result = ingest_rows(root, resident_id, rows, match_id=match_id)
                offset = len(lines)
                if on_batch:
                    on_batch(result)
        time.sleep(max(0.1, float(poll_s)))
