"""PokeMMO damage engine.

Port of frontend/src/utils/pokemmoDamage.ts: the Compare page and the MCP server must
report the same numbers. backend/tests/fixtures/damage_parity.json is generated from the
TypeScript engine and pins this module to it, so change both together and regenerate the
fixture with `npm run build:damage-fixtures` in frontend/.

Held items exist only here; without an item the results match the website.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from app.battle.items import HeldItem, active_item
from app.battle.type_chart import type_multiplier
from app.schemas.domain import Move, Pokemon

DEFAULT_LEVEL = 50
DEFAULT_IV = 31
DEFAULT_EV = 0

RANDOM_ROLLS = tuple(range(85, 101))
STAB_MODIFIER = 0x1800
MODIFIER_SCALE = 0x1000
MODIFIER_HALF = 0x800

SPECIAL_MOVES_USING_DEFENSE = {"psyshock", "psystrike", "secret-sword"}
STAT_DAMAGING_STATUSES = {"burn", "paralysis", "poison", "toxic"}
POISON_STATUSES = {"poison", "toxic"}
WEATHER_SUPPRESSING_ABILITIES = {"air-lock", "cloud-nine"}
WEATHER_SETTING_ABILITIES = {"drizzle": "rain", "drought": "sun"}
MOLD_BREAKER_ABILITIES = {"mold-breaker"}
CRITICAL_PREVENTING_ABILITIES = {"battle-armor", "shell-armor"}
SANDSTORM_DAMAGE_IMMUNE_ABILITIES = {
    "magic-guard",
    "overcoat",
    "sand-force",
    "sand-rush",
    "sand-veil",
}
HAIL_DAMAGE_IMMUNE_ABILITIES = {"ice-body", "magic-guard", "overcoat", "snow-cloak"}
ABILITY_TYPE_IMMUNITIES = {
    "dry-skin": "water",
    "flash-fire": "fire",
    "levitate": "ground",
    "lightning-rod": "electric",
    "motor-drive": "electric",
    "sap-sipper": "grass",
    "storm-drain": "water",
    "volt-absorb": "electric",
    "water-absorb": "water",
}
STATUS_PREVENTING_ABILITIES = {
    "burn": {"water-veil"},
    "paralysis": {"limber"},
    "poison": {"immunity"},
    "toxic": {"immunity"},
    "sleep": {"insomnia", "vital-spirit"},
    "freeze": {"magma-armor"},
}
WIND_MOVES = {"gust", "hurricane", "twister", "icy-wind"}
SOUND_MOVES = {
    "bug-buzz",
    "chatter",
    "echoed-voice",
    "grass-whistle",
    "growl",
    "heal-bell",
    "hyper-voice",
    "metal-sound",
    "perish-song",
    "relic-song",
    "roar",
    "round",
    "screech",
    "sing",
    "snarl",
    "snore",
    "supersonic",
    "uproar",
}
WEATHER_BALL_TYPES = {"sun": "fire", "rain": "water", "sandstorm": "rock", "hail": "ice"}
OHKO_MOVES = {"fissure", "guillotine", "horn-drill", "sheer-cold"}
RETALIATION_MOVES = {"counter", "mirror-coat", "metal-burst"}
SANDSTORM_IMMUNE_TYPES = {"rock", "ground", "steel"}


@dataclass(frozen=True)
class SideSettings:
    """One battler's build and current state. Stat keys are the dataset's hyphenated names."""

    level: int = DEFAULT_LEVEL
    ivs: dict[str, int] = field(default_factory=dict)
    evs: dict[str, int] = field(default_factory=dict)
    stages: dict[str, int] = field(default_factory=dict)
    current_hp_percent: float = 100
    increased_stat: str | None = None
    decreased_stat: str | None = None
    status: str = "none"
    ability: str | None = None
    item: str | None = None
    spikes: int = 0
    stealth_rock: bool = False


@dataclass(frozen=True)
class AbilityModifier:
    ability: str
    side: str
    multiplier: float


@dataclass(frozen=True)
class MoveProfile:
    type: str | None
    power: int | None
    weather_multiplier: float


@dataclass(frozen=True)
class DamageCalculation:
    kind: str
    attacker_stat: int
    defender_stat: int
    attack_stat_name: str
    defense_stat_name: str
    defender_hp: int
    defender_current_hp: int
    effective_power: int
    effective_type: str
    weather: str
    weather_multiplier: float
    critical: bool
    critical_multiplier: float
    critical_blocked_by: str | None
    status_damage_multiplier: float
    ability_modifiers: tuple[AbilityModifier, ...]
    ability_blocked_by: str | None
    sturdy_blocked_ohko: bool
    sash_blocked_ohko: bool
    item_multiplier: float
    gem_used: bool
    resist_berry_used: bool
    item_blocked: bool
    spikes_damage: int
    stealth_rock_damage: int
    entry_hazard_damage: int
    weather_residual_damage: int
    status_residual_damage: int
    ability_residual_damage: int
    item_residual_damage: int
    stab: float
    type_effectiveness: float
    rolls: tuple[int, ...]
    ohko_chance: float
    two_hko_chance: float

    @property
    def min_damage(self) -> int:
        return min(self.rolls)

    @property
    def max_damage(self) -> int:
        return max(self.rolls)

    @property
    def average_damage(self) -> float:
        return sum(self.rolls) / len(self.rolls)

    @property
    def min_percent(self) -> float:
        return self.min_damage / self.defender_hp * 100

    @property
    def max_percent(self) -> float:
        return self.max_damage / self.defender_hp * 100


def _apply_modifier(value: int, modifier: int) -> int:
    quotient, remainder = divmod(value * modifier, MODIFIER_SCALE)
    return quotient + 1 if remainder >= MODIFIER_HALF else quotient


def _apply_decimal_modifier(value: int, multiplier: float) -> int:
    # floor(x + 0.5) matches JavaScript's Math.round; Python's round() is half-to-even.
    return _apply_modifier(value, math.floor(multiplier * MODIFIER_SCALE + 0.5))


def normalize_ability(ability: str | None) -> str | None:
    return (ability or "").strip().lower() or None


def weather_is_suppressed(*abilities: str | None) -> bool:
    return any(normalize_ability(ability) in WEATHER_SUPPRESSING_ABILITIES for ability in abilities)


def held_item(pokemon: Pokemon, settings: SideSettings) -> HeldItem | None:
    return active_item(settings.item, pokemon.name, normalize_ability(settings.ability))


def effective_status(status: str, ability: str | None) -> str:
    if normalize_ability(ability) in STATUS_PREVENTING_ABILITIES.get(status, ()):
        return "none"
    return status


def _has_type(pokemon: Pokemon, type_name: str) -> bool:
    return any(item.lower() == type_name for item in pokemon.types)


def _apply_stat_stage(value: int, stage: int, ability: str | None) -> int:
    doubled = stage * 2 if ability == "simple" else stage
    clamped = min(6, max(-6, doubled))
    if clamped >= 0:
        return value * (2 + clamped) // 2
    return value * 2 // (2 - clamped)


def calculate_stat(
    pokemon: Pokemon,
    stat: str,
    settings: SideSettings,
    weather: str = "clear",
    *,
    apply_status: bool = True,
) -> int:
    """Final in-battle stat. `weather` must already account for Air Lock / Cloud Nine."""
    base = pokemon.stats.get(stat, 0)
    level = settings.level
    iv = settings.ivs.get(stat, DEFAULT_IV)
    ev = settings.evs.get(stat, DEFAULT_EV)
    core = (2 * base + iv + ev // 4) * level // 100

    if stat == "hp":
        return 1 if base == 1 else core + level + 10

    value = core + 5
    ability = normalize_ability(settings.ability)
    status = effective_status(settings.status, ability)
    statused = status != "none"

    if settings.increased_stat == stat:
        value = math.floor(value * 1.1)
    elif settings.decreased_stat == stat:
        value = math.floor(value * 0.9)

    value = _apply_stat_stage(value, settings.stages.get(stat, 0), ability)

    if stat == "special-defense" and weather == "sandstorm" and _has_type(pokemon, "rock"):
        value = math.floor(value * 1.5)

    if stat == "attack":
        if ability in ("huge-power", "pure-power"):
            value *= 2
        if ability == "guts" and statused:
            value = math.floor(value * 1.5)

    if stat == "defense" and ability == "marvel-scale" and statused:
        value = math.floor(value * 1.5)

    if stat == "special-attack" and ability == "solar-power" and weather == "sun":
        value = math.floor(value * 1.5)

    if stat == "speed":
        if (ability == "chlorophyll" and weather == "sun") or (
            ability == "swift-swim" and weather == "rain"
        ):
            value *= 2
        elif ability == "quick-feet" and statused:
            value = math.floor(value * 1.5)

    item = held_item(pokemon, settings)
    if item is not None and stat in item.stats:
        value = math.floor(value * item.stats[stat])

    if apply_status:
        if stat == "attack" and status == "burn" and ability != "guts":
            value = math.floor(value * 0.5)
        elif stat == "speed" and status == "paralysis":
            value = math.floor(value * 0.5)

    return value


def _move_stat_names(move: Move) -> tuple[str, str] | None:
    category = (move.category or "").lower()
    if move.name == "body-press":
        return "defense", "defense"
    if move.name == "foul-play":
        return "target-attack", "defense"
    if category == "physical":
        return "attack", "defense"
    if category == "special":
        uses_defense = move.name in SPECIAL_MOVES_USING_DEFENSE
        return "special-attack", "defense" if uses_defense else "special-defense"
    return None


def _effective_power(move: Move, weather: str, attacker_status: str, defender_status: str) -> int | None:
    if move.power is None:
        return None

    name = move.name
    if name == "dream-eater" and defender_status != "sleep":
        return None
    if name == "snore" and attacker_status != "sleep":
        return None
    if name == "weather-ball" and weather != "clear":
        return 100

    doubled = (
        name == "acrobatics"
        or (name == "facade" and attacker_status in STAT_DAMAGING_STATUSES)
        or (name == "hex" and defender_status != "none")
        or (name == "venoshock" and defender_status in POISON_STATUSES)
        or (name in ("wake-up-slap", "wakeup-slap") and defender_status == "sleep")
        or (name in ("smelling-salts", "smellingsalt") and defender_status == "paralysis")
    )
    return move.power * 2 if doubled else move.power


def _weather_damage_multiplier(move: Move, effective_type: str, weather: str) -> float:
    if move.name in ("solar-beam", "solarbeam"):
        return 1 if weather in ("clear", "sun") else 0.5
    if weather == "rain":
        return {"water": 1.5, "fire": 0.5}.get(effective_type, 1)
    if weather == "sun":
        return {"fire": 1.5, "water": 0.5}.get(effective_type, 1)
    return 1


def move_profile(
    move: Move,
    weather: str = "clear",
    attacker_status: str = "none",
    defender_status: str = "none",
    attacker_ability: str | None = None,
    defender_ability: str | None = None,
) -> MoveProfile:
    if normalize_ability(attacker_ability) == "normalize":
        move_type: str | None = "normal"
    elif move.name == "weather-ball" and weather != "clear":
        move_type = WEATHER_BALL_TYPES.get(weather, move.type)
    else:
        move_type = move.type
    return MoveProfile(
        type=move_type,
        power=_effective_power(
            move,
            weather,
            effective_status(attacker_status, attacker_ability),
            effective_status(defender_status, defender_ability),
        ),
        weather_multiplier=_weather_damage_multiplier(move, move_type, weather) if move_type else 1,
    )


def _active_defender_ability(attacker_ability: str | None, defender_ability: str | None) -> str | None:
    """Defender ability as seen by the move, i.e. None when Mold Breaker ignores it."""
    if normalize_ability(attacker_ability) in MOLD_BREAKER_ABILITIES:
        return None
    return normalize_ability(defender_ability)


def _ability_blocks_move(
    move: Move,
    effective_type: str,
    type_effectiveness: float,
    attacker_ability: str | None,
    defender_ability: str | None,
) -> str | None:
    ability = _active_defender_ability(attacker_ability, defender_ability)
    if ability is None:
        return None
    blocked = (
        ABILITY_TYPE_IMMUNITIES.get(ability) == effective_type.lower()
        or (ability == "wind-rider" and move.name in WIND_MOVES)
        or (ability == "soundproof" and move.name in SOUND_MOVES)
        or (ability == "wonder-guard" and type_effectiveness <= 1)
    )
    return ability if blocked else None


def adjusted_type_effectiveness(
    move: Move,
    effective_type: str,
    base_effectiveness: float,
    attacker_ability: str | None,
    defender_ability: str | None,
) -> float:
    effectiveness = base_effectiveness
    if (
        normalize_ability(attacker_ability) == "scrappy"
        and effectiveness == 0
        and effective_type in ("normal", "fighting")
    ):
        effectiveness = 1
    blocked = _ability_blocks_move(
        move, effective_type, effectiveness, attacker_ability, defender_ability
    )
    return 0 if blocked else effectiveness


def _ability_modifiers(
    move: Move,
    effective_type: str,
    type_effectiveness: float,
    weather: str,
    attacker_ability: str | None,
    defender_ability: str | None,
) -> tuple[AbilityModifier, ...]:
    attacker = normalize_ability(attacker_ability)
    defender = _active_defender_ability(attacker_ability, defender_ability)
    move_type = effective_type.lower()
    modifiers: list[AbilityModifier] = []

    if attacker == "hustle" and (move.category or "").lower() == "physical":
        modifiers.append(AbilityModifier(attacker, "attacker", 1.5))
    if attacker == "tinted-lens" and 0 < type_effectiveness < 1:
        modifiers.append(AbilityModifier(attacker, "attacker", 2))
    if attacker == "sand-force" and weather == "sandstorm" and move_type in SANDSTORM_IMMUNE_TYPES:
        modifiers.append(AbilityModifier(attacker, "attacker", 1.3))

    if defender == "thick-fat" and move_type in ("fire", "ice"):
        modifiers.append(AbilityModifier(defender, "defender", 0.5))
    if defender == "dry-skin" and move_type == "fire":
        modifiers.append(AbilityModifier(defender, "defender", 1.25))
    if defender == "solid-rock" and type_effectiveness > 1:
        modifiers.append(AbilityModifier(defender, "defender", 0.75))
    return tuple(modifiers)


def _roll_damage(
    base_damage: int,
    roll: int,
    has_stab: bool,
    type_effectiveness: float,
    weather_multiplier: float,
    critical_multiplier: float,
    status_multiplier: float,
    ability_modifiers: tuple[AbilityModifier, ...],
    item_multipliers: tuple[float, ...],
) -> int:
    if type_effectiveness == 0:
        return 0
    damage = base_damage
    if weather_multiplier == 1.5:
        damage = _apply_modifier(damage, STAB_MODIFIER)
    elif weather_multiplier == 0.5:
        damage = _apply_modifier(damage, MODIFIER_HALF)
    if critical_multiplier != 1:
        damage = _apply_decimal_modifier(damage, critical_multiplier)
    damage = damage * roll // 100
    if has_stab:
        damage = _apply_modifier(damage, STAB_MODIFIER)
    damage = math.floor(damage * type_effectiveness)
    if status_multiplier == 0.5:
        damage = _apply_modifier(damage, MODIFIER_HALF)
    for modifier in ability_modifiers:
        damage = _apply_decimal_modifier(damage, modifier.multiplier)
    for multiplier in item_multipliers:
        damage = _apply_decimal_modifier(damage, multiplier)
    return max(1, damage)


def weather_residual_damage(pokemon: Pokemon, hp: int, weather: str, ability: str | None) -> int:
    normalized = normalize_ability(ability)
    if weather == "sandstorm":
        immune = normalized in SANDSTORM_DAMAGE_IMMUNE_ABILITIES or any(
            _has_type(pokemon, name) for name in SANDSTORM_IMMUNE_TYPES
        )
    elif weather == "hail":
        immune = normalized in HAIL_DAMAGE_IMMUNE_ABILITIES or _has_type(pokemon, "ice")
    else:
        return 0
    return 0 if immune else max(1, hp // 16)


def status_residual_damage(hp: int, status: str, ability: str | None) -> int:
    normalized = normalize_ability(ability)
    if normalized == "magic-guard":
        return 0
    if normalized == "poison-heal" and status in POISON_STATUSES:
        return -max(1, hp // 8)
    divisor = {"burn": 16, "poison": 8, "toxic": 16}.get(status)
    return max(1, hp // divisor) if divisor else 0


def ability_residual_damage(hp: int, weather: str, ability: str | None) -> int:
    """Positive values hurt, negative values heal."""
    divisor = {
        ("rain", "rain-dish"): -16,
        ("rain", "dry-skin"): -8,
        ("hail", "ice-body"): -16,
        ("sun", "dry-skin"): 8,
        ("sun", "solar-power"): 8,
    }.get((weather, normalize_ability(ability)))
    if divisor is None:
        return 0
    amount = max(1, hp // abs(divisor))
    return amount if divisor > 0 else -amount


def item_residual_damage(pokemon: Pokemon, hp: int, item: HeldItem | None, ability: str | None) -> int:
    """Positive values hurt, negative values heal."""
    if item is None or item.name not in ("leftovers", "black-sludge"):
        return 0
    if item.name == "leftovers" or _has_type(pokemon, "poison"):
        return -max(1, hp // 16)
    return 0 if normalize_ability(ability) == "magic-guard" else max(1, hp // 8)


def entry_hazard_damage(pokemon: Pokemon, hp: int, settings: SideSettings) -> tuple[int, int]:
    """(spikes, stealth rock) damage taken on switch-in."""
    ability = normalize_ability(settings.ability)
    item = held_item(pokemon, settings)
    item_name = item.name if item else None
    if ability == "magic-guard" or item_name == "reinforced-boots":
        return 0, 0
    layers = min(3, max(0, settings.spikes))
    grounded = not _has_type(pokemon, "flying") and ability != "levitate"
    grounded = grounded and item_name != "air-balloon"
    spikes = max(1, hp // {1: 8, 2: 6, 3: 4}[layers]) if layers and grounded else 0
    rock = 0
    if settings.stealth_rock:
        rock = max(1, math.floor(hp * type_multiplier("rock", pokemon.types) / 8))
    return spikes, rock


def current_hp(max_hp: int, percent: float) -> int:
    return max(1, math.floor(max_hp * min(100, max(1, percent)) / 100))


def _fixed_damage_rolls(
    move: Move,
    attacker_level: int,
    defender_level: int,
    attacker_hp: int,
    defender_hp: int,
    type_effectiveness: float,
) -> tuple[str, tuple[int, ...]] | None:
    name = move.name
    if name in RETALIATION_MOVES:
        return None
    if type_effectiveness == 0:
        return ("ohko" if name in OHKO_MOVES else "fixed"), (0,)
    fixed = {
        "dragon-rage": 40,
        "sonic-boom": 20,
        "night-shade": attacker_level,
        "seismic-toss": attacker_level,
        "super-fang": max(1, defender_hp // 2),
        "endeavor": max(0, defender_hp - attacker_hp),
        "final-gambit": attacker_hp,
    }.get(name)
    if fixed is not None:
        return "fixed", (fixed,)
    if name == "psywave":
        low = max(1, attacker_level // 2)
        return "variable", tuple(range(low, max(low, attacker_level * 3 // 2) + 1))
    if name in OHKO_MOVES:
        return "ohko", (0 if defender_level > attacker_level else defender_hp,)
    return None


def _ko_chances(
    rolls: tuple[int, ...],
    max_hp: int,
    hp: int,
    hazard_damage: int,
    survives: bool,
    residual: int,
    second_rolls: tuple[int, ...],
    berry_heal: int,
    berry_threshold: float,
) -> tuple[float, float]:
    """`survives`: Sturdy or Focus Sash holds on at 1 HP. `second_rolls` can differ from the
    first hit's when it used up a gem or berry."""
    hp_after_hazards = max(0, hp - hazard_damage)
    if hp_after_hazards <= 0:
        ohko = len(rolls)
    elif survives:
        ohko = 0
    else:
        ohko = sum(1 for damage in rolls if damage >= hp_after_hazards)

    two_hko = 0
    for first in rolls:
        first_hit = max_hp - 1 if survives and first >= max_hp else first
        taken = hazard_damage + first_hit
        if taken < hp and hp - taken <= berry_threshold:
            taken = max(0, taken - berry_heal)
        taken = hp if taken >= hp else min(hp, max(0, taken + residual))
        two_hko += sum(1 for second in second_rolls if taken + second >= hp)
    return ohko / len(rolls) * 100, two_hko / (len(rolls) * len(second_rolls)) * 100


