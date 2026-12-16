import json

import pytest

from app.battle.items import CAN_EVOLVE, ITEMS
from app.core.config import DATA_DIR
from app.providers.repository import DataRepository
from app.schemas.battle import EvSpread, MoveRules, PokemonBuild
from app.services.battle_service import BattleService
from app.services.lookup import InvalidRequest
from app.services.pokemon_service import PokemonService


@pytest.fixture(scope="module")
def battle() -> BattleService:
    repository = DataRepository(DATA_DIR)
    repository.load()
    return BattleService(PokemonService(repository))


def build(pokemon: str, item: str | None = None, **options) -> PokemonBuild:
    return PokemonBuild(pokemon=pokemon, item=item, **options)


def hit(battle: BattleService, attacker: PokemonBuild, defender: PokemonBuild, move: str) -> dict:
    return battle.calculate_damage(attacker, defender, move)["results"][0]


def duel(battle: BattleService, mine: PokemonBuild, opponent: PokemonBuild) -> dict:
    result = battle.simulate_duel(mine, opponent, MoveRules(), iterations=400, seed=3)
    return result["scenarios"][0] | {"win_rate": result["win_rate"], "notes": result["notes"]}


def test_every_item_resolves_by_english_italian_and_alias(battle: BattleService) -> None:
    for item in ITEMS.values():
        for name in (item.name, item.italian, *item.aliases):
            assert battle.item_index.find(name) is item
    with pytest.raises(InvalidRequest, match="leftovers"):
        battle.resolve(build("swampert", "leftover"), MoveRules())


def test_species_lists_match_the_dataset() -> None:
    names = {row["name"] for row in json.loads((DATA_DIR / "pokemon.json").read_text())}
    assert CAN_EVOLVE <= names
    for item in ITEMS.values():
        assert (item.holders or frozenset()) <= names


@pytest.mark.parametrize(
    ("item", "multiplier"),
    [
        ("choice-band", 1.5),
        ("soft-sand", 1.2),
        ("earth-plate", 1.2),
        ("muscle-band", 1.1),
        ("life-orb", 1.3),
        ("ground-gem", 1.5),
        ("choice-specs", 1),
        ("mystic-water", 1),
        ("expert-belt", 1),
        ("leftovers", 1),
    ],
)
def test_attacker_items_scale_damage(battle: BattleService, item: str, multiplier: float) -> None:
    target = build("milotic")
    plain = hit(battle, build("swampert"), target, "earthquake")["damage"][1]
    boosted = hit(battle, build("swampert", item), target, "earthquake")["damage"][1]
    assert boosted == pytest.approx(plain * multiplier, rel=0.02)


def test_expert_belt_needs_a_super_effective_hit(battle: BattleService) -> None:
    plain = hit(battle, build("swampert"), build("manectric"), "earthquake")["damage"][1]
    belted = hit(battle, build("swampert", "expert-belt"), build("manectric"), "earthquake")
    assert belted["damage"][1] == pytest.approx(plain * 1.2, rel=0.02)


def test_defender_items_reduce_damage(battle: BattleService) -> None:
    surf = [
        hit(battle, build("milotic"), build("dusclops", item), "surf")["damage"][1]
        for item in (None, "eviolite", "assault-gear", "passho-berry")
    ]
    assert surf[1] == surf[2] == pytest.approx(surf[0] / 1.5, rel=0.03)
    # Water is not super effective on Dusclops, so the berry stays uneaten.
    assert surf[3] == surf[0]

    bare, berry = (
        hit(battle, build("swampert"), build("manectric", item), "earthquake")
        for item in (None, "shuca-berry")
    )
    assert berry["damage"][1] == pytest.approx(bare["damage"][1] / 2, abs=1)
    assert berry["first_hit_uses_up_item"]


def test_second_hit_does_not_reuse_a_gem(battle: BattleService) -> None:
    target = build("milotic", evs=EvSpread(hp=252, defense=252))
    attacker = {"evs": EvSpread(attack=0), "nature": "hardy"}
    gem, sand = (
        hit(battle, build("swampert", item, **attacker), target, "earthquake")
        for item in ("ground-gem", "choice-band")
    )
    assert gem["damage"][1] == pytest.approx(sand["damage"][1], rel=0.03)
    assert gem["two_hko_chance"] < sand["two_hko_chance"]


def test_item_that_does_nothing_for_its_holder_is_reported(battle: BattleService) -> None:
    for name, item in (("salamence", "eviolite"), ("salamence", "light-ball")):
        result = battle.calculate_damage(build("milotic"), build(name, item), "surf")
        assert any(f"{item} does nothing on {name}" in note for note in result["notes"])


