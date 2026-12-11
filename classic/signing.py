import base64
import json
import os
import shutil
import subprocess
from pathlib import Path

from .blake3_pure import blake3

from .errors import Refusal

ALGORITHM = "ed25519"
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def openssl_path():
    given = os.environ.get("DEADLOCK_CLASSIC_OPENSSL")
    if given:
        return given
    found = shutil.which("openssl")
    if found:
        return found
    looked = []
    roots = [os.environ.get("ProgramFiles") or "", os.environ.get("LOCALAPPDATA") or ""]
    tails = [r"Git\usr\bin\openssl.exe", r"Git\mingw64\bin\openssl.exe"]
    for root in roots:
        for tail in tails:
            if root:
                looked.append(os.path.join(root, tail))
    for candidate in looked:
        if os.path.isfile(candidate):
            return candidate
    raise Refusal("openssl-absent", "no openssl binary on PATH", looked=looked)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def digest_bytes(raw):
    return "blake3:" + blake3(raw).hexdigest()


def digest_record(record, fields):
    missing = [field for field in fields if field not in record]
    if missing:
        raise Refusal("record-field-absent", ", ".join(missing), fields=missing)
    return digest_bytes(canonical({field: record[field] for field in fields}))


def fingerprint(public_key):
    text = "\n".join(line.strip() for line in str(public_key or "").splitlines() if line.strip()) + "\n"
    if "BEGIN PUBLIC KEY" not in text:
        raise Refusal("public-key-invalid", "the key is not a PEM SPKI public key")
    return "blake3:" + blake3(text.encode("utf-8")).hexdigest()


def _run(args, timeout=30):
    try:
        return subprocess.run([openssl_path(), *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout,
                              creationflags=CREATE_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Refusal("openssl-failed", str(error)[:200]) from error


def keygen(private, public):
    private = Path(private)
    public = Path(public)
    private.parent.mkdir(parents=True, exist_ok=True)
    created = _run(["genpkey", "-algorithm", ALGORITHM, "-out", str(private)])
    if created.returncode != 0:
        raise Refusal("keygen-failed", created.stderr.strip()[:200])
    exported = _run(["pkey", "-in", str(private), "-pubout", "-out", str(public)])
    if exported.returncode != 0:
        raise Refusal("keygen-failed", exported.stderr.strip()[:200])
    text = public.read_text(encoding="utf-8")
    return {"private": str(private), "public": str(public), "fingerprint": fingerprint(text)}


def _tempfile_bytes(raw, suffix):
    import tempfile
    handle = tempfile.NamedTemporaryFile("wb", suffix=suffix, delete=False)
    handle.write(raw)
    handle.close()
    return Path(handle.name)


def _sign_stdin(raw, private_key):
    private = Path(private_key)
    if not private.is_file():
        raise Refusal("signing-key-absent", str(private))
    payload = _tempfile_bytes(raw, ".bin")
    try:
        try:
            result = subprocess.run(
                [openssl_path(), "pkeyutl", "-sign", "-inkey", str(private), "-rawin", "-in", str(payload)],
                capture_output=True, timeout=30, creationflags=CREATE_NO_WINDOW,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise Refusal("openssl-failed", str(error)[:200]) from error
    finally:
        payload.unlink(missing_ok=True)
    if result.returncode != 0 or len(result.stdout) != 64:
        raise Refusal("signing-failed", (result.stderr or b"").decode("utf-8", "replace")[:200],
                      bytes=len(result.stdout))
    return base64.b64encode(result.stdout).decode("ascii")


class tempfile_public_key:
    def __init__(self, public_pem):
        self.public_pem = public_pem
        self.path = None

    def __enter__(self):
        import tempfile
        handle = tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False, encoding="utf-8")
        handle.write(self.public_pem if str(self.public_pem).endswith("\n") else str(self.public_pem) + "\n")
        handle.close()
        self.path = Path(handle.name)
        return self.path

    def __exit__(self, *_exc):
        if self.path and self.path.exists():
            self.path.unlink()
        return False


def sign(raw, private_key):
    return _sign_stdin(raw, private_key)


def verify(raw, signature, public_pem):
    signature_bytes = base64.b64decode(signature, validate=False)
    if len(signature_bytes) != 64:
        raise Refusal("signature-length", f"an Ed25519 signature is 64 bytes, got {len(signature_bytes)}")
    signature_path = _tempfile_bytes(signature_bytes, ".sig")
    payload = _tempfile_bytes(raw, ".bin")
    try:
        with tempfile_public_key(public_pem) as material:
            try:
                result = subprocess.run(
                    [openssl_path(), "pkeyutl", "-verify", "-pubin", "-inkey", str(material),
                     "-rawin", "-in", str(payload), "-sigfile", str(signature_path)],
                    capture_output=True, timeout=30, creationflags=CREATE_NO_WINDOW,
                )
            except (OSError, subprocess.TimeoutExpired) as error:
                raise Refusal("openssl-failed", str(error)[:200]) from error
    finally:
        signature_path.unlink(missing_ok=True)
        payload.unlink(missing_ok=True)
    if result.returncode != 0:
        return False, (result.stderr or b"").decode("utf-8", "replace")[:200]
    return True, ""


def trust_load(path):
    target = Path(path)
    if not target.is_file():
        raise Refusal("trust-absent", str(target))
    body = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(body, dict) or not body.get("signers"):
        raise Refusal("trust-invalid", "the trust file carries no signers", path=str(target))
    registry = {}
    for name, entry in body["signers"].items():
        public = entry.get("public_key") if isinstance(entry, dict) else entry
        if not public:
            raise Refusal("trust-invalid", f"signer {name} carries no public key", signer=name)
        registry[str(name)] = {"public_key": public, "fingerprint": fingerprint(public),
                              "role": (entry or {}).get("role") if isinstance(entry, dict) else None}
    return registry


def trust_write(path, signers):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    body = {"schema": "deadlock-classic.trust/1",
            "signers": {name: {"public_key": public, "fingerprint": fingerprint(public)}
                        for name, public in signers.items()}}
    target.write_text(json.dumps(body, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"path": str(target), "signers": sorted(signers)}
