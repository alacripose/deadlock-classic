import json
import re
from pathlib import Path

from .data import load, property_map
from .localization import tokens as read_tokens
from . import components


def display_name(key, tokens):
    candidates = (
        key,
        "ability_" + key,
        "ability_" + key.replace("citadel_ability_", ""),
        key.replace("citadel_ability_", "ability_"),
        key.replace("citadel_", ""),
    )
    for candidate in candidates:
        value = tokens.get(candidate)
        if isinstance(value, str) and value:
            return value
    return key


def scalar(value):
    if isinstance(value, (str, int, float, bool)):
        return str(value).strip()
    return None


def number(value):
    match = re.search(r"-?\d+(?:\.\d+)?", str(value))
    return match.group(0) if match else None


def changed(classic, modern):
    old = scalar(classic)
    new = scalar(modern)
    if old is None or new is None:
        return None
    old_number = number(old)
    new_number = number(new)
    if old_number is not None and new_number is not None:
        try:
            if float(old_number) == float(new_number):
                return None
        except ValueError:
            pass
    if old == new:
        return None
    return {"classic": old, "modern": new}


def upgrade_text(entries, tokens):
    parts = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        prop = entry.get("m_strPropertyName")
        bonus = scalar(entry.get("m_strBonus"))
        if not prop or bonus is None:
            continue
        label = tokens.get(str(prop) + "_label") or tokens.get(str(prop)) or str(prop)
        parts.append((bonus + " " + label).strip())
    return " / ".join(parts)


def upgrade_signature(entries):
    signature = []
    for entry in entries:
        if isinstance(entry, dict):
            signature.append((entry.get("m_strPropertyName"), scalar(entry.get("m_strBonus"))))
    return signature


def property_label(prop, tokens):
    for suffix in ("_label", "_postvalue_label"):
        value = tokens.get(str(prop) + suffix)
        if isinstance(value, str) and value.strip():
            return value.strip()
    value = tokens.get(str(prop))
    if isinstance(value, str) and value.strip():
        return value.strip()
    return components.label_for(str(prop), tokens)


def item_definition(key, value):
    if not isinstance(value, dict):
        return False
    return key.startswith("upgrade_") or value.get("_class") == "citadel_item"


def value_entry(classic, modern):
    old = scalar(classic)
    new = scalar(modern)
    if old is None and new is None:
        return None
    if old is None:
        return {"classic": None, "modern": new, "added": True}
    if new is None:
        return {"classic": old, "modern": None, "removed": True}
    return changed(old, new)


def compare_entity(old_entity, current_entity, tokens, name=None):
    properties = {}
    labels = {}
    old_properties = old_entity.get("m_mapAbilityProperties")
    current_properties = current_entity.get("m_mapAbilityProperties")
    if isinstance(old_properties, dict) and isinstance(current_properties, dict):
        for prop in sorted(set(old_properties) | set(current_properties)):
            old_prop = old_properties.get(prop)
            current_prop = current_properties.get(prop)
            old_value = old_prop.get("m_strValue") if isinstance(old_prop, dict) else None
            current_value = current_prop.get("m_strValue") if isinstance(current_prop, dict) else None
            if prop in old_properties and prop not in current_properties:
                classic_value = old_value
            else:
                classic_value = effective_classic(old_entity, current_entity, prop) if prop in old_properties else None
            entry = value_entry(classic_value, current_value)
            if entry:
                properties[prop] = entry
                labels[prop] = property_label(prop, tokens)
    upgrades = []
    old_upgrades = old_entity.get("m_vecAbilityUpgrades")
    current_upgrades = current_entity.get("m_vecAbilityUpgrades")
    if isinstance(old_upgrades, list) and isinstance(current_upgrades, list):
        for tier, (old_upgrade, current_upgrade) in enumerate(zip(old_upgrades, current_upgrades)):
            if not isinstance(old_upgrade, dict) or not isinstance(current_upgrade, dict):
                continue
            old_entries = old_upgrade.get("m_vecPropertyUpgrades", [])
            current_entries = current_upgrade.get("m_vecPropertyUpgrades", [])
            if upgrade_signature(old_entries) == upgrade_signature(current_entries):
                continue
            classic_text = upgrade_text(old_entries, tokens)
            modern_text = upgrade_text(current_entries, tokens)
            if classic_text == modern_text:
                continue
            upgrades.append(
                {
                    "tier": tier,
                    "classic_text": classic_text,
                    "modern_text": modern_text,
                }
            )
    component_changes = components.component_diff(old_entity, current_entity, tokens)
    if not properties and not upgrades and not component_changes:
        return None
    result = {
        "name": name,
        "properties": properties,
        "labels": labels,
        "upgrades": upgrades,
    }
    if component_changes:
        result["components"] = component_changes
        result["classic_class"] = old_entity.get("_class")
        result["modern_class"] = current_entity.get("_class")
    return result


