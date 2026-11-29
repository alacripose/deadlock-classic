import hashlib
import json
import re

COMPONENT_FIELDS = (
    ("class", ("_class",), "Ability Class"),
    ("type", ("m_eAbilityType",), "Ability Type"),
    ("activation", ("m_eAbilityActivation",), "Activation"),
    ("targeting_location", ("m_eAbilityTargetingLocation",), "Targeting Location"),
    ("targeting_shape", ("m_eAbilityTargetingShape",), "Targeting Shape"),
    ("target_types", ("m_nAbilityTargetTypes",), "Target Types"),
    ("behaviors", ("m_AbilityBehaviorsBits", "m_nAbilityBehaviors"), "Ability Behaviors"),
    ("cone_angle", ("m_flTargetingConeAngle",), "Targeting Cone Angle"),
    ("trigger", ("m_AbilityToTrigger",), "Triggered Ability"),
    ("post_cast_states", ("m_bitsPostCastEnabledStateMask",), "Post-cast States"),
    ("channel_states", ("m_bitsChannelEnabledStateMask",), "Channel States"),
    ("pre_cast_states", ("m_bitsPreCastEnabledStateMask",), "Pre-cast States"),
    ("target_limit", ("AbilityUnitTargetLimit",), "Target Limit"),
    ("cast_delay", ("AbilityCastDelay",), "Cast Delay"),
    ("cast_range", ("AbilityCastRange",), "Cast Range"),
    ("duration", ("AbilityDuration",), "Ability Duration"),
    ("channel_time", ("AbilityChannelTime",), "Ability Channel Time"),
    ("cooldown", ("AbilityCooldown",), "Cooldown"),
    ("charges", ("AbilityCharges",), "Charges"),
    ("charge_delay", ("AbilityCooldownBetweenCharge",), "Charge Cooldown"),
    ("projectile", ("m_mapProjectileInfos", "m_projectileInfo"), "Projectile"),
    ("cast_animation", ("m_strCastAnimSequenceName",), "Cast Animation"),
    ("selection", ("m_strSelectionNameOverride",), "Selection"),
    ("shop_filters", ("m_eShopFilters", "m_eAdditionalShopFilters"), "Shop Filters"),
    ("tooltip_sections", ("m_vecTooltipSectionInfo",), "Tooltip Sections"),
    ("upgrades", ("m_vecAbilityUpgrades",), "Ability Upgrades"),
    ("properties", ("m_mapAbilityProperties",), "Ability Properties"),
)

