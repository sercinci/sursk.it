import pytest

from app.core.config import DATA_DIR
from app.providers.repository import DataRepository
from app.schemas.battle import EvSpread, MoveRules, PokemonBuild
from app.services.battle_service import BattleService, learn_sources
from app.services.lookup import InvalidRequest
from app.services.pokemon_service import PokemonService


@pytest.fixture(scope="module")
def battle() -> BattleService:
    repository = DataRepository(DATA_DIR)
    repository.load()
    return BattleService(PokemonService(repository))


def duel(battle: BattleService, mine: PokemonBuild, opponent: PokemonBuild, **options) -> dict:
    options = {"rules": MoveRules(), "iterations": 200, "seed": 7} | options
    return battle.simulate_duel(mine, opponent, **options)


@pytest.mark.parametrize("name", ["ice-beam", "Ice Beam", "icebeam", "Geloraggio"])
def test_moves_resolve_from_loose_and_italian_names(battle: BattleService, name: str) -> None:
    assert battle.find_move(name).name == "ice-beam"


def test_unknown_names_suggest_alternatives(battle: BattleService) -> None:
    with pytest.raises(InvalidRequest, match="metagross"):
        battle.find_pokemon("metagros")


def test_builds_reject_illegal_moves_and_abilities(battle: BattleService) -> None:
    gulpin = PokemonBuild(pokemon="gulpin")
    with pytest.raises(InvalidRequest, match="cannot learn"):
        duel(battle, PokemonBuild(pokemon="pikachu", moves=["spore"]), gulpin)
    with pytest.raises(InvalidRequest, match="static, lightning-rod"):
        duel(battle, PokemonBuild(pokemon="pikachu", ability="levitate"), gulpin)


def test_ev_total_is_capped() -> None:
    with pytest.raises(ValueError, match="510"):
        EvSpread(hp=252, attack=252, speed=252)


def test_assumed_spread_is_reported_and_explicit_one_is_not(battle: BattleService) -> None:
    assumed = battle.resolve(PokemonBuild(pokemon="salamence"), MoveRules())
    assert assumed.nature == "adamant"
    assert any("252 attack" in item for item in assumed.assumptions)

    explicit = battle.resolve(
        PokemonBuild(pokemon="salamence", nature="timid", evs=EvSpread(speed=252)), MoveRules()
    )
    assert explicit.settings.evs == {"speed": 252}
    assert not any("EVs" in item or "nature" in item for item in explicit.assumptions)


def test_move_rules_filter_the_learnset(battle: BattleService) -> None:
    salamence = battle.find_pokemon("salamence")
    rules = MoveRules(level_cap=20, exclude_tutor=True, exclude_egg=True)
    legal = battle.legal_moves(salamence, rules)
    assert 0 < len(legal) < len(battle.legal_moves(salamence, MoveRules()))
    for move in legal:
        for source in learn_sources(move, rules):
            assert source not in ("tutor", "egg", "special-egg")
            if source.startswith("level-up "):
                assert int(source.split()[1]) <= 20


def test_damage_covers_each_relevant_defender_ability(battle: BattleService) -> None:
    result = battle.calculate_damage(
        PokemonBuild(pokemon="swampert"), PokemonBuild(pokemon="manectric"), "earthquake"
    )
    assert result["results"][0]["type_effectiveness"] == 2

    electric = battle.calculate_damage(
        PokemonBuild(pokemon="gardevoir"), PokemonBuild(pokemon="manectric"), "thunderbolt"
    )
    by_ability = {row["defender_ability"]: row for row in electric["results"]}
    assert by_ability["lightning-rod"]["damage"] == [0, 0]
    assert by_ability["static"]["damage"][0] > 0


def test_variable_power_moves_require_an_explicit_power(battle: BattleService) -> None:
    attacker, defender = PokemonBuild(pokemon="sceptile"), PokemonBuild(pokemon="salamence")
    with pytest.raises(InvalidRequest, match="power_override"):
        battle.calculate_damage(attacker, defender, "return")
    result = battle.calculate_damage(attacker, defender, "return", power_override=102)
    assert result["results"][0]["power"] == 102


