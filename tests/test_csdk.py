import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from classic import csdk, payload
from classic.errors import Refusal


def fake_csdk(folder):
    root = Path(folder) / "csdk"
    compiler = root / "game" / "bin" / "win64" / "resourcecompiler.exe"
    compiler.parent.mkdir(parents=True)
    compiler.write_bytes(b"")
    gameinfo = root / "game" / "citadel" / "gameinfo.gi"
    gameinfo.parent.mkdir(parents=True)
    gameinfo.write_text("gameinfo", encoding="utf-8")
    return {"root": root, "compiler": compiler, "gameinfo": gameinfo}


def fake_payload(folder):
    root = Path(folder) / "payload"
    root.mkdir()
    body = b"map"
    (root / "maps").mkdir()
    (root / "maps" / "classic.vmap").write_bytes(body)
    manifest = {
        "schema": "deadlock-classic.payload/1",
        "addon": "deadlock_classic",
        "version": "0.1.0",
        "files": [{"path": "maps/classic.vmap", "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(), "redistributable": True}],
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return payload.load(root)


class CsdkTest(unittest.TestCase):
    def test_find(self):
        with tempfile.TemporaryDirectory() as folder:
            found = fake_csdk(folder)
            result = csdk.find(str(found["root"]))
            self.assertEqual(result["root"], found["root"])

    def test_absent(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(Refusal) as caught:
                csdk.find(str(Path(folder) / "none"))
            self.assertEqual(caught.exception.code, "csdk-absent")

    def test_gameinfo_absent(self):
        with tempfile.TemporaryDirectory() as folder:
            found = fake_csdk(folder)
            found["gameinfo"].unlink()
            with self.assertRaises(Refusal) as caught:
                csdk.find(str(found["root"]))
            self.assertEqual(caught.exception.code, "csdk-gameinfo-absent")

    def test_stage(self):
        with tempfile.TemporaryDirectory() as folder:
            found = fake_csdk(folder)
            data = fake_payload(folder)
            catalog = Path(folder) / "catalog.json"
            catalog.write_text("{}", encoding="utf-8")
            result = csdk.stage(found, "deadlock_classic", data, catalog_path=catalog)
            content = found["root"] / "content" / "citadel_addons" / "deadlock_classic"
            self.assertTrue((content / "maps" / "classic.vmap").is_file())
            self.assertTrue((content / "catalog.json").is_file())
            self.assertEqual(result["files"], 1)
            with self.assertRaises(Refusal) as caught:
                csdk.stage(found, "deadlock_classic", data, catalog_path=catalog)
            self.assertEqual(caught.exception.code, "addon-exists")

    def test_sources_include_panorama(self):
        with tempfile.TemporaryDirectory() as folder:
            found = fake_csdk(folder)
            data = fake_payload(folder)
            csdk.stage(found, "deadlock_classic", data)
            content = found["root"] / "content" / "citadel_addons" / "deadlock_classic" / "panorama"
            content.mkdir()
            for name in ("panel.xml", "panel.js", "panel.css"):
                (content / name).write_text("x", encoding="utf-8")
            names = sorted(path.name for path in csdk.sources(found, "deadlock_classic"))
            self.assertIn("panel.xml", names)
            self.assertIn("panel.js", names)
            self.assertIn("panel.css", names)

    def test_compile_without_sources(self):
        with tempfile.TemporaryDirectory() as folder:
            found = fake_csdk(folder)
            data = fake_payload(folder)
            csdk.stage(found, "deadlock_classic", data)
            (found["root"] / "content" / "citadel_addons" / "deadlock_classic" / "maps" / "classic.vmap").unlink()
            result = csdk.compile(found, "deadlock_classic")
            self.assertEqual(result["compiled"], 0)

    def test_compile_command(self):
        with tempfile.TemporaryDirectory() as folder:
            found = fake_csdk(folder)
            data = fake_payload(folder)
            csdk.stage(found, "deadlock_classic", data)
            output = found["root"] / "game" / "citadel_addons" / "deadlock_classic" / "maps" / "classic.vmap_c"
            output.parent.mkdir(parents=True)
            output.write_bytes(b"compiled")
            captured = {}

            def runner(command, **kwargs):
                captured["command"] = command
                captured["cwd"] = kwargs.get("cwd")
                return SimpleNamespace(returncode=0, stdout="ok", stderr="")

            with mock.patch("classic.csdk.subprocess.run", side_effect=runner):
                result = csdk.compile(found, "deadlock_classic")
            self.assertEqual(result["compiled"], 1)
            self.assertIn("-game", captured["command"])
            self.assertIn("citadel_addons/deadlock_classic/maps/classic.vmap", captured["command"])
            self.assertEqual(captured["cwd"], str(found["root"] / "content"))

    def test_compile_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            found = fake_csdk(folder)
            data = fake_payload(folder)
            csdk.stage(found, "deadlock_classic", data)

            def runner(command, **kwargs):
                return SimpleNamespace(returncode=3, stdout="bad", stderr="worse")

            with mock.patch("classic.csdk.subprocess.run", side_effect=runner):
                with self.assertRaises(Refusal) as caught:
                    csdk.compile(found, "deadlock_classic")
            self.assertEqual(caught.exception.code, "compile-failed")

    def test_install(self):
        with tempfile.TemporaryDirectory() as folder:
            found = fake_csdk(folder)
            data = fake_payload(folder)
            csdk.stage(found, "deadlock_classic", data)
            compiled = found["root"] / "game" / "citadel_addons" / "deadlock_classic" / "maps"
            compiled.mkdir(parents=True)
            (compiled / "classic.vmap_c").write_bytes(b"compiled")
            strip = Path(folder) / "strip"
            binary = strip / "game" / "bin" / "win64" / "deadlock.exe"
            binary.parent.mkdir(parents=True)
            binary.write_bytes(b"")
            result = csdk.install(found, strip, "deadlock_classic")
            self.assertEqual(result["files"], 1)
            self.assertTrue((strip / "game" / "citadel_addons" / "deadlock_classic" / "maps" / "classic.vmap_c").is_file())
            self.assertTrue((strip / "content" / "citadel_addons" / "deadlock_classic" / "maps" / "classic.vmap").is_file())

    def test_install_without_strip(self):
        with tempfile.TemporaryDirectory() as folder:
            found = fake_csdk(folder)
            with self.assertRaises(Refusal) as caught:
                csdk.install(found, Path(folder) / "strip", "deadlock_classic")
            self.assertEqual(caught.exception.code, "strip-absent")


if __name__ == "__main__":
    unittest.main()
