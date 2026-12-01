import tempfile
import unittest
from pathlib import Path

from classic import localization
from classic.errors import Refusal


class LocalizationTests(unittest.TestCase):
    def test_stage_copies_english_files_and_replaces_target(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "source"
            english = source / "citadel_heroes" / "citadel_heroes_english.txt"
            french = source / "citadel_heroes" / "citadel_heroes_french.txt"
            english.parent.mkdir(parents=True)
            english.write_text("english", encoding="utf-8")
            french.write_text("french", encoding="utf-8")
            target = Path(folder) / "target"
            target.mkdir()
            (target / "stale.txt").write_text("stale", encoding="utf-8")
            result = localization.stage(source, target)
            self.assertEqual(result["files"], 1)
            self.assertEqual(result["bytes"], len("english"))
            self.assertEqual((target / "citadel_heroes" / "citadel_heroes_english.txt").read_text(encoding="utf-8"), "english")
            self.assertFalse((target / "citadel_heroes" / "citadel_heroes_french.txt").exists())
            self.assertFalse((target / "stale.txt").exists())

    def test_tokens_reads_utf16_english_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            body = '"lang"\n{\n\t"Tokens"\n\t{\n\t\t"AbilityCooldown_label"\t\t"Old Cooldown"\n\t}\n}\n'
            (root / "citadel_english.txt").write_bytes(b"\xff\xfe" + body.encode("utf-16-le"))
            self.assertEqual(localization.tokens(root)["AbilityCooldown_label"], "Old Cooldown")

    def test_stage_refuses_missing_or_empty_reference(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(Refusal) as missing:
                localization.stage(Path(folder) / "missing", Path(folder) / "target")
            self.assertEqual(missing.exception.code, "localization-absent")
            empty = Path(folder) / "empty"
            empty.mkdir()
            with self.assertRaises(Refusal) as found:
                localization.stage(empty, Path(folder) / "target")
            self.assertEqual(found.exception.code, "localization-empty")

    def test_targeted_replacement_uncomments_stock_token_and_adds_missing_one(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "source"
            source.mkdir()
            (source / "deadlock_classic_english.txt").write_text(
                '"lang"\n{\n\t"Tokens"\n\t{\n\t\t"citadel_ability_psychic_daggers" "Custom"\n\t\t"DeadlockClassic_Tooltip_Modified" "Classic values"\n\t}\n}\n',
                encoding="utf-8",
            )
            stock = root / "stock"
            relative = "citadel_heroes/citadel_heroes_english.txt"
            target_file = stock / relative
            target_file.parent.mkdir(parents=True)
            target_file.write_text(
                '"lang"\n{\n\t"Language" "english"\n\t"Tokens"\n\t{\n\t\t//"citadel_ability_psychic_daggers"\t\t"Royal Flush"\n\t\t"Keep"\t"Keep"\n\t}\n}\n',
                encoding="utf-8",
            )
            target = root / "target"
            result = localization.stage_targeted(source, stock, target, relative)
            body = (target / relative).read_text(encoding="utf-8-sig")
            self.assertEqual(result["uncommented"], 1)
            self.assertEqual(result["added"], 1)
            self.assertIn('"citadel_ability_psychic_daggers"\t\t"Royal Flush"', body)
            self.assertNotIn('//"citadel_ability_psychic_daggers"', body)
            self.assertIn('"DeadlockClassic_Tooltip_Modified"\t\t"Classic values"', body)
            self.assertIn('"Keep"\t"Keep"', body)