def test_duel_is_reproducible_and_symmetric(battle: BattleService) -> None:
    metagross, swampert = PokemonBuild(pokemon="metagross"), PokemonBuild(pokemon="swampert")
    first = duel(battle, metagross, swampert, iterations=1000)
    assert first == duel(battle, metagross, swampert, iterations=1000)
    mirrored = duel(battle, swampert, metagross, iterations=1000)
    assert first["win_rate"] + mirrored["win_rate"] == pytest.approx(100, abs=6)


def test_mirror_match_is_even(battle: BattleService) -> None:
    flygon = PokemonBuild(pokemon="flygon", ability="levitate")
    assert duel(battle, flygon, flygon, iterations=2000)["win_rate"] == pytest.approx(50, abs=5)


def test_wonder_guard_stops_everything_but_super_effective_moves(battle: BattleService) -> None:
    shedinja = PokemonBuild(pokemon="shedinja")
    walled = PokemonBuild(pokemon="milotic", moves=["surf", "ice-beam"])
    assert duel(battle, shedinja, walled)["win_rate"] == 100


def test_truant_skips_every_other_turn(battle: BattleService) -> None:
    slaking = PokemonBuild(pokemon="slaking", moves=["scratch"])
    wall = PokemonBuild(pokemon="aggron", ability="heavy-metal", moves=["tackle"])
    usage = duel(battle, slaking, wall)["scenarios"][0]
    assert usage["average_turns"] > 2
    assert usage["win_rate"] < 50


def test_sturdy_survives_a_knockout_from_full_hp(battle: BattleService) -> None:
    swampert = PokemonBuild(pokemon="swampert", moves=["earthquake"], evs=EvSpread(attack=252))
    results = {
        # A move without recoil: recoil would take Aggron off full HP and break its own Sturdy.
        ability: duel(
            battle, swampert, PokemonBuild(pokemon="aggron", ability=ability, moves=["tackle"])
        )
        for ability in ("sturdy", "heavy-metal")
    }
    assert results["heavy-metal"]["scenarios"][0]["average_turns"] == 1
    assert results["sturdy"]["scenarios"][0]["average_turns"] == 2


def test_status_moves_are_reported_as_ignored(battle: BattleService) -> None:
    breloom = PokemonBuild(pokemon="breloom", moves=["spore", "seed-bomb"])
    notes = duel(battle, breloom, PokemonBuild(pokemon="swampert"))["notes"]
    assert any("spore ignored" in note for note in notes)


def test_two_pokemon_without_usable_moves_draw(battle: BattleService) -> None:
    breloom = PokemonBuild(pokemon="breloom", moves=["spore"])
    result = duel(battle, breloom, breloom)
    assert result["win_rate"] == 50


def test_team_analysis_covers_every_pairing_and_picks_six(battle: BattleService) -> None:
    pool = ["salamence", "metagross", "swampert", "gardevoir", "breloom", "manectric", "wurmple"]
    opponents = ["milotic", "aggron", "flygon"]
    result = battle.analyze_teams(
        [PokemonBuild(pokemon=name) for name in pool],
        [PokemonBuild(pokemon=name) for name in opponents],
        MoveRules(),
        seed=1,
    )
    assert len(result["matchups"]) == len(pool) * len(opponents)
    assert {row["id"] for row in result["opponent_threats"]} == set(opponents)
    assert len(result["suggested_six"]) == 6
    assert "wurmple" not in result["suggested_six"]


def test_repeated_species_get_distinct_ids(battle: BattleService) -> None:
    flygon = PokemonBuild(pokemon="flygon")
    result = battle.analyze_teams([flygon, flygon], [flygon], MoveRules(), seed=1)
    assert [member["id"] for member in result["my_team"]] == ["flygon#1", "flygon#2"]
    assert "suggested_six" not in result


def test_wind_rider_shiftry_blocks_hurricane(battle: BattleService) -> None:
    result = battle.calculate_damage(
        PokemonBuild(pokemon="pelipper"),
        PokemonBuild(pokemon="shiftry"),
        "hurricane",
    )
    blocked = {
        row["defender_ability"]: row.get("blocked_by_ability") for row in result["results"]
    }
    assert blocked["wind-rider"] == "wind-rider"
    assert any(blocker is None for blocker in blocked.values())


def test_protean_is_reported_as_unmodeled(battle: BattleService) -> None:
    result = battle.calculate_damage(
        PokemonBuild(pokemon="kecleon", ability="protean"),
        PokemonBuild(pokemon="shiftry"),
        "ice-beam",
    )
    assert any("protean" in note for note in result["notes"])
