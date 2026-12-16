# Sursk.it

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.119-009688?logo=fastapi&logoColor=white)
![Vue](https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vue.js&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5.8-3178C6?logo=typescript&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-black)

[Sursk.it](https://sursk.it) is a Pokemon data and battle-prep app for PokeMMO players, focused on Gen 3 and Hoenn.
Use it in the browser, or connect Claude, Codex or another assistant to its [MCP server](#mcp-server) and ask
questions or run battle simulations in plain language.

It ships as a monorepo with:

- a FastAPI backend that serves prebuilt JSON datasets
- a Vue 3 frontend for fast browsing/search
- an MCP server with data lookup and battle simulation tools
- build scripts that regenerate Pokemon/move/location/localization data

The repository is open to community contributions.

## Table of Contents

- [Why this project exists](#why-this-project-exists)
- [Features](#features)
- [MCP server](#mcp-server)
- [Architecture](#architecture)
- [Repository layout](#repository-layout)
- [Requirements](#requirements)
- [Quick start (local development)](#quick-start-local-development)
- [Configuration](#configuration)
- [API reference](#api-reference)
- [Data pipeline](#data-pipeline)
- [Testing](#testing)
- [Build and deployment](#build-and-deployment)
- [Contributing](#contributing)
- [Attribution and legal](#attribution-and-legal)
- [License](#license)

## Why this project exists

The app is designed to keep tournament-prep information in one place: Pokemon, moves, and Hoenn encounter locations.  
Instead of scraping at runtime, it serves versioned data files from the repository for predictable performance and deploy stability.

Current branding/domain in the codebase:

- App name: `Sursk.it`
- Domain: [sursk.it](https://sursk.it)

## Features

- Typed JSON API with a consistent envelope format (`data`, `meta`, `error`).
- Pokemon search with combined filters:
  - text/id search (`q`)
  - one or multiple types (`type=grass,poison`)
  - EV yield filter (`ev_yield=speed`)
  - Hoenn-only toggle (`hoenn_only=true`)
  - move filter (`move=tackle`)
  - pagination (`limit`, `offset`)
- Move listing and detail view with:
  - learner lists
  - TM purchase metadata for Hoenn
  - legacy type normalization (Fairy -> Normal for PokeMMO compatibility)
- Hoenn location listing/detail endpoints with encounter tables, map links, and birdview images.
- Pokemon comparison with a damage calculator.
- Team matchup page with type coverage, average stats and speed tiers, plus teams saved in the browser.
- Public, read-only MCP server with battle simulations (see [MCP server](#mcp-server)).
- English and Italian localization flow for API and UI.
- SPA served by the backend in production (single container deployment).

## MCP server

The backend exposes a [Model Context Protocol](https://modelcontextprotocol.io) server at `/mcp`
(streamable HTTP, stateless). It is read-only and needs no account or API key.

### Connect

Claude Code:

```bash
claude mcp add --transport http surskit https://sursk.it/mcp
```

Codex:

```bash
codex mcp add surskit --url https://sursk.it/mcp
```

Claude on web or desktop: add a custom connector with the URL `https://sursk.it/mcp`.

For local development use `http://localhost:8000/mcp`.

Then ask, for example:

> Simulate my Metagross, Swampert and Flygon against Salamence, Milotic and Aggron. Who should I lead with?

### Tools

| Tool | Purpose |
| --- | --- |
| `get_battle_rules` | Standard PokeMMO PvP clauses and bans, dataset coverage |
| `search_pokemon` | Find Pokemon by name, type, move, EV yield |
| `get_pokemon` | Stats, abilities, type matchups |
| `list_pokemon_moves` | Legal moves and how they are learned |
| `search_moves` | Find moves by type, category, power, priority |
| `get_move` | Move details, learners, TM purchase data |
| `search_items` | Held items and their PokeMMO effects |
| `find_hoenn_encounters` | Where to catch a Pokemon, or what lives in a location |
| `calculate_damage` | Damage range and KO chances for one move |
| `simulate_duel` | Monte Carlo 1v1 between two builds |
| `analyze_team_matchup` | Every pairing between two teams, threats and answers |

The `team_battle_plan` prompt walks an assistant through a full team matchup.

Names are accepted in English or Italian. Moves and abilities are validated against the dataset. Anything
left out of a build (EVs, nature, ability, item, moves) is assumed and listed in the response.

### Battle rules

Assistants start from PokeMMO's standard PvP clauses and bans. To play by other rules, say so in the chat;
they replace the defaults:

> Level 50, no tutor moves, no duplicate items, and we can swap two Pokemon between games.

The defaults live in `backend/app/data/battle_rules.json`, which is edited by hand. It summarizes the
PokeMMO wiki and records when that page was last updated.

### Simulation limits

Duels are 1v1 damage races: no switching, status or setup moves, or chance-based secondary effects. Held
items are applied when given; the ones that cannot be simulated are accepted and reported. Recoil is applied, but not weighed when choosing a move. Win rates are matchup indicators, not battle predictions.

Teams are limited to 12 Pokemon per side.

## Architecture

```mermaid
flowchart LR
    A["Vue 3 Frontend (Vite)"] -->|"/api"| B["FastAPI Backend"]
    G["Claude / Codex (MCP client)"] -->|"/mcp"| B
    B --> C["DataRepository (in-memory indexes)"]
    C --> D["backend/app/data/*.json"]
    E["scripts/*.py"] --> D
    A --> F["PokeAPI (evolution chain only, client-side)"]
```

### Runtime behavior

- On startup, FastAPI loads JSON files into memory and builds indexes by id, name, type, and move.
- API routes use a service layer (`PokemonService`) backed by `DataRepository`.
- If frontend assets exist in `backend/static`, FastAPI mounts and serves the SPA.
- If frontend assets are missing, `/` returns an API-style status payload.

## Repository layout

```text
.
├── backend/
│   ├── app/
│   │   ├── api/               # FastAPI routes and dependencies
│   │   ├── battle/            # damage engine and 1v1 duel simulator
│   │   ├── core/              # app config + locale resolution
│   │   ├── data/              # committed JSON datasets
│   │   ├── mcp/               # MCP server: tools, prompt, HTTP endpoint
│   │   ├── providers/         # repository/data access layer
│   │   ├── schemas/           # pydantic models and API envelope
│   │   └── services/          # service layer
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── tests/
├── frontend/
│   ├── scripts/               # damage parity fixture builder
│   ├── src/
│   │   ├── api/               # typed API client
│   │   ├── components/
│   │   ├── pages/
│   │   ├── router/
│   │   ├── stores/
│   │   └── i18n/
│   └── package.json
├── scripts/                   # dataset/localization builders
├── Dockerfile
├── Makefile
└── render.yaml
```

## Requirements

- Python `3.14` (recommended, see `.python-version`)
- Node.js `22+` and npm
- Git

Optional:

- Docker (for one-container local/prod-like run)

## Quick start (local development)

### 1) Clone and create Python environment

```bash
git clone https://github.com/sercinci/sursk.it.git
cd sursk.it
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements-dev.txt
```

### 2) Run backend

```bash
cd backend
uvicorn app.main:app --reload
```

Backend URL: `http://localhost:8000`  
OpenAPI docs: `http://localhost:8000/docs`

### 3) Run frontend (second terminal)

```bash
cd frontend
npm install
npm run dev
```

Frontend URL: `http://localhost:5173`  
Vite proxies `/api` and `/mcp` to `http://localhost:8000`.

### Makefile shortcuts

From repo root:

```bash
make backend
make frontend
make test
make build-data
```

## Configuration

### Backend environment variables

| Variable | Default | Description |
| --- | --- | --- |
| `APP_NAME` | `Sursk.it` | App name returned by root fallback response |
| `APP_DOMAIN` | `sursk.it` | Domain metadata returned by root fallback response |
| `FRONTEND_DIST` | `backend/static` | Folder mounted as SPA assets |

Login is optional locally. To enable it, copy `.env.example` to `.env` and fill in your own values. Never commit `.env`.

| Variable | Default | Description |
| --- | --- | --- |
| `XCORE_CLIENT_ID` | empty | OAuth client id. Login returns `503` without it |
| `XCORE_CLIENT_SECRET` | empty | OAuth client secret |
| `XCORE_BASE_URL` | see `config.py` | OAuth provider base URL |
| `XCORE_REDIRECT_URI` | `http://localhost:5173/api/auth/callback` | OAuth callback URL |
| `SESSION_SECRET_KEY` | empty | Signs the session cookie. Required on Render |

The MCP server and the data API work without any of these.

### Frontend environment variables

| Variable | Default | Description |
| --- | --- | --- |
| `VITE_API_BASE` | `/api` | Backend API base path |
| `VITE_POKEAPI_BASE` | `https://pokeapi.co/api/v2` | Used for evolution-chain requests in UI |

## API reference

All responses use this envelope:

```json
{
  "data": {},
  "meta": {},
  "error": null
}
```

Error responses:

```json
{
  "data": null,
  "meta": {},
  "error": {
    "code": "http_404",
    "message": "Pokemon '9999' not found",
    "details": null
  }
}
```

### Endpoints

| Method | Path | Notes |
| --- | --- | --- |
| `GET` | `/api/health` | Health probe |
| `GET` | `/api/pokemon` | List/search Pokemon |
| `GET` | `/api/pokemon/{pokemon_id}` | Pokemon detail |
| `GET` | `/api/pokemon/{pokemon_id}/moves` | Moves for one Pokemon |
| `GET` | `/api/moves` | Move list |
| `GET` | `/api/moves/{move_name}` | Move detail + learners |
| `GET` | `/api/locations` | Base location list |
| `GET` | `/api/locations/pokemmo/hoenn` | Hoenn-specific location list |
| `GET` | `/api/locations/pokemmo/hoenn/{location_name}` | Hoenn location detail |
| `GET` | `/api/meta/types` | List of Pokemon types present in dataset |

### Query params: `/api/pokemon`

| Param | Type | Default | Description |
| --- | --- | --- | --- |
| `q` | string | `null` | Name or number search (`25`, `#025`, `treecko`) |
| `type` | string | `null` | Comma-separated type filter (`grass,poison`) |
| `ev_yield` | string | `null` | EV stat filter (`speed`, `special-attack`, etc.) |
| `hoenn_only` | bool | `false` | Restrict ids to Gen 3 range |
| `move` | string | `null` | Filter Pokemon by move slug |
| `limit` | int | `24` | Page size (`1..100`) |
| `offset` | int | `0` | Page offset (`>= 0`) |

### Locale resolution

Locale is selected without a URL prefix:

- query override: `?lang=en` or `?lang=it`
- fallback: `Accept-Language` request header
- default: `en`

## Data pipeline

The app intentionally relies on pre-generated files in `backend/app/data`.
Core files include:

- `pokemon.json`
- `moves.json`
- `move_details.json`
- `locations.json`
- `pokemmo_hoenn_locations.json`
- `localization_it.json`
- `move_tm_hoenn_lookup.json`

### Scripts

| Script | Purpose | Writes |
| --- | --- | --- |
| `scripts/build_data.py` | Builds base Pokemon/move/location/move-detail data from PokeAPI | `pokemon.json`, `moves.json`, `locations.json`, `move_details.json` |
| `scripts/build_pokemmo_hoenn_locations.py` | Builds Hoenn encounter/location details from PokeMMO wiki (+ fallbacks) | `pokemmo_hoenn_locations.json` |
| `scripts/augment_hoenn_crossgen_pokemon.py` | Adds capturable Gen1/Gen2 entries seen in Hoenn encounter data | updates `pokemon.json` |
| `scripts/sync_pokemmo_learnsets.py` | Overlays current PokeMMO learnsets, move metadata, Pokemon core fields, and Italian display names from the local client dump when available | updates `pokemon.json`, `moves.json`, `move_details.json`, `localization_it.json` |
| `scripts/build_it_localization.py` | Builds Italian move/ability/location localization dataset | `localization_it.json` |

### Recommended regeneration order

```bash
source .venv/bin/activate
pip install -r backend/requirements-dev.txt

python3 scripts/build_data.py
python3 scripts/build_pokemmo_hoenn_locations.py
python3 scripts/augment_hoenn_crossgen_pokemon.py
python3 scripts/sync_pokemmo_learnsets.py
python3 scripts/build_it_localization.py
```

Note:

- These scripts call external services and can take time.
- `scripts/sync_pokemmo_learnsets.py` defaults to the macOS client export at `~/Library/Application Support/com.pokeemu.macos/pokemmo-client-live/dump/resources/dump.zip` when it exists.
- Commit regenerated data together with code changes that depend on it.

## Testing

Run backend tests from repository root:

```bash
source .venv/bin/activate
pytest
```

The suite covers API behavior (filters, localization, envelope shape), the MCP server over HTTP, the duel
simulator, and parity between the two damage engines.

The damage formula exists twice: `frontend/src/utils/pokemmoDamage.ts` (site calculator) and
`backend/app/battle/damage.py` (MCP tools). `backend/tests/fixtures/damage_parity.json` holds results from
the TypeScript engine, and the Python engine must reproduce them. After changing the formula, update both
engines and regenerate the fixture:

```bash
cd frontend && npm run build:damage-fixtures
```

## Build and deployment

### Docker (single deploy image)

Build:

```bash
docker build -t sursk-it .
```

Run:

```bash
docker run --rm -p 8000:8000 sursk-it
```

Open `http://localhost:8000`.

The Dockerfile:

- builds frontend assets in a Node stage
- installs backend deps in Python stage
- copies `frontend/dist` into `backend/static`
- serves both API + SPA from one FastAPI process

### Render

`render.yaml` is included for Docker-based deploys.  
Primary service config:

- type: `web`
- env: `docker`
- plan: `starter`
- autoDeploy: `true`

## Contributing

Contributions are welcome.

### Development workflow

1. Fork and clone the repository.
2. Create a feature branch.
3. Run the app locally (backend + frontend).
4. Run `pytest` before opening a PR.
5. If your change affects datasets, run the relevant build scripts and commit updated files.
6. Open a pull request with clear scope and testing notes.

### PR checklist

- Code is typed and readable.
- API responses keep the `ApiEnvelope` contract.
- Frontend handles loading and error states.
- Tests pass locally.
- Generated JSON changes are intentional and documented.

### Issue reports

Please include:

- expected behavior
- actual behavior
- reproduction steps
- relevant logs/screenshots
- OS + Python + Node versions

## Attribution and legal

This project references Pokemon-related data and community resources.
Primary sources used by scripts and/or UI:

- [PokeAPI](https://pokeapi.co/)
- [PokeMMO ShoutWiki](https://pokemmo.shoutwiki.com/wiki/Main_Page)
- [PokemonCentral Wiki](https://wiki.pokemoncentral.it/)
- [Bulbapedia / Bulbagarden Archives](https://bulbapedia.bulbagarden.net/)
- [PokeMMO Fandom Wiki](https://pokemmo.fandom.com/)

Pokemon is a trademark of Nintendo/Creatures Inc./GAME FREAK.
This repository is a fan-made informational project and is not affiliated with or endorsed by Nintendo, Game Freak, or The Pokemon Company.

## License

Code in this repository is licensed under the MIT License.  
See [LICENSE](./LICENSE).
