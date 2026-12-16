"""Monte Carlo 1v1 simulator built on the damage engine.

Both sides attack every turn with the move that best converts into a knockout. No switching,
items, status moves or chance-based secondary effects: the result answers "who wins the straight
damage race", not "who wins the battle".
"""

from __future__ import annotations

import math
import random
from collections import Counter
from dataclasses import dataclass, field, replace

from app.battle import move_effects as effects
from app.battle.damage import (
    MOLD_BREAKER_ABILITIES,
    OHKO_MOVES,
    WEATHER_SETTING_ABILITIES,
    SideSettings,
    ability_residual_damage,
    calculate_move_damage,
    calculate_stat,
    current_hp,
    effective_status,
    entry_hazard_damage,
    normalize_ability,
    status_residual_damage,
    weather_is_suppressed,
    weather_residual_damage,
)
from app.schemas.domain import Move, Pokemon

MAX_TURNS = 50
CANDIDATE_MOVES = 6
STAGE_DROP_IMMUNE_ABILITIES = {"clear-body", "white-smoke"}
EVASION_ABILITIES = {"sand-veil": "sandstorm", "snow-cloak": "hail"}

# Abilities that change a duel beyond what the damage engine already applies.
DUEL_ABILITIES = {
    "clear-body",
    "compound-eyes",
    "contrary",
    "hyper-cutter",
    "intimidate",
    "liquid-ooze",
    "no-guard",
    "rock-head",
    "sand-rush",
    "skill-link",
    "speed-boost",
    "super-luck",
    "truant",
    "white-smoke",
}


@dataclass(frozen=True)
class Combatant:
    pokemon: Pokemon
    settings: SideSettings
    moves: tuple[Move, ...]


@dataclass(frozen=True)
class DuelResult:
    iterations: int
    wins: tuple[int, int]
    draws: int
    average_turns: float
    average_winner_hp_percent: tuple[float | None, float | None]
    moves_used: tuple[dict[str, float], dict[str, float]]
    speeds: tuple[int, int]
    weather: str

    @property
    def win_rate(self) -> float:
        """First combatant's win rate in percent, counting a draw as half a win."""
        return (self.wins[0] + self.draws / 2) / self.iterations * 100


@dataclass
class _Battler:
    hp: int
    stages: dict[str, int]
    status: str
    sleep_turns: int = 0
    toxic_turns: int = 0
    charging: int | None = None
    hidden: bool = False
    recharging: bool = False
    loafing: bool = False
    moved: bool = False
    used: Counter[int] = field(default_factory=Counter)


def resolve_weather(requested: str | None, first: Combatant, second: Combatant) -> str:
    """Explicit weather wins; otherwise use the weather ability that activates last."""
    if weather_is_suppressed(first.settings.ability, second.settings.ability):
        return "clear"
    if requested is not None:
        return requested
    setters = [
        (calculate_stat(side.pokemon, "speed", side.settings), weather)
        for side in (first, second)
        if (weather := WEATHER_SETTING_ABILITIES.get(normalize_ability(side.settings.ability) or ""))
    ]
    # Faster abilities activate first, so the slower setter's weather stays.
    return min(setters)[1] if setters else "clear"