PRESENTATION_FIELDS = (
    "m_sParticle",
    "m_PreviewPathParticle",
    "m_strAbilityImage",
    "m_strShopIconLarge",
    "m_strCastSound",
    "m_previewParticle",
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

GENERIC_COMPONENT_LABELS = {
    "_class": "Ability Class",
    "m_eAbilityType": "Ability Type",
    "m_eAbilityActivation": "Activation",
    "m_eAbilityTargetingLocation": "Targeting Location",
    "m_eAbilityTargetingShape": "Targeting Shape",
    "m_nAbilityTargetTypes": "Target Types",
    "m_AbilityBehaviorsBits": "Ability Behaviors",
    "m_nAbilityBehaviors": "Ability Behaviors",
    "m_flTargetingConeAngle": "Targeting Cone Angle",
    "m_AbilityToTrigger": "Triggered Ability",
    "m_bitsPostCastEnabledStateMask": "Post-cast States",
    "m_bitsChannelEnabledStateMask": "Channel States",
    "m_bitsPreCastEnabledStateMask": "Pre-cast States",
    "m_mapProjectileInfos": "Projectile",
    "m_projectileInfo": "Projectile",
    "m_strCastAnimSequenceName": "Cast Animation",
    "m_strCastAnimGraphParam": "Cast Animation Graph",
    "m_strSelectionNameOverride": "Selection",
    "m_eShopFilters": "Shop Filters",
    "m_eAdditionalShopFilters": "Additional Shop Filters",
    "m_vecTooltipSectionInfo": "Tooltip Sections",
    "m_vecAbilityUpgrades": "Ability Upgrades",
    "m_mapAbilityProperties": "Ability Properties",
    "m_eItemSlotType": "Item Slot",
    "m_iItemTier": "Item Tier",
    "m_nUpgradeSlotCost": "Upgrade Slot Cost",
    "m_strAbilityImage": "Ability Image",
    "m_strShopIconLarge": "Shop Icon",
    "m_WeaponInfo": "Weapon Information",
    "m_mapWeaponInfos": "Weapon Information",
    "m_AutoIntrinsicModifiers": "Intrinsic Modifiers",
    "m_TargetModifier": "Target Modifier",
    "m_DebuffModifier": "Debuff Modifier",
}

CATEGORY_LABELS = {
    "class": "class identity",
    "type": "ability type",
    "activation": "activation",
    "targeting_location": "targeting location",
    "targeting_shape": "targeting shape",
    "target_types": "target types",
    "behaviors": "behaviors",
    "cone_angle": "cone geometry",
    "trigger": "trigger wiring",
    "post_cast_states": "post-cast states",
    "channel_states": "channel states",
    "pre_cast_states": "pre-cast states",
    "target_limit": "target limit",
    "cast_delay": "cast delay",
    "cast_range": "cast range",
    "duration": "duration",
    "channel_time": "channel time",
    "cooldown": "cooldown",
    "charges": "charges",
    "charge_delay": "charge delay",
    "projectile": "projectile",
    "cast_animation": "cast animation",
    "selection": "selection",
    "shop_filters": "shop filters",
    "tooltip_sections": "tooltip sections",
    "upgrades": "upgrades",
    "properties": "properties",
}

VALUE_TOKEN = re.compile(r"^#?(.+?)(?:_label|_postvalue_label|_desc|_active|_search)?$")


def value_type(value):
    if value is None:
        return "none"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "list"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def value_text(value):
    if value is None:
        return None
    if isinstance(value, (str, int, float, bool)):
        return str(value).strip()
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "list[" + str(len(value)) + "]"
    return str(value)


def value_key(value):
    if value is None:
        return "none"
    if isinstance(value, (str, int, float, bool)):
        return str(value).strip()
    try:
        encoded = json.dumps(value, sort_keys=True, default=str, ensure_ascii=False)
    except TypeError:
        encoded = repr(value)
    return hashlib.sha256(encoded.encode("utf-8", errors="replace")).hexdigest()[:16]


def label_for(field, tokens):
    if field in GENERIC_COMPONENT_LABELS:
        return GENERIC_COMPONENT_LABELS[field]
    for candidate in (field, field + "_label", field + "_postvalue_label"):
        value = tokens.get(candidate)
        if isinstance(value, str) and value.strip():
            return value.strip()
    stripped = field
    for prefix in ("m_str", "m_s", "m_b", "m_n", "m_i", "m_fl", "m_e", "m_vec", "m_map", "m_"):
        if stripped.startswith(prefix):
            stripped = stripped[len(prefix):]
            break
    stripped = re.sub(r"(?<!^)(?=[A-Z])", " ", stripped).replace("_", " ").strip()
    return stripped or field


def property_value(entity, name):
    properties = entity.get("m_mapAbilityProperties")
    if isinstance(properties, dict):
        entry = properties.get(name)
        if isinstance(entry, dict):
            return entry.get("m_strValue")
    return None


def field_value(entity, fields):
    for field in fields:
        if field in entity:
            return entity.get(field)
        value = property_value(entity, field)
        if value is not None:
            return value
    return None


def field_source(entity, fields):
    for field in fields:
        if field in entity:
            return field
        if isinstance(entity.get("m_mapAbilityProperties"), dict) and field in entity["m_mapAbilityProperties"]:
            return field
    return None


def component_map(entity, tokens):
    result = {}
    for category, fields, default in COMPONENT_FIELDS:
        source = field_source(entity, fields)
        if source is None:
            continue
        value = field_value(entity, fields)
        key = source if source in entity else "m_mapAbilityProperties." + str(source)
        result[key] = {
            "category": category,
            "label": label_for(source, tokens) if source not in GENERIC_COMPONENT_LABELS else default,
            "type": value_type(value),
            "value": value_text(value),
        }
    for key, value in entity.items():
        if key.startswith("_") or key == "generic_data_type" or key in PRESENTATION_FIELDS:
            continue
        if key in result or key in ("m_mapAbilityProperties", "m_vecAbilityUpgrades"):
            continue
        result[key] = {
            "category": "field",
            "label": label_for(key, tokens),
            "type": value_type(value),
            "value": value_text(value),
        }
    return result


def component_diff(old, current, tokens):
    result = {}
    for category, fields, default in COMPONENT_FIELDS:
        old_source = field_source(old, fields)
        current_source = field_source(current, fields)
        if old_source is None and current_source is None:
            continue
        old_value = field_value(old, fields)
        current_value = field_value(current, fields)
        if old_source is not None and current_source is not None and value_key(old_value) == value_key(current_value):
            continue
        if old_source is None and current_source is None:
            continue
        label = default
        if current_source is not None:
            label = label_for(current_source, tokens) if current_source not in GENERIC_COMPONENT_LABELS else default
        elif old_source is not None:
            label = label_for(old_source, tokens) if old_source not in GENERIC_COMPONENT_LABELS else default
        result[category] = {
            "label": label,
            "classic_field": old_source,
            "modern_field": current_source,
            "classic": value_text(old_value),
            "modern": value_text(current_value),
            "classic_type": value_type(old_value),
            "modern_type": value_type(current_value),
        }
    return result


def class_registry(collection, tokens):
    classes = {}
    for key, entity in collection.items():
        if not isinstance(entity, dict):
            continue
        class_name = entity.get("_class")
        if not isinstance(class_name, str) or not class_name:
            continue
        fields = component_map(entity, tokens)
        properties = entity.get("m_mapAbilityProperties")
        property_count = len(properties) if isinstance(properties, dict) else 0
        score = (property_count, len(fields))
        entry = classes.get(class_name)
        if entry is None or score > entry["score"]:
            classes[class_name] = {
                "score": score,
                "key": key,
                "field_count": len(fields),
                "property_count": property_count,
                "fields": {name: item["label"] for name, item in fields.items()},
            }
    for entry in classes.values():
        entry.pop("score", None)
    return classes


def build(old_abilities, current_abilities, old_items, current_items, tokens):
    proto = {}
    for kind, old, current in (
        ("abilities", old_abilities, current_abilities),
        ("items", old_items, current_items),
    ):
        for key, old_entity in old.items():
            current_entity = current.get(key)
            if not isinstance(old_entity, dict) or not isinstance(current_entity, dict):
                continue
            old_class = old_entity.get("_class")
            current_class = current_entity.get("_class")
            if not isinstance(old_class, str) or not isinstance(current_class, str) or old_class == current_class:
                continue
            proto[key] = {
                "kind": kind,
                "classic_class": old_class,
                "modern_class": current_class,
                "name": label_for(key, tokens),
            }
    return {
        "schema": "deadlock-classic.components/1",
        "classes": {
            "abilities": class_registry(old_abilities, tokens),
            "items": class_registry(old_items, tokens),
        },
        "current_classes": {
            "abilities": class_registry(current_abilities, tokens),
            "items": class_registry(current_items, tokens),
        },
        "proto": proto,
    }
