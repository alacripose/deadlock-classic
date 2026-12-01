import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*args):
    result = subprocess.run(
        [sys.executable, "-m", "classic.cli", *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout, result.stderr


class CliTest(unittest.TestCase):
    def test_catalog_check(self):
        code, out, err = run("catalog", "check", "examples/catalog/catalog.json")
        self.assertEqual(code, 0, err)
        body = json.loads(out)
        self.assertTrue(body["ok"])
        self.assertEqual(body["lanes"], 4)

    def test_payload_check(self):
        code, out, err = run("payload", "check", "examples/payload")
        self.assertEqual(code, 0, err)
        body = json.loads(out)
        self.assertTrue(body["ok"])
        self.assertEqual(body["payload"]["files"], 0)

    def test_missing_catalog(self):
        code, out, err = run("catalog", "check", "does-not-exist.json")
        self.assertEqual(code, 2, err)
        body = json.loads(out)
        self.assertFalse(body["ok"])
        self.assertEqual(body["refusal"]["code"], "catalog-absent")

    def test_stage_reads_payload_argument(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "csdk"
            compiler = root / "game" / "bin" / "win64" / "resourcecompiler.exe"
            compiler.parent.mkdir(parents=True)
            compiler.write_bytes(b"")
            gameinfo = root / "game" / "citadel" / "gameinfo.gi"
            gameinfo.parent.mkdir(parents=True)
            gameinfo.write_text("gameinfo", encoding="utf-8")
            code, out, err = run("stage", "--payload", "examples/payload", "--csdk", str(root))
            self.assertEqual(code, 0, err)
            body = json.loads(out)
            self.assertTrue(body["ok"])
            self.assertTrue((root / "content" / "citadel_addons" / "deadlock_classic").is_dir())

    def test_client_arguments_can_expose_a_live_console(self):
        from classic import session
        plain = session.client_arguments("127.0.0.1:27116", "alacriprime")
        self.assertNotIn("-netconport", plain)
        exposed = session.client_arguments("127.0.0.1:27116", "alacriprime", netcon_port=27120)
        self.assertEqual(exposed[exposed.index("-netconport") + 1], "27120")
        self.assertEqual(exposed[-2:], ["+connect", "127.0.0.1:27116"])

    def test_doctor(self):
        code, out, err = run("doctor")
        self.assertEqual(code, 0, err)
        body = json.loads(out)
        self.assertIn("steam_roots", body)
        self.assertIn("refusals", body)


if __name__ == "__main__":
    unittest.main()
