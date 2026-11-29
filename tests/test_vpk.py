import hashlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from classic import vpk
from classic.errors import Refusal


def source_tree(folder):
    root = Path(folder) / "compiled"
    (root / "panorama" / "layout").mkdir(parents=True)
    (root / "panorama" / "layout" / "panel.vxml_c").write_bytes(b"layout")
    (root / "panorama" / "scripts").mkdir()
    (root / "panorama" / "scripts" / "panel.vjs_c").write_bytes(b"script")
    return root


class VpkTest(unittest.TestCase):
    def test_find_explicit_tool(self):
        with tempfile.TemporaryDirectory() as folder:
            tool = Path(folder) / "Source2Viewer-CLI.exe"
            tool.write_bytes(b"")
            self.assertEqual(vpk.find(str(tool)), tool)

    def test_create(self):
        with tempfile.TemporaryDirectory() as folder:
            source = source_tree(folder)
            target = Path(folder) / "dist" / "deadlock_classic_dir.vpk"
            tool = Path(folder) / "tool.exe"
            tool.write_bytes(b"")

            def runner(command, **kwargs):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"vpk")
                return SimpleNamespace(returncode=0, stdout="ok", stderr="")

            with mock.patch("classic.vpk.subprocess.run", side_effect=runner) as run:
                result = vpk.create(source, Path(folder) / "dist", name="deadlock_classic", tool=str(tool))
            self.assertEqual(result["entries"], 2)
            self.assertEqual(result["bytes"], 3)
            self.assertEqual(result["sha256"], hashlib.sha256(b"vpk").hexdigest())
            self.assertIn("--vpk_create", run.call_args.args[0])

    def test_create_refuses_existing(self):
        with tempfile.TemporaryDirectory() as folder:
            source = source_tree(folder)
            target = Path(folder) / "dist" / "deadlock_classic_dir.vpk"
            target.parent.mkdir(parents=True)
            target.write_bytes(b"old")
            with self.assertRaises(Refusal) as caught:
                vpk.create(source, target.parent, name="deadlock_classic")
            self.assertEqual(caught.exception.code, "vpk-exists")

    def test_install(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "deadlock_classic_dir.vpk"
            source.write_bytes(b"vpk")
            addons = Path(folder) / "game" / "game" / "citadel" / "addons"
            addons.mkdir(parents=True)
            result = vpk.install(source, Path(folder) / "game")
            target = addons / "pak03_dir.vpk"
            self.assertEqual(result["path"], str(target))
            self.assertEqual(target.read_bytes(), b"vpk")

    def test_install_refuses_existing(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "deadlock_classic_dir.vpk"
            source.write_bytes(b"vpk")
            addons = Path(folder) / "game" / "game" / "citadel" / "addons"
            addons.mkdir(parents=True)
            (addons / "pak03_dir.vpk").write_bytes(b"old")
            with self.assertRaises(Refusal) as caught:
                vpk.install(source, Path(folder) / "game")
            self.assertEqual(caught.exception.code, "vpk-target-exists")

    def test_install_requires_game_addons(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "deadlock_classic_dir.vpk"
            source.write_bytes(b"vpk")
            with self.assertRaises(Refusal) as caught:
                vpk.install(source, Path(folder) / "game")
            self.assertEqual(caught.exception.code, "game-addons-absent")


if __name__ == "__main__":
    unittest.main()