def test_air_balloon_blocks_ground_until_popped(battle: BattleService) -> None:
    target = build("aggron", "air-balloon", ability="heavy-metal", moves=["tackle"])
    blocked = hit(battle, build("swampert"), target, "earthquake")
    assert blocked["damage"] == [0, 0]
    assert blocked["blocked_by_item"]
    popped = duel(battle, build("swampert", moves=["earthquake", "tackle"]), target)
    assert set(popped["moves_used"]["mine"]) == {"earthquake", "tackle"}


def test_focus_sash_survives_once(battle: BattleService) -> None:
    attacker = build("swampert", moves=["earthquake"])
    for item, turns in ((None, 1), ("focus-sash", 2)):
        target = build("manectric", item, ability="static", moves=["quick-attack"])
        assert duel(battle, attacker, target)["average_turns"] == turns


def test_choice_scarf_wins_the_speed_race(battle: BattleService) -> None:
    salamence = build("salamence", ability="moxie", moves=["dragon-claw"])
    plain = duel(battle, build("flygon", moves=["outrage"]), salamence)
    scarfed = duel(battle, build("flygon", "choice-scarf", moves=["outrage"]), salamence)
    assert scarfed["speed"]["mine"] == plain["speed"]["mine"] * 3 // 2
    assert scarfed["win_rate"] > plain["win_rate"] + 20


def test_choice_items_lock_the_first_move(battle: BattleService) -> None:
    # Bullet Punch finishes Salamence off, which a locked Metagross can no longer pick.
    moves = ["ice-punch", "bullet-punch"]
    salamence = build("salamence", ability="intimidate")
    free = duel(battle, build("metagross", ability="light-metal", moves=moves), salamence)
    locked = duel(
        battle, build("metagross", "choice-specs", ability="light-metal", moves=moves), salamence
    )
    assert set(free["moves_used"]["mine"]) == set(moves)
    assert set(locked["moves_used"]["mine"]) == {"ice-punch"}


def test_recovery_items_restore_hp(battle: BattleService) -> None:
    attacker = build("dusclops", moves=["shadow-punch"])
    left = {
        item: duel(battle, build("milotic", item, moves=["water-pulse"]), attacker)[
            "hp_left_when_winning"
        ]["mine"]
        for item in (None, "leftovers", "sitrus-berry", "shell-bell", "black-sludge")
    }
    assert left["black-sludge"] < left[None]
    for item in ("leftovers", "sitrus-berry", "shell-bell"):
        assert left[item] > left[None]


def test_life_orb_costs_hp(battle: BattleService) -> None:
    target = build("milotic", moves=["surf"])
    plain = duel(battle, build("salamence", moves=["outrage"]), target)
    orb = duel(battle, build("salamence", "life-orb", moves=["outrage"]), target)
    assert orb["average_turns"] <= plain["average_turns"]
    shedinja = build("shedinja", "life-orb", moves=["shadow-claw"])
    assert duel(battle, shedinja, build("flygon", moves=["earthquake"]))["average_turns"] == 1


def test_toxic_orb_feeds_poison_heal(battle: BattleService) -> None:
    opponent = build("dusclops", moves=["shadow-punch"])
    healed, poisoned, bare = (
        duel(battle, build("breloom", item, ability=ability, moves=["seed-bomb"]), opponent)[
            "hp_left_when_winning"
        ]["mine"]
        for item, ability in (
            ("toxic-orb", "poison-heal"),
            ("toxic-orb", "technician"),
            (None, "poison-heal"),
        )
    )
    assert healed > bare > poisoned


def test_white_herb_undoes_intimidate(battle: BattleService) -> None:
    salamence = build("salamence", ability="intimidate")
    herb, bare = (
        duel(battle, build("metagross", item, ability="light-metal", moves=["ice-punch"]), salamence)
        for item in ("white-herb", None)
    )
    assert herb["win_rate"] > 85 > 60 > bare["win_rate"]


def test_unsimulated_items_are_accepted_and_reported(battle: BattleService) -> None:
    result = duel(battle, build("swampert", "Rocky Helmet"), build("aggron"))
    assert any("rocky-helmet is not simulated" in note for note in result["notes"])


def test_missing_item_is_listed_as_an_assumption(battle: BattleService) -> None:
    result = battle.simulate_duel(
        build("swampert", "leftovers"), build("aggron"), MoveRules(), iterations=50, seed=1
    )
    assert result["mine"]["item"] == "leftovers"
    assert "no held item" not in result["mine"]["assumed"]
    assert "no held item" in result["opponent"]["assumed"]
