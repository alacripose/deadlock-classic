import copy
import json
import tempfile
import unittest
from pathlib import Path

from classic import catalog
from classic.errors import Refusal


def base():
    return {
        "schema": "deadlock-classic.catalog/1",
        "source": {
            "build": "may-2024",
            "captured": "2026-11-28",
            "provenance": "Owner extraction",
        },
        "lanes": 4,
        "heroes": [
            {
                "id": "classic-hero",
                "name": "Classic Hero",
                "role": "carry",
                "stats": {"health": 600.0, "speed": 7.2},
                "abilities": [{"id": "dash", "name": "Dash", "stats": {"cooldown": 10}}],
            }
        ],
        "items": [
            {
                "id": "classic-item",
                "name": "Classic Item",
                "slot": "weapon",
                "tier": 1,
                "cost": 500,
                "stats": {"damage": 12.5},
            }
        ],
        "balance": {"souls": 1.0, "respawn": 30.0},
    }


class CatalogTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(catalog.validate(base()), [])

    def test_lanes(self):
        data = base()
        data["lanes"] = 3
        self.assertIn("lanes must be 4", catalog.validate(data))

    def test_duplicate_hero(self):
        data = base()
        data["heroes"].append(copy.deepcopy(data["heroes"][0]))
        errors = catalog.validate(data)
        self.assertTrue(any("duplicated" in error for error in errors))

    def test_absolute_provenance(self):
        data = base()
        data["source"]["provenance"] = "F:\\builds\\may"
        self.assertTrue(any("absolute" in error for error in catalog.validate(data)))

    def test_bad_slot(self):
        data = base()
        data["items"][0]["slot"] = "magic"
        self.assertTrue(any("slot" in error for error in catalog.validate(data)))

    def test_empty_stats(self):
        data = base()
        data["heroes"][0]["stats"] = {}
        self.assertTrue(any("stats" in error for error in catalog.validate(data)))

    def test_require_content(self):
        data = base()
        data["heroes"] = []
        self.assertTrue(catalog.validate(data, require_content=True))

    def test_digest_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "catalog.json"
            data = base()
            catalog.write(path, data)
            loaded = catalog.load(path, require_content=True)
            self.assertEqual(loaded["source"]["digest"], catalog.fingerprint(loaded))
            body = json.loads(path.read_text(encoding="utf-8"))
            body["balance"]["souls"] = 2.0
            path.write_text(json.dumps(body), encoding="utf-8")
            with self.assertRaises(Refusal) as caught:
                catalog.load(path)
            self.assertEqual(caught.exception.code, "catalog-invalid")

    def test_diff(self):
        left = base()
        right = base()
        right["heroes"][0]["stats"]["health"] = 700.0
        right["items"][0]["cost"] = 600
        report = catalog.diff(left, right)
        self.assertEqual(report["heroes"]["changed"], ["classic-hero"])
        self.assertEqual(report["items"]["changed"], ["classic-item"])
        self.assertEqual(report["balance"]["changed"], [])
        right["heroes"].append({"id": "second", "name": "Second", "stats": {"health": 1}})
        self.assertEqual(catalog.diff(left, right)["heroes"]["added"], ["second"])

    def test_example_loads(self):
        example = Path(__file__).resolve().parent.parent / "examples" / "catalog" / "catalog.json"
        data = catalog.load(example)
        self.assertEqual(data["lanes"], 4)


if __name__ == "__main__":
    unittest.main()
