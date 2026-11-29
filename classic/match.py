import calendar
import json
import time
from pathlib import Path

from . import signing
from .errors import Refusal

SCHEMA = "deadlock-classic.match/1"
TRUST_SCHEMA = "deadlock-classic.trust/1"
SIGNED = ("schema", "match_id", "addon", "host", "residents", "player",
          "issued_at", "expires_at", "nonce")
REQUIRED_SIGNERS = ("popit-publisher", "restore-stream")
MAX_AGE_SECONDS = 3600
MAX_SKEW_SECONDS = 120


def iso(seconds=None):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(seconds)) if seconds else \
        time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def parse_iso(text):
    try:
        return float(calendar.timegm(time.strptime(str(text), "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError) as error:
        raise Refusal("match-time", f"not an ISO-8601 UTC timestamp: {text}") from error


def build(match_id, addon, host, residents, player, ttl_s=3600, nonce=None):
    if not residents:
        raise Refusal("match-residents-absent", "a match needs at least one resident slot")
    for resident in residents:
        for field in ("resident_id", "hero", "body_id"):
            if not resident.get(field):
                raise Refusal("resident-field-absent", f"a resident slot has no {field}", resident=resident)
        resident.setdefault("persistent", True)
    manifest = {
        "schema": SCHEMA,
        "match_id": match_id,
        "addon": addon,
        "host": host,
        "residents": residents,
        "player": player,
        "issued_at": iso(),
        "expires_at": iso(time.time() + ttl_s),
        "nonce": nonce or signing.digest_bytes(str(time.time_ns()).encode("ascii")).split(":")[1][:32],
        "signatures": [],
    }
    manifest["identity"] = identity(manifest)
    return manifest


def identity(manifest):
    return signing.digest_record(manifest, SIGNED)


def payload_bytes(manifest):
    return signing.canonical({field: manifest[field] for field in SIGNED})


def sign(manifest, signer, private_key, public_key):
    if signer not in REQUIRED_SIGNERS:
        raise Refusal("signer-unknown", f"{signer} is not one of {REQUIRED_SIGNERS}", signer=signer)
    existing = [item for item in manifest.get("signatures", []) if item.get("signer") == signer]
    if existing:
        raise Refusal("signature-duplicate", f"{signer} already signed this manifest", signer=signer)
    signature = signing.sign(payload_bytes(manifest), private_key)
    manifest.setdefault("signatures", []).append({
        "signer": signer,
        "algorithm": signing.ALGORITHM,
        "public_key": public_key,
        "fingerprint": signing.fingerprint(public_key),
        "signature": signature,
        "signed_at": iso(),
    })
    return manifest


def verify(manifest, trust, now=None, require_signers=REQUIRED_SIGNERS):
    now = now if now is not None else time.time()
    checks = []
    registry = trust if isinstance(trust, dict) and all(isinstance(v, dict) for v in trust.values()) else signing.trust_load(trust)
    if manifest.get("schema") != SCHEMA:
        raise Refusal("match-schema", f"expected {SCHEMA}, got {manifest.get('schema')}")
    if identity(manifest) != manifest.get("identity"):
        raise Refusal("match-identity", "the manifest bytes changed after it was identified")
    expires = parse_iso(manifest.get("expires_at"))
    issued = parse_iso(manifest.get("issued_at"))
    if expires < now:
        raise Refusal("match-expired", f"expired at {manifest.get('expires_at')}")
    if issued > now + MAX_SKEW_SECONDS:
        raise Refusal("match-not-yet", f"issued in the future: {manifest.get('issued_at')}")
    if now - issued > MAX_AGE_SECONDS:
        raise Refusal("match-stale", f"issued {int(now - issued)} s ago")
    signatures = manifest.get("signatures") or []
    seen = {}
    for item in signatures:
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
                          signer=signer, presented=item.get("fingerprint"),
                          trusted=trusted["fingerprint"])
        ok, detail = signing.verify(payload_bytes(manifest), item.get("signature", ""), trusted["public_key"])
        if not ok:
            raise Refusal("signature-invalid", detail or "the signature does not verify", signer=signer)
        seen[signer] = item["fingerprint"]
    missing = [signer for signer in require_signers if signer not in seen]
    if missing:
        raise Refusal("signature-absent", f"missing signers: {', '.join(missing)}", missing=missing)
    if len(set(seen.values())) < len(require_signers):
        raise Refusal("signature-not-dual", "the two signers used one key")
    checks.append({"name": "identity", "passed": True})
    checks.append({"name": "window", "passed": True, "issued_at": manifest["issued_at"],
                   "expires_at": manifest["expires_at"]})
    for signer, fingerprint in sorted(seen.items()):
        checks.append({"name": f"signature:{signer}", "passed": True, "fingerprint": fingerprint})
    return {"ok": True, "identity": manifest["identity"], "signers": sorted(seen),
            "match_id": manifest.get("match_id"), "checks": checks}


def load(path):
    target = Path(path)
    if not target.is_file():
        raise Refusal("match-absent", str(target))
    body = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(body, dict):
        raise Refusal("match-invalid", "a manifest is a JSON object", path=str(target))
    return body


def save(manifest, path):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"path": str(target), "identity": manifest.get("identity"), "bytes": target.stat().st_size}
