import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from classic import steam
from classic.errors import Refusal


class SteamTest(unittest.TestCase):
    def test_libraries_and_app(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "Steam"
            (root / "steamapps").mkdir(parents=True)
            second = Path(folder) / "Library"
            (second / "steamapps" / "common" / "Deadlock").mkdir(parents=True)
            (second / "steamapps" / "appmanifest_1422450.acf").write_text(
                '"AppState" { "appid" "1422450" "installdir" "Deadlock" "buildid" "999" "StateFlags" "4" }',
                encoding="utf-8",
            )
            (root / "steamapps" / "libraryfolders.vdf").write_text(
                '"libraryfolders" { "0" { "path" "' + str(root).replace("\\", "\\\\") + '" } "1" { "path" "' + str(second).replace("\\", "\\\\") + '" } }',
                encoding="utf-8",
            )
            libraries = steam.libraries(root)
            self.assertEqual(len(libraries), 2)
            app = steam.app(libraries)
            self.assertIsNotNone(app)
            self.assertEqual(app["installdir"], "Deadlock")
            self.assertEqual(app["buildid"], "999")
            self.assertTrue(Path(app["game"]).is_dir())

    def test_inventory(self):
        with tempfile.TemporaryDirectory() as folder:
            game = Path(folder) / "Deadlock"
            citadel = game / "game" / "citadel"
            citadel.mkdir(parents=True)
            (citadel / "pak01_dir.vpk").write_bytes(b"vpk")
            (citadel / "steam.inf").write_text("ClientVersion=1", encoding="utf-8")
            data = steam.inventory(game)
            self.assertTrue(data["steam_inf"])
            self.assertEqual(data["vpks"][0]["name"], "pak01_dir.vpk")

    def test_inventory_absent(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(Refusal) as caught:
                steam.inventory(Path(folder))
            self.assertEqual(caught.exception.code, "game-absent")

    def test_plan(self):
        with tempfile.TemporaryDirectory() as folder:
            command = steam.plan(Path(folder) / "Deadlock", "owner", steamcmd="/bin/steamcmd")
            self.assertEqual(command[0], "/bin/steamcmd")
            self.assertIn("1422450", command)
            self.assertIn("owner", command)
            self.assertNotIn("password", " ".join(command).lower())
            self.assertEqual(command[-2], "validate")

    def test_plan_requires_login(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(Refusal) as caught:
                steam.plan(Path(folder), "")
            self.assertEqual(caught.exception.code, "login-required")

    def test_plan_without_steamcmd(self):
        with mock.patch("classic.steam.find_steamcmd", return_value=None):
            with self.assertRaises(Refusal) as caught:
                steam.plan("game", "owner")
            self.assertEqual(caught.exception.code, "steamcmd-absent")


if __name__ == "__main__":
    unittest.main()
