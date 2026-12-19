from __future__ import annotations

import itertools
import random
from dataclasses import dataclass, replace
from functools import lru_cache

from app.battle import damage as engine
from app.battle.duel import DUEL_ABILITIES, Combatant, Duel, DuelResult, resolve_weather
from app.battle.items import ITEMS, HeldItem
from app.battle.move_effects import (
    MULTI_HIT_MOVES,
    NOT_SIMULATED,
    TWO_HIT_MOVES,
    VARIABLE_POWER_MOVES,
)
from app.battle.natures import NATURES
from app.schemas.battle import MoveRules, PokemonBuild
from app.schemas.domain import Move, Pokemon, PokemonMove
from app.services.lookup import InvalidRequest, LookupFailed, NameIndex
from app.services.pokemon_service import PokemonService

TEAM_ITERATIONS = 60
WIN_THRESHOLD = 65
BATTLE_TEAM_SIZE = 6

# Damage abilities present in the dataset that the shared damage engine does not apply.
UNMODELED_DAMAGE_ABILITIES = {
    "adaptability",
    "analytic",
    "blaze",
    "competitive",
    "overgrow",
    "protean",
    "reckless",
    "rivalry",
    "sheer-force",
    "swarm",
    "technician",
    "torrent",
    "toxic-boost",
}

ENGINE_ABILITIES = frozenset(
    set(engine.ABILITY_TYPE_IMMUNITIES)
    | engine.WEATHER_SUPPRESSING_ABILITIES
    | set(engine.WEATHER_SETTING_ABILITIES)
    | engine.MOLD_BREAKER_ABILITIES
    | engine.CRITICAL_PREVENTING_ABILITIES
    | engine.SANDSTORM_DAMAGE_IMMUNE_ABILITIES
    | engine.HAIL_DAMAGE_IMMUNE_ABILITIES
    | {
        "chlorophyll",
        "guts",
        "huge-power",
        "hustle",
        "marvel-scale",
        "normalize",
        "poison-heal",
        "pure-power",
        "quick-feet",
        "rain-dish",
        "scrappy",
        "simple",
        "sniper",
        "solar-power",
        "solid-rock",
        "soundproof",
        "sturdy",
        "swift-swim",
        "thick-fat",
        "tinted-lens",
        "wind-rider",
        "wonder-guard",
    }
)
SIMULATED_ABILITIES = ENGINE_ABILITIES | DUEL_ABILITIES

SIMULATION_LIMITS = (
    "1v1 damage race at fixed positions: no switching, status or setup moves, "
    "flinches or other chance-based secondary effects. Treat win rates as matchup "
    "indicators, not battle predictions."
)


@dataclass(frozen=True)
class ResolvedBuild:
    pokemon: Pokemon
    settings: engine.SideSettings
    nature: str | None
    moves: tuple[PokemonMove, ...]
    moves_given: bool
    assumptions: tuple[str, ...]

    def with_ability(self, ability: str | None) -> engine.SideSettings:
        return replace(self.settings, ability=ability)


def _is_damaging(move: Move) -> bool:
    return bool(move.type and move.power and (move.category or "").lower() != "status")


def _percent(value: float | None) -> float | None:
    return None if value is None else round(value, 1)


def learn_sources(move: PokemonMove, rules: MoveRules) -> list[str]:
    """How the move can be learned under the rules, e.g. ["level-up 32", "tm"]."""
    sources = []
    for entry in move.methods:
        if entry.method == "level-up":
            if rules.level_cap is not None and (entry.level is None or entry.level > rules.level_cap):
                continue
            sources.append(f"level-up {entry.level}" if entry.level is not None else "level-up")
            continue
        if rules.exclude_tutor and entry.method == "tutor":
            continue
        if rules.exclude_egg and entry.method in ("egg", "special-egg"):
            continue
        sources.append(entry.method)
    return sources


