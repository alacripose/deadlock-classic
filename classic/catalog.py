import hashlib
import json
import re
from pathlib import Path

from .errors import Refusal

SCHEMA = "deadlock-classic.catalog/1"
BUILD = "may-2024"
SLOTS = ("weapon", "vitality", "spirit")
SLUG = re.compile(r"^[a-z0-9][a-z0-9_-]{1,40}$")
DIGEST = re.compile(r"^[0-9a-f]{64}$")
ABSOLUTE = re.compile(r"^(?:[A-Za-z]:[\\/]|/|\\\\)")


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _stats(value, label, errors):
    if not isinstance(value, dict) or not value:
        errors.append(label + " must be a non-empty object")
        return
    for key, item in value.items():
        if not isinstance(key, str) or not key:
            errors.append(label + " has an empty stat name")
        if not _number(item):
            errors.append(label + "." + str(key) + " must be a number")


def fingerprint(data):
    body = {key: value for key, value in data.items() if key != "source"}
    source = dict(data.get("source") or {})
    source.pop("digest", None)
    body["source"] = source
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def validate(data, require_content=False):
    errors = []
    if not isinstance(data, dict):
        return ["catalog must be a JSON object"]
    if data.get("schema") != SCHEMA:
        errors.append("schema must be " + SCHEMA)
    source = data.get("source")
    if not isinstance(source, dict):
        errors.append("source must be an object")
    else:
        if source.get("build") != BUILD:
            errors.append("source.build must be " + BUILD)
        provenance = source.get("provenance")
        if not isinstance(provenance, str) or len(provenance.strip()) < 3:
            errors.append("source.provenance must be a short note")
        elif ABSOLUTE.search(provenance):
            errors.append("source.provenance must not be an absolute path")
        digest = source.get("digest")
        if digest is not None:
            if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
                errors.append("source.digest must be a sha256 hex string")
            elif digest != fingerprint(data):
                errors.append("source.digest does not match the catalog")
        captured = source.get("captured")
        if captured is not None and not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", str(captured)):
            errors.append("source.captured must be a date")
    if data.get("lanes") != 4:
        errors.append("lanes must be 4")

    heroes = data.get("heroes")
    hero_ids = set()
    if not isinstance(heroes, list):
        errors.append("heroes must be an array")
        heroes = []
    for index, hero in enumerate(heroes):
        label = "heroes[%d]" % index
        if not isinstance(hero, dict):
            errors.append(label + " must be an object")
            continue
        hero_id = hero.get("id")
        if not isinstance(hero_id, str) or not SLUG.fullmatch(hero_id):
            errors.append(label + ".id must be a lowercase slug")
        elif hero_id in hero_ids:
            errors.append(label + ".id is duplicated")
        else:
            hero_ids.add(hero_id)
        if not isinstance(hero.get("name"), str) or not hero.get("name", "").strip():
            errors.append(label + ".name is required")
        if hero.get("role") is not None and not isinstance(hero.get("role"), str):
            errors.append(label + ".role must be a string")
        _stats(hero.get("stats"), label + ".stats", errors)
        abilities = hero.get("abilities")
        ability_ids = set()
        if abilities is not None:
            if not isinstance(abilities, list):
                errors.append(label + ".abilities must be an array")
            else:
                for ability_index, ability in enumerate(abilities):
                    ability_label = label + ".abilities[%d]" % ability_index
                    if not isinstance(ability, dict):
                        errors.append(ability_label + " must be an object")
                        continue
                    ability_id = ability.get("id")
                    if not isinstance(ability_id, str) or not SLUG.fullmatch(ability_id):
                        errors.append(ability_label + ".id must be a lowercase slug")
                    elif ability_id in ability_ids:
                        errors.append(ability_label + ".id is duplicated")
                    else:
                        ability_ids.add(ability_id)
                    if not isinstance(ability.get("name"), str) or not ability.get("name", "").strip():
                        errors.append(ability_label + ".name is required")
                    if ability.get("stats") is not None:
                        _stats(ability.get("stats"), ability_label + ".stats", errors)

    items = data.get("items")
    item_ids = set()
    if not isinstance(items, list):
        errors.append("items must be an array")
        items = []
    for index, item in enumerate(items):
        label = "items[%d]" % index
        if not isinstance(item, dict):
            errors.append(label + " must be an object")
            continue
        item_id = item.get("id")
        if not isinstance(item_id, str) or not SLUG.fullmatch(item_id):
            errors.append(label + ".id must be a lowercase slug")
        elif item_id in item_ids:
            errors.append(label + ".id is duplicated")
        else:
            item_ids.add(item_id)
        if not isinstance(item.get("name"), str) or not item.get("name", "").strip():
            errors.append(label + ".name is required")
        if item.get("slot") not in SLOTS:
            errors.append(label + ".slot must be one of " + ", ".join(SLOTS))
        tier = item.get("tier")
        if not isinstance(tier, int) or isinstance(tier, bool) or not 1 <= tier <= 4:
            errors.append(label + ".tier must be 1 to 4")
        cost = item.get("cost")
        if not isinstance(cost, int) or isinstance(cost, bool) or cost < 0:
            errors.append(label + ".cost must be a non-negative integer")
        _stats(item.get("stats"), label + ".stats", errors)

    balance = data.get("balance")
    if not isinstance(balance, dict):
        errors.append("balance must be an object")
    else:
        for key, value in balance.items():
            if not isinstance(key, str) or not key:
                errors.append("balance key must be a name")
            if not _number(value):
                errors.append("balance." + str(key) + " must be a number")

    if require_content and not heroes:
        errors.append("at least one hero is required")
    if require_content and not items:
        errors.append("at least one item is required")
    return errors


def load(path, require_content=False):
    path = Path(path)
    if not path.is_file():
        raise Refusal("catalog-absent", "catalog file is missing", path=str(path))
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise Refusal("catalog-json", str(error), path=str(path)) from None
    errors = validate(data, require_content=require_content)
    if errors:
        raise Refusal("catalog-invalid", errors[0], errors=errors, path=str(path))
    return data


def write(path, data, require_content=False):
    body = dict(data)
    body["source"] = dict(body.get("source") or {})
    body["source"]["digest"] = fingerprint(body)
    errors = validate(body, require_content=require_content)
    if errors:
        raise Refusal("catalog-invalid", errors[0], errors=errors)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target


def diff(left, right):
    report = {}
    for section, key in (("heroes", "heroes"), ("items", "items")):
        old = {row.get("id"): row for row in left.get(key, []) if isinstance(row, dict)}
        new = {row.get("id"): row for row in right.get(key, []) if isinstance(row, dict)}
        report[section] = {
            "added": sorted(set(new) - set(old)),
            "removed": sorted(set(old) - set(new)),
            "changed": sorted(name for name in set(old) & set(new) if old[name] != new[name]),
        }
    old_balance = left.get("balance") or {}
    new_balance = right.get("balance") or {}
    report["balance"] = {
        "added": sorted(set(new_balance) - set(old_balance)),
        "removed": sorted(set(old_balance) - set(new_balance)),
        "changed": sorted(
            name
            for name in set(old_balance) & set(new_balance)
            if old_balance[name] != new_balance[name]
        ),
    }
    return report
