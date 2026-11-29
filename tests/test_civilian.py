import json
import tempfile
import unittest
from pathlib import Path

from classic import civilian
from classic.errors import Refusal

LOCALIZATION = """\"lang\"
{
    \"Language\" \"English\"
    \"Tokens\"
    {
        \"viscous_goo_mastery\" \"Goo Mastery\"
        \"viscous_goo_mastery_desc\" \"Strengthen the reach and impact of your goo.\"
        \"viscous_goo_puddle\" \"Goo Puddle\"
        \"citadel_weapon_viscous_alt\" \"Goo Cannon\"
        \"haze_smoke_bomb\" \"Smoke Bomb\"
    }
}
"""


def reference(folder):
    path = Path(folder) / "citadel_heroes_english.txt"
    path.write_text(LOCALIZATION, encoding="utf-8")
    return path


class SeedTest(unittest.TestCase):
    def test_seed_ingests_only_the_hero_localization_facts(self):
        with tempfile.TemporaryDirectory() as folder:
            result = civilian.seed(folder, "civ01", "viscous", reference(folder))
            self.assertTrue(result["ok"])
            self.assertEqual(result["facts"], 4)
            self.assertEqual(result["records"], 5)
            status = civilian.status(folder, "civ01")
            self.assertEqual(status["facts"], 4)
            self.assertEqual(status["identity"]["hero"], "viscous")
            self.assertEqual(status["identity"]["hero_title"], "Viscous")
            self.assertTrue(status["digest"].startswith("blake3:"))

    def test_reseeding_keeps_the_chat_ledger(self):
        with tempfile.TemporaryDirectory() as folder:
            source = reference(folder)
            civilian.seed(folder, "civ01", "viscous", source, match_id="m1")
            civilian.learn(folder, "civ01", "player", "my name is Ada")
            again = civilian.seed(folder, "civ01", "viscous", source, match_id="m2")
            self.assertFalse(again["created"])
            self.assertEqual(again["added"], 0)
            self.assertEqual(civilian.status(folder, "civ01")["chat"], 1)
            self.assertEqual(civilian.status(folder, "civ01")["facts"], 4)

    def test_a_hero_without_localization_facts_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(Refusal) as caught:
                civilian.seed(folder, "civ01", "wraith", reference(folder))
            self.assertEqual(caught.exception.code, "civilian-hero-facts-absent")

    def test_an_invalid_resident_id_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(Refusal) as caught:
                civilian.seed(folder, "../escape", "viscous", reference(folder))
            self.assertEqual(caught.exception.code, "resident-id-invalid")


class ChatTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        civilian.seed(self.root, "civ01", "viscous", reference(self.root))

    def tearDown(self):
        self.folder.cleanup()

    def test_player_speech_becomes_a_named_claim(self):
        result = civilian.learn(self.root, "civ01", "player", "my name is Ada")
        self.assertEqual(result["learned"]["claim"]["predicate"], "name")
        self.assertEqual(result["learned"]["claim"]["value"], "Ada")
        self.assertIn("Viscous", result["reply"])

    def test_another_bot_can_teach_and_the_store_keeps_both_speakers(self):
        civilian.learn(self.root, "civ01", "player", "i like the blue lane")
        civilian.learn(self.root, "civ01", "bot:bebop", "remember that the urn opens at ten")
        status = civilian.status(self.root, "civ01")
        self.assertEqual(status["speakers"], ["bot:bebop", "player"])
        claims = {item["predicate"]: item["value"] for item in status["claims"]}
        self.assertEqual(claims["likes"], "the blue lane")
        self.assertEqual(claims["memory"], "the urn opens at ten")

    def test_an_unknown_speaker_is_refused(self):
        with self.assertRaises(Refusal) as caught:
            civilian.learn(self.root, "civ01", "stranger", "hello")
        self.assertEqual(caught.exception.code, "civilian-speaker-unknown")

    def test_an_unseeded_resident_is_refused(self):
        with self.assertRaises(Refusal) as caught:
            civilian.learn(self.root, "civ02", "player", "hello")
        self.assertEqual(caught.exception.code, "civilian-absent")


if __name__ == "__main__":
    unittest.main()
