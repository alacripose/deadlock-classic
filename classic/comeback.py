import re
from pathlib import Path

from .errors import Refusal

DEFAULT_SOURCE = Path(__file__).resolve().parent.parent / "native" / "DeadlockClassic.NoComeback" / "NoComebackPlugin.cs"

FAMILIES = ("comeback", "secure_gold_behind", "biased_urn", "rich_nw_penalty", "idol_balance",
            "gold_deficit", "trailingteam", "idol_think")

ALLOWED_UNCOVERED = {
    "citadel_player_gold_comeback_killer_fraction": "allocation of a pool whose multiplier is zero",
    "citadel_player_gold_comeback_assister_ratio": "allocation of a pool whose multiplier is zero",
    "citadel_player_gold_comeback_npc_max_mutliplier_delta": "net worth gap at which a zeroed max multiplier is reached",
    "citadel_tick_gold_comeback_redirect_payout": "payout of a redirect whose fraction is zero",
    "citadel_comeback_redirect_max_ratio": "own-team ratio at which a zeroed redirect fraction is reached",
    "citadel_secure_gold_behind_max_delta": "net worth gap at which a zeroed secure bonus is reached",
    "citadel_golden_idol_balance_threshold": "urn bias disabled by citadel_allow_biased_urn_pickups",
    "citadel_golden_idol_balance_threshold_first_spawn": "urn bias disabled by citadel_allow_biased_urn_pickups",
    "citadel_player_spawn_time_rich_nw_penalty_min_ramp_behind_nw_pct": "threshold of a penalty whose ramp magnitudes are zero",
    "citadel_player_spawn_time_rich_nw_penalty_max_ramp_behind_nw_pct": "threshold of a penalty whose ramp magnitudes are zero",
    "citadel_player_spawn_time_rich_nw_penalty_min_ramp_gametime": "threshold of a penalty whose ramp magnitudes are zero",
    "citadel_player_spawn_time_rich_nw_penalty_max_ramp_gametime": "threshold of a penalty whose ramp magnitudes are zero",
    "citadel_trailingteam_bias_threshold_min": "threshold of a trailing-team bias whose deficit multiplier is held at 1.00",
    "citadel_trailingteam_bias_threshold_max": "threshold of a trailing-team bias whose deficit multiplier is held at 1.00",
    "citadel_idol_think_bias_interval": "cadence of a bias disabled by citadel_allow_biased_urn_pickups",
}

SCHEMA_SEEDS = ("comeback", "trailingbonus", "trailingteam", "kothtrailing")

SCHEMA_SIDE = {
    "m_nComebackBonusHealth": "street_brawl mode parameter; a convar write cannot set it",
    "m_nComebackBonusHealthCritical": "street_brawl critical-health parameter; a convar write cannot set it",
    "m_iComebackBounty": "bounty paid through the comeback path; a convar write cannot set it",
    "m_flComebackWeightScale_Trailing_1": "comeback weight scale, first trailing term",
    "m_flComebackWeightScale_Trailing_2": "comeback weight scale, second trailing term",
    "m_flTrailingBonusFullDeficitPercent": "king of the hill parameter; a convar write cannot set it",
    "m_nKothTrailingBonusGold": "king of the hill trailing gold bonus; a convar write cannot set it",
    "m_nKothTrailingTeam": "king of the hill trailing team marker",
}

TARGET = re.compile(r'\("(citadel_[a-z0-9_]+)",\s*"([^"]+)"\)')
CONVAR = re.compile(r"citadel_[a-z0-9_]+")
FIELD = re.compile(r"m_[A-Za-z0-9_]{2,70}")


def parse_targets(source=None):
    path = Path(source) if source else DEFAULT_SOURCE
    if not path.is_file():
        raise Refusal("comeback-source-absent", "the plugin source is missing", path=str(path))
    rows = TARGET.findall(path.read_text(encoding="utf-8", errors="replace"))
    if not rows:
        raise Refusal("comeback-targets-absent", "the plugin names no target convar", path=str(path))
    names = [name for name, _ in rows]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise Refusal("comeback-target-duplicated", "a target is named twice", duplicates=duplicates)
    for name, value in rows:
        try:
            float(value)
        except ValueError:
            raise Refusal("comeback-target-value", "a target is not a number", name=name, value=value)
    return rows


def scan(dll):
    path = Path(dll)
    if not path.is_file():
        raise Refusal("comeback-dll-absent", "the server binary is missing", path=str(path))
    text = path.read_bytes().decode("latin-1", errors="replace")
    found = {name for name in CONVAR.findall(text) if any(family in name for family in FAMILIES)}
    if not found:
        raise Refusal("comeback-dll-empty", "no comeback convar was found in the binary", path=str(path))
    return found


def scan_fields(dll):
    path = Path(dll)
    if not path.is_file():
        raise Refusal("comeback-dll-absent", "the server binary is missing", path=str(path))
    text = path.read_bytes().decode("latin-1", errors="replace")
    return {name for name in FIELD.findall(text)
            if any(seed in name.lower() for seed in SCHEMA_SEEDS)}


def check(source=None, dll=None):
    rows = parse_targets(source)
    targets = {name: value for name, value in rows}
    found = scan(dll)
    uncovered = sorted(name for name in found if name not in targets and name not in ALLOWED_UNCOVERED)
    if uncovered:
        raise Refusal("comeback-uncovered", "a comeback convar has no target", uncovered=uncovered)
    absent = sorted(name for name in targets if name not in found)
    if absent:
        raise Refusal("comeback-target-absent", "a target is not in the binary", absent=absent)
    fields = scan_fields(dll)
    field_uncovered = sorted(name for name in fields if name not in SCHEMA_SIDE)
    if field_uncovered:
        raise Refusal("comeback-field-uncovered",
                      "a comeback schema name is outside the convar mechanism and is not registered",
                      uncovered=field_uncovered)
    field_absent = sorted(name for name in SCHEMA_SIDE if name not in fields)
    if field_absent:
        raise Refusal("comeback-field-absent",
                      "a registered schema-side comeback name is no longer in the binary",
                      absent=field_absent)
    return {
        "schema": "deadlock-classic.comeback/1",
        "dll": str(dll),
        "found": len(found),
        "targets": targets,
        "allowed": ALLOWED_UNCOVERED,
        "uncovered": [],
        "absent": [],
        "fields": sorted(fields),
        "fields_uncovered": [],
        "fields_absent": [],
    }
