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

    def test_seeded_facts_name_the_localization_file_that_defines_them(self):
        with tempfile.TemporaryDirectory() as folder:
            civilian.seed(folder, "civ01", "viscous", reference(folder))
            status = civilian.status(folder, "civ01")
            self.assertEqual(status["fact_sources"], ["localization/citadel_heroes_english.txt"])
            self.assertEqual(status["fact_rows"][0]["source"], "localization/citadel_heroes_english.txt")
            self.assertEqual(status["duplicates"], 0)

    def test_reconcile_drops_a_fact_the_installed_files_do_not_define(self):
        with tempfile.TemporaryDirectory() as folder:
            source = reference(folder)
            civilian.seed(folder, "civ01", "viscous", source)
            invented = {"schema": civilian.KNOWLEDGE_SCHEMA, "kind": "localization.fact",
                        "resident_id": "civ01", "hero": "viscous", "speaker": "localization",
                        "token": "viscous_unlisted_fact", "text": "Unlisted Goo"}
            ledger = civilian.ledger_path(folder, "civ01")
            with open(ledger, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(invented) + "\n")
            dry = civilian.reconcile(folder, "civ01", reference=source)
            self.assertFalse(dry["applied"])
            self.assertEqual(dry["records_before"], 6)
            self.assertEqual(civilian.status(folder, "civ01")["facts"], 5)
            applied = civilian.reconcile(folder, "civ01", reference=source, apply=True)
            self.assertEqual(applied["records_after"], 5)
            self.assertEqual(applied["undefined_tokens"], ["viscous_unlisted_fact"])
            self.assertEqual(civilian.status(folder, "civ01")["facts"], 4)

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

    def test_a_like_is_recalled_as_the_players_not_the_civilians(self):
        result = civilian.learn(self.root, "civ01", "player", "i like the blue lane", source="rat burger")
        self.assertEqual(result["learned"]["claim"], {"predicate": "likes", "value": "the blue lane"})
        self.assertEqual(result["learned"]["speaker"], "player")
        self.assertEqual(result["learned"]["source"], "rat burger")
        self.assertEqual(result["reply"], "I am Viscous. I will remember that you like the blue lane.")
        self.assertNotIn("my likes", result["reply"])
        self.assertNotIn("I like", result["reply"])

    def test_a_compound_statement_keeps_each_clause_with_its_owner(self):
        result = civilian.learn(self.root, "civ01", "player",
                                "my name is alacriprime and i main the goo", source="rat burger")
        claims = result["learned"]["claims"]
        self.assertEqual([claim["predicate"] for claim in claims], ["name", "mains"])
        self.assertEqual([claim["value"] for claim in claims], ["alacriprime", "the goo"])
        self.assertIn("your name is alacriprime", result["reply"])
        self.assertIn("you main the goo", result["reply"])
        self.assertEqual(result["reply"],
                         "I am Viscous. I will remember your name is alacriprime and that you main the goo.")
        self.assertNotIn("my name is", result["reply"])
        recalled = civilian.recall(self.root, "civ01", kind="chat", query="alacriprime")
        self.assertEqual(recalled["count"], 1)
        self.assertEqual(recalled["rows"][0]["source"], "rat burger")
        status = civilian.status(self.root, "civ01")
        owners = {(item["predicate"], item["speaker"]) for item in status["claims"]}
        self.assertIn(("name", "player"), owners)
        self.assertIn(("mains", "player"), owners)

    def test_the_civilian_still_answers_a_memory_in_the_first_person(self):
        result = civilian.learn(self.root, "civ01", "player", "remember that the urn opens at ten")
        self.assertEqual(result["reply"], "I am Viscous. I will remember that the urn opens at ten.")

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
