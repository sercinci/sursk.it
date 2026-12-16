import json

from fastapi.testclient import TestClient

from app.main import app

HEADERS = {
    "Accept": "application/json, text/event-stream",
    "MCP-Protocol-Version": "2025-06-18",
}


def rpc(client: TestClient, method: str, params: dict | None = None, **headers: str) -> dict:
    response = client.post(
        "/mcp",
        headers=HEADERS | headers,
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
    )
    assert response.status_code == 200, response.text
    return response.json()["result"]


def call(client: TestClient, tool: str, **arguments) -> dict:
    return rpc(client, "tools/call", {"name": tool, "arguments": arguments})


def data(result: dict) -> dict:
    assert not result.get("isError"), result
    return json.loads(result["content"][0]["text"])


def test_initialize_and_discover_read_only_tools() -> None:
    with TestClient(app) as client:
        info = rpc(
            client,
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "test", "version": "1"},
            },
        )
        assert info["serverInfo"]["name"] == "sursk.it"
        assert "PokeMMO" in info["instructions"]

        tools = {tool["name"]: tool for tool in rpc(client, "tools/list")["tools"]}
        assert set(tools) == {
            "get_battle_rules",
            "search_items",
            "search_pokemon",
            "get_pokemon",
            "list_pokemon_moves",
            "search_moves",
            "get_move",
            "find_hoenn_encounters",
            "calculate_damage",
            "simulate_duel",
            "analyze_team_matchup",
        }
        assert all(tool["annotations"]["readOnlyHint"] for tool in tools.values())
        assert all(tool["description"] for tool in tools.values())


def test_public_hostname_is_accepted() -> None:
    """The SDK rejects non-localhost Host headers unless told otherwise."""
    with TestClient(app) as client:
        assert rpc(client, "tools/list", Host="sursk.it", Origin="https://claude.ai")["tools"]


def test_only_post_is_served() -> None:
    with TestClient(app) as client:
        response = client.get("/mcp")
        assert response.status_code == 405
        assert response.headers["allow"] == "POST"


def test_data_tools() -> None:
    with TestClient(app) as client:
        salamence = data(call(client, "get_pokemon", pokemon="Salamence"))
        assert salamence["defensive_matchups"]["weaknesses"]["ice"] == 4

        ice_beam = data(call(client, "get_move", move="Geloraggio", lang="it"))
        assert ice_beam["display_name"] == "Geloraggio"
        assert "price_pokeyen" in ice_beam["tm_purchase"]

        dragons = data(call(client, "search_pokemon", types=["dragon"], move="Ice Beam"))
        assert all("dragon" in row["types"] for row in dragons["pokemon"])

        priority = data(call(client, "search_moves", move_type="ice", priority_only=True))
        assert [move["name"] for move in priority["moves"]] == ["ice-shard"]

        learnset = data(call(client, "list_pokemon_moves", pokemon=373, category="special"))
        assert all(move["category"] == "special" for move in learnset["moves"])


def test_rules_are_defaults_and_say_what_is_covered() -> None:
    with TestClient(app) as client:
        rules = data(call(client, "get_battle_rules"))
        assert "replaces the matching default" in rules["precedence"]
        assert set(rules["clauses"]) == {"evasion", "sleep", "ohko", "species", "summon"}
        assert rules["source_updated"]
        assert "not the whole game" in rules["coverage"]

        missing = call(client, "get_pokemon", pokemon="charizard")
        assert missing["isError"]
        assert "can still exist in PokeMMO" in missing["content"][0]["text"]


def test_items_are_searchable_in_both_languages() -> None:
    with TestClient(app) as client:
        found = data(call(client, "search_items", query="Avanzi", lang="it"))
        assert [item["name"] for item in found["items"]] == ["leftovers"]
        assert found["items"][0]["display_name"] == "Avanzi"

        speed = data(call(client, "search_items", query="speed", simulated_only=True))
        assert "choice-scarf" in [item["name"] for item in speed["items"]]
        assert all(item["simulated"] for item in speed["items"])


def test_encounters_by_pokemon_and_localized_location() -> None:
    with TestClient(app) as client:
        bagon = data(call(client, "find_hoenn_encounters", pokemon="bagon"))
        assert [place["location"] for place in bagon["locations"]] == ["Meteor Falls"]

        route = data(call(client, "find_hoenn_encounters", location="Percorso 119", lang="it"))
        assert route["locations"][0]["location"] == "Percorso 119"


def test_simulation_tools() -> None:
    manectric, gyarados = {"pokemon": "manectric"}, {"pokemon": "gyarados"}
    with TestClient(app) as client:
        damage = data(
            call(client, "calculate_damage", attacker=manectric, defender=gyarados, move="thunderbolt")
        )
        assert damage["results"][0]["ohko_chance"] == 100

        result = data(call(client, "simulate_duel", mine=manectric, opponent=gyarados, seed=1))
        assert result["win_rate"] == 100

        teams = data(
            call(client, "analyze_team_matchup", my_team=[manectric], opponent_team=[gyarados])
        )
        assert teams["matchups"][0]["outcome"] == "win"


def test_mistakes_come_back_as_readable_tool_errors() -> None:
    with TestClient(app) as client:
        unknown = call(client, "get_pokemon", pokemon="manetric")
        assert unknown["isError"]
        assert "Did you mean: manectric" in unknown["content"][0]["text"]

        typo = call(
            client,
            "simulate_duel",
            mine={"pokemon": "manectric", "sp_atk": 252},
            opponent={"pokemon": "gyarados"},
        )
        assert typo["isError"]
        assert "sp_atk" in typo["content"][0]["text"]


def test_battle_plan_prompt() -> None:
    with TestClient(app) as client:
        prompt = rpc(
            client,
            "prompts/get",
            {
                "name": "team_battle_plan",
                "arguments": {
                    "my_team": "flygon",
                    "opponent_team": "milotic",
                    "constraints": "level cap 50",
                },
            },
        )
        text = prompt["messages"][0]["content"]["text"]
        assert "My team: flygon" in text
        assert "Constraints: level cap 50" in text


def test_tools_need_no_login_and_set_no_cookie() -> None:
    with TestClient(app) as client:
        assert client.get("/api/auth/me").status_code == 401
        data(call(client, "get_pokemon", pokemon="flygon"))
        assert not client.cookies
