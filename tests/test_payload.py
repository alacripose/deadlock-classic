import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from classic import payload
from classic.errors import Refusal

ROOT = Path(__file__).resolve().parent.parent

PACK = {
    "file": "deadlock_classic_dir.vpk",
    "bytes": 12,
    "sha256": "0" * 64,
    "entry_count": 2,
    "entry_bytes": 9,
    "entries": [
        {"path": "panorama/a.vxml_c", "bytes": 4, "origin": "payload source",
         "from": "panorama/a.xml"},
        {"path": "resource/b.txt", "bytes": 5, "origin": "local data build"},
    ],
}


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

    def test_pack_inventory_holds(self):
        self.assertEqual(payload.pack_errors(PACK), [])
        self.assertEqual(payload.pack_errors(PACK, ["panorama/a.xml"]), [])

    def test_pack_source_must_be_a_listed_file(self):
        self.assertTrue(payload.pack_errors(PACK, ["panorama/b.xml"]))

    def test_pack_external_names_no_source(self):
        broken = dict(PACK, entries=[dict(PACK["entries"][1], origin="local data build",
                                          **{"from": "panorama/a.xml"})])
        broken["entry_count"] = 1
        broken["entry_bytes"] = 5
        self.assertTrue(payload.pack_errors(broken, ["panorama/a.xml"]))

    def test_pack_file_is_a_name(self):
        for name in ("../x.vpk", "a/b.vpk", ""):
            self.assertTrue(payload.pack_errors(dict(PACK, file=name)), name)

    def test_pack_inventory_counts(self):
        for key, value in (("entry_count", 3), ("entry_bytes", 8)):
            broken = dict(PACK, **{key: value})
            self.assertTrue(payload.pack_errors(broken), key)

    def test_pack_origin_refused(self):
        broken = dict(PACK, entries=[dict(PACK["entries"][0], origin="somewhere")])
        broken["entry_count"] = 1
        broken["entry_bytes"] = 4
        self.assertTrue(payload.pack_errors(broken))

    def test_pack_entry_repeated(self):
        broken = dict(PACK, entries=[PACK["entries"][0], PACK["entries"][0]])
        broken["entry_bytes"] = 8
        self.assertTrue(payload.pack_errors(broken))

    def test_a_named_vpk_must_exist(self):
        root = ROOT / "payload"
        if not (root / "manifest.json").is_file():
            self.skipTest("no payload on this checkout")
        with self.assertRaises(Refusal) as caught:
            payload.verify(root, vpk=root / "not-there.vpk")
        self.assertEqual(caught.exception.code, "payload-pack-absent")

    def test_the_repository_payload_rides_in_git(self):
        root = ROOT / "payload"
        if not (root / "manifest.json").is_file():
            self.skipTest("no payload on this checkout")
        body = payload.verify(root)
        self.assertEqual(body["vpk"]["from_sources"], 5)
        self.assertEqual(body["vpk"]["entries"],
                         body["vpk"]["from_sources"] + body["vpk"]["external"])
        self.assertEqual(body["vpk"]["reproducible"], "no")
        self.assertIn("payload-pack-unreproducible", body["vpk"]["refusal"])

    def test_redistributable_flag(self):
        with tempfile.TemporaryDirectory() as folder:
            build(folder, redistributable=False)
            data = payload.load(folder)
            self.assertEqual(payload.summary(data)["redistributable"], 0)


if __name__ == "__main__":
    unittest.main()
