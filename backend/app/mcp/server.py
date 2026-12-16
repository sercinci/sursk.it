"""MCP server: PokeMMO data and battle simulations for Claude, Codex and other MCP clients.

The server only supplies facts and simulations; reasoning is left to the connected assistant,
so it needs no model, API key or user account. Every tool is read-only.
"""

from __future__ import annotations

import functools
import json
from collections.abc import Callable
from typing import Annotated, Any, Literal

import anyio
import anyio.to_thread
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from app.battle.items import ITEMS
from app.battle.move_effects import NOT_SIMULATED
from app.battle.type_chart import defensive_profile
from app.core.config import DATA_DIR
from app.schemas.battle import MoveRules, PokemonBuild, Weather
from app.schemas.domain import LocationDetail, PokemonMove
from app.services.battle_service import BattleService, learn_sources
from app.services.lookup import InvalidRequest, NameIndex

MAX_TEAM_SIZE = 12
# Simulations are CPU-bound; cap how many run at once so the website stays responsive.
MAX_CONCURRENT_SIMULATIONS = 2

Lang = Annotated[Literal["en", "it"], Field(description="Language of names and descriptions")]
PokemonRef = Annotated[str | int, Field(description="Pokemon name or National Dex number")]
WeatherParam = Annotated[
    Weather | None,
    Field(description="Omit to derive it from Drizzle/Drought; pass 'clear' to force none"),
]
Team = Annotated[list[PokemonBuild], Field(min_length=1, max_length=MAX_TEAM_SIZE)]

BATTLE_RULES = json.loads((DATA_DIR / "battle_rules.json").read_text(encoding="utf-8"))
RULES_PRECEDENCE = (
    "These are the defaults. Any rule the user states (level, allowed or banned Pokemon, moves, "
    "abilities or items, team size, clauses, changes between games) replaces the matching default. "
    "If the user mentions a tournament or custom format without giving its rules, ask for them."
)

INSTRUCTIONS = """\
PokeMMO Pokedex data and battle simulations (Hoenn-centred dataset, Gen 5 mechanics).

- {coverage}
- Before advising on a team or match, call get_battle_rules. Those PokeMMO rules are the default;
  rules the user gives replace them.
- PokeMMO differs from the main games: learnsets, some stats and move data are its own, there is
  no Fairy type, and there are no Mega Evolutions, Z-moves or Dynamax. Trust these tools over
  memory for types, effectiveness, learnsets and damage.
- Names are matched loosely, in English or Italian. Stat names use hyphens in results.
- For a team matchup call analyze_team_matchup first, then simulate_duel or calculate_damage on
  the pairings that decide it.
- Unknown abilities, moves and spreads are allowed. Results list what was "assumed"; tell the
  user about assumptions that matter and ask for the real set when it would change the answer.
- Pass held items in builds when known; look up PokeMMO's versions with search_items, since some
  effects and names differ from the main games.
- Simulations are 1v1 damage races without switching, status or setup moves. Account for those
  yourself and present win rates as indicators, not predictions.
"""

BATTLE_PLAN_PROMPT = """\
Prepare a PokeMMO battle plan using the sursk.it tools.

My team: {my_team}
Opponent team: {opponent_team}
{constraints}
0. Call get_battle_rules. Any constraint I gave replaces the matching default. Leave out anything
   the resulting rules forbid, and say which rules you used.
1. Call analyze_team_matchup with everything known about both teams (level, ability, item, nature,
   EVs, moves). If my list has more than 6 Pokemon it is a pool: choose 6 and say why the rest stay
   on the bench. Use suggested_six as a starting point, not as the answer.
2. Check the pairings that decide the match with simulate_duel or calculate_damage, covering each
   possible opponent ability when it changes the outcome.
3. Use list_pokemon_moves for what the simulator ignores: setup, hazards, status, priority and
   surprise TM or tutor coverage on the opponent's side.

Then report:
- Verdict: who is favoured and the two or three facts that decide it.
- Lead: which Pokemon and why.
- Opponent threats, most dangerous first: my best answer and the move to use.
- Switch-ins: one per opponent Pokemon.
- Game plan: early, mid and late game, including the win condition.
- If I have a bench: one to three swaps for games 2 and 3 of a best-of-3, each tied to a likely
  opponent adjustment.

Only call a move super effective, or recommend it, if the tools confirm it. State speed and damage
figures for key claims, and flag anything that depends on an unknown ability, item or spread.
"""


