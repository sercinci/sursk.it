"""Gen 5 type chart. Mirrors frontend/src/constants/typeEffectiveness.ts."""

from __future__ import annotations

from collections.abc import Iterable

_DOUBLE: dict[str, set[str]] = {
    "normal": set(),
    "fire": {"grass", "ice", "bug", "steel"},
    "water": {"fire", "ground", "rock"},
    "electric": {"water", "flying"},
    "grass": {"water", "ground", "rock"},
    "ice": {"grass", "ground", "flying", "dragon"},
    "fighting": {"normal", "ice", "rock", "dark", "steel"},
    "poison": {"grass"},
    "ground": {"fire", "electric", "poison", "rock", "steel"},
    "flying": {"grass", "fighting", "bug"},
    "psychic": {"fighting", "poison"},
    "bug": {"grass", "psychic", "dark"},
    "rock": {"fire", "ice", "flying", "bug"},
    "ghost": {"psychic", "ghost"},
    "dragon": {"dragon"},
    "dark": {"psychic", "ghost"},
    "steel": {"ice", "rock"},
}

_HALF: dict[str, set[str]] = {
    "normal": {"rock", "steel"},
    "fire": {"fire", "water", "rock", "dragon"},
    "water": {"water", "grass", "dragon"},
    "electric": {"electric", "grass", "dragon"},
    "grass": {"fire", "grass", "poison", "flying", "bug", "dragon", "steel"},
    "ice": {"fire", "water", "ice", "steel"},
    "fighting": {"poison", "flying", "psychic", "bug"},
    "poison": {"poison", "ground", "rock", "ghost"},
    "ground": {"grass", "bug"},
    "flying": {"electric", "rock", "steel"},
    "psychic": {"psychic", "steel"},
    "bug": {"fire", "fighting", "poison", "flying", "ghost", "steel"},
    "rock": {"fighting", "ground", "steel"},
    "ghost": {"dark", "steel"},
    "dragon": {"steel"},
    "dark": {"fighting", "dark", "steel"},
    "steel": {"fire", "water", "electric", "steel"},
}

_ZERO: dict[str, set[str]] = {
    "normal": {"ghost"},
    "electric": {"ground"},
    "fighting": {"ghost"},
    "poison": {"steel"},
    "ground": {"flying"},
    "psychic": {"dark"},
    "ghost": {"normal"},
}

ATTACK_TYPES: tuple[str, ...] = tuple(_DOUBLE)


def type_multiplier(attack_type: str, defender_types: Iterable[str]) -> float:
    """Multiplier of one attacking type against a (possibly dual) typing."""
    attack = attack_type.lower()
    multiplier = 1.0
    for raw_type in defender_types:
        defend = raw_type.lower()
        if defend in _ZERO.get(attack, ()):
            return 0.0
        if defend in _DOUBLE.get(attack, ()):
            multiplier *= 2
        elif defend in _HALF.get(attack, ()):
            multiplier *= 0.5
    return multiplier


def defensive_profile(defender_types: Iterable[str]) -> dict[str, dict[str, float]]:
    """Weaknesses, resistances and immunities of a typing, before abilities."""
    types = list(defender_types)
    multipliers = {attack: type_multiplier(attack, types) for attack in ATTACK_TYPES}
    return {
        "weaknesses": {key: value for key, value in multipliers.items() if value > 1},
        "resistances": {key: value for key, value in multipliers.items() if 0 < value < 1},
        "immunities": {key: value for key, value in multipliers.items() if value == 0},
    }