class BattleService:
    """Resolves loosely specified builds and runs damage, duel and team simulations."""

    def __init__(self, pokemon_service: PokemonService) -> None:
        self.pokemon_service = pokemon_service
        repository = pokemon_service.repository

        self.pokemon_index: NameIndex[Pokemon] = NameIndex("Pokemon")
        for pokemon in repository.pokemon:
            self.pokemon_index.add(pokemon.name, pokemon)
        for pokemon in repository.pokemon:
            self.pokemon_index.add(pokemon.name.split("-")[0], pokemon)

        self.move_index: NameIndex[str] = NameIndex("move")
        for move in repository.moves:
            self.move_index.add(move.name, move.name)
        for move in repository.moves:
            self.move_index.add(move.display_name, move.name)
            self.move_index.add(repository.it_move_display_by_slug.get(move.name), move.name)
        for alias, move in repository.moves_by_name.items():
            self.move_index.add(alias, move.name)

        self.item_index: NameIndex[HeldItem] = NameIndex("held item")
        for item in ITEMS.values():
            self.item_index.add(item.name, item)
        for item in ITEMS.values():
            for alias in (item.italian, *item.aliases):
                self.item_index.add(alias, item)

        # Bound per instance: the dataset is immutable once loaded.
        self.learnset = lru_cache(maxsize=None)(self._learnset)

    # ── Lookups ─────────────────────────────────────────────────────────────

    def find_pokemon(self, identifier: str | int) -> Pokemon:
        text = str(identifier).strip().lstrip("#")
        if text.isdigit():
            pokemon = self.pokemon_service.get_pokemon(int(text))
            if pokemon is None:
                raise InvalidRequest(f"No data for dex number {int(text)}. {self.coverage}")
            return pokemon
        try:
            return self.pokemon_index.find(text)
        except LookupFailed as exc:
            raise LookupFailed(f"{exc} {self.coverage}") from exc

    @property
    def coverage(self) -> str:
        total = len(self.pokemon_service.repository.pokemon)
        return (
            f"This dataset covers {total} Pokemon for Hoenn play, not the whole game: "
            "a missing Pokemon can still exist in PokeMMO."
        )

    def find_move(self, name: str) -> Move:
        return self.pokemon_service.repository.moves_by_name[self.move_index.find(name)]

    def _learnset(self, pokemon_id: int) -> dict[str, PokemonMove]:
        """Learnable moves keyed by the canonical slug used in moves.json."""
        moves = {}
        for move in self.pokemon_service.list_pokemon_moves(pokemon_id):
            try:
                slug = self.move_index.find(move.name) if move.type else move.name
            except LookupFailed:
                slug = move.name
            moves[slug] = move.model_copy(update={"name": slug})
        return moves

    def legal_moves(self, pokemon: Pokemon, rules: MoveRules) -> list[PokemonMove]:
        return [move for move in self.learnset(pokemon.id).values() if learn_sources(move, rules)]

    # ── Builds ──────────────────────────────────────────────────────────────

    def resolve(
        self, build: PokemonBuild, rules: MoveRules, attacking_with: Move | None = None
    ) -> ResolvedBuild:
        """Fill in unknown details. `attacking_with` steers the assumed spread."""
        pokemon = self.find_pokemon(build.pokemon)
        assumptions: list[str] = []

        level = build.level or rules.level_cap or engine.DEFAULT_LEVEL
        if build.level is None:
            assumptions.append(f"level {level}")

        ability = self._resolve_ability(pokemon, build.ability)
        item = self.item_index.find(build.item) if build.item else None
        if item is None:
            assumptions.append("no held item")
        moves = self._resolve_moves(pokemon, build.moves, rules)

        evs = build.evs.by_stat() if build.evs else {}
        nature = self._resolve_nature(build.nature)
        if build.evs is None and build.nature is None:
            known_moves = (attacking_with,) if attacking_with else moves if build.moves else ()
            attack_stat = self._preferred_attack(pokemon, known_moves)
            evs = {attack_stat: 252, "speed": 252, "hp": 4}
            nature = "adamant" if attack_stat == "attack" else "modest"
            assumptions.append(f"252 {attack_stat} / 252 speed / 4 hp EVs, {nature} nature")
        elif build.evs is None:
            assumptions.append("0 EVs")
        elif nature is None:
            assumptions.append("neutral nature")
        if build.moves is None:
            assumptions.append("any legal move")

        increased, decreased = NATURES[nature] if nature else (None, None)
        return ResolvedBuild(
            pokemon=pokemon,
            settings=engine.SideSettings(
                level=level,
                ivs=build.ivs.by_stat() if build.ivs else {},
                evs=evs,
                stages=build.stages.by_stat() if build.stages else {},
                current_hp_percent=build.current_hp_percent,
                increased_stat=increased,
                decreased_stat=decreased,
                status=build.status,
                ability=ability,
                item=item.name if item else None,
                spikes=build.spikes,
                stealth_rock=build.stealth_rock,
            ),
            nature=nature,
            moves=moves,
            moves_given=build.moves is not None,
            assumptions=tuple(assumptions),
        )

    def _resolve_ability(self, pokemon: Pokemon, name: str | None) -> str | None:
        if name is None:
            return pokemon.abilities[0].name if len(pokemon.abilities) == 1 else None
        index: NameIndex[str] = NameIndex("ability")
        localized = self.pokemon_service.repository.it_ability_display_by_slug
        for ability in pokemon.abilities:
            index.add(ability.name, ability.name)
            index.add(ability.display_name, ability.name)
            index.add(localized.get(ability.name.lower()), ability.name)
        try:
            return index.find(name)
        except LookupFailed as exc:
            options = ", ".join(ability.name for ability in pokemon.abilities)
            raise InvalidRequest(f"{pokemon.name} cannot have '{name}'. Abilities: {options}.") from exc

    def _resolve_nature(self, name: str | None) -> str | None:
        if name is None:
            return None
        nature = name.strip().lower()
        if nature not in NATURES:
            raise InvalidRequest(f"Unknown nature '{name}'. Natures: {', '.join(NATURES)}.")
        return nature

    def _resolve_moves(
        self, pokemon: Pokemon, names: list[str] | None, rules: MoveRules
    ) -> tuple[PokemonMove, ...]:
        if names is None:
            return tuple(self.legal_moves(pokemon, rules))
        return tuple(self._legal_move(pokemon, name, rules) for name in dict.fromkeys(names))

    def _legal_move(self, pokemon: Pokemon, name: str, rules: MoveRules) -> PokemonMove:
        slug = self.move_index.find(name)
        move = self.learnset(pokemon.id).get(slug)
        if move is None:
            raise InvalidRequest(f"{pokemon.name} cannot learn {slug} in PokeMMO.")
        if not learn_sources(move, rules):
            raise InvalidRequest(f"{pokemon.name} cannot use {slug} under the given move rules.")
        return move

    @staticmethod
    def _preferred_attack(pokemon: Pokemon, moves: tuple[Move, ...]) -> str:
        categories = [move.category for move in moves if _is_damaging(move)]
        physical, special = categories.count("physical"), categories.count("special")
        if physical == special:
            stats = pokemon.stats
            return (
                "attack"
                if stats.get("attack", 0) >= stats.get("special-attack", 0)
                else "special-attack"
            )
        return "attack" if physical > special else "special-attack"

    def describe(self, build: ResolvedBuild, weather: str = "clear") -> dict:
        settings = build.settings
        summary = {
            "pokemon": build.pokemon.name,
            "types": build.pokemon.types,
            "level": settings.level,
            "ability": settings.ability or [ability.name for ability in build.pokemon.abilities],
            **({"item": settings.item} if settings.item else {}),
            "nature": build.nature or "neutral",
            "evs": {stat: value for stat, value in settings.evs.items() if value},
            "stats": {
                stat: engine.calculate_stat(build.pokemon, stat, settings, weather)
                for stat in build.pokemon.stats
            },
        }
        if build.moves_given:
            summary["moves"] = [move.name for move in build.moves]
        if build.assumptions:
            summary["assumed"] = list(build.assumptions)
        return summary

    # ── Damage ──────────────────────────────────────────────────────────────

    def calculate_damage(
        self,
        attacker_build: PokemonBuild,
        defender_build: PokemonBuild,
        move_name: str,
        weather: str | None = None,
        critical: bool = False,
        power_override: int | None = None,
        type_override: str | None = None,
    ) -> dict:
        rules = MoveRules()
        move: Move = self._legal_move(self.find_pokemon(attacker_build.pokemon), move_name, rules)
        attacker = self.resolve(attacker_build, rules, attacking_with=move)
        defender = self.resolve(defender_build, rules)
        if not _is_damaging(move):
            raise InvalidRequest(f"{move.name} deals no direct damage.")
        if move.name in VARIABLE_POWER_MOVES and power_override is None:
            raise InvalidRequest(
                f"{move.name} has variable base power that the dataset does not store. "
                "Work out its power for this situation and pass power_override "
                "(e.g. 102 for Return at maximum happiness)."
            )
        updates: dict[str, object] = {}
        if power_override is not None:
            updates["power"] = power_override
        if type_override is not None:
            updates["type"] = type_override.strip().lower()
        move = move.model_copy(update=updates)

        results = []
        for mine, theirs in self._ability_scenarios(attacker, defender, ENGINE_ABILITIES):
            attacker_settings = attacker.with_ability(mine)
            defender_settings = defender.with_ability(theirs)
            scenario_weather = resolve_weather(
                weather,
                Combatant(attacker.pokemon, attacker_settings, ()),
                Combatant(defender.pokemon, defender_settings, ()),
            )
            result = engine.calculate_move_damage(
                attacker.pokemon,
                defender.pokemon,
                move,
                attacker_settings,
                defender_settings,
                weather=scenario_weather,
                critical=critical,
            )
            if result is None:
                raise InvalidRequest(
                    f"{move.name} deals no computable damage in this situation "
                    "(it depends on damage taken, or its condition is not met)."
                )
            results.append(self._describe_damage(mine, theirs, result))

        notes = [
            *self._ability_notes(attacker),
            *self._item_notes(attacker),
            *self._item_notes(defender),
        ]
        if move.category == "physical" and "intimidate" in self._ability_names(defender):
            notes.append("Intimidate is not applied here; pass attacker stages.attack = -1 for it.")
        if move.name in NOT_SIMULATED and move.name not in VARIABLE_POWER_MOVES:
            notes.append(f"{move.name}: {NOT_SIMULATED[move.name]}; figures are for a connecting hit.")
        if hits_note := _multi_hit_note(move):
            notes.append(hits_note)
        return {
            "move": {
                "name": move.name,
                "category": move.category,
                "accuracy": move.accuracy,
                "priority": move.priority or 0,
            },
            "attacker": self.describe(attacker),
            "defender": self.describe(defender),
            "results": results,
            "notes": notes,
        }

    @staticmethod
    def _describe_damage(mine: str | None, theirs: str | None, result: engine.DamageCalculation) -> dict:
        details: dict[str, object] = {
            "attacker_ability": mine,
            "defender_ability": theirs,
            "damage": [result.min_damage, result.max_damage],
            "percent": [_percent(result.min_percent), _percent(result.max_percent)],
            "ohko_chance": _percent(result.ohko_chance),
            "two_hko_chance": _percent(result.two_hko_chance),
            "defender_hp": [result.defender_current_hp, result.defender_hp],
            "type": result.effective_type,
            "power": result.effective_power,
            "type_effectiveness": result.type_effectiveness,
            "stab": result.stab > 1,
            "weather": result.weather,
            "rolls": list(result.rolls),
        }
        optional = {
            "blocked_by_ability": result.ability_blocked_by,
            "critical_blocked_by": result.critical_blocked_by,
            "blocked_by_item": result.item_blocked,
            "survives_with_sturdy": result.sturdy_blocked_ohko,
            "survives_with_focus_sash": result.sash_blocked_ohko,
            "item_multiplier": round(result.item_multiplier, 3) if result.item_multiplier != 1 else 0,
            "first_hit_uses_up_item": result.gem_used or result.resist_berry_used,
            "entry_hazard_damage": result.entry_hazard_damage,
            "end_of_turn_damage": result.weather_residual_damage
            + result.status_residual_damage
            + result.ability_residual_damage
            + result.item_residual_damage,
            "ability_modifiers": {item.ability: item.multiplier for item in result.ability_modifiers},
        }
        details.update({key: value for key, value in optional.items() if value})
        return details

    # ── Duels ───────────────────────────────────────────────────────────────

    def simulate_duel(
        self,
        mine: PokemonBuild,
        theirs: PokemonBuild,
        rules: MoveRules,
        weather: str | None = None,
        iterations: int = 500,
        seed: int | None = None,
    ) -> dict:
        me, foe = self.resolve(mine, rules), self.resolve(theirs, rules)
        rng = random.Random(seed)
        scenarios = []
        for my_ability, their_ability in self._ability_scenarios(me, foe):
            result = self._duel(me, foe, my_ability, their_ability, weather, rng).run(iterations)
            scenarios.append(
                {
                    "my_ability": my_ability,
                    "opponent_ability": their_ability,
                    "win_rate": _percent(result.win_rate),
                    "draws": result.draws,
                    "average_turns": _percent(result.average_turns),
                    "speed": {"mine": result.speeds[0], "opponent": result.speeds[1]},
                    "weather": result.weather,
                    "hp_left_when_winning": {
                        "mine": _percent(result.average_winner_hp_percent[0]),
                        "opponent": _percent(result.average_winner_hp_percent[1]),
                    },
                    "moves_used": {
                        "mine": _rounded(result.moves_used[0]),
                        "opponent": _rounded(result.moves_used[1]),
                    },
                }
            )
        rates = [scenario["win_rate"] for scenario in scenarios]
        return {
            "mine": self.describe(me),
            "opponent": self.describe(foe),
            "win_rate": _percent(sum(rates) / len(rates)),
            "iterations_per_scenario": iterations,
            "scenarios": scenarios,
            "notes": [*self._build_notes(me), *self._build_notes(foe)],
            "limits": SIMULATION_LIMITS,
        }

    def _duel(
        self,
        me: ResolvedBuild,
        foe: ResolvedBuild,
        my_ability: str | None,
        their_ability: str | None,
        weather: str | None,
        rng: random.Random,
    ) -> Duel:
        return Duel(
            Combatant(me.pokemon, me.with_ability(my_ability), self._usable_moves(me)),
            Combatant(foe.pokemon, foe.with_ability(their_ability), self._usable_moves(foe)),
            weather,
            rng,
        )

    @staticmethod
    def _usable_moves(build: ResolvedBuild) -> tuple[Move, ...]:
        return tuple(
            move
            for move in build.moves
            if _is_damaging(move)
            and move.name not in NOT_SIMULATED
            and (build.moves_given or move.name not in engine.OHKO_MOVES)
        )

    def _ability_scenarios(
        self,
        me: ResolvedBuild,
        foe: ResolvedBuild,
        modeled: frozenset[str] = SIMULATED_ABILITIES,
    ) -> list[tuple[str | None, str | None]]:
        return list(
            itertools.product(
                self._distinct_abilities(me, modeled), self._distinct_abilities(foe, modeled)
            )
        )

    @staticmethod
    def _ability_names(build: ResolvedBuild) -> list[str]:
        if build.settings.ability:
            return [build.settings.ability]
        return [ability.name for ability in build.pokemon.abilities]

    def _distinct_abilities(self, build: ResolvedBuild, modeled: frozenset[str]) -> list[str | None]:
        """Possible abilities, keeping one of those that have no modeled effect."""
        relevant = modeled | engine.STATUS_PREVENTING_ABILITIES.get(build.settings.status, set())
        names = self._ability_names(build)
        inert = [name for name in names if name not in relevant]
        return [name for name in names if name in relevant] + inert[:1] or [None]

    def _ability_notes(self, build: ResolvedBuild) -> list[str]:
        return [
            f"{build.pokemon.name}'s {name} is not modeled and can raise real damage."
            for name in self._ability_names(build)
            if name in UNMODELED_DAMAGE_ABILITIES
        ]

    @staticmethod
    def _item_notes(build: ResolvedBuild) -> list[str]:
        name, holder = build.settings.item, build.pokemon.name
        if name is None:
            return []
        item = ITEMS[name]
        if not item.simulated:
            return [f"{holder}'s {name} is not simulated. Its effect: {item.effect}."]
        if not item.works_for(holder):
            return [f"{name} does nothing on {holder}. Its effect: {item.effect}."]
        return []

    def _build_notes(self, build: ResolvedBuild) -> list[str]:
        notes = [*self._ability_notes(build), *self._item_notes(build)]
        if build.moves_given:
            for move in build.moves:
                if not _is_damaging(move):
                    notes.append(f"{build.pokemon.name}'s {move.name} ignored: not a damaging move.")
                elif move.name in NOT_SIMULATED:
                    reason = NOT_SIMULATED[move.name]
                    notes.append(f"{build.pokemon.name}'s {move.name} ignored: {reason}.")
        return notes

    # ── Teams ───────────────────────────────────────────────────────────────

    def analyze_teams(
        self,
        my_team: list[PokemonBuild],
        opponent_team: list[PokemonBuild],
        rules: MoveRules,
        weather: str | None = None,
        seed: int | None = None,
    ) -> dict:
        mine = [self.resolve(build, rules) for build in my_team]
        theirs = [self.resolve(build, rules) for build in opponent_team]
        rng = random.Random(seed)
        my_labels, their_labels = _labels(mine), _labels(theirs)

        rates: list[list[float]] = []
        matchups = []
        for my_label, me in zip(my_labels, mine):
            row = []
            for their_label, foe in zip(their_labels, theirs):
                matchup, rate = self._team_matchup(me, foe, weather, rng)
                matchups.append({"mine": my_label, "opponent": their_label, **matchup})
                row.append(rate)
            rates.append(row)

        result = {
            "my_team": [{"id": label, **self.describe(b)} for label, b in zip(my_labels, mine)],
            "opponent_team": [
                {"id": label, **self.describe(b)} for label, b in zip(their_labels, theirs)
            ],
            "matchups": matchups,
            "my_team_summary": [
                {
                    "id": label,
                    "average_win_rate": _percent(sum(row) / len(row)),
                    "beats": [their_labels[i] for i, rate in enumerate(row) if rate >= WIN_THRESHOLD],
                    "loses_to": [
                        their_labels[i] for i, rate in enumerate(row) if rate <= 100 - WIN_THRESHOLD
                    ],
                }
                for label, row in zip(my_labels, rates)
            ],
            "opponent_threats": self._threats(rates, my_labels, their_labels),
            "notes": sorted(
                {note for build in [*mine, *theirs] for note in self._build_notes(build)}
            ),
            "limits": SIMULATION_LIMITS,
        }
        if len(mine) > BATTLE_TEAM_SIZE:
            result["suggested_six"] = [my_labels[i] for i in _best_six(rates)]
        return result

    def _team_matchup(
        self,
        me: ResolvedBuild,
        foe: ResolvedBuild,
        weather: str | None,
        rng: random.Random,
    ) -> tuple[dict, float]:
        """Compact summary of one pairing plus its average win rate."""
        rates: dict[str, int] = {}
        details: dict = {}
        for my_ability, their_ability in self._ability_scenarios(me, foe):
            duel = self._duel(me, foe, my_ability, their_ability, weather, rng)
            result = duel.run(TEAM_ITERATIONS)
            rates[f"{my_ability} vs {their_ability}"] = round(result.win_rate)
            if not details:
                details = {
                    "speed": list(result.speeds),
                    "my_move": self._main_move(duel, result, 0),
                    "opponent_move": self._main_move(duel, result, 1),
                }
        average = sum(rates.values()) / len(rates)
        matchup = {"win_rate": round(average), "outcome": _outcome(average), **details}
        if len({_outcome(rate) for rate in rates.values()}) > 1:
            matchup["win_rate_by_ability"] = rates
        return matchup, average

    @staticmethod
    def _main_move(duel: Duel, result: DuelResult, index: int) -> str | None:
        """Most used move with its damage on a fresh target, e.g. "surf 2x 61-72% (2HKO 100%)"."""
        name = next(iter(result.moves_used[index]), None)
        move = next((move for move in duel.moves[index] if move.name == name), None)
        move = move or duel.opening_move(index)
        if move is None:
            return None
        attacker, defender = duel.sides[index], duel.sides[1 - index]
        hit = engine.calculate_move_damage(
            attacker.pokemon,
            defender.pokemon,
            move,
            duel.opening_settings(index),
            duel.opening_settings(1 - index),
            weather=duel.weather,
        )
        if hit is None:
            return move.name
        chance = (
            f"OHKO {hit.ohko_chance:.0f}%" if hit.ohko_chance else f"2HKO {hit.two_hko_chance:.0f}%"
        )
        hits = " per hit" if _multi_hit_note(move) else ""
        return (
            f"{move.name} {hit.type_effectiveness:g}x "
            f"{hit.min_percent:.0f}-{hit.max_percent:.0f}%{hits} ({chance})"
        )

    @staticmethod
    def _threats(rates: list[list[float]], my_labels: list[str], their_labels: list[str]) -> list[dict]:
        threats = []
        for column, label in enumerate(their_labels):
            ranked = sorted(
                ((row[column], my_labels[i]) for i, row in enumerate(rates)), reverse=True
            )
            threats.append(
                {
                    "id": label,
                    "my_average_win_rate": _percent(sum(rate for rate, _ in ranked) / len(ranked)),
                    "best_answers": [name for rate, name in ranked if rate >= WIN_THRESHOLD][:3],
                }
            )
        return sorted(threats, key=lambda item: item["my_average_win_rate"])


