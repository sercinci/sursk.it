import { computed, readonly, ref } from "vue";

export type AppLocale = "en" | "it";

const STORAGE_KEY = "surskit.locale";
const SUPPORTED_LOCALES: AppLocale[] = ["en", "it"];

const UI_MESSAGES: Record<AppLocale, Record<string, string>> = {
  en: {
    "brand.tagline": "Walks on water",

    "nav.pokedex": "Pokédex",
    "nav.moves": "Moves",
    "nav.locations": "Locations",
    "nav.compare": "Compare",
    "nav.team": "Team",
    "nav.about": "About",
    "nav.language": "Language",

    "about.eyebrow": "About",
    "about.title": "About Sursk.it",
    "about.intro":
      "Sursk.it is a lightweight place to explore the Pokemon data my friends and I use for our 3rd generation PokeMMO tournament. The goal is simple: keep the information we need in one fast, clean interface instead of spreading it across a dozen tabs.",
    "about.purpose_title": "What this site is for",
    "about.purpose_body_1":
      "This project started as a personal tool built around a specific use case: team building, move checking, matchup research, and quick lookups during tournament prep. Existing community resources already do excellent work. Sursk.it is not meant to replace them. It is meant to bring the pieces I rely on into a single, fluid experience that is easier to navigate and faster to use.",
    "about.purpose_body_2":
      "The primary focus is still my own workflow, so the product will continue to evolve around practical needs. If it is useful for your runs, your tournaments, or your own planning, use it freely.",
    "about.purpose_body_3":
      "Contributions are welcome anytime. If you want to improve the data, the tools, or the interface, you are invited to take part.",
    "about.name_title": "Why Surskit?",
    "about.name_body_1":
      "\"I picked Surskit because it can walk on water. Building something that does not sink seemed promising.\"",
    "about.thanks_title": "Thank you",
    "about.thanks_body":
      "This project stands on top of a lot of excellent community work. These are some of the resources that helped shape it:",
    "about.login_title": "Login",
    "about.login_body":
      "You log in to Sursk.it with an Uzora account. Uzora is one profile for your games on PC, PlayStation, Xbox and more:",
    "about.legal_title": "Legal info",
    "about.legal_body_1":
      "Pokémon © 2002–2026 Pokémon. © 1995–2026 Nintendo/Creatures Inc./GAME FREAK inc. ™, ® and Pokémon character names are trademarks of Nintendo.",
    "about.legal_body_2": "No copyright or trademark infringement is intended in using Pokémon content on this page.",
    "about.signature_prefix": "Developed by Pokemon Trainer",
    "about.signature_suffix": "Built with patience, data, and a few Repels.",
    "about.bmc": "Buy me a coffee",

    "home.eyebrow": "Glide Through Hoenn",
    "home.title": "A lightweight Pokédex for fast Gen 3 PokeMMO prep.",
    "home.description": "Sursk.it brings Pokemon, moves, and Hoenn locations into one fluid interface so you can search quickly, compare cleanly, and stop wrestling with a stack of tabs.",
    "home.open_pokedex": "Open Pokédex",
    "home.browse_moves": "Browse Moves",
    "home.notes_title": "Why It Feels Light",
    "home.note_static_data": "Static data, fast load times, minimal noise.",
    "home.note_shareable_filters": "URL-driven filters for quick, shareable searches.",
    "home.note_single_deploy": "Built to stay simple instead of becoming a dashboard.",
    "home.domain": "Domain: sursk.it",

    "pokedex.title": "Pokédex Search",
    "pokedex.subtitle": "Search by name or Pokédex number and open a Pokémon to see details.",
    "pokedex.showing": "Showing {count} of {total}",
    "pokedex.prev": "Prev",
    "pokedex.next": "Next",
    "pokedex.page": "Page {page}",
    "pokedex.empty": "No Pokémon found.",

    "filters.search": "Search",
    "filters.search_placeholder": "Search by name or number (e.g. pikachu or 25)",
    "filters.hoenn_only": "Gen.3 only",
    "filters.type": "Type",
    "filters.ev_yield": "EV Yield",
    "filters.ev_all": "All EV yields",
    "filters.clear": "Clear filters",

    "moves.title": "Moves",
    "moves.subtitle": "Complete move list loaded from static JSON.",
    "moves.filter_placeholder": "Filter moves",
    "moves.filter.type": "Type",
    "moves.filter.category": "Category",
    "moves.filter.all_types": "All types",
    "moves.filter.all_categories": "All categories",
    "moves.column.move": "Move",
    "moves.column.type": "Type",
    "moves.column.category": "Category",
    "moves.column.power": "Power",
    "moves.column.pp": "PP",
    "moves.column.accuracy": "Accuracy",
    "moves.column.priority": "Priority",
    "moves.power.special_damage": "Special",
    "moves.description": "Description",
    "moves.effectiveness": "Effectiveness",
    "moves.no_matchups": "No type matchup data available.",
    "moves.loading_detail": "Loading move details...",
    "moves.no_description": "No description available.",
    "moves.tm_purchase": "TM purchase",
    "moves.price": "Price",
    "moves.learners": "Learners",
    "moves.loading_learners": "Loading learner data...",
    "moves.no_learners": "No learner data available.",

    "type_tooltip.pokemon_context": "Pokémon defense",
    "type_tooltip.move_context": "move offense",
    "type_tooltip.aria": "{type} type matchup: {context}",

    "locations.region": "Hoenn Region",
    "locations.title": "Locations",
    "locations.subtitle": "Browse each Hoenn area and preview the capturable Pokémon sprites.",
    "locations.search": "Search Locations",
    "locations.search_placeholder": "Type a location name (e.g. Slateport, Route 119, Granite)",
    "locations.locations_count": "{count} locations",
    "locations.no_match_section": "No matching locations in this section.",
    "locations.no_section": "No locations in this section yet.",
    "locations.none": "No Hoenn location data found.",
    "locations.section.settlements": "Settlements",
    "locations.section.routes": "Routes",
    "locations.section.landmarks": "Landmarks",
    "locations.section.settlements_desc": "Cities and towns, including places where water encounters may be available.",
    "locations.section.routes_desc": "Route areas across Hoenn, including overworld and underwater route variants.",
    "locations.section.landmarks_desc": "Caves, forests, towers, and other non-route, non-settlement areas.",

    "location_detail.back": "Back to Locations",
    "location_detail.loading": "Loading location details...",
    "location_detail.region": "PokéMMO • Hoenn",
    "location_detail.encounter_entries": "{count} encounter entries",
    "location_detail.birdview": "Birdview",
    "location_detail.birdview_none": "Birdview image not available.",
    "location_detail.birdview_source": "Birdview Source",
    "location_detail.map": "Map",
    "location_detail.map_none": "Map image not available.",
    "location_detail.map_source": "Map Source",
    "location_detail.page": "PokéMMO Page",
    "location_detail.encounters": "Encounters",
    "location_detail.column.pokemon": "Pokémon",
    "location_detail.column.sub_area": "Sub-area",
    "location_detail.column.levels": "Levels",
    "location_detail.column.method": "Method",
    "location_detail.column.rate": "Rate",
    "location_detail.column.time": "Time",
    "location_detail.any_period": "Any",
    "location_detail.alt_birdview": "{name} birdview",
    "location_detail.alt_birdview_labeled": "{name} {label}",
    "location_detail.alt_map": "{name} map",

    "pokemon.loading": "Loading Pokémon...",
    "pokemon.not_found": "Pokémon not found.",
    "pokemon.abilities": "Abilities",
    "pokemon.no_abilities": "No abilities available.",
    "pokemon.statistics": "Statistics",
    "pokemon.damage_dealt": "Damage Dealt (STAB)",
    "pokemon.damage_taken": "Damage Taken",
    "pokemon.moves_list": "Moves List",
    "pokemon.location": "Location",
    "pokemon.loading_moves": "Loading moves...",
    "pokemon.no_hoenn_locations": "No Hoenn encounter locations available.",
    "pokemon.filters": "Filters",
    "pokemon.clear": "Clear",
    "pokemon.filter.type": "Type",
    "pokemon.filter.category": "Category",
    "pokemon.filter.learn": "Learn",
    "pokemon.open_move": "Open",
    "pokemon.stab_damage_to": "STAB moves deal {multiplier} damage to",
    "pokemon.takes_from": "Takes {multiplier} from",
    "pokemon.ev_yield": "EV Yield",
    "pokemon.ev_none": "None",
    "pokemon.no_evolution_data": "No evolution data.",
    "pokemon.evolution_loading": "Loading...",

    "compare.eyebrow": "Battle Prep",
    "compare.title": "Pokémon Comparison",
    "compare.subtitle": "Select two Pokémon and analyze their stats, type matchup, and move coverage.",
    "compare.pick_pokemon": "Pick a Pokémon",
    "compare.search_placeholder": "Search by name or number",
    "compare.change": "Change",
    "compare.section.statistics": "Statistics",
    "compare.section.type_matchup": "STAB vs Type",
    "compare.section.moves": "Move Effectiveness",
    "compare.select_prompt": "Select both Pokémon above to begin the comparison.",
    "compare.physical": "Physical",
    "compare.special": "Special",
    "compare.offense_vs_defense": "Offense vs Defense",
    "compare.level": "Level",
    "compare.iv": "IV",
    "compare.ev": "EV",
    "compare.stage": "Mod",
    "compare.current_hp": "Current HP %",
    "compare.current_hp_short": "HP%",
    "compare.nature": "Nature",
    "compare.nature_placeholder": "Search nature",
    "compare.nature_neutral": "neutral",
    "compare.clear_nature": "Clear nature",
    "compare.weather": "Weather",
    "compare.weather.clear": "Clear",
    "compare.weather.sun": "Sun",
    "compare.weather.rain": "Rain",
    "compare.weather.sandstorm": "Sandstorm",
    "compare.weather.hail": "Hail",
    "compare.spikes": "Spikes",
    "compare.stealth_rock": "Stealth Rock",
    "compare.entry_hazards": "Entry hazards",
    "compare.status": "Status",
    "compare.status.none": "Healthy",
    "compare.status.burn": "Burned",
    "compare.status.paralysis": "Paralyzed",
    "compare.status.poison": "Poisoned",
    "compare.status.toxic": "Badly Poisoned",
    "compare.status.sleep": "Asleep",
    "compare.status.freeze": "Frozen",
    "compare.ability": "Ability",
    "compare.stab_vs": "STAB attacking {name}",
    "compare.moves_vs": "Moves vs {name}",
    "compare.loading_moves": "Loading moves…",
    "compare.no_damage_moves": "No damaging moves.",
    "compare.immune": "Immune",
    "compare.swap": "Swap Pokémon",
    "compare.damage_range": "Damage",
    "compare.critical": "Critical",
    "compare.residual": "chip",
    "compare.heal": "heal",
    "compare.ohko_block": "blocks OHKO",
    "compare.damage_note": "Lv. {level} · per-stat IV/EV · selected natures/weather/status/abilities · no items or screens.",

    "team.eyebrow": "Battle Prep",
    "team.title": "Team Matchup",
    "team.subtitle": "Build your team and analyze type matchups, weaknesses, and offensive coverage.",
    "team.my_team": "My Team",
    "team.opp_team": "Opponent",
    "team.clear": "Clear",
    "team.search_placeholder": "Add a Pokémon…",
    "team.empty_prompt": "Add Pokémon to your team above to start the analysis.",
    "team.no_opp_prompt": "Add Pokémon to the opponent's team to see the matchup.",
    "team.section.defensive": "Defensive Weaknesses",
    "team.section.defensive_desc": "Attack types that hit at least one team member super effectively, sorted by threat level.",
    "team.section.matchup": "Type Coverage Matchup",
    "team.section.matchup_desc": "STAB effectiveness and type vulnerabilities for both teams.",
    "team.section.stats": "Average Stats",
    "team.my_stab_coverage": "STAB Coverage",
    "team.my_weaknesses": "Type Weaknesses",
    "team.opp_stab_threats": "STAB Coverage",
    "team.opp_weaknesses": "Type Weaknesses",
    "team.matrix.coverage_hint": "coverage against their team",
    "team.matrix.threats_hint": "threats against your team",
    "team.no_types": "No types available yet.",
    "team.no_weaknesses": "No type weaknesses.",
    "team.stats_avg_note": "Average base stats across loaded team members.",
    "team.section.speed": "Speed Tiers",
    "team.speed_tier_note": "Lv. 50, neutral nature, 252 EVs, 31 IVs. Blue = your team, yellow = opponent.",
    "mcp.eyebrow": "MCP server",
    "mcp.title": "Simulate this matchup with Claude or Codex",
    "mcp.description":
      "Connect your own assistant to Sursk.it. It can run 1v1 and team simulations, calculate damage, and answer questions about PokeMMO Pokémon, moves, and encounters. Free, with no login or API key.",
    "mcp.step_connect": "Connect once",
    "mcp.other_client": "Other clients",
    "mcp.other_hint": "Add this URL as a remote (streamable HTTP) MCP server. On claude.ai, add it as a custom connector.",
    "mcp.step_ask": "Ask about your teams",
    "mcp.teams_missing": "Add Pokémon to both teams to get a ready-made prompt.",
    "mcp.copy": "Copy",
    "mcp.copied": "Copied",
    "mcp.copy_failed": "Copying was blocked. Select the text and copy it manually.",
    "mcp.prompt":
      "Use the sursk.it MCP tools to prepare a PokeMMO battle plan.\nMy team: {my}\nOpponent team: {opp}\nStart with analyze_team_matchup, then check the deciding pairings. Tell me who is favoured, my best lead, the biggest threats with my best answer to each, and a game plan.",

    "team.stored.eyebrow": "Local storage",
    "team.stored.title": "Stored Teams",
    "team.stored.subtitle": "Save your current team locally with IVs, EVs, nature, ability, and up to four known moves per Pokémon.",
    "team.stored.load_subtitle": "Load a local team into either side of the matchup, or edit the saved build details.",
    "team.stored.name_placeholder": "Team name",
    "team.stored.save_current": "Save",
    "team.stored.empty": "No stored teams yet. Add Pokémon to My Team, name the team, then save it here.",
    "team.stored.default_name": "Team {count}",
    "team.stored.expand": "Expand stored team",
    "team.stored.collapse": "Collapse stored team",
    "team.stored.import": "Import",
    "team.stored.load": "Load",
    "team.stored.load_as_my": "Load as my team",
    "team.stored.load_as_opp": "Load as opponent",
    "team.stored.my_short": "My",
    "team.stored.opp_short": "Opp",
    "team.stored.edit": "Edit",
    "team.stored.compare_lead": "Compare lead",
    "team.stored.delete": "Delete",
    "team.stored.compare_a": "Compare A",
    "team.stored.compare_b": "Compare B",
    "team.stored.no_nature": "No nature",
    "team.stored.no_matching_natures": "No matching natures",
    "team.stored.moves": "Known moves",
    "team.stored.move_slot": "Move {slot}",
    "team.stored.move_search_placeholder": "Search move",
    "team.stored.no_matching_moves": "No matching moves",
    "team.stored.no_move": "No move",

    "compare.stored.title": "Stored Builds",
    "compare.stored.subtitle": "Import a locally saved Pokémon build to prefill IVs, EVs, nature, ability, and known moves.",
    "compare.stored.import_a": "Import to A",
    "compare.stored.import_b": "Import to B",
    "compare.stored.none": "Select saved build",
    "compare.stored.known_moves": "Using stored moves",
    "compare.stored.known_move": "Known",

    "team_save.back": "Back to Team",
    "team_save.title_new": "Save Team",
    "team_save.title_edit": "Edit Team",
    "team_save.subtitle": "Name the team and set each Pokémon's IVs, EVs, nature, ability, and known moves.",
    "team_save.save": "Save team",
    "team_save.duplicate": "Duplicate",
    "team_save.duplicate_name": "{name} copy",
    "team_save.add_pokemon": "Add Pokémon",
    "team_save.compare_pokemon": "Compare {name}",
    "team_save.remove": "Remove",
    "team_save.remove_pokemon": "Remove {name}",
    "team_save.team_full": "Team is full",
    "team_save.status_new": "Not saved yet",
    "team_save.status_saved": "No unsaved changes",
    "team_save.status_unsaved": "Unsaved changes",
    "team_save.empty": "No team members were provided. Build a team first, then save it.",
    "team_save.loading_pokemon": "Loading Pokémon",
  },
  it: {
    "brand.tagline": "Walks on water",

    "nav.pokedex": "Pokédex",
    "nav.moves": "Mosse",
    "nav.locations": "Luoghi",
    "nav.compare": "Confronto",
    "nav.team": "Team",
    "nav.about": "Info",
    "nav.language": "Lingua",

    "about.eyebrow": "Info",
    "about.title": "Cos'è Sursk.it",
    "about.intro":
      "Sursk.it è un punto di accesso leggero per esplorare i dati Pokémon che io e i miei amici usiamo per il nostro torneo PokeMMO di terza generazione. L'obiettivo è semplice: tenere tutte le informazioni che ci servono in un'interfaccia veloce e pulita, invece di spargerle su una dozzina di schede aperte.",
    "about.purpose_title": "A cosa serve questo sito",
    "about.purpose_body_1":
      "Questo progetto è nato come strumento personale attorno a un'esigenza concreta: costruzione team, verifica mosse, studio dei matchup e consultazioni rapide durante la preparazione al torneo. Le risorse della community che già esistono fanno un ottimo lavoro. Sursk.it non vuole sostituirle. Vuole raccogliere in un'unica esperienza fluida le parti che uso più spesso, in modo più rapido e più semplice da navigare.",
    "about.purpose_body_2":
      "Il focus principale resta il mio flusso di lavoro, quindi il prodotto continuerà a evolversi seguendo esigenze pratiche. Se può esserti utile per run, tornei o pianificazione personale, usalo liberamente.",
    "about.purpose_body_3":
      "I contributi sono sempre benvenuti. Se vuoi migliorare i dati, gli strumenti o l'interfaccia, puoi partecipare in qualsiasi momento.",
    "about.name_title": "Perché Surskit?",
    "about.name_body_1":
      "\"Ho scelto Surskit perché può camminare sull'acqua. Costruire qualcosa che non affondi sembrava un buon inizio.\"",
    "about.thanks_title": "Ringraziamenti",
    "about.thanks_body":
      "Questo progetto si appoggia a molto del grande lavoro fatto dalla community. Queste sono alcune delle risorse che lo hanno aiutato a prendere forma:",
    "about.login_title": "Login",
    "about.login_body":
      "Per accedere a Sursk.it usi un account Uzora. Uzora è un unico profilo per i tuoi giochi su PC, PlayStation, Xbox e altro:",
    "about.legal_title": "Informazioni legali",
    "about.legal_body_1":
      "Pokémon © 2002–2026 Pokémon. © 1995–2026 Nintendo/Creatures Inc./GAME FREAK inc. ™, ® e i nomi dei personaggi Pokémon sono marchi registrati di Nintendo.",
    "about.legal_body_2": "Non si intende violare alcun copyright o marchio tramite l'uso di contenuti Pokémon in questa pagina.",
    "about.signature_prefix": "Sviluppato dal Pokémon Trainer",
    "about.signature_suffix": "Creato con pazienza, dati e qualche Repellente.",
    "about.bmc": "Offrimi un caffè",

    "home.eyebrow": "Scivola In Hoenn",
    "home.title": "Un Pokédex leggero per preparare in fretta il Gen 3 su PokeMMO.",
    "home.description": "Sursk.it riunisce Pokémon, mosse e luoghi di Hoenn in un'unica interfaccia fluida, così puoi cercare in fretta, confrontare con chiarezza e smettere di combattere con una pila di schede aperte.",
    "home.open_pokedex": "Apri Pokédex",
    "home.browse_moves": "Sfoglia mosse",
    "home.notes_title": "Perché Sembra Leggero",
    "home.note_static_data": "Dati statici, caricamenti rapidi, poco rumore.",
    "home.note_shareable_filters": "Filtri guidati da URL per ricerche rapide e condivisibili.",
    "home.note_single_deploy": "Pensato per restare semplice, non per diventare una dashboard pesante.",
    "home.domain": "Dominio: sursk.it",

    "pokedex.title": "Ricerca Pokédex",
    "pokedex.subtitle": "Cerca per nome o numero Pokédex e apri un Pokémon per vedere i dettagli.",
    "pokedex.showing": "Mostrati {count} di {total}",
    "pokedex.prev": "Prec",
    "pokedex.next": "Succ",
    "pokedex.page": "Pagina {page}",
    "pokedex.empty": "Nessun Pokémon trovato.",

    "filters.search": "Cerca",
    "filters.search_placeholder": "Cerca per nome o numero (es. pikachu o 25)",
    "filters.hoenn_only": "Solo Gen.3",
    "filters.type": "Tipo",
    "filters.ev_yield": "EV",
    "filters.ev_all": "Tutte le EV",
    "filters.clear": "Cancella filtri",

    "moves.title": "Mosse",
    "moves.subtitle": "Elenco completo mosse caricato da JSON statico.",
    "moves.filter_placeholder": "Filtra mosse",
    "moves.filter.type": "Tipo",
    "moves.filter.category": "Categoria",
    "moves.filter.all_types": "Tutti i tipi",
    "moves.filter.all_categories": "Tutte le categorie",
    "moves.column.move": "Mossa",
    "moves.column.type": "Tipo",
    "moves.column.category": "Categoria",
    "moves.column.power": "Potenza",
    "moves.column.pp": "PP",
    "moves.column.accuracy": "Precisione",
    "moves.column.priority": "Priorità",
    "moves.power.special_damage": "Speciale",
    "moves.description": "Descrizione",
    "moves.effectiveness": "Efficacia",
    "moves.no_matchups": "Nessun dato matchup disponibile.",
    "moves.loading_detail": "Caricamento dettagli mossa...",
    "moves.no_description": "Nessuna descrizione disponibile.",
    "moves.tm_purchase": "Acquisto MT",
    "moves.price": "Prezzo",
    "moves.learners": "Pokémon che imparano",
    "moves.loading_learners": "Caricamento elenco Pokémon...",
    "moves.no_learners": "Nessun dato apprendimento disponibile.",

    "type_tooltip.pokemon_context": "difesa Pokémon",
    "type_tooltip.move_context": "attacco della mossa",
    "type_tooltip.aria": "Matchup del tipo {type}: {context}",

    "locations.region": "Regione di Hoenn",
    "locations.title": "Luoghi",
    "locations.subtitle": "Esplora le aree di Hoenn e visualizza i Pokémon catturabili.",
    "locations.search": "Cerca luogo",
    "locations.search_placeholder": "Inserisci un luogo (es. Porto Selcepoli, Percorso 119)",
    "locations.locations_count": "{count} luoghi",
    "locations.no_match_section": "Nessun luogo corrispondente in questa sezione.",
    "locations.no_section": "Nessun luogo in questa sezione.",
    "locations.none": "Nessun dato sui luoghi di Hoenn.",
    "locations.section.settlements": "Città e paesi",
    "locations.section.routes": "Percorsi",
    "locations.section.landmarks": "Punti di interesse",
    "locations.section.settlements_desc": "Città e paesi, incluse aree con possibili incontri in acqua.",
    "locations.section.routes_desc": "Percorsi di Hoenn, incluse varianti terrestri e subacquee.",
    "locations.section.landmarks_desc": "Grotte, foreste, torri e altre aree non urbane.",

    "location_detail.back": "Torna ai Luoghi",
    "location_detail.loading": "Caricamento dettagli luogo...",
    "location_detail.region": "PokéMMO • Hoenn",
    "location_detail.encounter_entries": "{count} righe incontro",
    "location_detail.birdview": "Vista area",
    "location_detail.birdview_none": "Immagine vista area non disponibile.",
    "location_detail.birdview_source": "Fonte vista area",
    "location_detail.map": "Mappa",
    "location_detail.map_none": "Immagine mappa non disponibile.",
    "location_detail.map_source": "Fonte mappa",
    "location_detail.page": "Pagina PokéMMO",
    "location_detail.encounters": "Incontri",
    "location_detail.column.pokemon": "Pokémon",
    "location_detail.column.sub_area": "Sotto-area",
    "location_detail.column.levels": "Livelli",
    "location_detail.column.method": "Metodo",
    "location_detail.column.rate": "Frequenza",
    "location_detail.column.time": "Fascia oraria",
    "location_detail.any_period": "Qualsiasi",
    "location_detail.alt_birdview": "Vista area di {name}",
    "location_detail.alt_birdview_labeled": "{name} {label}",
    "location_detail.alt_map": "Mappa di {name}",

    "pokemon.loading": "Caricamento Pokémon...",
    "pokemon.not_found": "Pokémon non trovato.",
    "pokemon.abilities": "Abilità",
    "pokemon.no_abilities": "Nessuna abilità disponibile.",
    "pokemon.statistics": "Statistiche",
    "pokemon.damage_dealt": "Danno inflitto (STAB)",
    "pokemon.damage_taken": "Danno subito",
    "pokemon.moves_list": "Lista mosse",
    "pokemon.location": "Luoghi",
    "pokemon.loading_moves": "Caricamento mosse...",
    "pokemon.no_hoenn_locations": "Nessun luogo di incontro a Hoenn.",
    "pokemon.filters": "Filtri",
    "pokemon.clear": "Pulisci",
    "pokemon.filter.type": "Tipo",
    "pokemon.filter.category": "Categoria",
    "pokemon.filter.learn": "Apprendimento",
    "pokemon.open_move": "Apri",
    "pokemon.stab_damage_to": "Le mosse STAB infliggono {multiplier} a",
    "pokemon.takes_from": "Subisce {multiplier} da",
    "pokemon.ev_yield": "EV",
    "pokemon.ev_none": "Nessuna",
    "pokemon.no_evolution_data": "Nessun dato evoluzione.",
    "pokemon.evolution_loading": "Caricamento...",

    "compare.eyebrow": "Prep battaglia",
    "compare.title": "Confronto Pokémon",
    "compare.subtitle": "Seleziona due Pokémon e analizza statistiche, matchup di tipo ed efficacia delle mosse.",
    "compare.pick_pokemon": "Scegli un Pokémon",
    "compare.search_placeholder": "Cerca per nome o numero",
    "compare.change": "Cambia",
    "compare.section.statistics": "Statistiche",
    "compare.section.type_matchup": "STAB vs Tipo",
    "compare.section.moves": "Efficacia mosse",
    "compare.select_prompt": "Seleziona entrambi i Pokémon per iniziare il confronto.",
    "compare.physical": "Fisico",
    "compare.special": "Speciale",
    "compare.offense_vs_defense": "Attacco vs Difesa",
    "compare.level": "Livello",
    "compare.iv": "IV",
    "compare.ev": "EV",
    "compare.stage": "Mod",
    "compare.current_hp": "PS attuali %",
    "compare.current_hp_short": "PS%",
    "compare.nature": "Natura",
    "compare.nature_placeholder": "Cerca natura",
    "compare.nature_neutral": "neutra",
    "compare.clear_nature": "Cancella natura",
    "compare.weather": "Meteo",
    "compare.weather.clear": "Sereno",
    "compare.weather.sun": "Sole",
    "compare.weather.rain": "Pioggia",
    "compare.weather.sandstorm": "Terrempesta",
    "compare.weather.hail": "Grandine",
    "compare.spikes": "Punte",
    "compare.stealth_rock": "Levitoroccia",
    "compare.entry_hazards": "Insidie",
    "compare.status": "Status",
    "compare.status.none": "Normale",
    "compare.status.burn": "Scottato",
    "compare.status.paralysis": "Paralizzato",
    "compare.status.poison": "Avvelenato",
    "compare.status.toxic": "Iperavvelenato",
    "compare.status.sleep": "Addormentato",
    "compare.status.freeze": "Congelato",
    "compare.ability": "Abilità",
    "compare.stab_vs": "STAB vs {name}",
    "compare.moves_vs": "Mosse vs {name}",
    "compare.loading_moves": "Caricamento mosse…",
    "compare.no_damage_moves": "Nessuna mossa offensiva.",
    "compare.immune": "Immune",
    "compare.swap": "Inverti Pokémon",
    "compare.damage_range": "Danno",
    "compare.critical": "Brutto colpo",
    "compare.residual": "chip",
    "compare.heal": "cura",
    "compare.ohko_block": "blocca OHKO",
    "compare.damage_note": "Lv. {level} · IV/EV per statistica · nature/meteo/status/abilità selezionati · senza strumenti o barriere.",

    "team.eyebrow": "Prep battaglia",
    "team.title": "Analisi Team",
    "team.subtitle": "Costruisci il tuo team e analizza matchup di tipo, debolezze e copertura offensiva.",
    "team.my_team": "Il mio team",
    "team.opp_team": "Avversario",
    "team.clear": "Cancella",
    "team.search_placeholder": "Aggiungi un Pokémon…",
    "team.empty_prompt": "Aggiungi Pokémon al tuo team per iniziare l'analisi.",
    "team.no_opp_prompt": "Aggiungi Pokémon al team avversario per vedere il matchup.",
    "team.section.defensive": "Debolezze difensive",
    "team.section.defensive_desc": "Tipi d'attacco che colpiscono super efficacemente almeno un membro del team, ordinati per pericolosità.",
    "team.section.matchup": "Matchup copertura tipi",
    "team.section.matchup_desc": "Efficacia STAB e vulnerabilità di tipo per entrambi i team.",
    "team.section.stats": "Statistiche medie",
    "team.my_stab_coverage": "Copertura STAB",
    "team.my_weaknesses": "Debolezze di tipo",
    "team.opp_stab_threats": "Copertura STAB",
    "team.opp_weaknesses": "Debolezze di tipo",
    "team.matrix.coverage_hint": "copertura contro il loro team",
    "team.matrix.threats_hint": "minacce contro il tuo team",
    "team.no_types": "Nessun tipo disponibile.",
    "team.no_weaknesses": "Nessuna debolezza di tipo.",
    "team.stats_avg_note": "Media delle statistiche base tra i membri del team caricati.",
    "team.section.speed": "Livelli di velocità",
    "team.speed_tier_note": "Lv. 50, natura neutrale, 252 EV, 31 IV. Blu = tuo team, giallo = avversario.",
    "mcp.eyebrow": "Server MCP",
    "mcp.title": "Simula questo matchup con Claude o Codex",
    "mcp.description":
      "Collega il tuo assistente a Sursk.it. Può simulare scontri 1v1 e tra team, calcolare i danni e rispondere a domande su Pokémon, mosse e incontri di PokeMMO. Gratis, senza login né chiavi API.",
    "mcp.step_connect": "Collega una volta",
    "mcp.other_client": "Altri client",
    "mcp.other_hint": "Aggiungi questo URL come server MCP remoto (streamable HTTP). Su claude.ai, aggiungilo come connettore personalizzato.",
    "mcp.step_ask": "Chiedi dei tuoi team",
    "mcp.teams_missing": "Aggiungi Pokémon a entrambi i team per ottenere un prompt già pronto.",
    "mcp.copy": "Copia",
    "mcp.copied": "Copiato",
    "mcp.copy_failed": "Copia bloccata. Seleziona il testo e copialo manualmente.",
    "mcp.prompt":
      "Usa gli strumenti MCP di sursk.it per preparare un piano di battaglia PokeMMO.\nIl mio team: {my}\nTeam avversario: {opp}\nParti da analyze_team_matchup, poi verifica gli scontri decisivi. Dimmi chi è favorito, il miglior lead, le minacce principali con la mia risposta migliore per ognuna e un piano di gioco.",

    "team.stored.eyebrow": "Archivio locale",
    "team.stored.title": "Team salvati",
    "team.stored.subtitle": "Salva il team corrente in locale con IV, EV, natura, abilità e fino a quattro mosse per Pokémon.",
    "team.stored.load_subtitle": "Carica un team locale su uno dei due lati del matchup, oppure modifica i dettagli della build salvata.",
    "team.stored.name_placeholder": "Nome team",
    "team.stored.save_current": "Salva",
    "team.stored.empty": "Nessun team salvato. Aggiungi Pokémon al tuo team, dai un nome e salvalo qui.",
    "team.stored.default_name": "Team {count}",
    "team.stored.expand": "Espandi team salvato",
    "team.stored.collapse": "Comprimi team salvato",
    "team.stored.import": "Importa",
    "team.stored.load": "Carica",
    "team.stored.load_as_my": "Carica come tuo team",
    "team.stored.load_as_opp": "Carica come avversario",
    "team.stored.my_short": "Mio",
    "team.stored.opp_short": "Avv",
    "team.stored.edit": "Modifica",
    "team.stored.compare_lead": "Confronta lead",
    "team.stored.delete": "Elimina",
    "team.stored.compare_a": "Confronta A",
    "team.stored.compare_b": "Confronta B",
    "team.stored.no_nature": "Nessuna natura",
    "team.stored.no_matching_natures": "Nessuna natura trovata",
    "team.stored.moves": "Mosse conosciute",
    "team.stored.move_slot": "Mossa {slot}",
    "team.stored.move_search_placeholder": "Cerca mossa",
    "team.stored.no_matching_moves": "Nessuna mossa trovata",
    "team.stored.no_move": "Nessuna mossa",

    "compare.stored.title": "Build salvate",
    "compare.stored.subtitle": "Importa una build locale per precompilare IV, EV, natura, abilità e mosse conosciute.",
    "compare.stored.import_a": "Importa in A",
    "compare.stored.import_b": "Importa in B",
    "compare.stored.none": "Seleziona build",
    "compare.stored.known_moves": "Mosse salvate attive",
    "compare.stored.known_move": "Salvata",

    "team_save.back": "Torna al Team",
    "team_save.title_new": "Salva team",
    "team_save.title_edit": "Modifica team",
    "team_save.subtitle": "Dai un nome al team e imposta IV, EV, natura, abilità e mosse conosciute per ogni Pokémon.",
    "team_save.save": "Salva team",
    "team_save.duplicate": "Duplica",
    "team_save.duplicate_name": "Copia di {name}",
    "team_save.add_pokemon": "Aggiungi Pokémon",
    "team_save.compare_pokemon": "Confronta {name}",
    "team_save.remove": "Rimuovi",
    "team_save.remove_pokemon": "Rimuovi {name}",
    "team_save.team_full": "Team completo",
    "team_save.status_new": "Non ancora salvato",
    "team_save.status_saved": "Nessuna modifica non salvata",
    "team_save.status_unsaved": "Modifiche non salvate",
    "team_save.empty": "Nessun membro del team fornito. Costruisci prima un team, poi salvalo.",
    "team_save.loading_pokemon": "Caricamento Pokémon",
  },
};

