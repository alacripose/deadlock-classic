import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from classic import package, payload
from classic.errors import Refusal

ROOT = Path(__file__).resolve().parent.parent


def make_payload(folder, redistributable=True):
    root = Path(folder) / "payload"
    (root / "maps").mkdir(parents=True)
    body = b"map"
    (root / "maps" / "classic.vmap").write_bytes(body)
    manifest = {
        "schema": "deadlock-classic.payload/1",
        "addon": "deadlock_classic",
        "version": "0.1.0",
        "files": [{"path": "maps/classic.vmap", "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(), "redistributable": redistributable}],
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return payload.load(root)


class PackageTest(unittest.TestCase):
    def test_tool_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            result = package.build_tool(folder, root=ROOT)
            target = Path(result["path"])
            self.assertTrue(target.is_file())
            with zipfile.ZipFile(target) as archive:
                names = archive.namelist()
            self.assertIn("classic/cli.py", names)
            self.assertIn("README.md", names)
            self.assertIn("schemas/catalog.schema.json", names)
            self.assertNotIn("classic.json", names)
            self.assertFalse(any("__pycache__" in name for name in names))
            self.assertEqual(result["sha256"], hashlib.sha256(target.read_bytes()).hexdigest())

    def test_addon_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            data = make_payload(folder)
            catalog = Path(folder) / "catalog.json"
            catalog.write_text("{}", encoding="utf-8")
            result = package.build_addon(Path(folder) / "dist", data, catalog)
            with zipfile.ZipFile(result["path"]) as archive:
                names = archive.namelist()
            self.assertIn("deadlock_classic/maps/classic.vmap", names)
            self.assertIn("deadlock_classic/catalog.json", names)
            self.assertIn("deadlock_classic/manifest.json", names)
            self.assertIn("SHA256SUMS", names)

    def test_addon_refuses_non_redistributable(self):
        with tempfile.TemporaryDirectory() as folder:
            data = make_payload(folder, redistributable=False)
            with self.assertRaises(Refusal) as caught:
                package.build_addon(Path(folder) / "dist", data, Path(folder) / "catalog.json")
            self.assertEqual(caught.exception.code, "payload-not-redistributable")


if __name__ == "__main__":
    unittest.main()
