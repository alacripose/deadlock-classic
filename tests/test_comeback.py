import tempfile
import unittest
from pathlib import Path

from classic import comeback
from classic.errors import Refusal

PINNED = {
    "citadel_player_gold_comeback_multiplier": "0",
    "citadel_player_gold_comeback_npc_max_mutliplier_value": "1",
    "citadel_comeback_redirect_fraction": "0",
    "citadel_secure_gold_behind_max_bonus": "0",
    "citadel_allow_biased_urn_pickups": "0",
    "citadel_player_spawn_time_rich_nw_penalty_min_ramp_pct": "0",
    "citadel_player_spawn_time_rich_nw_penalty_max_ramp_pct": "0",
    "citadel_player_spawn_time_rich_nw_penalty_min_ramp_extratime": "0",
    "citadel_player_spawn_time_rich_nw_penalty_max_ramp_extratime": "0",
    "citadel_tick_gold_deficit_max_multiplier": "1",
    "citadel_tick_gold_deficit_max_ratio": "1.01",
}


def binary(names):
    return ("\x00" + "\x00".join(names) + "\x00").encode("latin-1")


class ComebackTests(unittest.TestCase):
    def test_plugin_table_is_the_pinned_set(self):
        rows = comeback.parse_targets()
        self.assertEqual(dict(rows), PINNED)
        self.assertEqual(len({name for name, _ in rows}), len(PINNED))

    def test_scan_sees_the_deficit_family(self):
        names = ["citadel_tick_gold_deficit_max_multiplier", "citadel_trailingsomething_else"]
        with tempfile.TemporaryDirectory() as folder:
            dll = Path(folder) / "server.dll"
            dll.write_bytes(binary(names))
            found = comeback.scan(dll)
        self.assertEqual(found, {"citadel_tick_gold_deficit_max_multiplier"})

    def test_check_passes_when_the_binary_is_covered(self):
        convars = [name for name, _ in comeback.parse_targets()] + list(comeback.ALLOWED_UNCOVERED)
        with tempfile.TemporaryDirectory() as folder:
            dll = Path(folder) / "server.dll"
            dll.write_bytes(binary(convars + list(comeback.SCHEMA_SIDE) + ["citadel_unrelated_setting"]))
            result = comeback.check(dll=dll)
        self.assertEqual(result["uncovered"], [])
        self.assertEqual(result["absent"], [])
        self.assertEqual(result["found"], len(convars))

    def test_check_refuses_a_comeback_convar_without_a_target(self):
        names = [name for name, _ in comeback.parse_targets()] + ["citadel_new_comeback_bonus"]
        with tempfile.TemporaryDirectory() as folder:
            dll = Path(folder) / "server.dll"
            dll.write_bytes(binary(names))
            with self.assertRaises(Refusal) as caught:
                comeback.check(dll=dll)
        self.assertEqual(caught.exception.code, "comeback-uncovered")
        self.assertEqual(caught.exception.detail["uncovered"], ["citadel_new_comeback_bonus"])

    def test_check_refuses_a_target_the_binary_does_not_carry(self):
        names = [name for name, _ in comeback.parse_targets() if name != "citadel_comeback_redirect_fraction"]
        with tempfile.TemporaryDirectory() as folder:
            dll = Path(folder) / "server.dll"
            dll.write_bytes(binary(names))
            with self.assertRaises(Refusal) as caught:
                comeback.check(dll=dll)
        self.assertEqual(caught.exception.code, "comeback-target-absent")
        self.assertEqual(caught.exception.detail["absent"], ["citadel_comeback_redirect_fraction"])

    def test_allowed_names_are_convar_shaped(self):
        for name in comeback.ALLOWED_UNCOVERED:
            self.assertTrue(name.startswith("citadel_"))
            self.assertTrue(any(family in name for family in comeback.FAMILIES))

    def test_allowed_names_are_not_targets(self):
        targets = dict(comeback.parse_targets())
        for name in comeback.ALLOWED_UNCOVERED:
            self.assertNotIn(name, targets)

    def test_schema_side_set_is_the_pinned_eight(self):
        self.assertEqual(set(comeback.SCHEMA_SIDE), {
            "m_nComebackBonusHealth", "m_nComebackBonusHealthCritical", "m_iComebackBounty",
            "m_flComebackWeightScale_Trailing_1", "m_flComebackWeightScale_Trailing_2",
            "m_flTrailingBonusFullDeficitPercent", "m_nKothTrailingBonusGold", "m_nKothTrailingTeam"})
        for name in comeback.SCHEMA_SIDE:
            self.assertTrue(any(seed in name.lower() for seed in comeback.SCHEMA_SEEDS), name)

    def test_scan_fields_finds_a_schema_side_name(self):
        names = ["m_nComebackBonusHealth", "m_flLODBias", "citadel_tick_gold_deficit_max_ratio"]
        with tempfile.TemporaryDirectory() as folder:
            dll = Path(folder) / "server.dll"
            dll.write_bytes(binary(names))
            found = comeback.scan_fields(dll)
        self.assertEqual(found, {"m_nComebackBonusHealth"})

    def test_check_refuses_an_unregistered_schema_side_name(self):
        names = [name for name, _ in comeback.parse_targets()] + ["m_flComebackNewBonusScale"]
        with tempfile.TemporaryDirectory() as folder:
            dll = Path(folder) / "server.dll"
            dll.write_bytes(binary(names))
            with self.assertRaises(Refusal) as caught:
                comeback.check(dll=dll)
        self.assertEqual(caught.exception.code, "comeback-field-uncovered")
        self.assertEqual(caught.exception.detail["uncovered"], ["m_flComebackNewBonusScale"])

    def test_check_reports_the_registered_schema_side_names(self):
        names = [name for name, _ in comeback.parse_targets()] + list(comeback.SCHEMA_SIDE)
        with tempfile.TemporaryDirectory() as folder:
            dll = Path(folder) / "server.dll"
            dll.write_bytes(binary(names))
            result = comeback.check(dll=dll)
        self.assertEqual(result["fields"], sorted(comeback.SCHEMA_SIDE))
        self.assertEqual(result["fields_uncovered"], [])
        self.assertEqual(result["fields_absent"], [])

    def test_check_refuses_a_registered_field_that_left_the_binary(self):
        names = ([name for name, _ in comeback.parse_targets()]
                 + [name for name in comeback.SCHEMA_SIDE if name != "m_iComebackBounty"])
        with tempfile.TemporaryDirectory() as folder:
            dll = Path(folder) / "server.dll"
            dll.write_bytes(binary(names))
            with self.assertRaises(Refusal) as caught:
                comeback.check(dll=dll)
        self.assertEqual(caught.exception.code, "comeback-field-absent")
        self.assertEqual(caught.exception.detail["absent"], ["m_iComebackBounty"])


if __name__ == "__main__":
    unittest.main()