const TYPE_LABELS: Record<AppLocale, Record<string, string>> = {
  en: {},
  it: {
    normal: "Normale",
    fighting: "Lotta",
    flying: "Volante",
    poison: "Veleno",
    ground: "Terra",
    rock: "Roccia",
    bug: "Coleottero",
    ghost: "Spettro",
    steel: "Acciaio",
    fire: "Fuoco",
    water: "Acqua",
    grass: "Erba",
    electric: "Elettro",
    psychic: "Psico",
    ice: "Ghiaccio",
    dragon: "Drago",
    dark: "Buio"
  }
};

const MOVE_CATEGORY_LABELS: Record<AppLocale, Record<string, string>> = {
  en: { physical: "Physical", special: "Special", status: "Status" },
  it: { physical: "Fisico", special: "Speciale", status: "Stato" }
};

const LEARN_METHOD_LABELS: Record<AppLocale, Record<string, string>> = {
  en: { "level-up": "Level-up", tm: "TM", tutor: "Tutor", egg: "Egg", special: "Special", prevo: "Pre-Evo", "on-evolution": "On Evolution", "special-egg": "Special Egg" },
  it: { "level-up": "Livello", tm: "MT", tutor: "Tutor", egg: "Uovo", special: "Special", prevo: "Pre-Evo", "on-evolution": "On Evolution", "special-egg": "Special Egg" }
};

