import os
import tempfile
import unittest
from pathlib import Path

from classic import data

try:
    import keyvalues3
except ImportError:
    keyvalues3 = None

ROOT = Path(__file__).resolve().parent.parent
OLD = Path(os.environ.get("DEADLOCK_CLASSIC_2024_ABILITIES", str(ROOT / "artifacts" / "reference" / "2024" / "scripts" / "abilities.vdata")))
CURRENT = Path(os.environ.get("DEADLOCK_CLASSIC_CURRENT_ABILITIES", str(ROOT / "artifacts" / "reference" / "current" / "scripts" / "abilities.vdata")))


def unwrap(value):
    value = data.plain(value)
    if isinstance(value, dict):
        return {key: unwrap(item) for key, item in value.items()}
    if isinstance(value, list):
        return [unwrap(item) for item in value]
    return value


def tokens(value):
    return {part.strip() for part in str(value or "").split("|") if part.strip()}


def bonus(value):
    value = data.plain(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return value


def upgrade_shape(entries):
    result = []
    for tier in data.plain(entries) or []:
        if not isinstance(tier, dict):
            continue
        result.append(
            [
                (entry.get("m_strPropertyName"), bonus(entry.get("m_strBonus")))
                for entry in data.plain(tier.get("m_vecPropertyUpgrades")) or []
                if isinstance(entry, dict)
            ]
        )
    return result


@unittest.skipUnless(
    keyvalues3 is not None and OLD.is_file() and CURRENT.is_file(),
    "2024 and current ability references unavailable",
)
class ReferenceShapeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        out = Path(cls.folder.name) / "abilities.vdata"
        data.migrate("abilities", CURRENT, OLD, out)
        cls.doc = keyvalues3.read(str(out)).value
        cls.old = keyvalues3.read(str(OLD)).value

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_haze_migrated_record_uses_reference_duration_and_targeting(self):
        haze = self.doc["ability_bullet_flurry"]
        old = self.old["ability_bullet_flurry"]
        current = keyvalues3.read(str(CURRENT)).value["ability_bullet_flurry"]
        properties = data.plain(haze["m_mapAbilityProperties"])
        old_properties = data.plain(old["m_mapAbilityProperties"])
        self.assertEqual(data.plain(properties["AbilityDuration"]["m_strValue"]), "3.0")
        self.assertEqual(
            data.plain(properties["AbilityDuration"]["m_strValue"]),
            data.plain(old_properties["AbilityChannelTime"]["m_strValue"]),
        )
        self.assertEqual(data.plain(properties["AbilityChannelTime"]["m_strValue"]), "3.0")
        self.assertEqual(tokens(haze["m_AbilityBehaviorsBits"]), tokens(current["m_AbilityBehaviorsBits"]))
        self.assertNotIn("CITADEL_ABILITY_BEHAVIOR_CHANNELLED", str(haze["m_AbilityBehaviorsBits"]))
        self.assertEqual(haze["m_eAbilityTargetingLocation"], old["m_eAbilityTargetingLocation"])
        self.assertEqual(haze["m_eAbilityTargetingLocation"], "CITADEL_ABILITY_TARGETING_LOCATION_SELF")
        self.assertNotIn("m_flTargetingConeAngle", haze)
        for key in ("m_nAbilityTargetTypes", "m_nAbilityTargetFlags"):
            if key in old:
                self.assertEqual(haze.get(key), old.get(key))
        self.assertEqual(upgrade_shape(haze["m_vecAbilityUpgrades"]), upgrade_shape(old["m_vecAbilityUpgrades"]))

    def test_silence_migrated_record_uses_2024_tracked_projectile(self):
        silence = self.doc["upgrade_targeted_silence"]
        old = self.old["upgrade_targeted_silence"]
        self.assertNotIn("m_projectileInfo", silence)
        primary_raw = data.plain(silence["m_mapProjectileInfos"])["primary"]
        primary = data.plain(primary_raw)
        old_projectile = data.plain(old["m_projectileInfo"])
        self.assertEqual(silence["_class"], old["_class"])
        self.assertEqual(primary["_class"], "citadel_tracked_projectile")
        self.assertIn("subclass", str(primary_raw.flags))
        self.assertEqual(data.plain(primary["m_particle"]), data.plain(old_projectile["m_particle"]))
        self.assertEqual(str(primary["m_particle"].flags), str(old_projectile["m_particle"].flags))
        self.assertIn("resource_name", str(primary["m_particle"].flags))
        for key in ("m_flSpeed", "m_flUpSpeed", "m_flGravityScale", "m_bHideWarningParticle"):
            if key in old_projectile:
                self.assertEqual(data.plain(primary[key]), data.plain(old_projectile[key]))
        self.assertEqual(silence["m_eAbilityTargetingLocation"], old["m_eAbilityTargetingLocation"])
        self.assertEqual(silence["m_flTargetingConeAngle"], old["m_flTargetingConeAngle"])
        if "m_nAbilityBehaviors" in old and "m_AbilityBehaviorsBits" in silence:
            self.assertEqual(tokens(silence["m_AbilityBehaviorsBits"]), tokens(old["m_nAbilityBehaviors"]))
        properties = data.plain(silence["m_mapAbilityProperties"])
        old_properties = data.plain(old["m_mapAbilityProperties"])
        for key, entry in old_properties.items():
            self.assertIn(key, properties)
            self.assertEqual(data.plain(properties[key]["m_strValue"]), data.plain(entry["m_strValue"]))

    def test_current_absent_imbue_is_removed(self):
        for key in ("upgrade_cooldown_reduction", "upgrade_imbued_duration_extender", "upgrade_tech_range"):
            self.assertNotIn("m_TargetAbilityEffectsToApply", self.doc[key])
        self.assertEqual(
            self.doc["upgrade_magic_reach"]["m_TargetAbilityEffectsToApply"],
            "CITADEL_TARGET_ABILITY_BEHAVIOR_IMBUE_MODIFIER_VALUE",
        )

    def test_all_2024_item_tiers_survive_migration(self):
        for key, item in self.old.items():
            if not key.startswith("upgrade_") or not isinstance(item, dict):
                continue
            migrated = self.doc.get(key)
            if not isinstance(migrated, dict):
                continue
            self.assertEqual(migrated.get("m_iItemTier"), item.get("m_iItemTier"), key)
            if "m_vecAbilityUpgrades" in item and "m_vecAbilityUpgrades" in migrated:
                self.assertEqual(
                    upgrade_shape(migrated["m_vecAbilityUpgrades"]),
                    upgrade_shape(item["m_vecAbilityUpgrades"]),
                    key,
                )
