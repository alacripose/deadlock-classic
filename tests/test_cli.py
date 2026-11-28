import json
import subprocess
import sys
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

    def test_doctor(self):
        code, out, err = run("doctor")
        self.assertEqual(code, 0, err)
        body = json.loads(out)
        self.assertIn("steam_roots", body)
        self.assertIn("refusals", body)


if __name__ == "__main__":
    unittest.main()