def effective_classic(old_ability, current_ability, prop):
    old_properties = old_ability.get("m_mapAbilityProperties")
    current_properties = current_ability.get("m_mapAbilityProperties")
    if not isinstance(old_properties, dict) or not isinstance(current_properties, dict):
        return None
    if prop == "AbilityChannelTime" and old_ability.get("_class") == "ability_bullet_flurry":
        old_channel = old_properties.get("AbilityChannelTime")
        if isinstance(old_channel, dict):
            return old_channel.get("m_strValue")
    mapping = property_map(old_properties, current_properties)
    for source, target in mapping.items():
        if target == prop and isinstance(old_properties.get(source), dict):
            return old_properties[source].get("m_strValue")
    return None


def name_index(collection, tokens):
    found = {}
    for key, entity in collection.items():
        if not isinstance(entity, dict):
            continue
        name = display_name(key, tokens)
        if name:
            found.setdefault(name, key)
    return found


def compare(old, current, tokens):
    abilities = {}
    current_names = name_index(current, tokens)
    for key, old_ability in old.items():
        if item_definition(key, old_ability):
            continue
        current_key = key if key in current else current_names.get(display_name(key, tokens))
        current_ability = current.get(current_key)
        if not isinstance(old_ability, dict) or not isinstance(current_ability, dict):
            continue
        name = display_name(key, tokens)
        entity = compare_entity(old_ability, current_ability, tokens, name)
        if entity:
            abilities[current_key] = entity
    return abilities


def compare_items(old, current, tokens):
    items = {}
    current_names = name_index(current, tokens)
    for key, old_item in old.items():
        if not item_definition(key, old_item):
            continue
        current_key = key if key in current else current_names.get(display_name(key, tokens))
        current_item = current.get(current_key)
        if not isinstance(old_item, dict) or not isinstance(current_item, dict):
            continue
        name = display_name(key, tokens)
        entity = compare_entity(old_item, current_item, tokens, name)
        if entity:
            items[current_key] = entity
    return items


def build(old_path, current_path, localization):
    old = load(old_path).value
    current = load(current_path).value
    tokens = read_tokens(localization)
    abilities = compare(old, current, tokens)
    items = compare_items(old, current, tokens)
    return {
        "abilities": abilities,
        "items": items,
        "components": components.build(old, current, old, current, tokens),
        "changed_values": sum(len(item["properties"]) for item in abilities.values())
        + sum(len(item["properties"]) for item in items.values())
        + sum(len(item["upgrades"]) for item in abilities.values())
        + sum(len(item["upgrades"]) for item in items.values())
        + sum(len(item.get("components", {})) for item in abilities.values())
        + sum(len(item.get("components", {})) for item in items.values()),
    }


def script(abilities, items=None, component_registry=None):
    payload = {"schema": "deadlock-classic.diff/2", "abilities": abilities, "items": items or {}}
    if component_registry:
        payload["component_registry"] = component_registry
    return "var ClassicDiff = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