const STAT_LABELS: Record<AppLocale, Record<string, string>> = {
  en: {
    hp: "HP",
    attack: "Atk",
    defense: "Def",
    "special-attack": "SpA",
    "special-defense": "SpD",
    speed: "Spe"
  },
  it: {
    hp: "PS",
    attack: "Att",
    defense: "Dif",
    "special-attack": "AttS",
    "special-defense": "DifS",
    speed: "Vel"
  }
};

function isSupportedLocale(value: string): value is AppLocale {
  return SUPPORTED_LOCALES.includes(value as AppLocale);
}

function detectBrowserLocale(): AppLocale {
  if (typeof navigator === "undefined") {
    return "en";
  }
  const candidates = [...(navigator.languages ?? []), navigator.language].filter(Boolean);
  for (const candidate of candidates) {
    const token = candidate.toLowerCase().split("-")[0];
    if (isSupportedLocale(token)) {
      return token;
    }
  }
  return "en";
}

function resolveInitialLocale(): AppLocale {
  if (typeof window === "undefined") {
    return "en";
  }
  const stored = window.localStorage.getItem(STORAGE_KEY)?.trim().toLowerCase();
  if (stored && isSupportedLocale(stored)) {
    return stored;
  }
  return detectBrowserLocale();
}

const currentLocale = ref<AppLocale>(resolveInitialLocale());

