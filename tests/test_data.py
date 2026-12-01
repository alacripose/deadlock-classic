import tempfile
import unittest
from pathlib import Path

from classic import data

try:
    import keyvalues3
except ImportError:
    keyvalues3 = None


@unittest.skipUnless(keyvalues3, "keyvalues3 is not installed")
class DataTests(unittest.TestCase):
    def write(self, root, name, value):
        path = Path(root) / name
        keyvalues3.write(value, str(path))
        return path

    def test_hero_merge_keeps_current_schema_and_ports_balance(self):
        with tempfile.TemporaryDirectory() as folder:
            current = self.write(folder, "current.vdata", {
                "generic_data_type": "CitadelHeroData_t",
                "hero_inferno": {
                    "m_HeroID": 1,
                    "m_bDisabled": False,
                    "m_strModelName": "current",
                    "m_mapStartingStats": {"EMaxHealth": 800.0, "EMaxMoveSpeed": 6.5},
                    "m_mapStandardLevelUpUpgrades": {"HEALTH": 41.0},
                    "m_mapLevelInfo": {"2": {"m_unRequiredGold": 200, "m_mapBonusCurrencies": {"EAbilityPoints": 1}}},
                },
            })
            old = self.write(folder, "old.vdata", {
                "hero_inferno": {
                    "m_HeroID": 1,
                    "m_strModelName": "old",
                    "m_bPlayerSelectable": True,
                    "m_mapStartingStats": {"EMaxHealth": 750.0, "EMaxMoveSpeed": 7.5, "ERemoved": 1},
                    "m_mapStandardLevelUpUpgrades": {"HEALTH": 40.0, "REMOVED": 2.0},
                    "m_mapLevelInfo": {
                        "2": {"m_unRequiredGold": 400, "m_mapBonusCurrencies": {"EAbilityPoints": 2}},
                        "3": {"m_unRequiredGold": 800},
                    },
                },
            })
            target = Path(folder) / "out.vdata"
            result = data.migrate("heroes", current, old, target)
            migrated = keyvalues3.read(str(target)).value["hero_inferno"]
            self.assertEqual(migrated["m_mapStartingStats"]["EMaxHealth"], 750.0)
            self.assertEqual(migrated["m_mapStartingStats"]["EMaxMoveSpeed"], 7.5)
            self.assertNotIn("ERemoved", migrated["m_mapStartingStats"])
            self.assertEqual(migrated["m_mapStandardLevelUpUpgrades"]["HEALTH"], 40.0)
            self.assertNotIn("REMOVED", migrated["m_mapStandardLevelUpUpgrades"])
            self.assertEqual(migrated["m_mapLevelInfo"]["2"]["m_unRequiredGold"], 400)
            self.assertNotIn("3", migrated["m_mapLevelInfo"])
            self.assertNotIn("m_bPlayerSelectable", migrated)
            self.assertEqual(migrated["m_strModelName"], "current")
            self.assertEqual(result["counts"]["heroes"], 1)

    def test_hero_gold_levels_stay_strictly_increasing(self):
        with tempfile.TemporaryDirectory() as folder:
            current = self.write(folder, "current.vdata", {
                "hero_inferno": {
                    "m_HeroID": 1,
                    "m_bDisabled": False,
                    "m_mapLevelInfo": {
                        "2": {"m_unRequiredGold": 200},
                        "3": {"m_unRequiredGold": 300},
                    },
                },
            })
            old = self.write(folder, "old.vdata", {
                "hero_inferno": {
                    "m_HeroID": 1,
                    "m_bPlayerSelectable": True,
                    "m_mapLevelInfo": {"2": {"m_unRequiredGold": 400}},
                },
            })
            target = Path(folder) / "out.vdata"
            result = data.migrate("heroes", current, old, target)
            levels = keyvalues3.read(str(target)).value["hero_inferno"]["m_mapLevelInfo"]
            self.assertEqual(levels["2"]["m_unRequiredGold"], 400)
            self.assertEqual(levels["3"]["m_unRequiredGold"], 401)
            self.assertEqual(result["counts"]["gold_clamped"], 1)

    def test_roster_disables_only_non_2024_heroes(self):
        with tempfile.TemporaryDirectory() as folder:
            current = self.write(folder, "current.vdata", {
                "hero_inferno": {"m_HeroID": 1, "m_bDisabled": False},
                "hero_wraith": {"m_HeroID": 7, "m_bDisabled": True},
                "hero_bomber": {"m_HeroID": 56, "m_bDisabled": True},
                "hero_viper": {"m_HeroID": 58, "m_bDisabled": False},
                "hero_kali": {"m_HeroID": 21, "m_bDisabled": False},
            })
            old = self.write(folder, "old.vdata", {
                "hero_inferno": {"m_HeroID": 1, "m_bPlayerSelectable": True, "m_bDisabled": False},
                "hero_wraith": {"m_HeroID": 7, "m_bPlayerSelectable": True, "m_bDisabled": False},
                "hero_kali": {"m_HeroID": 21, "m_bPlayerSelectable": True, "m_bDisabled": True},
            })
            target = Path(folder) / "out.vdata"
            result = data.migrate("heroes", current, old, target)
            migrated = keyvalues3.read(str(target)).value
            self.assertFalse(migrated["hero_inferno"]["m_bDisabled"])
            self.assertFalse(migrated["hero_wraith"]["m_bDisabled"])
            self.assertTrue(migrated["hero_bomber"]["m_bDisabled"])
            self.assertTrue(migrated["hero_viper"]["m_bDisabled"])
            self.assertTrue(migrated["hero_kali"]["m_bDisabled"])
            self.assertEqual(migrated["hero_inferno"]["m_eHeroDevelopmentState"], "EHeroDevState_Release")
            self.assertEqual(migrated["hero_wraith"]["m_eHeroDevelopmentState"], "EHeroDevState_Release")
            self.assertEqual(migrated["hero_bomber"]["m_eHeroDevelopmentState"], "EHeroDevState_InDevelopment")
            self.assertEqual(migrated["hero_viper"]["m_eHeroDevelopmentState"], "EHeroDevState_InDevelopment")
            self.assertEqual(migrated["hero_kali"]["m_eHeroDevelopmentState"], "EHeroDevState_InDevelopment")
            self.assertEqual(result["counts"]["disabled_heroes"], 3)
            self.assertEqual(result["counts"]["enabled_heroes"], 2)

    def test_ability_merge_replaces_shared_and_adds_old_definitions(self):
        with tempfile.TemporaryDirectory() as folder:
            current = self.write(folder, "current.vdata", {
                "generic_data_type": "CitadelAbilityVData",
                "_include": ["scripts/abilities/example.vdata_inc"],
                "upgrade_clip_size": {
                    "_class": "citadel_item",
                    "m_iItemCost": 500,
                    "m_strCurrentOnly": "drop",
                },
                "ability_current_only": {"_class": "citadel_ability_current"},
            })
            old = self.write(folder, "old.vdata", {
                "upgrade_clip_size": {
                    "_class": "citadel_item",
                    "m_nUpgradeSlotCost": 1,
                },
                "ability_old_only": {"_class": "citadel_ability_psychic_daggers"},
                "ability_old_base": {"_class": "citadel_ability_base"},
            })
            target = Path(folder) / "out.vdata"
            result = data.migrate("abilities", current, old, target)
            document = keyvalues3.read(str(target)).value
            item = document["upgrade_clip_size"]
            self.assertNotIn("_include", document)
            self.assertEqual(item["_class"], "citadel_item")
            self.assertEqual(item["m_nUpgradeSlotCost"], 1)
            self.assertNotIn("m_iItemCost", item)
            self.assertEqual(document["ability_old_only"]["_class"], "citadel_ability_psychic_daggers")
            self.assertEqual(document["ability_old_base"]["_class"], "citadel_ability_base")
            self.assertEqual(document["ability_current_only"]["_class"], "citadel_ability_current")
            self.assertEqual(result["counts"]["definitions"], 3)
            self.assertEqual(result["counts"]["replaced"], 1)
            self.assertEqual(result["counts"]["added"], 2)
            self.assertEqual(result["counts"]["current_only"], 1)

    def test_zipline_abilities_keep_current_values(self):
        with tempfile.TemporaryDirectory() as folder:
            current = self.write(folder, "current.vdata", {
                "generic_data_type": "CitadelAbilityVData",
                "citadel_ability_zip_line": {
                    "_class": "citadel_ability_zip_line",
                    "m_mapAbilityProperties": {"AbilityCooldown": {"m_strValue": 1}},
                },
                "citadel_ability_trooper_zip_line": {
                    "_class": "citadel_ability_trooper_zip_line",
                    "m_mapAbilityProperties": {"AbilityCooldown": {"m_strValue": 1}},
                },
                "citadel_ability_zipline_boost": {
                    "_class": "citadel_ability_zipline_boost",
                    "m_mapAbilityProperties": {"AbilityCooldown": {"m_strValue": 360}},
                },
                "citadel_ability_shieldedsentry": {
                    "_class": "citadel_ability_shieldedsentry",
                    "m_mapAbilityProperties": {"AbilityCooldown": {"m_strValue": 35}},
                },
            })
            old = self.write(folder, "old.vdata", {
                "citadel_ability_zip_line": {
                    "_class": "citadel_ability_zip_line",
                    "m_mapAbilityProperties": {"AbilityCooldown": {"m_strValue": "1"}},
                },
                "citadel_ability_trooper_zip_line": {
                    "_class": "citadel_ability_trooper_zip_line",
                    "m_mapAbilityProperties": {"AbilityCooldown": {"m_strValue": "1"}},
                },
                "citadel_ability_zipline_boost": {
                    "_class": "citadel_ability_zipline_boost",
                    "m_mapAbilityProperties": {"AbilityCooldown": {"m_strValue": "380"}},
                },
                "citadel_ability_shieldedsentry": {
                    "_class": "citadel_ability_shieldedsentry",
                    "m_mapAbilityProperties": {"AbilityCooldown": {"m_strValue": "45"}},
                },
            })
            target = Path(folder) / "out.vdata"
            result = data.migrate("abilities", current, old, target)
            document = keyvalues3.read(str(target)).value
            for key in ("citadel_ability_zip_line", "citadel_ability_trooper_zip_line"):
                self.assertEqual(document[key]["m_mapAbilityProperties"]["AbilityCooldown"]["m_strValue"], 1)
            boost = document["citadel_ability_zipline_boost"]
            self.assertEqual(boost["m_mapAbilityProperties"]["AbilityCooldown"]["m_strValue"], 360)
            sentry = document["citadel_ability_shieldedsentry"]
            self.assertEqual(sentry["m_mapAbilityProperties"]["AbilityCooldown"]["m_strValue"], "45")
            self.assertEqual(result["counts"]["live_only"], [
                "citadel_ability_trooper_zip_line",
                "citadel_ability_zip_line",
                "citadel_ability_zipline_boost",
            ])

    def test_haze_duration_uses_reference_channel_length(self):
        with tempfile.TemporaryDirectory() as folder:
            current = self.write(folder, "current.vdata", {
                "ability_bullet_flurry": {
                    "_class": "ability_bullet_flurry",
                    "m_sParticle": "current_particle",
                    "m_AbilityBehaviorsBits": "CITADEL_ABILITY_BEHAVIOR_EXCLUSIVE_USE | CITADEL_ABILITY_BEHAVIOR_NO_TARGET",
                    "m_eAbilityTargetingLocation": "CITADEL_ABILITY_TARGETING_LOCATION_CUSTOM",
                    "m_flTargetingConeAngle": 65,
                    "m_mapAbilityProperties": {
                        "AbilityDuration": {"m_strValue": "3.5"},
                        "AbilityChannelTime": {"m_strValue": "0"},
                    },
                },
            })
            old = self.write(folder, "old.vdata", {
                "ability_bullet_flurry": {
                    "_class": "ability_bullet_flurry",
                    "m_sParticle": "old_particle",
                    "m_nAbilityBehaviors": "CITADEL_ABILITY_BEHAVIOR_CHANNELLED | CITADEL_ABILITY_BEHAVIOR_NO_TARGET",
                    "m_eAbilityTargetingLocation": "CITADEL_ABILITY_TARGETING_LOCATION_SELF",
                    "m_mapAbilityProperties": {
                        "AbilityDuration": {"m_strValue": "0"},
                        "AbilityChannelTime": {"m_strValue": "3.0"},
                    },
                },
            })
            target = Path(folder) / "out.vdata"
            data.migrate("abilities", current, old, target)
            ability = keyvalues3.read(str(target)).value["ability_bullet_flurry"]
            properties = ability["m_mapAbilityProperties"]
            self.assertEqual(properties["AbilityDuration"]["m_strValue"], "3.0")
            self.assertEqual(properties["AbilityChannelTime"]["m_strValue"], "3.0")
            self.assertNotIn("CITADEL_ABILITY_BEHAVIOR_CHANNELLED", str(ability["m_AbilityBehaviorsBits"]))
            self.assertEqual(ability["m_sParticle"], "current_particle")
            self.assertEqual(ability["m_eAbilityTargetingLocation"], "CITADEL_ABILITY_TARGETING_LOCATION_SELF")
            self.assertNotIn("m_flTargetingConeAngle", ability)

    def test_items_missing_or_disabled_in_reference_are_disabled(self):
        with tempfile.TemporaryDirectory() as folder:
            current = self.write(folder, "current.vdata", {
                "upgrade_new_item": {
                    "_class": "citadel_item",
                    "m_bDisabled": False,
                },
                "upgrade_old_disabled": {
                    "_class": "citadel_item",
                    "m_bDisabled": False,
                },
                "upgrade_old_enabled": {
                    "_class": "citadel_item",
                    "m_bDisabled": False,
                },
            })
            old = self.write(folder, "old.vdata", {
                "upgrade_old_disabled": {
                    "_class": "citadel_item",
                    "m_bDisabled": True,
                },
                "upgrade_old_enabled": {
                    "_class": "citadel_item",
                    "m_bDisabled": False,
                },
            })
            target = Path(folder) / "out.vdata"
            result = data.migrate("abilities", current, old, target)
            migrated = keyvalues3.read(str(target)).value
            self.assertTrue(migrated["upgrade_new_item"]["m_bDisabled"])
            self.assertTrue(migrated["upgrade_old_disabled"]["m_bDisabled"])
            self.assertFalse(migrated["upgrade_old_enabled"]["m_bDisabled"])
            self.assertEqual(migrated["upgrade_new_item"]["m_eItemSlotType"], "EItemSlotType_Invalid")
            self.assertEqual(migrated["upgrade_old_disabled"]["m_iItemTier"], "EModTier_Invalid")
            self.assertFalse(migrated["upgrade_new_item"]["m_bStartTrained"])
            self.assertNotIn("m_eItemSlotType", migrated["upgrade_old_enabled"])
            self.assertEqual(result["counts"]["items_new_disabled"], 1)
            self.assertEqual(result["counts"]["items_old_disabled"], 1)

    def test_item_merge_preserves_specialized_current_class(self):
        with tempfile.TemporaryDirectory() as folder:
            current = self.write(folder, "current.vdata", {
                "upgrade_generic": {"_class": "citadel_item"},
                "upgrade_special": {
                    "_class": "upgrade_weapon_special",
                    "m_mapAbilityProperties": {"CurrentOnly": {"m_strValue": "1"}},
                },
            })
            old = self.write(folder, "old.vdata", {
                "upgrade_generic": {
                    "_class": "citadel_item",
                    "m_mapAbilityProperties": {"GenericValue": {"m_strValue": "2"}},
                },
                "upgrade_special": {
                    "_class": "citadel_item",
                    "m_mapAbilityProperties": {"ClassicValue": {"m_strValue": "40"}},
                },
                "upgrade_old_only": {"_class": "citadel_item"},
            })
            target = Path(folder) / "out.vdata"
            data.migrate("abilities", current, old, target)
            migrated = keyvalues3.read(str(target)).value
            self.assertEqual(migrated["upgrade_generic"]["_class"], "citadel_item")
            self.assertEqual(migrated["upgrade_special"]["_class"], "upgrade_weapon_special")
            self.assertEqual(migrated["upgrade_special"]["m_mapAbilityProperties"]["ClassicValue"]["m_strValue"], "40")
            self.assertEqual(migrated["upgrade_old_only"]["_class"], "citadel_item")

    def test_ability_merge_keeps_current_presentation(self):
        with tempfile.TemporaryDirectory() as folder:
            current = self.write(folder, "current.vdata", {
                "citadel_ability_shieldedsentry": {
                    "_class": "citadel_ability_shieldedsentry",
                    "m_sParticle": "current_particle",
                    "m_strModel": "current_model",
                    "m_mapAbilityProperties": {"AbilityCooldown": {"m_strValue": "35"}},
                },
            })
            old = self.write(folder, "old.vdata", {
                "citadel_ability_shieldedsentry": {
                    "_class": "citadel_ability_shieldedsentry",
                    "m_sParticle": "old_particle",
                    "m_strModel": "old_model",
                    "m_strCurrentOnly": "drop",
                    "m_mapAbilityProperties": {"AbilityCooldown": {"m_strValue": "45"}},
                },
            })
            target = Path(folder) / "out.vdata"
            data.migrate("abilities", current, old, target)
            ability = keyvalues3.read(str(target)).value["citadel_ability_shieldedsentry"]
            self.assertEqual(ability["m_sParticle"], "current_particle")
            self.assertEqual(ability["m_strModel"], "current_model")
            self.assertNotIn("m_strCurrentOnly", ability)
            self.assertEqual(ability["m_mapAbilityProperties"]["AbilityCooldown"]["m_strValue"], "45")

    def test_old_only_ability_uses_slot_donor_class_and_presentation(self):
        with tempfile.TemporaryDirectory() as folder:
            current_folder = Path(folder) / "current"
            old_folder = Path(folder) / "old"
            current_folder.mkdir()
            old_folder.mkdir()
            current = self.write(current_folder, "abilities.vdata", {
                "citadel_ability_card_toss": {
                    "_class": "citadel_ability_card_toss",
                    "m_sParticle": "modern_card_particle",
                    "m_mapProjectileInfos": {"primary": {"m_strModel": "modern_card_model"}},
                    "m_mapAbilityProperties": {"Damage": {"m_strValue": "45"}},
                },
            })
            self.write(current_folder, "heroes.vdata", {
                "hero_wraith": {
                    "m_HeroID": 7,
                    "m_bDisabled": False,
                    "m_mapBoundAbilities": {"ESlot_Signature_1": "citadel_ability_card_toss"},
                },
            })
            old = self.write(old_folder, "abilities.vdata", {
                "citadel_ability_psychic_daggers": {
                    "_class": "citadel_ability_psychic_daggers",
                    "m_sParticle": "old_particle",
                    "m_mapAbilityProperties": {"DamagePerDagger": {"m_strValue": "40"}},
                },
            })
            self.write(old_folder, "heroes.vdata", {
                "hero_wraith": {
                    "m_HeroID": 7,
                    "m_bPlayerSelectable": True,
                    "m_bDisabled": False,
                    "m_mapBoundAbilities": {"ESlot_Signature_1": "citadel_ability_psychic_daggers"},
                },
            })
            target = Path(folder) / "out.vdata"
            result = data.migrate("abilities", current, old, target)
            ability = keyvalues3.read(str(target)).value["citadel_ability_psychic_daggers"]
            self.assertEqual(ability["_class"], "citadel_ability_card_toss")
            self.assertEqual(ability["m_sParticle"], "modern_card_particle")
            self.assertNotIn("old_particle", str(ability))
            self.assertEqual(ability["m_mapAbilityProperties"]["Damage"]["m_strValue"], "40")
            self.assertNotIn("DamagePerDagger", ability["m_mapAbilityProperties"])
            self.assertEqual(result["counts"]["ported"], 1)
            self.assertEqual(result["counts"]["class_fallback"], 1)
            self.assertEqual(result["counts"]["matches"]["citadel_ability_psychic_daggers"]["donor"], "citadel_ability_card_toss")
            self.assertEqual(result["counts"]["matches"]["citadel_ability_psychic_daggers"]["class"], "donor")

    def test_hero_merge_copies_old_ability_bindings_and_keeps_current_extras(self):
        with tempfile.TemporaryDirectory() as folder:
            current = self.write(folder, "current.vdata", {
                "hero_inferno": {
                    "m_HeroID": 1,
                    "m_bDisabled": False,
                    "m_mapBoundAbilities": {
                        "ESlot_Ability_ClimbRope": "citadel_ability_climb_rope",
                        "ESlot_Signature_1": "modern_ability",
                    },
                },
            })
            old = self.write(folder, "old.vdata", {
                "hero_inferno": {
                    "m_HeroID": 1,
                    "m_bPlayerSelectable": True,
                    "m_mapBoundAbilities": {
                        "ESlot_Signature_1": "old_ability",
                        "ESlot_Signature_2": "old_ability_two",
                    },
                },
            })
            target = Path(folder) / "out.vdata"
            result = data.migrate("heroes", current, old, target)
            bound = keyvalues3.read(str(target)).value["hero_inferno"]["m_mapBoundAbilities"]
            self.assertEqual(bound["ESlot_Signature_1"], "old_ability")
            self.assertEqual(bound["ESlot_Signature_2"], "old_ability_two")
            self.assertEqual(bound["ESlot_Ability_ClimbRope"], "citadel_ability_climb_rope")
            self.assertEqual(result["counts"]["bindings"], 2)
            self.assertEqual(result["counts"]["bindings_preserved"], 1)

    def test_shared_item_ports_legacy_targeting_and_behavior_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            current = self.write(folder, "current.vdata", {
                "upgrade_targeted_silence": {
                    "_class": "upgrade_silence_glyph",
                    "m_eAbilityActivation": "CITADEL_ABILITY_ACTIVATION_INSTANT_CAST",
                    "m_eAbilityTargetingLocation": "CITADEL_ABILITY_TARGETING_LOCATION_NONE",
                    "m_eAbilityTargetingShape": "CITADEL_ABILITY_TARGETING_SHAPE_SPHERE",
                    "m_nAbilityTargetTypes": "CITADEL_UNIT_TARGET_HERO_ENEMY",
                    "m_AbilityBehaviorsBits": "CITADEL_ABILITY_BEHAVIOR_PROJECTILE",
                    "m_strCastSound": "modern_sound",
                    "m_mapProjectileInfos": {
                        "primary": {
                            "_class": "citadel_projectile",
                            "m_nTargetTypes": "CITADEL_UNIT_TARGET_HERO_ENEMY",
                            "m_flSpeed": 2200,
                            "m_particle": "particles/upgrades/silence_wave_projectile.vpcf",
                            "m_nBehaviors": "PBF_StickToWorld",
                            "m_AutoProjectileModifier": {"_class": "modifier_cone_wave_projectile"},
                        },
                    },
                    "m_mapAbilityProperties": {
                        "AbilityCooldown": {"m_strValue": "42"},
                    },
                },
                "upgrade_rupture": {
                    "_class": "upgrade_tracking_projectile_apply_modifier",
                },
            })
            old = self.write(folder, "old.vdata", {
                "upgrade_targeted_silence": {
                    "_class": "upgrade_tracking_projectile_apply_modifier",
                    "m_eAbilityActivation": "CITADEL_ABILITY_ACTIVATION_PRESS",
                    "m_eAbilityTargetingLocation": "CITADEL_ABILITY_TARGETING_LOCATION_UNIT",
                    "m_eAbilityTargetingShape": "CITADEL_ABILITY_TARGETING_SHAPE_CONE",
                    "m_nAbilityTargetTypes": "CITADEL_UNIT_TARGET_HERO_ENEMY",
                    "m_nAbilityBehaviors": "CITADEL_ABILITY_BEHAVIOR_PROJECTILE",
                    "m_flTargetingConeAngle": 45,
                    "m_strCastSound": "old_sound",
                    "m_projectileInfo": {
                        "m_particle": "particles/upgrades/targeted_silence_projectile.vpcf",
                        "m_flSpeed": 2000,
                        "m_flUpSpeed": 0,
                        "m_bHideWarningParticle": 1,
                        "m_LoopingSound": "Mods.Weapon.TargetedSilence.Projectile.Lp",
                    },
                    "m_HUDPanel": {"m_vecButtonHints": [{"m_eButtonHintType": "EButtonHintType_TwoButtonCombination"}]},
                    "m_mapAbilityProperties": {
                        "AbilityCooldown": {"m_strValue": "35"},
                    },
                },
            })
            target = Path(folder) / "out.vdata"
            result = data.migrate("abilities", current, old, target)
            item = keyvalues3.read(str(target)).value["upgrade_targeted_silence"]
            self.assertEqual(item["_class"], "upgrade_tracking_projectile_apply_modifier")
            self.assertEqual(item["m_eAbilityActivation"], "CITADEL_ABILITY_ACTIVATION_PRESS")
            self.assertEqual(item["m_eAbilityTargetingLocation"], "CITADEL_ABILITY_TARGETING_LOCATION_UNIT")
            self.assertEqual(item["m_eAbilityTargetingShape"], "CITADEL_ABILITY_TARGETING_SHAPE_CONE")
            self.assertEqual(item["m_nAbilityTargetTypes"], "CITADEL_UNIT_TARGET_HERO_ENEMY")
            self.assertEqual(item["m_AbilityBehaviorsBits"], "CITADEL_ABILITY_BEHAVIOR_PROJECTILE")
            self.assertEqual(item["m_flTargetingConeAngle"], 45)
            self.assertEqual(item["m_strCastSound"], "modern_sound")
            self.assertNotIn("m_HUDPanel", item)
            self.assertNotIn("EButtonHintType_TwoButtonCombination", str(item))
            projectiles = item["m_mapProjectileInfos"]["primary"]
            self.assertEqual(projectiles["_class"], "citadel_tracked_projectile")
            self.assertEqual(projectiles["m_particle"], "particles/upgrades/targeted_silence_projectile.vpcf")
            self.assertEqual(projectiles["m_flSpeed"], 2000)
            self.assertNotIn("m_projectileInfo", item)
            self.assertNotIn("m_nBehaviors", projectiles)
            self.assertNotIn("m_AutoProjectileModifier", projectiles)
            self.assertEqual(result["counts"]["replaced"], 1)

    def test_shared_item_replaces_live_only_stats_with_classic_stats(self):
        with tempfile.TemporaryDirectory() as folder:
            current = self.write(folder, "current.vdata", {
                "upgrade_diviners_kevlar": {
                    "_class": "upgrade_diviners_kevlar",
                    "m_strCastSound": "modern_sound",
                    "m_mapAbilityProperties": {
                        "AbilityCooldown": {"m_strValue": "40.0"},
                        "UltimateCooldownReduction": {"m_strValue": "10"},
                        "BonusAbilityDurationPercent": {"m_strValue": "15"},
                        "BuffDuration": {"m_strValue": "20"},
                    },
                },
            })
            old = self.write(folder, "old.vdata", {
                "upgrade_diviners_kevlar": {
                    "_class": "upgrade_diviners_kevlar",
                    "m_strCastSound": "old_sound",
                    "m_mapAbilityProperties": {
                        "AbilityCooldown": {"m_strValue": "30"},
                        "AbilityLifestealPercentHero": {"m_strValue": "20"},
                        "BulletShieldOnCast": {"m_strValue": "700"},
                        "BuffDuration": {"m_strValue": "10"},
                    },
                },
            })
            target = Path(folder) / "out.vdata"
            data.migrate("abilities", current, old, target)
            item = keyvalues3.read(str(target)).value["upgrade_diviners_kevlar"]
            properties = item["m_mapAbilityProperties"]
            self.assertEqual(properties["AbilityCooldown"]["m_strValue"], "30")
            self.assertEqual(properties["AbilityLifestealPercentHero"]["m_strValue"], "20")
            self.assertEqual(properties["BuffDuration"]["m_strValue"], "10")
            self.assertNotIn("UltimateCooldownReduction", properties)
            self.assertNotIn("BonusAbilityDurationPercent", properties)
            self.assertEqual(item["m_strCastSound"], "modern_sound")

    def test_item_imbue_follows_current_schema(self):
        with tempfile.TemporaryDirectory() as folder:
            current = self.write(folder, "current.vdata", {
                "upgrade_no_imbue": {
                    "_class": "citadel_item",
                    "m_mapAbilityProperties": {"AbilityCooldown": {"m_strValue": "40"}},
                },
                "upgrade_keep_imbue": {
                    "_class": "citadel_item",
                    "m_TargetAbilityEffectsToApply": "CURRENT_IMBUE",
                    "m_mapAbilityProperties": {"AbilityCooldown": {"m_strValue": "40"}},
                },
            })
            old = self.write(folder, "old.vdata", {
                "upgrade_no_imbue": {
                    "_class": "citadel_item",
                    "m_TargetAbilityEffectsToApply": "OLD_IMBUE",
                    "m_mapAbilityProperties": {"AbilityCooldown": {"m_strValue": "30"}},
                },
                "upgrade_keep_imbue": {
                    "_class": "citadel_item",
                    "m_TargetAbilityEffectsToApply": "OLD_IMBUE",
                    "m_mapAbilityProperties": {"AbilityCooldown": {"m_strValue": "30"}},
                },
            })
            target = Path(folder) / "out.vdata"
            data.migrate("abilities", current, old, target)
            document = keyvalues3.read(str(target)).value
            self.assertNotIn("m_TargetAbilityEffectsToApply", document["upgrade_no_imbue"])
            self.assertEqual(document["upgrade_keep_imbue"]["m_TargetAbilityEffectsToApply"], "CURRENT_IMBUE")
            self.assertEqual(document["upgrade_no_imbue"]["m_mapAbilityProperties"]["AbilityCooldown"]["m_strValue"], "30")
