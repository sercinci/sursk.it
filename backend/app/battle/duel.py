"""Monte Carlo 1v1 simulator built on the damage engine.

Both sides attack every turn with the move that best converts into a knockout. Held items are
applied when given. No switching, status moves or chance-based secondary effects: the result
answers "who wins the straight damage race", not "who wins the battle".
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
    STATUS_PREVENTING_ABILITIES,
    WEATHER_SETTING_ABILITIES,
    DamageCalculation,
    SideSettings,
    ability_residual_damage,
    calculate_move_damage,
    calculate_stat,
    current_hp,
    effective_status,
    entry_hazard_damage,
    held_item,
    item_residual_damage,
    normalize_ability,
    status_residual_damage,
    weather_is_suppressed,
    weather_residual_damage,
)
from app.battle.items import CHOICE_ITEMS, CRITICAL_ITEMS, ITEMS, MOVES_LAST_ITEMS
from app.schemas.domain import Move, Pokemon

MAX_TURNS = 50
CANDIDATE_MOVES = 6
STAGE_DROP_IMMUNE_ABILITIES = {"clear-body", "white-smoke"}
STATUS_ORBS = {"flame-orb": ("burn", {"fire"}), "toxic-orb": ("toxic", {"poison", "steel"})}
CRITICAL_ODDS = (1 / 16, 1 / 8, 1 / 4, 1 / 3)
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
    # Held item while it still works; None once consumed.
    item: str | None = None
    locked: int | None = None
    sleep_turns: int = 0
    toxic_turns: int = 0
    charging: int | None = None
    hidden: bool = False
    recharging: bool = False
    loafing: bool = False
    moved: bool = False
    used: Counter[int] = field(default_factory=Counter)

    def key(self) -> tuple:
        """What damage and speed depend on, apart from HP."""
        return self.status, self.item, tuple(self.stages.items())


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
        self._hit_cache: dict[tuple, DamageCalculation | None] = {}
        self._speed_cache: dict[tuple, int] = {}
        self._choice_cache: dict[tuple, int | None] = {}

        self.openers = tuple(self._fresh(side) for side in self.sides)
        for index in (0, 1):
            if self.abilities[index] == "intimidate":
                self._change_stages(1 - index, self.openers[1 - index], {"attack": -1}, False)

        self.moves = tuple(self._candidates(index) for index in (0, 1))

    @staticmethod
    def _fresh(side: Combatant) -> _Battler:
        item = held_item(side.pokemon, side.settings)
        return _Battler(
            hp=calculate_stat(side.pokemon, "hp", side.settings),
            stages=dict(side.settings.stages),
            status=effective_status(side.settings.status, side.settings.ability),
            item=item.name if item else None,
        )

    def opening_settings(self, index: int) -> SideSettings:
        """Build as it stands on turn one, after Intimidate."""
        return replace(self.sides[index].settings, stages=self.openers[index].stages)

    # ── Move knowledge ──────────────────────────────────────────────────────

    def _candidates(self, index: int) -> tuple[Move, ...]:
        """Keep only moves worth considering, so whole learnsets stay cheap to simulate."""
        moves = self.sides[index].moves
        if len(moves) <= 4:
            return moves
        me, foe = self.openers[index], self.openers[1 - index]
        scored = []
        for move in moves:
            hit = self._hit(index, move, me, foe)
            if hit and hit.max_damage > 0:
                scored.append((self._score(index, move, hit, me, foe, slower=False), move))
        scored.sort(key=lambda item: -item[0])
        best = [move for _, move in scored[:CANDIDATE_MOVES]]
        priority = next((m for _, m in scored if (m.priority or 0) > 0 and m not in best), None)
        return tuple([*best, priority] if priority else best)

    def _hit(
        self,
        index: int,
        move: Move,
        me: _Battler,
        foe: _Battler,
        critical: bool | None = None,
    ) -> DamageCalculation | None:
        """Damage of one hit. `critical` defaults to whether the move always crits."""
        if critical is None:
            critical = move.name in effects.ALWAYS_CRITICAL_MOVES
        key = (
            index,
            move.name,
            critical,
            me.key(),
            foe.key(),
            # Only fixed-damage moves depend on current HP.
            (me.hp, foe.hp) if move.true_damage else None,
        )
        if key not in self._hit_cache:
            self._hit_cache[key] = calculate_move_damage(
                self.sides[index].pokemon,
                self.sides[1 - index].pokemon,
                move,
                self._settings(index, me),
                self._settings(1 - index, foe),
                weather=self.weather,
                critical=critical,
                ko_chances=False,
            )
        return self._hit_cache[key]

    def _settings(self, index: int, battler: _Battler) -> SideSettings:
        return replace(
            self.sides[index].settings,
            stages=battler.stages,
            status=battler.status,
            item=battler.item,
            # The half point keeps HP exact through the engine's percent-and-floor conversion.
            current_hp_percent=(battler.hp + 0.5) / self.max_hp[index] * 100,
        )

    def _holds_on(self, index: int) -> bool:
        """Whether this side's Sturdy protects it from being knocked out at full HP."""
        return (
            self.abilities[index] == "sturdy"
            and self.abilities[1 - index] not in MOLD_BREAKER_ABILITIES
        )

    def _accuracy(self, index: int, move: Move, me: _Battler) -> float:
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
        if me.item == "wide-lens":
            accuracy *= 1.1
        if mine == "hustle" and (move.category or "").lower() == "physical":
            accuracy *= 0.8
        if EVASION_ABILITIES.get(theirs or "") == self.weather:
            accuracy *= 0.8
        return min(1, accuracy)

    def _needs_charge(self, move: Move) -> bool:
        if move.name in effects.SUN_CHARGED_MOVES and self.weather == "sun":
            return False
        return move.name in effects.CHARGE_MOVES

    def _average_hits(self, index: int, move: Move, me: _Battler) -> float:
        if move.name in effects.TWO_HIT_MOVES:
            return 2
        if move.name in effects.MULTI_HIT_MOVES:
            if self.abilities[index] == "skill-link":
                return 5
            if me.item == "loaded-dice":
                return 4.5
            return sum(count * odds for count, odds in effects.MULTI_HIT_DISTRIBUTION)
        return 1

    def _score(
        self,
        index: int,
        move: Move,
        hit: DamageCalculation,
        me: _Battler,
        foe: _Battler,
        *,
        slower: bool,
    ) -> float:
        """Chance to knock out now plus expected share of the remaining HP removed."""
        hp = foe.hp
        accuracy = self._accuracy(index, move, me)
        hits = self._average_hits(index, move, me)
        totals = [min(hp, roll * hits) for roll in hit.rolls]
        knockout = accuracy * sum(total >= hp for total in totals) / len(totals)
        expected = accuracy * sum(totals) / len(totals) / hp
        if self._needs_charge(move) and me.item != "power-herb":
            return (knockout + expected) / 2
        if move.name in effects.RECHARGE_MOVES:
            expected = knockout + (expected - knockout) / 2
        if slower and (move.priority or 0) > 0:
            knockout *= 1.5
        return knockout + expected

    def _choose(self, index: int, me: _Battler, foe: _Battler, slower: bool) -> int | None:
        if me.locked is not None:
            return me.locked
        key = (index, me.hp, foe.hp, slower, me.key(), foe.key())
        if key not in self._choice_cache:
            best, best_score = None, 0.0
            for position, move in enumerate(self.moves[index]):
                if move.name == "sucker-punch" and not self.moves[1 - index]:
                    continue
                hit = self._hit(index, move, me, foe)
                if hit is None:
                    continue
                score = self._score(index, move, hit, me, foe, slower=slower)
                if score > best_score:
                    best, best_score = position, score
            self._choice_cache[key] = best
        return self._choice_cache[key]

    def opening_move(self, index: int) -> Move | None:
        """Move picked on turn one at full strength."""
        battlers = (self._start(0), self._start(1))
        speeds = [self._speed(side, battlers[side]) for side in (0, 1)]
        me, foe = battlers[index], battlers[1 - index]
        if foe.hp <= 0:
            return None
        choice = self._choose(index, me, foe, speeds[index] < speeds[1 - index])
        return None if choice is None else self.moves[index][choice]

    # ── State changes ───────────────────────────────────────────────────────

    def _change_stages(
        self, index: int, battler: _Battler, changes: dict[str, int], own_move: bool
    ) -> None:
        ability, stages = self.abilities[index], battler.stages
        for stat, amount in changes.items():
            if ability == "contrary":
                amount = -amount
            if amount < 0 and not own_move and (
                ability in STAGE_DROP_IMMUNE_ABILITIES or battler.item == "pure-amulet"
            ):
                continue
            if amount < 0 and not own_move and ability == "hyper-cutter" and stat == "attack":
                continue
            stages[stat] = min(6, max(-6, stages.get(stat, 0) + amount))
        if battler.item == "white-herb" and min(stages.values(), default=0) < 0:
            stages.update({stat: 0 for stat, stage in stages.items() if stage < 0})
            battler.item = None

    def _speed(self, index: int, battler: _Battler) -> int:
        key = (index, battler.key())
        if key not in self._speed_cache:
            speed = calculate_stat(
                self.sides[index].pokemon, "speed", self._settings(index, battler), self.weather
            )
            if self.abilities[index] == "sand-rush" and self.weather == "sandstorm":
                speed *= 2
            self._speed_cache[key] = speed
        return self._speed_cache[key]

    def _hits(self, index: int, move: Move, me: _Battler) -> int:
        if move.name in effects.MULTI_HIT_MOVES and self.abilities[index] != "skill-link":
            if me.item == "loaded-dice":
                return self.rng.choice((4, 5))
            counts, odds = zip(*effects.MULTI_HIT_DISTRIBUTION)
            return self.rng.choices(counts, odds)[0]
        return int(self._average_hits(index, move, me))

    def _is_critical(self, index: int, move: Move, me: _Battler) -> bool:
        if move.name in effects.ALWAYS_CRITICAL_MOVES:
            return True
        stage = (
            (move.name in effects.HIGH_CRITICAL_MOVES)
            + (self.abilities[index] == "super-luck")
            + (me.item in CRITICAL_ITEMS)
        )
        return self.rng.random() < CRITICAL_ODDS[stage]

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

        if me.item in CHOICE_ITEMS:
            me.locked = choice

        if me.charging is None and self._needs_charge(move):
            self._change_stages(index, me, effects.CHARGE_STAGE_CHANGES.get(move.name, {}), True)
            if me.item != "power-herb":
                me.charging = choice
                me.hidden = move.name in effects.SEMI_INVULNERABLE_MOVES
                return
            me.item = None
        me.charging, me.hidden = None, False
        me.used[choice] += 1

        if move.name == "sucker-punch" and foe.moved:
            return
        hit = self._hit(index, move, me, foe)
        if hit is None:
            return
        missed = foe.hidden and "no-guard" not in self.abilities
        if missed or self.rng.random() >= self._accuracy(index, move, me):
            if move.name in effects.CRASH_MOVES:
                self._hurt_self(index, me, self.rng.choice(hit.rolls) // 2)
            return

        dealt = 0
        for _ in range(self._hits(index, move, me)):
            critical = self._is_critical(index, move, me)
            landed = self._hit(index, move, me, foe, critical) or hit
            damage = self.rng.choice(landed.rolls)
            if foe.hp == self.max_hp[1 - index] and damage >= foe.hp:
                if self._holds_on(1 - index):
                    damage = foe.hp - 1
                elif foe.item == "focus-sash":
                    damage, foe.item = foe.hp - 1, None
            damage = min(damage, foe.hp)
            foe.hp -= damage
            dealt += damage
            if foe.hp <= 0:
                break
            if damage > 0:
                self._item_after_hit(1 - index, foe, landed)
        if dealt <= 0:
            return
        if hit.gem_used:
            me.item = None

        if move.name in effects.DRAIN_MOVES:
            share = effects.DRAIN_MOVES[move.name] * (1.3 if me.item == "big-root" else 1)
            amount = max(1, math.floor(dealt * share))
            if self.abilities[1 - index] == "liquid-ooze":
                self._hurt_self(index, me, amount)
            else:
                me.hp = min(self.max_hp[index], me.hp + amount)
        if move.name in effects.RECOIL_MOVES and self.abilities[index] != "rock-head":
            recoil = max(1, math.floor(dealt * effects.RECOIL_MOVES[move.name]))
            self._hurt_self(index, me, recoil)
        if me.item == "life-orb":
            self._hurt_self(index, me, max(1, self.max_hp[index] // 10))
        elif me.item == "shell-bell" and me.hp > 0:
            me.hp = min(self.max_hp[index], me.hp + max(1, dealt // 8))
        if move.name in effects.RECHARGE_MOVES:
            me.recharging = True
        self._change_stages(index, me, effects.USER_STAGE_CHANGES.get(move.name, {}), True)
        self._change_stages(1 - index, foe, effects.TARGET_STAGE_CHANGES.get(move.name, {}), False)

    def _item_after_hit(self, index: int, battler: _Battler, hit: DamageCalculation) -> None:
        """Items of a Pokemon that just took damage and is still standing."""
        if hit.resist_berry_used or battler.item == "air-balloon":
            battler.item = None
        elif battler.item == "type-policy" and hit.type_effectiveness > 1:
            battler.item = None
            self._change_stages(index, battler, {"attack": 2, "special-attack": 2}, True)
        elif battler.item == "enigma-berry" and hit.type_effectiveness > 1:
            battler.item = None
            self._heal_quarter(index, battler)
        self._eat_low_hp_berry(index, battler)

    def _eat_low_hp_berry(self, index: int, battler: _Battler) -> None:
        if battler.item is None or battler.hp <= 0:
            return
        if battler.item == "sitrus-berry" and battler.hp * 2 <= self.max_hp[index]:
            battler.item = None
            self._heal_quarter(index, battler)
        elif (stat := ITEMS[battler.item].pinch_stat) and battler.hp * 4 <= self.max_hp[index]:
            battler.item = None
            self._change_stages(index, battler, {stat: 1}, True)

    def _heal_quarter(self, index: int, battler: _Battler) -> None:
        battler.hp = min(self.max_hp[index], battler.hp + max(1, self.max_hp[index] // 4))

    def _hurt_self(self, index: int, me: _Battler, amount: int) -> None:
        if self.abilities[index] != "magic-guard":
            me.hp = max(0, me.hp - amount)

    def _end_of_turn(self, index: int, me: _Battler) -> None:
        side, ability, hp = self.sides[index], self.abilities[index], self.max_hp[index]
        residual = weather_residual_damage(side.pokemon, hp, self.weather, ability)
        residual += ability_residual_damage(hp, self.weather, ability)
        residual += item_residual_damage(
            side.pokemon, hp, ITEMS[me.item] if me.item else None, ability
        )
        status_damage = status_residual_damage(hp, me.status, ability)
        if me.status == "toxic" and status_damage > 0:
            me.toxic_turns += 1
            status_damage *= me.toxic_turns
        me.hp = min(hp, max(0, me.hp - residual - status_damage))
        if ability == "speed-boost":
            self._change_stages(index, me, {"speed": 1}, True)
        self._eat_low_hp_berry(index, me)
        if me.item in STATUS_ORBS and me.status == "none":
            status, immune_types = STATUS_ORBS[me.item]
            if ability not in STATUS_PREVENTING_ABILITIES[status] and not immune_types.intersection(
                name.lower() for name in side.pokemon.types
            ):
                me.status = status

    # ── Battle loop ─────────────────────────────────────────────────────────

    def _start(self, index: int) -> _Battler:
        side, opener = self.sides[index], self.openers[index]
        hp = current_hp(self.max_hp[index], side.settings.current_hp_percent)
        hazards = sum(entry_hazard_damage(side.pokemon, self.max_hp[index], side.settings))
        battler = _Battler(
            hp=max(0, hp - hazards),
            stages=dict(opener.stages),
            status=opener.status,
            item=opener.item,
            sleep_turns=self.rng.randint(1, 3) if opener.status == "sleep" else 0,
        )
        self._eat_low_hp_berry(index, battler)
        return battler

    def _fight(self) -> tuple[int | None, int, tuple[_Battler, _Battler]]:
        """(winner index or None, turns, final state)"""
        battlers = (self._start(0), self._start(1))
        turn = 0
        while turn < MAX_TURNS and all(battler.hp > 0 for battler in battlers):
            turn += 1
            speeds = [self._speed(index, battlers[index]) for index in (0, 1)]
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

            def order(index: int) -> tuple[int, bool, int, float]:
                choice = choices[index]
                priority = (self.moves[index][choice].priority or 0) if choice is not None else 0
                on_time = battlers[index].item not in MOVES_LAST_ITEMS
                return priority, on_time, speeds[index], self.rng.random()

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
            speeds=(self._speed(0, self.openers[0]), self._speed(1, self.openers[1])),
            weather=self.weather,
        )
