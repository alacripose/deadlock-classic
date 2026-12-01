import json
import unittest

from classic import diff


class DiffTests(unittest.TestCase):
    def test_changed_property_and_upgrade_only(self):
        old = {
            "ability_test": {
                "m_mapAbilityProperties": {
                    "Damage": {"m_strValue": "40"},
                    "AbilityCooldown": {"m_strValue": "30"},
                },
                "m_vecAbilityUpgrades": [
                    {"m_vecPropertyUpgrades": [{"m_strPropertyName": "Damage", "m_strBonus": "10"}]}
                ],
            }
        }
        current = {
            "ability_test": {
                "m_mapAbilityProperties": {
                    "Damage": {"m_strValue": "50"},
                    "AbilityCooldown": {"m_strValue": "30.0"},
                },
                "m_vecAbilityUpgrades": [
                    {"m_vecPropertyUpgrades": [{"m_strPropertyName": "Damage", "m_strBonus": "15"}]}
                ],
            }
        }
        result = diff.compare(old, current, {"ability_test": "Test Ability"})
        ability = result["ability_test"]
        self.assertEqual(ability["name"], "Test Ability")
        self.assertEqual(ability["properties"], {"Damage": {"classic": "40", "modern": "50"}})
        self.assertEqual(
            ability["upgrades"],
            [{"tier": 0, "classic_text": "10 Damage", "modern_text": "15 Damage"}],
        )

    def test_haze_channel_is_compared_against_duration(self):
        old = {
            "ability_bullet_flurry": {
                "_class": "ability_bullet_flurry",
                "m_mapAbilityProperties": {
                    "AbilityDuration": {"m_strValue": "0"},
                    "AbilityChannelTime": {"m_strValue": "3.0"},
                },
            }
        }
        current = {
            "ability_bullet_flurry": {
                "_class": "ability_bullet_flurry",
                "m_mapAbilityProperties": {
                    "AbilityDuration": {"m_strValue": "3.5"},
                    "AbilityChannelTime": {"m_strValue": "0"},
                },
            }
        }
        result = diff.compare(old, current, {"ability_bullet_flurry": "Bullet Dance"})
        properties = result["ability_bullet_flurry"]["properties"]
        self.assertEqual(properties["AbilityDuration"], {"classic": "3.0", "modern": "3.5"})
        self.assertEqual(properties["AbilityChannelTime"], {"classic": "3.0", "modern": "0"})

    def test_item_compare_includes_labels_and_dropped_properties(self):
        old = {
            "upgrade_test": {
                "_class": "citadel_item",
                "m_mapAbilityProperties": {
                    "DamagePerChain": {"m_strValue": "30"},
                    "BonusFireRate": {"m_strValue": "14"},
                },
            }
        }
        current = {
            "upgrade_test": {
                "_class": "citadel_item",
                "m_mapAbilityProperties": {"DamagePerChain": {"m_strValue": "33"}},
            }
        }
        result = diff.compare_items(old, current, {"DamagePerChain_label": "Shock Damage"})
        item = result["upgrade_test"]
        self.assertEqual(item["labels"]["DamagePerChain"], "Shock Damage")
        self.assertEqual(item["properties"]["DamagePerChain"], {"classic": "30", "modern": "33"})
        self.assertEqual(item["properties"]["BonusFireRate"], {"classic": "14", "modern": None, "removed": True})

    def test_script_is_parseable(self):
        text = diff.script(
            {"ability_test": {"name": "Test", "properties": {}, "upgrades": []}},
            {"upgrade_test": {"name": "Test Item", "properties": {}, "upgrades": []}},
        )
        self.assertTrue(text.startswith("var ClassicDiff = "))
        payload = json.loads(text.split(" = ", 1)[1].rstrip(";\n"))
        self.assertIn("ability_test", payload["abilities"])
        self.assertIn("upgrade_test", payload["items"])

    def test_component_diff_tracks_class_targeting_and_behavior(self):
        old = {
            "upgrade_targeted_silence": {
                "_class": "upgrade_tracking_projectile_apply_modifier",
                "m_eAbilityActivation": "CITADEL_ABILITY_ACTIVATION_PRESS",
                "m_eAbilityTargetingLocation": "CITADEL_ABILITY_TARGETING_LOCATION_UNIT",
                "m_eAbilityTargetingShape": "CITADEL_ABILITY_TARGETING_SHAPE_CONE",
                "m_flTargetingConeAngle": 45,
                "m_nAbilityBehaviors": "CITADEL_ABILITY_BEHAVIOR_PROJECTILE",
            }
        }
        current = {
            "upgrade_targeted_silence": {
                "_class": "upgrade_silence_glyph",
                "m_eAbilityActivation": "CITADEL_ABILITY_ACTIVATION_INSTANT_CAST",
                "m_eAbilityTargetingLocation": "CITADEL_ABILITY_TARGETING_LOCATION_NONE",
                "m_eAbilityTargetingShape": "CITADEL_ABILITY_TARGETING_SHAPE_SPHERE",
                "m_AbilityBehaviorsBits": "CITADEL_ABILITY_BEHAVIOR_PROJECTILE",
            }
        }
        result = diff.compare_items(old, current, {"upgrade_targeted_silence": "Silence Wave"})
        components = result["upgrade_targeted_silence"]["components"]
        self.assertEqual(components["class"]["classic"], "upgrade_tracking_projectile_apply_modifier")
        self.assertEqual(components["class"]["modern"], "upgrade_silence_glyph")
        self.assertEqual(components["activation"]["classic"], "CITADEL_ABILITY_ACTIVATION_PRESS")
        self.assertEqual(components["targeting_location"]["modern"], "CITADEL_ABILITY_TARGETING_LOCATION_NONE")
        self.assertEqual(components["targeting_shape"]["classic"], "CITADEL_ABILITY_TARGETING_SHAPE_CONE")
        self.assertEqual(components["cone_angle"]["classic"], "45")
        self.assertIsNone(components["cone_angle"]["modern"])

    def test_component_registry_keeps_each_build_class(self):
        from classic import components

        old = {"old": {"_class": "old_class", "m_nAbilityBehaviors": "OLD_FLAG", "m_mapAbilityProperties": {"Damage": {"m_strValue": "1"}}}}
        current = {"new": {"_class": "new_class", "m_AbilityBehaviorsBits": "NEW_FLAG", "m_mapAbilityProperties": {"Damage": {"m_strValue": "2"}}}}
        result = components.build(old, current, {}, {}, {"Damage_label": "Damage"})
        self.assertEqual(result["classes"]["abilities"]["old_class"]["key"], "old")
        self.assertEqual(result["current_classes"]["abilities"]["new_class"]["key"], "new")
        self.assertIn("m_nAbilityBehaviors", result["classes"]["abilities"]["old_class"]["fields"])
        self.assertIn("m_AbilityBehaviorsBits", result["current_classes"]["abilities"]["new_class"]["fields"])


if __name__ == "__main__":
    unittest.main()
