import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "payload" / "panorama" / "scripts" / "classic_tooltip.js"
HARNESS = ROOT / "tests" / "tooltip_harness.js"
NODE = shutil.which("node")


@unittest.skipUnless(NODE and SCRIPT.is_file(), "node tooltip harness unavailable")
class TooltipJsTests(unittest.TestCase):
    def run_scenario(self, scenario):
        result = subprocess.run(
            [NODE, str(HARNESS), scenario],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_repeated_ticks_keep_one_row_per_property(self):
        self.run_scenario("repeated-ticks")

    def test_parent_and_child_value_paths_create_one_comparison(self):
        self.run_scenario("parent-child")

    def test_nested_upgrade_panel_does_not_start_second_ticker(self):
        self.run_scenario("nested-outer-first")

    def test_nested_upgrade_panel_started_first_converges_to_one_comparison(self):
        self.run_scenario("nested-inner-first")

    def test_changed_content_rebuilds_exactly_once(self):
        self.run_scenario("content-change")

    def test_diff_rows_keep_property_context(self):
        self.run_scenario("context")

    def test_hidden_property_panel_keeps_context(self):
        self.run_scenario("hidden-label")

    def test_unchanged_same_value_row_keeps_native_label(self):
        self.run_scenario("duplicate-value")

    def test_plain_sibling_labels_do_not_false_match(self):
        self.run_scenario("plain-stat")

    def test_important_stat_split_labels_stay_attached(self):
        self.run_scenario("important-stat")
