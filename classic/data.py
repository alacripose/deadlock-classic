import copy
import re
from pathlib import Path

from .errors import Refusal

NUMBER = re.compile(r"^-?(?:\d+(?:\.\d*)?|\.\d+)$")
HERO_SECTIONS = ("m_mapStartingStats", "m_mapStandardLevelUpUpgrades")
LEVEL_FIELDS = ("m_unRequiredGold",)
ABILITY_FIELDS = ("m_strValue", "m_strDisableValue")
ITEM_FIELDS = ("m_iItemCost",)
ITEM_CURRENT_FIELDS = (
    "m_TargetAbilityEffectsToApply",
)
ITEM_PRESENTATION_FIELDS = (
    "m_sParticle",
    "m_PreviewPathParticle",
    "m_strAbilityImage",
    "m_strShopIconLarge",
    "m_previewParticle",
    "m_strCastSound",
    "m_strHitConfirmationSound",
    "m_strHitConfirmSound",
    "m_strChannelLoopSound",
    "m_strCastDelaySound",
    "m_strSelectedLoopSound",
    "m_strSelectedSound",
    "m_strDamageTakenSound",
    "m_strAbilityOffCooldownSound",
    "m_strAbilityChargeReadySound",
    "m_skillshotMissParticle",
    "m_mapCastEventParticles",
    "m_cameraSequenceCastStart",
    "m_cameraSequenceCastComplete",
    "m_HUDPanel",
)
BEHAVIOR_FIELDS = (
    ("m_eAbilityType", "m_eAbilityType"),
    ("m_eAbilityActivation", "m_eAbilityActivation"),
    ("m_eAbilityTargetingLocation", "m_eAbilityTargetingLocation"),
    ("m_eAbilityTargetingShape", "m_eAbilityTargetingShape"),
    ("m_nAbilityBehaviors", "m_AbilityBehaviorsBits"),
    ("m_AbilityBehaviorsBits", "m_AbilityBehaviorsBits"),
    ("m_nAbilityTargetTypes", "m_nAbilityTargetTypes"),
    ("m_flTargetingConeAngle", "m_flTargetingConeAngle"),
    ("m_AbilityToTrigger", "m_AbilityToTrigger"),
    ("m_bitsPostCastEnabledStateMask", "m_bitsPostCastEnabledStateMask"),
    ("m_bitsChannelEnabledStateMask", "m_bitsChannelEnabledStateMask"),
    ("m_bitsPreCastEnabledStateMask", "m_bitsPreCastEnabledStateMask"),
    ("m_bSnapToZeroSpeedOnEnd", "m_bSnapToZeroSpeedOnEnd"),
    ("m_bUseCurveToDefineSpeed", "m_bUseCurveToDefineSpeed"),
    ("m_MovementSpeedCurve", "m_MovementSpeedCurve"),
    ("m_flDashSpeed", "m_flDashSpeed"),
    ("m_flDashCastTriggerRadius", "m_flDashCastTriggerRadius"),
    ("m_strCastAnimGraphParam", "m_strCastAnimGraphParam"),
    ("m_strCastAnimSequenceName", "m_strCastAnimSequenceName"),
    ("m_strSelectionNameOverride", "m_strSelectionNameOverride"),
)
HERO_STATE_ENABLED = "EHeroDevState_Release"
HERO_STATE_DISABLED = "EHeroDevState_InDevelopment"
LIVE_ONLY_ABILITIES = (
    "citadel_ability_zip_line",
    "citadel_ability_trooper_zip_line",
    "citadel_ability_zipline_boost",
)
NPC_PREFIXES = (
    "npc_",
    "citadel_weapon_",
    "ability_melee_",
    "citadel_ability_melee_",
    "citadel_weapon_bosstier",
    "citadel_weapon_base_defense",
    "citadel_ability_tier2boss",
    "citadel_ability_tier3boss",
    "ability_medic_trooper",
    "super_neutral_",
    "trooper_",
)
PRESENTATION_TOKENS = (
    "particle",
    "model",
    "sound",
    "anim",
    "camera",
    "sequence",
    "effect",
    "material",
    "texture",
    "icon",
    "visual",
    "preview",
    "skin",
    "deploy",
    "projectileinfo",
    "explode",
    "trail",
    "beam",
    "decal",
    "glow",
    "light",
    "mesh",
    "attachment",
    "muzzle",
    "hud",
)


def reader():
    try:
        import keyvalues3
    except ImportError:
        raise Refusal("kv3-reader-absent", "keyvalues3 is required for data migration") from None
    return keyvalues3