def _rounded(values: dict[str, float]) -> dict[str, float]:
    return {key: round(value, 1) for key, value in values.items()}


def _multi_hit_note(move: Move) -> str | None:
    if move.name in TWO_HIT_MOVES:
        return f"{move.name} hits twice; figures are per hit."
    if move.name in MULTI_HIT_MOVES:
        return f"{move.name} hits 2-5 times; figures are per hit."
    return None


def _outcome(rate: float) -> str:
    if rate >= WIN_THRESHOLD:
        return "win"
    return "lose" if rate <= 100 - WIN_THRESHOLD else "even"


def _labels(builds: list[ResolvedBuild]) -> list[str]:
    """Pokemon names, numbered when a team repeats a species."""
    names = [build.pokemon.name for build in builds]
    return [
        f"{name}#{names[: i + 1].count(name)}" if names.count(name) > 1 else name
        for i, name in enumerate(names)
    ]


def _best_six(rates: list[list[float]]) -> tuple[int, ...]:
    """The six that leave every opponent with the strongest pair of answers."""

    def value(indexes: tuple[int, ...]) -> float:
        total = 0.0
        for column in range(len(rates[0])):
            best, second = sorted((rates[i][column] for i in indexes), reverse=True)[:2]
            total += best + second / 2
        return total

    return max(itertools.combinations(range(len(rates)), BATTLE_TEAM_SIZE), key=value)
