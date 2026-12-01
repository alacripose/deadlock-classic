import tempfile
import unittest
from pathlib import Path

from classic import chatbridge, chatlog, civilian

LOCALIZATION = """\"lang\"
{
    \"Language\" \"English\"
    \"Tokens\"
    {
        \"viscous_goo_grenade\" \"Splatter\"
        \"viscous_goo_grenade_desc\" \"Throw a ball of goo.\"
        \"Citadel_Viscous_HeroTag_1\" \"Evasive\"
    }
}
"""


class ChatBridgeTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        source = self.root / "citadel_heroes_english.txt"
        source.write_text(LOCALIZATION, encoding="utf-8")
        civilian.seed(self.root, "civ01", "viscous", source, match_id="m-live")

    def tearDown(self):
        self.folder.cleanup()

    def test_live_inbox_rows_are_learned_and_kept_separate_from_localization(self):
        rows = [
            {"schema": chatbridge.INBOX_SCHEMA, "resident_id": "civ01", "speaker": "player",
             "source_name": "rat burger", "slot": 1, "text": "remember that the urn opens at ten",
             "match_id": "m-live"},
        ]
        result = chatbridge.ingest_rows(self.root, "civ01", rows, match_id="m-live")
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["refused_count"], 0)
        status = civilian.status(self.root, "civ01")
        self.assertEqual(status["facts"], 3)
        self.assertEqual(status["chat"], 1)
        self.assertEqual(status["sources"], ["rat burger"])
        self.assertEqual(status["learned_chat"][0]["source"], "rat burger")
        self.assertEqual(status["learned_chat"][0]["claim"]["predicate"], "memory")
        self.assertEqual(status["fact_rows"][0]["speaker"], "localization")
        recalled = civilian.recall(self.root, "civ01", kind="chat", query="urn")
        self.assertEqual(recalled["count"], 1)
        self.assertEqual(recalled["rows"][0]["source"], "rat burger")

    def test_bot_source_is_attributed_without_claiming_it_is_a_player(self):
        rows = [{"speaker": "bot:bot3", "source_name": "Bot3", "text": "welcome civ01",
                 "match_id": "m-live"}]
        result = chatbridge.ingest_rows(self.root, "civ01", rows)
        self.assertEqual(result["count"], 1)
        status = civilian.status(self.root, "civ01")
        self.assertEqual(status["sources"], ["Bot3"])
        self.assertEqual(status["learned_chat"][0]["speaker"], "bot:bot3")

    def test_a_duplicate_utterance_is_not_written_twice(self):
        row = {"speaker": "player", "source_name": "rat burger", "text": "hello civ01"}
        chatbridge.ingest_rows(self.root, "civ01", [row])
        again = chatbridge.ingest_rows(self.root, "civ01", [row])
        self.assertEqual(again["count"], 1)
        self.assertTrue(again["learned"][0]["duplicate"])
        self.assertEqual(civilian.status(self.root, "civ01")["chat"], 1)


class ChatLogTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        source = self.root / "citadel_heroes_english.txt"
        source.write_text(LOCALIZATION, encoding="utf-8")
        civilian.seed(self.root, "civ01", "viscous", source, match_id="m-live")
        self.log = self.root / "server-27115.log"

    def tearDown(self):
        self.folder.cleanup()

    def test_a_real_chat_line_is_parsed_with_its_speaker(self):
        row = chatlog.parse_line("[All Chat][rat burger (160192648)]: remember that the urn opens at ten")
        self.assertEqual(row["source_name"], "rat burger")
        self.assertEqual(row["speaker"], "player")
        self.assertEqual(row["slot"], 160192648)
        self.assertEqual(row["text"], "remember that the urn opens at ten")
        self.assertTrue(row["all_chat"])
        self.assertIsNone(chatlog.parse_line("IN_PROGRESS_LONG_FRAME TOOK 40ms"))

    def test_a_bot_speaker_is_attributed_as_a_bot(self):
        row = chatlog.parse_line("[Team Chat][Bot3 (5)]: hold the blue lane")
        self.assertEqual(row["speaker"], "bot:bot3")
        self.assertFalse(row["all_chat"])

    def test_tailing_reads_only_complete_lines(self):
        self.log.write_text("noise\n[All Chat][rat burger (7)]: hello civ01\n[All Chat][rat burger",
                            encoding="utf-8")
        rows, offset = chatlog.tail(self.log, 0)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["text"], "hello civ01")
        with open(self.log, "a", encoding="utf-8") as handle:
            handle.write(" (7)]: second line\n")
        more, offset = chatlog.tail(self.log, offset)
        self.assertEqual([row["text"] for row in more], ["second line"])

    def test_ingest_learns_the_exchange_and_ignores_the_civilian_itself(self):
        rows = [chatlog.parse_line("[All Chat][rat burger (7)]: remember that the urn opens at ten"),
                chatlog.parse_line("[All Chat][civ01 (0)]: I will remember: the urn opens at ten")]
        result = chatlog.ingest(rows, self.root, "civ01", match_id="m-live", self_name="civ01")
        self.assertEqual(result["count"], 1)
        status = civilian.status(self.root, "civ01")
        self.assertEqual(status["chat"], 1)
        self.assertEqual(status["sources"], ["rat burger"])
        self.assertEqual(status["learned_chat"][0]["claim"]["value"], "the urn opens at ten")
        recalled = civilian.recall(self.root, "civ01", kind="chat", query="urn")
        self.assertEqual(recalled["count"], 1)
        self.assertIn("I will remember", result["learned"][0]["reply"])


if __name__ == "__main__":
    unittest.main()
