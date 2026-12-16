"""The Python damage engine must match the frontend engine shown on the Compare page."""

import json
from pathlib import Path

import pytest

from app.battle.damage import (
    SideSettings,
    calculate_move_damage,
    calculate_stat,
    weather_is_suppressed,
)
from app.battle.natures import NATURES
from app.battle.type_chart import type_multiplier
from app.schemas.domain import Move, Pokemon

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "damage_parity.json").read_text(encoding="utf-8")
)


def _pokemon(raw: dict) -> Pokemon:
    return Pokemon(id=1, moves=[], sprites={}, **raw)


def _settings(raw: dict) -> SideSettings:
    nature = raw["nature"] or {"increasedStat": None, "decreasedStat": None}
    return SideSettings(
        level=raw["level"],
        ivs=raw["ivs"],
        evs=raw["evs"],
        stages=raw["stages"],
        current_hp_percent=raw["currentHpPercent"],
        increased_stat=nature["increasedStat"],
        decreased_stat=nature["decreasedStat"],
        status=raw["status"],
        ability=raw["ability"],
        spikes=raw["hazards"]["spikes"],
        stealth_rock=raw["hazards"]["stealthRock"],
    )


@pytest.mark.parametrize("case", FIXTURE["cases"], ids=lambda case: case["move"]["name"])
def test_damage_matches_frontend_engine(case: dict) -> None:
    attacker, defender = _pokemon(case["attacker"]), _pokemon(case["defender"])
    attacker_settings = _settings(case["attackerSettings"])
    defender_settings = _settings(case["defenderSettings"])
    result = calculate_move_damage(
        attacker,
        defender,
        Move(**case["move"]),
        attacker_settings,
        defender_settings,
        weather=case["weather"],
        critical=case["critical"],
    )

    expected = case["expected"]
    if expected is None:
        assert result is None
    else:
        assert result is not None
        actual = {key: getattr(result, key) for key in expected}
        actual["rolls"] = list(actual["rolls"])
        for key, value in expected.items():
            if isinstance(value, float):
                assert actual[key] == pytest.approx(value), key
            else:
                assert actual[key] == value, key

    suppressed = weather_is_suppressed(attacker_settings.ability, defender_settings.ability)
    weather = "clear" if suppressed else case["weather"]
    assert calculate_stat(attacker, "speed", attacker_settings, weather) == case["attackerSpeed"]


def test_type_chart_matches_frontend() -> None:
    for attack, row in FIXTURE["typeChart"].items():
        for defend, multiplier in row.items():
            assert type_multiplier(attack, [defend]) == multiplier, (attack, defend)


def test_natures_match_frontend() -> None:
    assert {key: list(value) for key, value in NATURES.items()} == FIXTURE["natures"]
