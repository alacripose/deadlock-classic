import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from classic import payload
from classic.errors import Refusal


def build(folder, relative="maps/classic.vmap", body=b"map", redistributable=True, extra=None):
    root = Path(folder)
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)
    entry = {
        "path": relative,
        "bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
        "redistributable": redistributable,
    }
    manifest = {
        "schema": "deadlock-classic.payload/1",
        "addon": "deadlock_classic",
        "version": "0.1.0",
        "files": [entry] if extra is None else [entry] + extra,
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return manifest


class PayloadTest(unittest.TestCase):
    def test_valid(self):
        with tempfile.TemporaryDirectory() as folder:
            build(folder)
            data = payload.load(folder)
            self.assertEqual(len(data["files"]), 1)
            self.assertEqual(payload.summary(data)["bytes"], 3)

    def test_path_traversal(self):
        data = {"schema": "deadlock-classic.payload/1", "addon": "a", "version": "0.1.0", "files": [{"path": "../x", "bytes": 1, "sha256": "0" * 64, "redistributable": True}]}
        self.assertTrue(payload.validate(data))

    def test_absolute_path(self):
        for relative in ("/maps/x", "C:/maps/x", "C:\\maps\\x", "game/citadel/x", "maps/x.vpk"):
            data = {"schema": "deadlock-classic.payload/1", "addon": "a", "version": "0.1.0", "files": [{"path": relative, "bytes": 1, "sha256": "0" * 64, "redistributable": True}]}
            self.assertTrue(payload.validate(data), relative)

    def test_size_mismatch(self):
        with tempfile.TemporaryDirectory() as folder:
            manifest = build(folder)
            manifest["files"][0]["bytes"] = 999
            (Path(folder) / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(Refusal) as caught:
                payload.load(folder)
            self.assertEqual(caught.exception.code, "payload-size")

    def test_digest_mismatch(self):
        with tempfile.TemporaryDirectory() as folder:
            build(folder)
            (Path(folder) / "maps" / "classic.vmap").write_bytes(b"xxx")
            with self.assertRaises(Refusal) as caught:
                payload.load(folder)
            self.assertEqual(caught.exception.code, "payload-digest")

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            build(folder)
            (Path(folder) / "maps" / "classic.vmap").unlink()
            with self.assertRaises(Refusal) as caught:
                payload.load(folder)
            self.assertEqual(caught.exception.code, "payload-file-absent")

    def test_stage_and_replace(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "payload"
            root.mkdir()
            build(root)
            data = payload.load(root)
            target = Path(folder) / "stage"
            result = payload.stage(data, target)
            self.assertEqual(result["files"], 1)
            self.assertTrue((target / "maps" / "classic.vmap").is_file())
            with self.assertRaises(Refusal) as caught:
                payload.stage(data, target)
            self.assertEqual(caught.exception.code, "addon-exists")
            payload.stage(data, target, replace=True)

    def test_redistributable_flag(self):
        with tempfile.TemporaryDirectory() as folder:
            build(folder, redistributable=False)
            data = payload.load(folder)
            self.assertEqual(payload.summary(data)["redistributable"], 0)


if __name__ == "__main__":
    unittest.main()