def _compact(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def build_mcp_server(battle: BattleService) -> MCPServer:
    service = battle.pokemon_service
    server = MCPServer(
        name="sursk.it",
        title="Sursk.it PokeMMO",
        version="1.1.0",
        instructions=INSTRUCTIONS.format(coverage=battle.coverage),
        website_url="https://sursk.it",
    )
    simulations = anyio.CapacityLimiter(MAX_CONCURRENT_SIMULATIONS)

    def tool(title: str, *, simulation: bool = False) -> Callable[[Callable[..., dict]], object]:
        """Register a tool that runs off the event loop and answers with compact JSON."""

        def decorator(function: Callable[..., dict]) -> object:
            @functools.wraps(function)
            async def run(**arguments: Any) -> str:
                try:
                    payload = await anyio.to_thread.run_sync(
                        functools.partial(function, **arguments),
                        limiter=simulations if simulation else None,
                    )
                except InvalidRequest as exc:
                    raise ToolError(str(exc)) from exc
                return _compact(payload)

            run.__annotations__ = {**function.__annotations__, "return": "str"}
            return server.tool(
                title=title,
                annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False),
                structured_output=False,
            )(run)

        return decorator

    def move_row(move: PokemonMove, lang: str) -> dict[str, Any]:
        row: dict[str, Any] = {
            "name": move.name,
            "type": move.type,
            "category": move.category,
            "power": move.power,
            "accuracy": move.accuracy,
            "pp": move.pp,
        }
        if lang != "en":
            row["display_name"] = move.localized_names.get(lang)
        if move.priority:
            row["priority"] = move.priority
        if move.true_damage or move.name in NOT_SIMULATED:
            row["special_damage"] = NOT_SIMULATED.get(move.name, "fixed damage")
        return row

    # ── Rules ───────────────────────────────────────────────────────────────

    @tool("Get battle rules")
    def get_battle_rules() -> dict:
        """Standard PokeMMO PvP clauses and bans, and what this server covers.

        Call it before giving team or battle advice. Rules stated by the user take precedence.
        """
        return {
            "precedence": RULES_PRECEDENCE,
            **BATTLE_RULES,
            "enforced_by_tools": (
                "Nothing here is enforced by the simulations. Apply move limits with the rules "
                "argument (level_cap, exclude_tutor, exclude_egg) and check the rest yourself."
            ),
            "coverage": battle.coverage,
        }

    @tool("Search held items")
    def search_items(
        query: Annotated[
            str | None, Field(description="Part of a name or effect, e.g. 'berry' or 'speed'")
        ] = None,
        simulated_only: Annotated[
            bool, Field(description="Only items the simulations apply")
        ] = False,
        lang: Lang = "en",
    ) -> dict:
        """Held items that matter in battle, with their PokeMMO effect."""
        words = (query or "").lower().replace("-", " ").split()
        rows = []
        for item in ITEMS.values():
            text = " ".join((item.name, item.italian, item.effect, *item.aliases))
            if (item.simulated or not simulated_only) and all(
                word in text.lower().replace("-", " ") for word in words
            ):
                row = {"name": item.name, "effect": item.effect, "simulated": item.simulated}
                if lang == "it":
                    row["display_name"] = item.italian
                rows.append(row)
        return {"total": len(rows), "items": rows}

    # ── Data ────────────────────────────────────────────────────────────────

    @tool("Search Pokemon")
    def search_pokemon(
        query: Annotated[str | None, Field(description="Part of a name, or a dex number")] = None,
        types: Annotated[list[str] | None, Field(description="Must have all of these types")] = None,
        ev_yield: Annotated[str | None, Field(description="Stat, e.g. 'speed'")] = None,
        move: Annotated[str | None, Field(description="Must be able to learn this move")] = None,
        hoenn_only: Annotated[bool, Field(description="Only dex numbers 252-386")] = False,
        limit: Annotated[int, Field(ge=1, le=100)] = 25,
        offset: Annotated[int, Field(ge=0)] = 0,
    ) -> dict:
        """Find Pokemon by name, type, EV yield or learnable move. Excludes legendaries."""
        rows, total = service.search_pokemon(
            q=query,
            pokemon_types=types,
            ev_yield=ev_yield,
            hoenn_only=hoenn_only,
            move=battle.find_move(move).name if move else None,
            limit=limit,
            offset=offset,
        )
        return {
            "total": total,
            "offset": offset,
            "pokemon": [
                {"id": row.id, "name": row.name, "types": row.types, "ev_yield": row.ev_yield}
                for row in rows
            ],
        }

    @tool("Get Pokemon")
    def get_pokemon(pokemon: PokemonRef, lang: Lang = "en") -> dict:
        """Types, base stats, abilities, type matchups, EV yield and Hoenn locations of a Pokemon."""
        found = battle.find_pokemon(pokemon)
        detail = service.get_pokemon(found.id, locale=lang) or found
        return {
            "id": detail.id,
            "name": detail.name,
            "types": detail.types,
            "base_stats": detail.stats,
            "abilities": [
                {
                    "name": ability.name,
                    "display_name": ability.display_name or ability.name.replace("-", " ").title(),
                    "description": ability.description,
                }
                for ability in detail.abilities
            ],
            "defensive_matchups": defensive_profile(detail.types),
            "ev_yield": detail.ev_yield,
            "hoenn_locations": [
                location.display_name
                for location in service.list_hoenn_encounters(locale=lang)
                if any(entry.pokemon_id == detail.id for entry in location.encounters)
            ],
        }

    @tool("List a Pokemon's moves")
    def list_pokemon_moves(
        pokemon: PokemonRef,
        category: Literal["physical", "special", "status"] | None = None,
        move_type: Annotated[str | None, Field(description="Move type, e.g. 'ice'")] = None,
        rules: MoveRules | None = None,
        lang: Lang = "en",
    ) -> dict:
        """PokeMMO learnset of a Pokemon and how each move is learned."""
        found = battle.find_pokemon(pokemon)
        rules = rules or MoveRules()
        moves = [
            {**move_row(move, lang), "learned_by": learn_sources(move, rules)}
            for move in battle.legal_moves(found, rules)
            if (category is None or move.category == category)
            and (move_type is None or move.type == move_type.strip().lower())
        ]
        return {"pokemon": found.name, "total": len(moves), "moves": moves}

    @tool("Search moves")
    def search_moves(
        query: Annotated[str | None, Field(description="Part of a move name")] = None,
        move_type: Annotated[str | None, Field(description="Move type, e.g. 'ice'")] = None,
        category: Literal["physical", "special", "status"] | None = None,
        min_power: Annotated[int | None, Field(ge=1)] = None,
        priority_only: Annotated[bool, Field(description="Only moves with raised priority")] = False,
        limit: Annotated[int, Field(ge=1, le=100)] = 50,
        lang: Lang = "en",
    ) -> dict:
        """Find moves by name, type, category, power or priority."""
        needle = (query or "").strip().lower().replace("-", " ")
        rows = [
            move
            for move in service.list_moves(locale=lang)
            if (
                not needle
                or needle in move.name.replace("-", " ")
                or any(needle in name.lower() for name in move.localized_names.values())
            )
            and (move_type is None or move.type == move_type.strip().lower())
            and (category is None or move.category == category)
            and (min_power is None or (move.power or 0) >= min_power)
            and (not priority_only or (move.priority or 0) > 0)
        ]
        return {
            "total": len(rows),
            "moves": [
                move_row(PokemonMove(**move.model_dump()), lang) for move in rows[:limit]
            ],
        }

    @tool("Get move")
    def get_move(
        move: Annotated[str, Field(description="Move name in English or Italian")],
        lang: Lang = "en",
    ) -> dict:
        """Move data, effect, where to buy its TM in Hoenn, and every Pokemon that learns it."""
        found = battle.find_move(move)
        detail = service.get_move_detail(found.name, locale=lang)
        listed = next((row for row in service.list_moves(lang) if row.name == found.name), found)
        payload = move_row(PokemonMove(**listed.model_dump()), lang)
        if detail is None:
            return payload
        payload["description"] = detail.description
        if detail.tm_purchase:
            payload["tm_purchase"] = detail.tm_purchase.model_dump(exclude_none=True)
        payload["learners"] = {
            learner.pokemon_name: learn_sources(
                PokemonMove(name=found.name, methods=learner.methods), MoveRules()
            )
            for learner in detail.learners
        }
        return payload

    @tool("Find Hoenn encounters")
    def find_hoenn_encounters(
        pokemon: PokemonRef | None = None,
        location: Annotated[str | None, Field(description="e.g. 'Route 119', 'Meteor Falls'")] = None,
        lang: Lang = "en",
    ) -> dict:
        """Where a Pokemon appears in Hoenn, or what appears at a location. Give at least one."""
        if pokemon is None and location is None:
            raise InvalidRequest("Give a pokemon, a location, or both.")
        pokemon_id = battle.find_pokemon(pokemon).id if pokemon is not None else None
        places = service.list_hoenn_encounters(locale=lang)
        if location is not None:
            index: NameIndex[LocationDetail] = NameIndex("Hoenn location")
            for place in places:
                index.add(place.display_name, place)
            for place in places:
                index.add(place.name, place)
            for english, place in zip(service.list_hoenn_encounters(), places):
                index.add(english.display_name, place)
            places = [index.find(location)]
        return {
            "locations": [
                {
                    "location": place.display_name,
                    "source": place.source_url,
                    "encounters": [
                        entry.model_dump(exclude_none=True, exclude={"category", "pokemon_id"})
                        for entry in entries
                    ],
                }
                for place in places
                if (
                    entries := [
                        entry
                        for entry in place.encounters
                        if pokemon_id is None or entry.pokemon_id == pokemon_id
                    ]
                )
            ]
        }

    # ── Simulations ─────────────────────────────────────────────────────────

    @tool("Calculate damage", simulation=True)
    def calculate_damage(
        attacker: PokemonBuild,
        defender: PokemonBuild,
        move: str,
        weather: WeatherParam = None,
        critical: bool = False,
        power_override: Annotated[
            int | None,
            Field(ge=1, le=500, description="For variable-power moves such as Return or Flail"),
        ] = None,
        type_override: Annotated[
            str | None, Field(description="For moves whose type varies, such as Hidden Power")
        ] = None,
    ) -> dict:
        """Exact damage rolls and KO chances of one move, for every relevant ability combination.

        Same engine as the Compare page on sursk.it, plus held items when given.
        """
        return battle.calculate_damage(
            attacker, defender, move, weather, critical, power_override, type_override
        )

    @tool("Simulate a 1v1", simulation=True)
    def simulate_duel(
        mine: PokemonBuild,
        opponent: PokemonBuild,
        weather: WeatherParam = None,
        rules: MoveRules | None = None,
        iterations: Annotated[int, Field(ge=50, le=2000, description="Battles per scenario")] = 500,
        seed: Annotated[int | None, Field(description="Set for reproducible results")] = None,
    ) -> dict:
        """Simulate many 1v1 battles and report win rate, speed, moves used and HP left.

        Both sides attack with their best move every turn. Models damage rolls, accuracy, critical
        hits, priority, recoil, drain, recharge and charge turns, guaranteed stat changes, weather
        held items and most relevant abilities. Unknown abilities produce one scenario each.
        """
        return battle.simulate_duel(
            mine, opponent, rules or MoveRules(), weather, iterations, seed
        )

    @tool("Analyze team matchup", simulation=True)
    def analyze_team_matchup(
        my_team: Team,
        opponent_team: Team,
        weather: WeatherParam = None,
        rules: MoveRules | None = None,
        seed: Annotated[int | None, Field(description="Set for reproducible results")] = None,
    ) -> dict:
        """Simulate every 1v1 between two teams (1-12 Pokemon each).

        Returns per-pairing win rate, speeds and best moves, each member's good and bad matchups,
        and opponent threats with my best answers. Move notes read "name effectiveness
        min-max% of HP (KO chance)". Pools above 6 also get a suggested_six.
        """
        return battle.analyze_teams(my_team, opponent_team, rules or MoveRules(), weather, seed)

    @server.prompt(title="Team battle plan")
    def team_battle_plan(my_team: str, opponent_team: str, constraints: str = "") -> str:
        """Full matchup breakdown: lead, threats, switch-ins, game plan and best-of-3 swaps."""
        return BATTLE_PLAN_PROMPT.format(
            my_team=my_team,
            opponent_team=opponent_team,
            constraints=f"Constraints: {constraints}\n" if constraints else "",
        )

    return server