export function useLocale() {
  const locale = readonly(currentLocale);
  const isItalian = computed(() => currentLocale.value === "it");
  function setLocale(next: AppLocale) {
    if (!isSupportedLocale(next)) {
      return;
    }
    currentLocale.value = next;
    if (typeof window !== "undefined") {
      window.localStorage.setItem(STORAGE_KEY, next);
    }
  }
  return { locale, isItalian, setLocale };
}

export function getCurrentLocale(): AppLocale {
  return currentLocale.value;
}

export function t(key: string, values?: Record<string, string | number>): string {
  const localized = UI_MESSAGES[currentLocale.value][key] ?? UI_MESSAGES.en[key] ?? key;
  if (!values) {
    return localized;
  }
  return localized.replace(/\{(\w+)\}/g, (_match, name: string) => String(values[name] ?? ""));
}

export function labelType(type: string | null | undefined): string {
  if (!type) {
    return "-";
  }
  return TYPE_LABELS[currentLocale.value][type.toLowerCase()] ?? type;
}

export function labelMoveCategory(category: string | null | undefined): string {
  if (!category) {
    return "-";
  }
  return MOVE_CATEGORY_LABELS[currentLocale.value][category.toLowerCase()] ?? category;
}

export function labelLearnMethod(method: string): string {
  return LEARN_METHOD_LABELS[currentLocale.value][method] ?? method.replaceAll("-", " ");
}

export function labelStatShort(stat: string): string {
  return STAT_LABELS[currentLocale.value][stat] ?? stat;
}