def calculate_move_damage(
    attacker: Pokemon,
    defender: Pokemon,
    move: Move,
    attacker_settings: SideSettings,
    defender_settings: SideSettings,
    *,
    weather: str = "clear",
    critical: bool = False,
    ko_chances: bool = True,
) -> DamageCalculation | None:
    """Damage of one hit, or None when the move deals no computable damage.

    `ko_chances=False` skips the comparatively slow KO odds and leaves them at 0.
    """
    attacker_ability = normalize_ability(attacker_settings.ability)
    defender_ability = normalize_ability(defender_settings.ability)
    if weather_is_suppressed(attacker_ability, defender_ability):
        weather = "clear"

    attacker_status = effective_status(attacker_settings.status, attacker_ability)
    defender_status = effective_status(defender_settings.status, defender_ability)
    profile = move_profile(
        move, weather, attacker_status, defender_status, attacker_ability, defender_ability
    )
    if profile.power is None or profile.type is None:
        return None

    attacker_item = held_item(attacker, attacker_settings)
    defender_item = held_item(defender, defender_settings)
    move_type = profile.type.lower()
    power = profile.power
    gem_used = attacker_item is not None and attacker_item.gem == move_type and not move.true_damage
    if move.name == "acrobatics" and attacker_settings.item is not None and not gem_used:
        # The shared profile assumes the empty-handed power.
        power //= 2

    visible_defender_ability = _active_defender_ability(attacker_ability, defender_ability)
    critical_blocked_by = (
        visible_defender_ability
        if critical and visible_defender_ability in CRITICAL_PREVENTING_ABILITIES
        else None
    )
    critical = critical and critical_blocked_by is None
    critical_multiplier = (2.25 if attacker_ability == "sniper" else 1.5) if critical else 1

    max_hp = calculate_stat(defender, "hp", defender_settings)
    hp = current_hp(max_hp, defender_settings.current_hp_percent)
    base_effectiveness = type_multiplier(profile.type, defender.types)
    effectiveness = adjusted_type_effectiveness(
        move, profile.type, base_effectiveness, attacker_ability, defender_ability
    )
    blocked_by = _ability_blocks_move(
        move, profile.type, base_effectiveness, attacker_ability, defender_ability
    )
    item_blocked = (
        move_type == "ground"
        and effectiveness > 0
        and defender_item is not None
        and defender_item.name == "air-balloon"
    )
    if item_blocked:
        effectiveness = 0
    if effectiveness == 0:
        gem_used = False
    resist_berry_used = (
        defender_item is not None
        and defender_item.resists == move_type
        and (effectiveness > 1 or (move_type == "normal" and effectiveness > 0))
        and not move.true_damage
    )
    spikes, stealth_rock = entry_hazard_damage(defender, max_hp, defender_settings)
    hazards = min(hp, spikes + stealth_rock)
    weather_residual = weather_residual_damage(defender, max_hp, weather, defender_ability)
    status_residual = status_residual_damage(max_hp, defender_status, defender_ability)
    ability_residual = ability_residual_damage(max_hp, weather, defender_ability)
    item_residual = item_residual_damage(defender, max_hp, defender_item, defender_ability)

    attack_stat = defense_stat = 0
    attack_name, defense_name = "fixed", "hp"
    stab: float = 1
    weather_multiplier: float = 1
    status_multiplier: float = 1
    modifiers: tuple[AbilityModifier, ...] = ()
    item_multipliers: tuple[float, ...] = ()
    power_multiplier: float = 1
    sturdy_blocks_ohko_move = False

    if move.true_damage:
        attacker_hp = current_hp(
            calculate_stat(attacker, "hp", attacker_settings),
            attacker_settings.current_hp_percent,
        )
        fixed = _fixed_damage_rolls(
            move,
            attacker_settings.level,
            defender_settings.level,
            attacker_hp,
            hp,
            effectiveness,
        )
        if fixed is None:
            return None
        kind, rolls = fixed
        critical, critical_multiplier, critical_blocked_by = False, 1, None
        sturdy_blocks_ohko_move = (
            kind == "ohko" and max(rolls) > 0 and visible_defender_ability == "sturdy"
        )
        if sturdy_blocks_ohko_move:
            rolls = (0,)
    else:
        kind = "standard"
        stat_names = _move_stat_names(move)
        if stat_names is None:
            return None
        attack_name, defense_name = stat_names
        source, source_settings = attacker, attacker_settings
        if attack_name == "target-attack":
            attack_name = "attack"
            source, source_settings = defender, defender_settings
        if critical and source_settings.stages.get(attack_name, 0) < 0:
            source_settings = replace(
                source_settings, stages={**source_settings.stages, attack_name: 0}
            )
        guard_settings = defender_settings
        if critical and guard_settings.stages.get(defense_name, 0) > 0:
            guard_settings = replace(
                guard_settings, stages={**guard_settings.stages, defense_name: 0}
            )
        attack_stat = calculate_stat(
            source, attack_name, source_settings, weather, apply_status=False
        )
        defense_stat = calculate_stat(
            defender, defense_name, guard_settings, weather, apply_status=False
        )
        if attack_stat <= 0 or defense_stat <= 0:
            return None

        has_stab = _has_type(attacker, profile.type.lower())
        stab = 1.5 if has_stab else 1
        weather_multiplier = profile.weather_multiplier
        if (
            attacker_status == "burn"
            and (move.category or "").lower() == "physical"
            and move.name != "facade"
            and attacker_ability != "guts"
        ):
            status_multiplier = 0.5
        modifiers = _ability_modifiers(
            move, profile.type, effectiveness, weather, attacker_ability, defender_ability
        )
        if attacker_item is not None:
            power_multiplier = (
                1.5
                if gem_used
                else attacker_item.type_power.get(move_type, 1)
                * attacker_item.category_power.get((move.category or "").lower(), 1)
            )
            if power_multiplier != 1:
                power = _apply_decimal_modifier(power, power_multiplier)
            item_multipliers += (attacker_item.damage,)
            if effectiveness > 1:
                item_multipliers += (attacker_item.super_effective_damage,)
        if resist_berry_used:
            item_multipliers += (0.5,)
        item_multipliers = tuple(value for value in item_multipliers if value != 1)
        level_factor = 2 * attacker_settings.level // 5 + 2
        base_damage = level_factor * power * attack_stat // defense_stat // 50 + 2
        rolls = tuple(
            _roll_damage(
                base_damage,
                roll,
                has_stab,
                effectiveness,
                weather_multiplier,
                critical_multiplier,
                status_multiplier,
                modifiers,
                item_multipliers,
            )
            for roll in RANDOM_ROLLS
        )

    knocked_out_from_full = hp == max_hp and hazards == 0 and max(rolls) >= max_hp
    sturdy_blocked = sturdy_blocks_ohko_move or (
        visible_defender_ability == "sturdy" and knocked_out_from_full
    )
    sash_blocked = (
        not sturdy_blocked
        and knocked_out_from_full
        and defender_item is not None
        and defender_item.name == "focus-sash"
    )
    ohko = two_hko = 0.0
    if ko_chances:
        second_rolls = rolls
        if gem_used or resist_berry_used:
            second = calculate_move_damage(
                attacker,
                defender,
                move,
                replace(attacker_settings, item=None) if gem_used else attacker_settings,
                replace(defender_settings, item=None) if resist_berry_used else defender_settings,
                weather=weather,
                critical=critical,
                ko_chances=False,
            )
            second_rolls = second.rolls if second else rolls
        eats_berry = defender_item is not None and (
            defender_item.name == "sitrus-berry"
            or (defender_item.name == "enigma-berry" and effectiveness > 1)
        )
        ohko, two_hko = _ko_chances(
            rolls,
            max_hp,
            hp,
            hazards,
            sturdy_blocked or sash_blocked,
            weather_residual + status_residual + ability_residual + item_residual,
            second_rolls,
            max(1, max_hp // 4) if eats_berry else 0,
            max_hp / 2 if eats_berry and defender_item.name == "sitrus-berry" else max_hp,
        )

    return DamageCalculation(
        kind=kind,
        attacker_stat=attack_stat,
        defender_stat=defense_stat,
        attack_stat_name=attack_name,
        defense_stat_name=defense_name,
        defender_hp=max_hp,
        defender_current_hp=hp,
        effective_power=power,
        effective_type=profile.type,
        weather=weather,
        weather_multiplier=weather_multiplier,
        critical=critical,
        critical_multiplier=critical_multiplier,
        critical_blocked_by=critical_blocked_by,
        status_damage_multiplier=status_multiplier,
        ability_modifiers=modifiers,
        ability_blocked_by=blocked_by,
        sturdy_blocked_ohko=sturdy_blocked,
        sash_blocked_ohko=sash_blocked,
        item_multiplier=power_multiplier * math.prod(item_multipliers),
        gem_used=gem_used,
        resist_berry_used=resist_berry_used,
        item_blocked=item_blocked,
        spikes_damage=spikes,
        stealth_rock_damage=stealth_rock,
        entry_hazard_damage=hazards,
        weather_residual_damage=weather_residual,
        status_residual_damage=status_residual,
        ability_residual_damage=ability_residual,
        item_residual_damage=item_residual,
        stab=stab,
        type_effectiveness=effectiveness,
        rolls=rolls,
        ohko_chance=ohko,
        two_hko_chance=two_hko,
    )
