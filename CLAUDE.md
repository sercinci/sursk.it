# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

**Backend** (from repo root, venv must be active):
```bash
source .venv/bin/activate
pip install -r backend/requirements-dev.txt
cd backend && uvicorn app.main:app --reload   # http://localhost:8000
# or via Makefile:
make backend
```

**Frontend** (second terminal):
```bash
cd frontend && npm install && npm run dev     # http://localhost:5173
# or:
make frontend
```

**Tests** (from repo root, venv active):
```bash
pytest                  # runs backend/tests/
pytest backend/tests/test_api_smoke.py        # single test file
```

**Build frontend for production**:
```bash
cd frontend && npm run build    # outputs to frontend/dist/
# In Docker the dist is copied to backend/static/ automatically
```

**Regenerate damage parity fixture** (after changing the damage formula):
```bash
cd frontend && npm run build:damage-fixtures
```

**Regenerate data** (run in order, calls external APIs):
```bash
python3 scripts/build_data.py
python3 scripts/build_pokemmo_hoenn_locations.py
python3 scripts/augment_hoenn_crossgen_pokemon.py
python3 scripts/build_it_localization.py
```

## Architecture

This is a monorepo with a FastAPI backend (REST API + MCP server) and a Vue 3 frontend deployed as a single Docker container.

### Backend (`backend/`)

- **Startup**: `DataRepository` loads all JSON files from `backend/app/data/` into memory and builds indexes by id, name, type, and move. A single `PokemonService` instance (stored on `app.state`) wraps the repository.
- **Layers**: `api/routes.py` → `services/pokemon_service.py` → `providers/repository.py` → `app/data/*.json`
- **API envelope**: All responses use `ApiEnvelope[T]` with `data`, `meta`, and `error` fields. Use `success()` / `failure()` helpers from `app/schemas/common.py` — never return raw dicts from route handlers.
- **Locale**: Resolved per-request in `app/core/locale.py` via `?lang=` query param or `Accept-Language` header; passed as a dependency to routes and down to the service/repository.
- **MCP server** (`app/mcp/`): Public, read-only, stateless streamable HTTP at `/mcp`, so Claude/Codex can query data and run simulations. Tools in `server.py` are thin wrappers over `BattleService` / `PokemonService`; raise `InvalidRequest` for user-fixable input so the assistant gets a readable error. MCP responses do not use `ApiEnvelope`. The session manager can run only once, so it is built inside the app lifespan.
- **Battle engine** (`app/battle/`): `damage.py` is a port of `frontend/src/utils/pokemmoDamage.ts`. Change both together, then regenerate the parity fixture; `test_damage_parity.py` compares them. `duel.py` is the Monte Carlo 1v1 simulator on top of it. Effects that are not modeled must be reported in the response `notes`, never silently ignored. Held items (`items.py`) exist only in the Python engine; without an item both engines must still match. Item numbers come from the PokeMMO client text, not the main games.
- **Battle rules** (`app/data/battle_rules.json`): hand-edited PokeMMO PvP defaults, served by `get_battle_rules`. Rules a user states in the chat take precedence, so do not store rules of specific tournaments.
- **SPA serving**: In production, if `backend/static/` exists, FastAPI mounts it as an SPA (all unknown paths → `index.html`) via the custom `SPAStaticFiles` class in `main.py`.

### Frontend (`frontend/src/`)

- **Stack**: Vue 3, TypeScript, Vite, TailwindCSS, TanStack Vue Query (data fetching), Pinia (filters state), vue-router.
- **`@` alias** resolves to `frontend/src/`.
- **API client** (`src/api/client.ts`): All calls go through `request<T>()` which hits `VITE_API_BASE` (default `/api`) and appends `?lang=` automatically. Evolution chains are the only data fetched directly from PokeAPI (client-side), not from the backend.
- **Types** (`src/types.ts`): Single source of truth for all API response shapes; mirrors Pydantic schemas in `backend/app/schemas/domain.py`.
- **Dev proxy**: Vite proxies `/api` and `/mcp` → `http://localhost:8000`, so no CORS issues during development.

### Data pipeline

Pre-generated JSON files in `backend/app/data/` are committed and served directly — no database, no runtime scraping. Scripts in `scripts/` regenerate these files from PokeAPI and PokeMMO wiki sources. Commit regenerated data together with any code changes that depend on it.

### PokeMMO game settings

The data targets PokeMMO with these specific settings, which determine which Pokemon, moves, and TMs are valid:

- **Pokemon types**: generation 2–5 (i.e. types introduced up to Gen 5 are present; Fairy type from Gen 6 is normalized to Normal for PokeMMO compatibility)
- **Client dump overlay**: current PokeMMO learnsets, move metadata, Pokemon types/stats/EV yields/ability slots, and Italian move/ability display names are overlaid after the PokeAPI base build from the client `Dump Moddable Resources -> Pokedex Data` export when available. Move learn methods include level-up, TM, tutor, egg, pre-evolution, evolution, and special/event labels.

Primary data sources: local PokeMMO client dump, [PokeMMO ShoutWiki – Hoenn](https://pokemmo.shoutwiki.com/wiki/Hoenn), [PokeMMO Hub Pokédex](https://pokemmohub.com/tools/pokedex/). [PokeMMO Data](https://github.com/PokeMMOZone/PokeMMO-Data) is kept as a fallback/reference source.

### Deployment

Single Docker image: Node stage builds frontend, Python stage installs backend deps, `frontend/dist` is copied to `backend/static/`, FastAPI serves both. Deployed on Render via `render.yaml`.