class Duel:
    def __init__(
        self,
        first: Combatant,
        second: Combatant,
        weather: str | None = None,
        rng: random.Random | None = None,
    ) -> None:
        self.weather = resolve_weather(weather, first, second)
        self.rng = rng or random.Random()
        self.sides = (first, second)
        self.abilities = tuple(normalize_ability(side.settings.ability) for side in self.sides)
        self.max_hp = tuple(calculate_stat(side.pokemon, "hp", side.settings) for side in self.sides)
        self.start_stages = tuple(dict(side.settings.stages) for side in self.sides)
        self._roll_cache: dict[tuple, tuple[int, ...] | None] = {}
        self._speed_cache: dict[tuple, int] = {}
        self._choice_cache: dict[tuple, int | None] = {}

        for index in (0, 1):
            if self.abilities[index] == "intimidate":
                self._change_stages(1 - index, self.start_stages[1 - index], {"attack": -1}, False)

        self.moves = tuple(self._candidates(index) for index in (0, 1))

    # ── Move knowledge ──────────────────────────────────────────────────────

    def _candidates(self, index: int) -> tuple[Move, ...]:
        """Keep only moves worth considering, so whole learnsets stay cheap to simulate."""
        moves = self.sides[index].moves
        if len(moves) <= 4:
            return moves
        hp = self.max_hp[1 - index]
        scored = []
        for move in moves:
            rolls = self._rolls(
                index, move, self.start_stages[index], self.start_stages[1 - index], hp, hp
            )
            if rolls and max(rolls) > 0:
                scored.append((self._score(index, move, rolls, hp, slower=False), move))
        scored.sort(key=lambda item: -item[0])
        best = [move for _, move in scored[:CANDIDATE_MOVES]]
        priority = next((m for _, m in scored if (m.priority or 0) > 0 and m not in best), None)
        return tuple([*best, priority] if priority else best)

    def _rolls(
        self,
        index: int,
        move: Move,
        attacker_stages: dict[str, int],
        defender_stages: dict[str, int],
        attacker_hp: int,
        defender_hp: int,
        critical: bool | None = None,
    ) -> tuple[int, ...] | None:
        """Possible damage of one hit. `critical` defaults to whether the move always crits."""
        if critical is None:
            critical = move.name in effects.ALWAYS_CRITICAL_MOVES
        key = (
            index,
            move.name,
            critical,
            tuple(sorted(attacker_stages.items())),
            tuple(sorted(defender_stages.items())),
            # Only fixed-damage moves depend on current HP.
            (attacker_hp, defender_hp) if move.true_damage else None,
        )
        if key not in self._roll_cache:
            attacker, defender = self.sides[index], self.sides[1 - index]
            # The half point keeps HP exact through the engine's percent-and-floor conversion.
            result = calculate_move_damage(
                attacker.pokemon,
                defender.pokemon,
                move,
                replace(
                    attacker.settings,
                    stages=attacker_stages,
                    current_hp_percent=(attacker_hp + 0.5) / self.max_hp[index] * 100,
                ),
                replace(
                    defender.settings,
                    stages=defender_stages,
                    current_hp_percent=(defender_hp + 0.5) / self.max_hp[1 - index] * 100,
                ),
                weather=self.weather,
                critical=critical,
                ko_chances=False,
            )
            self._roll_cache[key] = result.rolls if result else None
        return self._roll_cache[key]

    def _holds_on(self, index: int) -> bool:
        """Whether this side's Sturdy protects it from being knocked out at full HP."""
        return (
            self.abilities[index] == "sturdy"
            and self.abilities[1 - index] not in MOLD_BREAKER_ABILITIES
        )

    def _accuracy(self, index: int, move: Move) -> float:
        mine, theirs = self.abilities[index], self.abilities[1 - index]
        if "no-guard" in (mine, theirs):
            return 1
        if move.name in OHKO_MOVES:
            gap = self.sides[index].settings.level - self.sides[1 - index].settings.level
            return min(1, (30 + gap) / 100) if gap >= 0 else 0
        if move.accuracy is None:
            return 1
        accuracy = move.accuracy / 100
        if move.name in ("thunder", "hurricane"):
            accuracy = {"rain": 1, "sun": 0.5}.get(self.weather, accuracy)
            if self.weather == "rain":
                return 1
        if move.name == "blizzard" and self.weather == "hail":
            return 1
        if mine == "compound-eyes":
            accuracy *= 1.3
        if mine == "hustle" and (move.category or "").lower() == "physical":
            accuracy *= 0.8
        if EVASION_ABILITIES.get(theirs or "") == self.weather:
            accuracy *= 0.8
        return min(1, accuracy)

    def _needs_charge(self, move: Move) -> bool:
        if move.name in effects.SUN_CHARGED_MOVES and self.weather == "sun":
            return False
        return move.name in effects.CHARGE_MOVES

    def _average_hits(self, index: int, move: Move) -> float:
        if move.name in effects.TWO_HIT_MOVES:
            return 2
        if move.name in effects.MULTI_HIT_MOVES:
            if self.abilities[index] == "skill-link":
                return 5
            return sum(count * odds for count, odds in effects.MULTI_HIT_DISTRIBUTION)
        return 1

    def _score(
        self, index: int, move: Move, rolls: tuple[int, ...], hp: int, *, slower: bool
    ) -> float:
        """Chance to knock out now plus expected share of the remaining HP removed."""
        accuracy = self._accuracy(index, move)
        hits = self._average_hits(index, move)
        totals = [min(hp, roll * hits) for roll in rolls]
        knockout = accuracy * sum(total >= hp for total in totals) / len(totals)
        expected = accuracy * sum(totals) / len(totals) / hp
        if self._needs_charge(move):
            return (knockout + expected) / 2
        if move.name in effects.RECHARGE_MOVES:
            expected = knockout + (expected - knockout) / 2
        if slower and (move.priority or 0) > 0:
            knockout *= 1.5
        return knockout + expected

    def _choose(self, index: int, me: _Battler, foe: _Battler, slower: bool) -> int | None:
        key = (
            index,
            me.hp,
            foe.hp,
            slower,
            tuple(sorted(me.stages.items())),
            tuple(sorted(foe.stages.items())),
        )
        if key not in self._choice_cache:
            best, best_score = None, 0.0
            for position, move in enumerate(self.moves[index]):
                if move.name == "sucker-punch" and not self.moves[1 - index]:
                    continue
                rolls = self._rolls(index, move, me.stages, foe.stages, me.hp, foe.hp)
                if rolls is None:
                    continue
                score = self._score(index, move, rolls, foe.hp, slower=slower)
                if score > best_score:
                    best, best_score = position, score
            self._choice_cache[key] = best
        return self._choice_cache[key]

    def opening_move(self, index: int) -> Move | None:
        """Move picked on turn one at full strength."""
        battlers = (self._start(0), self._start(1))
        speeds = [self._speed(side, battlers[side].stages) for side in (0, 1)]
        me, foe = battlers[index], battlers[1 - index]
        if foe.hp <= 0:
            return None
        choice = self._choose(index, me, foe, speeds[index] < speeds[1 - index])
        return None if choice is None else self.moves[index][choice]

    # ── State changes ───────────────────────────────────────────────────────

    def _change_stages(
        self, index: int, stages: dict[str, int], changes: dict[str, int], own_move: bool
    ) -> None:
        ability = self.abilities[index]
        for stat, amount in changes.items():
            if ability == "contrary":
                amount = -amount
            if amount < 0 and not own_move and ability in STAGE_DROP_IMMUNE_ABILITIES:
                continue
            if amount < 0 and not own_move and ability == "hyper-cutter" and stat == "attack":
                continue
            stages[stat] = min(6, max(-6, stages.get(stat, 0) + amount))

    def _speed(self, index: int, stages: dict[str, int]) -> int:
        key = (index, stages.get("speed", 0))
        if key not in self._speed_cache:
            side = self.sides[index]
            speed = calculate_stat(
                side.pokemon, "speed", replace(side.settings, stages=stages), self.weather
            )
            if self.abilities[index] == "sand-rush" and self.weather == "sandstorm":
                speed *= 2
            self._speed_cache[key] = speed
        return self._speed_cache[key]

    def _hits(self, index: int, move: Move) -> int:
        if move.name in effects.MULTI_HIT_MOVES and self.abilities[index] != "skill-link":
            counts, odds = zip(*effects.MULTI_HIT_DISTRIBUTION)
            return self.rng.choices(counts, odds)[0]
        return int(self._average_hits(index, move))

    def _is_critical(self, index: int, move: Move) -> bool:
        if move.name in effects.ALWAYS_CRITICAL_MOVES:
            return True
        stage = (move.name in effects.HIGH_CRITICAL_MOVES) + (self.abilities[index] == "super-luck")
        return self.rng.random() < (1 / 16, 1 / 8, 1 / 4)[stage]

    def _can_act(self, index: int, me: _Battler) -> bool:
        if me.recharging:
            me.recharging = False
            # Truant's off-turn overlaps the recharge turn.
            me.loafing = False
            return False
        if me.status == "sleep":
            if me.sleep_turns > 0:
                me.sleep_turns -= 1
                return False
            me.status = "none"
        if me.status == "freeze":
            if self.rng.random() >= 0.2:
                return False
            me.status = "none"
        if self.abilities[index] == "truant":
            me.loafing = not me.loafing
            if not me.loafing:
                return False
        return not (me.status == "paralysis" and self.rng.random() < 0.25)

    def _act(self, index: int, choice: int | None, me: _Battler, foe: _Battler) -> None:
        me.moved = True
        if not self._can_act(index, me):
            me.charging, me.hidden = None, False
            return
        if choice is None:
            return
        move = self.moves[index][choice]

        if me.charging is None and self._needs_charge(move):
            me.charging = choice
            me.hidden = move.name in effects.SEMI_INVULNERABLE_MOVES
            self._change_stages(index, me.stages, effects.CHARGE_STAGE_CHANGES.get(move.name, {}), True)
            return
        me.charging, me.hidden = None, False
        me.used[choice] += 1

        if move.name == "sucker-punch" and foe.moved:
            return
        state = (me.stages, foe.stages, me.hp, foe.hp)
        rolls = self._rolls(index, move, *state)
        if rolls is None:
            return
        missed = foe.hidden and "no-guard" not in self.abilities
        if missed or self.rng.random() >= self._accuracy(index, move):
            if move.name in effects.CRASH_MOVES:
                self._hurt_self(index, me, self.rng.choice(rolls) // 2)
            return

        dealt = 0
        for _ in range(self._hits(index, move)):
            critical = self._is_critical(index, move)
            damage = self.rng.choice(self._rolls(index, move, *state, critical) or rolls)
            if self._holds_on(1 - index) and foe.hp == self.max_hp[1 - index]:
                damage = min(damage, foe.hp - 1)
            damage = min(damage, foe.hp)
            foe.hp -= damage
            dealt += damage
            if foe.hp <= 0:
                break
        if dealt <= 0:
            return

        if move.name in effects.DRAIN_MOVES:
            amount = max(1, math.floor(dealt * effects.DRAIN_MOVES[move.name]))
            if self.abilities[1 - index] == "liquid-ooze":
                self._hurt_self(index, me, amount)
            else:
                me.hp = min(self.max_hp[index], me.hp + amount)
        if move.name in effects.RECOIL_MOVES and self.abilities[index] != "rock-head":
            recoil = max(1, math.floor(dealt * effects.RECOIL_MOVES[move.name]))
            self._hurt_self(index, me, recoil)
        if move.name in effects.RECHARGE_MOVES:
            me.recharging = True
        self._change_stages(index, me.stages, effects.USER_STAGE_CHANGES.get(move.name, {}), True)
        self._change_stages(
            1 - index, foe.stages, effects.TARGET_STAGE_CHANGES.get(move.name, {}), False
        )

    def _hurt_self(self, index: int, me: _Battler, amount: int) -> None:
        if self.abilities[index] != "magic-guard":
            me.hp = max(0, me.hp - amount)

    def _end_of_turn(self, index: int, me: _Battler) -> None:
        side, ability, hp = self.sides[index], self.abilities[index], self.max_hp[index]
        residual = weather_residual_damage(side.pokemon, hp, self.weather, ability)
        residual += ability_residual_damage(hp, self.weather, ability)
        status_damage = status_residual_damage(hp, me.status, ability)
        if me.status == "toxic" and status_damage > 0:
            me.toxic_turns += 1
            status_damage *= me.toxic_turns
        me.hp = min(hp, max(0, me.hp - residual - status_damage))
        if ability == "speed-boost":
            self._change_stages(index, me.stages, {"speed": 1}, True)

    # ── Battle loop ─────────────────────────────────────────────────────────

    def _start(self, index: int) -> _Battler:
        side = self.sides[index]
        hp = current_hp(self.max_hp[index], side.settings.current_hp_percent)
        hazards = sum(entry_hazard_damage(side.pokemon, self.max_hp[index], side.settings))
        status = effective_status(side.settings.status, side.settings.ability)
        return _Battler(
            hp=max(0, hp - hazards),
            stages=dict(self.start_stages[index]),
            status=status,
            sleep_turns=self.rng.randint(1, 3) if status == "sleep" else 0,
        )

    def _fight(self) -> tuple[int | None, int, tuple[_Battler, _Battler]]:
        """(winner index or None, turns, final state)"""
        battlers = (self._start(0), self._start(1))
        turn = 0
        while turn < MAX_TURNS and all(battler.hp > 0 for battler in battlers):
            turn += 1
            speeds = [self._speed(index, battlers[index].stages) for index in (0, 1)]
            choices = []
            for index, me in enumerate(battlers):
                me.moved = False
                foe = battlers[1 - index]
                choices.append(
                    me.charging
                    if me.charging is not None
                    else self._choose(index, me, foe, speeds[index] < speeds[1 - index])
                )
            if choices == [None, None]:
                break

            def order(index: int) -> tuple[int, int, float]:
                choice = choices[index]
                priority = (self.moves[index][choice].priority or 0) if choice is not None else 0
                return priority, speeds[index], self.rng.random()

            for index in sorted((0, 1), key=order, reverse=True):
                if all(battler.hp > 0 for battler in battlers):
                    self._act(index, choices[index], battlers[index], battlers[1 - index])
            for index, me in enumerate(battlers):
                if me.hp > 0:
                    self._end_of_turn(index, me)

        alive = [index for index in (0, 1) if battlers[index].hp > 0]
        return (alive[0] if len(alive) == 1 else None), turn, battlers

    def run(self, iterations: int) -> DuelResult:
        wins = [0, 0]
        winner_hp = [0.0, 0.0]
        turns = 0
        used: tuple[Counter[int], Counter[int]] = (Counter(), Counter())
        for _ in range(iterations):
            winner, length, battlers = self._fight()
            turns += length
            for index in (0, 1):
                used[index].update(battlers[index].used)
            if winner is not None:
                wins[winner] += 1
                winner_hp[winner] += battlers[winner].hp / self.max_hp[winner] * 100
        return DuelResult(
            iterations=iterations,
            wins=(wins[0], wins[1]),
            draws=iterations - sum(wins),
            average_turns=turns / iterations,
            average_winner_hp_percent=tuple(
                winner_hp[index] / wins[index] if wins[index] else None for index in (0, 1)
            ),
            moves_used=tuple(
                {
                    self.moves[index][position].name: count / used[index].total() * 100
                    for position, count in used[index].most_common()
                }
                for index in (0, 1)
            ),
            speeds=(self._speed(0, self.start_stages[0]), self._speed(1, self.start_stages[1])),
            weather=self.weather,
        )