def load(path):
    path = Path(path)
    if not path.is_file():
        raise Refusal("vdata-absent", "VData source is missing", path=str(path))
    return reader().read(str(path))


def save(document, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    module = reader()
    encoding = document.original_encoding or module.ENCODING_TEXT
    module.write(document, str(path), encoding=encoding, format=document.format)
    return path


def numeric(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def numeric_text(value):
    return isinstance(value, str) and bool(NUMBER.fullmatch(value.strip()))


def port_value(target, value):
    if numeric(value):
        if numeric(target):
            return value
        if isinstance(target, str):
            return str(value)
        return None
    if numeric_text(value):
        if isinstance(target, str):
            return value
        if numeric(target):
            number = float(value)
            if isinstance(target, int) and number.is_integer():
                return int(number)
            return number
    return None


def copy_numbers(target, source):
    copied = 0
    if not isinstance(target, dict) or not isinstance(source, dict):
        return copied
    for key, value in source.items():
        if key in target and numeric(value) and numeric(target[key]):
            target[key] = value
            copied += 1
    return copied


def hero_ids(root):
    found = {}
    if not isinstance(root, dict):
        return found
    for key, entry in root.items():
        if key.startswith("_") or key == "generic_data_type":
            continue
        if not isinstance(entry, dict):
            continue
        hero_id = entry.get("m_HeroID")
        if numeric(hero_id):
            found[int(hero_id)] = key
    return found


def normalize_gold(levels):
    changed = 0
    previous = None
    for level in sorted(levels, key=lambda key: int(key) if str(key).isdigit() else 0):
        info = levels.get(level)
        if not isinstance(info, dict) or not numeric(info.get("m_unRequiredGold")):
            continue
        value = info["m_unRequiredGold"]
        if previous is not None and value <= previous:
            value = previous + 1
            info["m_unRequiredGold"] = value
            changed += 1
        previous = value
    return changed


def apply_roster(current, old):
    old_heroes = hero_ids(old)
    disabled = 0
    enabled = 0
    for hero_id, key in hero_ids(current).items():
        target = current.get(key)
        if hero_id == 0 or not isinstance(target, dict):
            continue
        source = old.get(old_heroes.get(hero_id, ""), {})
        if hero_id not in old_heroes:
            target["m_bDisabled"] = True
        elif isinstance(source.get("m_bDisabled"), bool):
            target["m_bDisabled"] = source["m_bDisabled"]
        else:
            target["m_bDisabled"] = source.get("m_bPlayerSelectable") is not True
        if target.get("m_bDisabled") is True:
            target["m_eHeroDevelopmentState"] = HERO_STATE_DISABLED
            disabled += 1
        else:
            target["m_eHeroDevelopmentState"] = HERO_STATE_ENABLED
            enabled += 1
    return disabled, enabled


def merge_heroes(current, old):
    current_ids = hero_ids(current)
    old_ids = hero_ids(old)
    counts = {"heroes": 0, "stats": 0, "levels": 0, "gold_clamped": 0, "bindings": 0, "bindings_preserved": 0}
    for hero_id in sorted(set(current_ids) & set(old_ids)):
        target = current[current_ids[hero_id]]
        source = old[old_ids[hero_id]]
        if not isinstance(target, dict) or not isinstance(source, dict):
            continue
        counts["heroes"] += 1
        for section in HERO_SECTIONS:
            counts["stats"] += copy_numbers(target.get(section), source.get(section))
        target_levels = target.get("m_mapLevelInfo")
        source_levels = source.get("m_mapLevelInfo")
        if isinstance(target_levels, dict) and isinstance(source_levels, dict):
            for level, source_info in source_levels.items():
                target_info = target_levels.get(level)
                if not isinstance(target_info, dict) or not isinstance(source_info, dict):
                    continue
                for field in LEVEL_FIELDS:
                    value = source_info.get(field)
                    if field in target_info and numeric(value) and numeric(target_info[field]):
                        target_info[field] = value
                        counts["levels"] += 1
                counts["levels"] += copy_numbers(
                    target_info.get("m_mapBonusCurrencies"),
                    source_info.get("m_mapBonusCurrencies"),
                )
            counts["gold_clamped"] += normalize_gold(target_levels)
        if source.get("m_bDisabled") is not True:
            target_bindings = target.get("m_mapBoundAbilities")
            source_bindings = source.get("m_mapBoundAbilities")
            if isinstance(source_bindings, dict):
                if not isinstance(target_bindings, dict):
                    target["m_mapBoundAbilities"] = copy.deepcopy(source_bindings)
                    counts["bindings"] += len(source_bindings)
                else:
                    for slot, ability in source_bindings.items():
                        if not isinstance(slot, str) or not isinstance(ability, str):
                            continue
                        if target_bindings.get(slot) != ability:
                            target_bindings[slot] = ability
                            counts["bindings"] += 1
                    counts["bindings_preserved"] += sum(1 for slot in target_bindings if slot not in source_bindings)
    counts["disabled_heroes"], counts["enabled_heroes"] = apply_roster(current, old)
    return counts


def merge_upgrade_list(target, source):
    copied = 0
    if not isinstance(target, list) or not isinstance(source, list):
        return copied
    for index, target_tier in enumerate(target):
        if index >= len(source) or not isinstance(target_tier, dict) or not isinstance(source[index], dict):
            continue
        target_props = target_tier.get("m_vecPropertyUpgrades")
        source_props = source[index].get("m_vecPropertyUpgrades")
        if not isinstance(target_props, list) or not isinstance(source_props, list):
            continue
        source_by_name = {
            entry.get("m_strPropertyName"): entry
            for entry in source_props
            if isinstance(entry, dict) and isinstance(entry.get("m_strPropertyName"), str)
        }
        for target_prop in target_props:
            if not isinstance(target_prop, dict):
                continue
            source_prop = source_by_name.get(target_prop.get("m_strPropertyName"))
            if not isinstance(source_prop, dict):
                continue
            if "m_strBonus" not in target_prop:
                continue
            bonus = port_value(target_prop["m_strBonus"], source_prop.get("m_strBonus"))
            if bonus is not None:
                target_prop["m_strBonus"] = bonus
                copied += 1
    return copied


def dependency_keys(old, keys):
    found = set()
    pending = list(keys)
    while pending:
        key = pending.pop()
        if key in found or key not in old or not isinstance(old[key], dict):
            continue
        found.add(key)
        for field in ("_base", "_multibase"):
            value = old[key].get(field)
            if isinstance(value, str):
                pending.append(value)
            elif isinstance(value, list):
                pending.extend(item for item in value if isinstance(item, str))
    return found


def value_number(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        match = re.search(r"-?\d+(?:\.\d+)?", value)
        if match:
            return float(match.group(0))
    return None


def positive(value):
    found = value_number(value)
    return found is not None and found > 0


def presentation_key(key):
    lowered = key.lower()
    return any(token in lowered for token in PRESENTATION_TOKENS)


def property_alias(key, properties):
    if key in properties:
        return key
    aliases = {
        "DamagePerDagger": "Damage",
        "DamagePerProjectile": "Damage",
        "ProjectileDamage": "Damage",
        "ShootInterval": "CooldownBetweenCards",
    }
    candidate = aliases.get(key)
    if candidate in properties:
        return candidate
    for suffix in ("PerDagger", "PerProjectile"):
        if key.endswith(suffix):
            candidate = key[: -len(suffix)]
            if candidate in properties:
                return candidate
    return None


def ability_properties(ability):
    if not isinstance(ability, dict):
        return {}
    value = ability.get("m_mapAbilityProperties")
    return value if isinstance(value, dict) else {}


def property_map(old_properties, current_properties):
    mapping = {key: key for key in old_properties if key in current_properties}
    old_duration = old_properties.get("AbilityDuration")
    old_channel = old_properties.get("AbilityChannelTime")
    current_duration = current_properties.get("AbilityDuration")
    current_channel = current_properties.get("AbilityChannelTime")
    old_duration_positive = isinstance(old_duration, dict) and positive(old_duration.get("m_strValue"))
    old_channel_positive = isinstance(old_channel, dict) and positive(old_channel.get("m_strValue"))
    current_duration_positive = isinstance(current_duration, dict) and positive(current_duration.get("m_strValue"))
    current_channel_positive = isinstance(current_channel, dict) and positive(current_channel.get("m_strValue"))
    if (
        old_channel_positive
        and not old_duration_positive
        and current_duration_positive
        and not current_channel_positive
    ):
        mapping.pop("AbilityDuration", None)
        mapping.pop("AbilityChannelTime", None)
        mapping["AbilityChannelTime"] = "AbilityDuration"
    elif (
        old_duration_positive
        and not old_channel_positive
        and current_channel_positive
        and not current_duration_positive
    ):
        mapping.pop("AbilityDuration", None)
        mapping.pop("AbilityChannelTime", None)
        mapping["AbilityDuration"] = "AbilityChannelTime"
    return mapping


def ability_signature(ability):
    return {
        "properties": set(ability_properties(ability)),
        "upgrades": {
            entry.get("m_strPropertyName")
            for tier in ability.get("m_vecAbilityUpgrades", [])
            if isinstance(tier, dict)
            for entry in tier.get("m_vecPropertyUpgrades", [])
            if isinstance(entry, dict) and isinstance(entry.get("m_strPropertyName"), str)
        },
        "class": ability.get("_class"),
    }


def match_score(old_ability, current_ability):
    old = ability_signature(old_ability)
    current = ability_signature(current_ability)
    property_score = len(old["properties"] & current["properties"]) / max(len(old["properties"]), 1)
    upgrade_score = len(old["upgrades"] & current["upgrades"]) / max(len(old["upgrades"]), 1)
    class_score = 1.0 if old["class"] and old["class"] == current["class"] else 0.0
    tier_score = 0.0
    old_tiers = old_ability.get("m_vecAbilityUpgrades")
    current_tiers = current_ability.get("m_vecAbilityUpgrades")
    if isinstance(old_tiers, list) and isinstance(current_tiers, list) and old_tiers:
        tier_score = min(len(old_tiers), len(current_tiers)) / max(len(old_tiers), 1)
    return round(property_score * 0.55 + upgrade_score * 0.25 + class_score * 0.15 + tier_score * 0.05, 4)


def donors(old_heroes, current_heroes, old_abilities, current_abilities):
    current_by_class = {}
    for key, ability in current_abilities.items():
        if isinstance(ability, dict) and isinstance(ability.get("_class"), str):
            current_by_class.setdefault(ability["_class"], key)
    current_by_id = hero_ids(current_heroes)
    found = {}
    for old_id, old_key in hero_ids(old_heroes).items():
        old_hero = old_heroes.get(old_key)
        current_key = current_by_id.get(old_id)
        current_hero = current_heroes.get(current_key) if current_key else None
        if old_id == 0 or not isinstance(old_hero, dict) or old_hero.get("m_bDisabled") is True:
            continue
        old_bound = old_hero.get("m_mapBoundAbilities")
        current_bound = current_hero.get("m_mapBoundAbilities") if isinstance(current_hero, dict) else None
        if not isinstance(old_bound, dict):
            continue
        for slot, ability_key in old_bound.items():
            if not isinstance(ability_key, str) or ability_key in current_abilities:
                continue
            old_ability = old_abilities.get(ability_key)
            if not isinstance(old_ability, dict):
                continue
            donor_key = None
            reason = "none"
            old_class = old_ability.get("_class")
            if isinstance(old_class, str) and old_class in current_by_class:
                donor_key = current_by_class[old_class]
                reason = "class"
            elif isinstance(current_bound, dict):
                candidate = current_bound.get(slot)
                if isinstance(candidate, str) and candidate in current_abilities:
                    donor_key = candidate
                    reason = "slot"
            if donor_key is None:
                best = None
                best_score = -1.0
                for candidate, candidate_ability in current_abilities.items():
                    if not isinstance(candidate_ability, dict):
                        continue
                    score = match_score(old_ability, candidate_ability)
                    if score > best_score:
                        best = candidate
                        best_score = score
                donor_key = best
                reason = "signature"
            if donor_key is None:
                continue
            found[ability_key] = {
                "donor": donor_key,
                "reason": reason,
                "score": match_score(old_ability, current_abilities.get(donor_key, {})),
                "slot": slot,
                "hero": old_key,
            }
    return found


def merge_property(target, source):
    if isinstance(target, dict):
        result = copy.deepcopy(target)
        for key in ("m_strValue", "m_strDisableValue"):
            if key in source:
                result[key] = copy.deepcopy(source[key])
        return result
    result = copy.deepcopy(source)
    for key in list(result):
        if key.startswith("m_e"):
            result.pop(key, None)
    return result


def merge_property_maps(target, source, mapping=None):
    if not isinstance(source, dict):
        return copy.deepcopy(source)
    current = target if isinstance(target, dict) else {}
    aliases = mapping or {}
    result = {}
    for key, property_value in source.items():
        if not isinstance(property_value, dict):
            continue
        target_key = aliases.get(key, key)
        result[key] = merge_property(current.get(key) or current.get(target_key), property_value)
    return result


def merge_ability_fields(target, source):
    result = copy.deepcopy(target)
    old_properties = ability_properties(source)
    current_properties = result.get("m_mapAbilityProperties")
    if not isinstance(current_properties, dict):
        current_properties = {}
    mapping = property_map(old_properties, current_properties)
    result["m_mapAbilityProperties"] = merge_property_maps(current_properties, old_properties, mapping)
    current_properties = result["m_mapAbilityProperties"]
    is_haze_ult = source.get("_class") == "ability_bullet_flurry"
    if is_haze_ult:
        old_channel = old_properties.get("AbilityChannelTime")
        target_channel = current_properties.get("AbilityChannelTime")
        target_duration = current_properties.get("AbilityDuration")
        value = old_channel.get("m_strValue") if isinstance(old_channel, dict) else None
        if positive(value) and isinstance(target_duration, dict):
            target_duration["m_strValue"] = copy.deepcopy(value)
        if positive(value) and isinstance(target_channel, dict):
            target_channel["m_strValue"] = copy.deepcopy(value)
        for key in ("m_eAbilityTargetingLocation", "m_nAbilityTargetTypes", "m_nAbilityTargetFlags"):
            if key in source:
                result[key] = copy.deepcopy(source[key])
        if "m_flTargetingConeAngle" not in source:
            result.pop("m_flTargetingConeAngle", None)
    old_upgrades = source.get("m_vecAbilityUpgrades")
    if isinstance(old_upgrades, list) and old_upgrades:
        result["m_vecAbilityUpgrades"] = copy.deepcopy(old_upgrades)
    old_sections = source.get("m_vecTooltipSectionInfo")
    if isinstance(old_sections, list):
        result["m_vecTooltipSectionInfo"] = copy.deepcopy(old_sections)
    old_details = source.get("m_AbilityTooltipDetails")
    if isinstance(old_details, dict):
        result["m_AbilityTooltipDetails"] = copy.deepcopy(old_details)
    port_behavior_fields(result, source)
    if is_haze_ult:
        current_behaviors = target.get("m_AbilityBehaviorsBits")
        if isinstance(current_behaviors, str):
            result["m_AbilityBehaviorsBits"] = copy.deepcopy(current_behaviors)
    return result


PROJECTILE_CLASSES = {
    "upgrade_tracking_projectile_apply_modifier": "citadel_tracked_projectile",
}
PROJECTILE_FIELDS = (
    "m_particle",
    "m_flSpeed",
    "m_flUpSpeed",
    "m_flGravityScale",
    "m_LoopingSound",
    "m_HitTargetSound",
    "m_bHideWarningParticle",
)


def plain(value):
    while hasattr(value, "value") and hasattr(value, "flags"):
        value = value.value
    return value


def merge_projectiles(result, target):
    legacy = plain(result.get("m_projectileInfo"))
    current_raw = target.get("m_mapProjectileInfos")
    current = plain(current_raw)
    if not isinstance(legacy, dict) or not isinstance(current, dict):
        return 0
    primary_raw = current.get("primary")
    primary = plain(primary_raw)
    if not isinstance(primary, dict):
        return 0
    merged_raw = copy.deepcopy(primary_raw)
    merged = plain(merged_raw)
    for key in PROJECTILE_FIELDS:
        if key in legacy:
            merged[key] = copy.deepcopy(legacy[key])
    projectile_class = PROJECTILE_CLASSES.get(result.get("_class"))
    if projectile_class:
        merged["_class"] = projectile_class
    merged.pop("m_nBehaviors", None)
    merged.pop("m_AutoProjectileModifier", None)
    mapping = copy.deepcopy(current_raw)
    plain(mapping)["primary"] = merged_raw
    result["m_mapProjectileInfos"] = mapping
    result.pop("m_projectileInfo", None)
    return 1


def merge_item_fields(target, source, known_classes=None):
    result = copy.deepcopy(source)
    known_classes = known_classes or set()
    current_properties = target.get("m_mapAbilityProperties")
    old_properties = result.get("m_mapAbilityProperties")
    if isinstance(old_properties, dict):
        result["m_mapAbilityProperties"] = merge_property_maps(
            current_properties if isinstance(current_properties, dict) else {}, old_properties
        )
    for key in ITEM_CURRENT_FIELDS:
        if key in target:
            result[key] = copy.deepcopy(target[key])
        else:
            result.pop(key, None)
    for key in ITEM_PRESENTATION_FIELDS:
        if key in target:
            result[key] = copy.deepcopy(target[key])
        else:
            result.pop(key, None)
    current_class = target.get("_class")
    old_class = source.get("_class")
    if isinstance(old_class, str) and old_class in PROJECTILE_CLASSES:
        result["_class"] = old_class
    elif isinstance(current_class, str):
        result["_class"] = current_class
    elif isinstance(old_class, str) and old_class in known_classes:
        result["_class"] = old_class
    if "m_nAbilityBehaviors" in source and "m_AbilityBehaviorsBits" in target:
        result["m_AbilityBehaviorsBits"] = copy.deepcopy(source["m_nAbilityBehaviors"])
    merge_projectiles(result, target)
    return result


def port_behavior_fields(target, source):
    if not isinstance(target, dict) or not isinstance(source, dict):
        return 0
    copied = 0
    for old_field, current_field in BEHAVIOR_FIELDS:
        if old_field not in source:
            if old_field == "m_flTargetingConeAngle" and old_field in target:
                target.pop(old_field, None)
            continue
        value = copy.deepcopy(source[old_field])
        if current_field not in target and current_field != "m_flTargetingConeAngle":
            continue
        target[current_field] = value
        copied += 1
    old_projectile = source.get("m_projectileInfo")
    current_projectiles = target.get("m_mapProjectileInfos")
    if isinstance(old_projectile, dict) and isinstance(current_projectiles, dict) and "primary" in current_projectiles:
        copied_projectile = copy.deepcopy(old_projectile)
        current_projectiles["primary"] = copied_projectile
        copied += 1
    old_projectiles = source.get("m_mapProjectileInfos")
    if isinstance(old_projectiles, dict) and isinstance(current_projectiles, dict):
        target["m_mapProjectileInfos"] = copy.deepcopy(old_projectiles)
        copied += 1
    return copied


def port_old_ability(source, donor, class_fallback=False):
    if class_fallback and isinstance(donor, dict):
        result = copy.deepcopy(donor)
        result["_class"] = donor.get("_class")
        target_properties = result.get("m_mapAbilityProperties")
        if not isinstance(target_properties, dict):
            target_properties = {}
            result["m_mapAbilityProperties"] = target_properties
        for source_key, source_property in ability_properties(source).items():
            if not isinstance(source_property, dict):
                continue
            target_key = property_alias(source_key, target_properties)
            if not isinstance(target_key, str):
                continue
            target_property = target_properties.get(target_key)
            if not isinstance(target_property, dict):
                continue
            value = source_property.get("m_strValue")
            if value is None or not positive(value):
                continue
            target_property["m_strValue"] = copy.deepcopy(value)
            if "m_strDisableValue" in source_property and "m_strDisableValue" in target_property:
                target_property["m_strDisableValue"] = copy.deepcopy(source_property["m_strDisableValue"])
        return result
    result = copy.deepcopy(source)
    for key in list(result):
        if presentation_key(key):
            result.pop(key, None)
    if isinstance(result.get("m_mapAbilityProperties"), dict):
        donor_properties = donor.get("m_mapAbilityProperties") if isinstance(donor, dict) else {}
        result["m_mapAbilityProperties"] = merge_property_maps(
            donor_properties if isinstance(donor_properties, dict) else {},
            result["m_mapAbilityProperties"],
        )
    if not isinstance(donor, dict):
        return result
    for key, value in donor.items():
        if presentation_key(key):
            result[key] = copy.deepcopy(value)
    return result


def compatible(source, target):
    if isinstance(source, dict) and isinstance(target, dict):
        return all(compatible(value, target[key]) for key, value in source.items() if key in target)
    if isinstance(source, list) and isinstance(target, list):
        return all(compatible(value, other) for value, other in zip(source, target))
    if numeric(target) and isinstance(source, str) and not numeric_text(source):
        return False
    return True


def token_values(root, found=None):
    if found is None:
        found = set()
    if hasattr(root, "value") and hasattr(root, "flags"):
        root = root.value
    if isinstance(root, dict):
        for value in root.values():
            token_values(value, found)
    elif isinstance(root, list):
        for value in root:
            token_values(value, found)
    elif isinstance(root, str):
        for part in root.split("|"):
            part = part.strip()
            if re.fullmatch(r"[A-Z][A-Z0-9_]+", part):
                found.add(part)
    return found


def enum_values(root):
    if hasattr(root, "value") and hasattr(root, "flags"):
        root = root.value
    found = {}
    if isinstance(root, dict):
        for key, value in root.items():
            if key.startswith("m_e") and isinstance(value, str):
                found.setdefault(key, set()).add(value)
            nested = enum_values(value)
            for name, values in nested.items():
                found.setdefault(name, set()).update(values)
    elif isinstance(root, list):
        for value in root:
            nested = enum_values(value)
            for name, values in nested.items():
                found.setdefault(name, set()).update(values)
    return found


def sanitize_enums(source, target, known, current_known=None, current_tokens=None):
    if hasattr(source, "value") and hasattr(source, "flags"):
        inner_target = target.value if hasattr(target, "value") and hasattr(target, "flags") else target
        inner = sanitize_enums(source.value, inner_target, known, current_known, current_tokens)
        return type(source)(inner, source.flags)
    if isinstance(source, dict):
        result = {}
        for key, value in source.items():
            other = target.get(key) if isinstance(target, dict) else None
            if key == "m_mapAbilityProperties" and isinstance(value, dict):
                result[key] = merge_property_maps(other if isinstance(other, dict) else {}, value)
                continue
            if current_tokens is not None and isinstance(value, str) and key in (
                "m_AbilityBehaviorsBits",
                "m_nAbilityTargetTypes",
                "m_nAbilityTargetFlags",
                "m_bitsPostCastEnabledStateMask",
                "m_bitsChannelEnabledStateMask",
                "m_bitsPreCastEnabledStateMask",
                "m_bitsInterruptingStates",
            ):
                parts = [part.strip() for part in value.split("|") if part.strip()]
                if parts:
                    filtered = [part for part in parts if part in current_tokens]
                    result[key] = " | ".join(filtered)
                    continue
            if key == "m_vecAlwaysShowInStatModifierUI" and isinstance(value, list):
                allowed = current_known.get(key, set()) if isinstance(current_known, dict) else known.get(key, set())
                target_list = other if isinstance(other, list) else []
                items = []
                for index, item in enumerate(value):
                    if isinstance(item, str) and item.startswith("MODIFIER_VALUE_"):
                        if item in allowed:
                            items.append(item)
                        elif index < len(target_list) and target_list[index] in allowed:
                            items.append(target_list[index])
                        continue
                    items.append(sanitize_enums(item, target_list[index] if index < len(target_list) else None, known, current_known, current_tokens))
                result[key] = items
                continue
            if key == "m_subclassScaleFunction" and not isinstance(value, (dict, list)):
                if isinstance(other, (dict, list)):
                    result[key] = copy.deepcopy(other)
                continue
            if isinstance(target, dict) and key in target:
                if key == "m_subclassScaleFunction" and isinstance(value, str) and isinstance(other, (dict, list)):
                    result[key] = copy.deepcopy(other)
                    continue
                if key == "m_eAbilityTargetingLocation" and value == "CITADEL_ABILITY_TARGETING_LOCATION_SELF":
                    result[key] = value
                    continue
                if key.startswith("m_e") and isinstance(value, str) and key in known and value not in known[key]:
                    result[key] = copy.deepcopy(other)
                    continue
                if numeric(other) and isinstance(value, str) and numeric_text(value):
                    number = float(value)
                    result[key] = int(number) if isinstance(other, int) and number.is_integer() else number
                    continue
            elif key == "m_subclassScaleFunction" and isinstance(value, str):
                continue
            elif key.startswith("m_e") and isinstance(value, str) and key in known and value not in known[key]:
                continue
            result[key] = sanitize_enums(value, other, known, current_known, current_tokens)
        return result
    if isinstance(source, list):
        target = target if isinstance(target, list) else []
        return [sanitize_enums(value, target[index] if index < len(target) else None, known, current_known, current_tokens) for index, value in enumerate(source)]
    return source


def disabled_value(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1")
    if numeric(value):
        return value != 0
    return False


def disable_unavailable_items(current, old):
    counts = {"items_disabled": 0, "items_new_disabled": 0, "items_old_disabled": 0}
    for key, target in current.items():
        if not key.startswith("upgrade_") or not isinstance(target, dict):
            continue
        source = old.get(key)
        unavailable = not isinstance(source, dict)
        disabled = unavailable or disabled_value(source.get("m_bDisabled")) or disabled_value(source.get("m_bInDevelopment"))
        if not disabled:
            continue
        target["m_bDisabled"] = True
        target["m_eItemSlotType"] = "EItemSlotType_Invalid"
        if unavailable or "m_iItemTier" not in target:
            target["m_iItemTier"] = "EModTier_Invalid"
        target["m_bStartTrained"] = False
        counts["items_disabled"] += 1
        if unavailable:
            counts["items_new_disabled"] += 1
        else:
            counts["items_old_disabled"] += 1
    return counts


def ability_definition(key, value):
    if not isinstance(value, dict):
        return False
    ability_class = value.get("_class")
    if isinstance(ability_class, str) and (ability_class.startswith("ability_") or ability_class.startswith("citadel_ability_")):
        return True
    return key.startswith("ability_") or key.startswith("citadel_ability_")


def item_definition(key, value):
    if not isinstance(value, dict):
        return False
    return key.startswith("upgrade_") or value.get("_class") == "citadel_item"


def merge_abilities(current, old, keys=None, port_donors=None):
    counts = {"definitions": 0, "added": 0, "replaced": 0, "skipped": 0, "current_only": 0, "selected": 0, "ported": 0, "class_fallback": 0}
    selected = dependency_keys(old, old.keys())
    selected = {key for key in selected if not key.startswith(NPC_PREFIXES)}
    selected = selected.difference(LIVE_ONLY_ABILITIES)
    counts["selected"] = len(selected)
    counts["live_only"] = sorted(key for key in LIVE_ONLY_ABILITIES if key in current)
    current_known = enum_values(current)
    current_tokens = token_values(current)
    known = {name: set(values) for name, values in current_known.items()}
    for name, values in enum_values(old).items():
        known.setdefault(name, set()).update(values)
    current_classes = {
        value.get("_class")
        for value in current.values()
        if isinstance(value, dict) and isinstance(value.get("_class"), str)
    }
    port_donors = port_donors or {}
    for key in sorted(selected):
        source = old[key]
        target = current.get(key)
        if isinstance(target, dict) and item_definition(key, target) and item_definition(key, source):
            merged = merge_item_fields(target, source, current_classes)
            current[key] = sanitize_enums(merged, target, known, current_known, current_tokens)
            counts["replaced"] += 1
        elif isinstance(target, dict) and ability_definition(key, target) and ability_definition(key, source):
            merged = merge_ability_fields(target, source)
            current[key] = sanitize_enums(merged, target, known, current_known, current_tokens)
            counts["replaced"] += 1
        elif isinstance(target, dict):
            if not compatible(source, target):
                counts["skipped"] += 1
                continue
            sanitized = sanitize_enums(source, target, known, current_known, current_tokens)
            if "m_HUDPanel" in sanitized:
                if "m_HUDPanel" in target:
                    sanitized["m_HUDPanel"] = copy.deepcopy(target["m_HUDPanel"])
                else:
                    sanitized.pop("m_HUDPanel", None)
            current[key] = copy.deepcopy(sanitized)
            counts["replaced"] += 1
        else:
            match = port_donors.get(key, {})
            donor_key = match.get("donor")
            donor = current.get(donor_key) if isinstance(donor_key, str) else None
            old_class = source.get("_class") if isinstance(source, dict) else None
            class_fallback = (
                ability_definition(key, source)
                and isinstance(donor, dict)
                and isinstance(old_class, str)
                and old_class not in current_classes
            )
            merged = port_old_ability(source, donor, class_fallback)
            current[key] = sanitize_enums(merged, donor if isinstance(donor, dict) else None, known, current_known, current_tokens)
            counts["added"] += 1
            if isinstance(donor, dict):
                counts["ported"] += 1
                match["class"] = "donor" if class_fallback else "old"
                if class_fallback:
                    counts["class_fallback"] += 1
        counts["definitions"] += 1
    counts.update(disable_unavailable_items(current, old))
    counts["current_only"] = sum(
        1 for key, value in current.items()
        if not key.startswith("_") and key != "generic_data_type" and isinstance(value, dict) and key not in old
    )
    return counts


def migrate(kind, template, reference, out):
    current = load(template)
    old = load(reference)
    if not isinstance(current.value, dict) or not isinstance(old.value, dict):
        raise Refusal("vdata-root", "VData root must be an object")
    if kind == "heroes":
        counts = merge_heroes(current.value, old.value)
    elif kind == "abilities":
        current.value.pop("_include", None)
        keys = None
        heroes_path = Path(reference).with_name("heroes.vdata")
        if heroes_path.is_file():
            heroes = load(heroes_path).value
            keys = set()
            frequency = {}
            enabled = 0
            if isinstance(heroes, dict):
                for entry in heroes.values():
                    if not isinstance(entry, dict) or entry.get("m_bDisabled") is True:
                        continue
                    hero_id = entry.get("m_HeroID")
                    if not numeric(hero_id) or int(hero_id) == 0:
                        continue
                    enabled += 1
                    bound = entry.get("m_mapBoundAbilities")
                    if isinstance(bound, dict):
                        for value in bound.values():
                            if isinstance(value, str):
                                keys.add(value)
                                frequency[value] = frequency.get(value, 0) + 1
            if old.value:
                threshold = max(enabled // 2, 1)
                keys = {
                    key
                    for key in keys
                    if key not in current.value or frequency.get(key, 0) < threshold
                }
        port_donors = {}
        current_heroes_path = Path(template).with_name("heroes.vdata")
        if heroes_path.is_file() and current_heroes_path.is_file():
            port_donors = donors(
                load(heroes_path).value,
                load(current_heroes_path).value,
                old.value,
                current.value,
            )
        counts = merge_abilities(current.value, old.value, keys, port_donors)
        counts["matches"] = port_donors
    else:
        raise Refusal("vdata-kind", "unknown data kind", kind=kind)
    target = save(current, out)
    return {
        "kind": kind,
        "template": str(template),
        "reference": str(reference),
        "out": str(target),
        "bytes": target.stat().st_size,
        "counts": counts,
    }
