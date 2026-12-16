// Generates backend/tests/fixtures/damage_parity.json from the TypeScript damage engine.
// The Python port (backend/app/battle/damage.py) is tested against it.
import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createServer } from "vite";

const CASES = 300;
const frontendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const dataDir = path.resolve(frontendDir, "../backend/app/data");
const outputPath = path.resolve(frontendDir, "../backend/tests/fixtures/damage_parity.json");

// Seeded so that regenerating without an engine or data change yields an identical file.
let seed = 20240501;
function random() {
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}
const pick = (items) => items[Math.floor(random() * items.length)];
const chance = (probability) => random() < probability;
const integer = (min, max) => min + Math.floor(random() * (max - min + 1));

const STATS = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"];
const WEATHERS = ["clear", "sun", "rain", "sandstorm", "hail"];
const STATUSES = ["burn", "paralysis", "poison", "toxic", "sleep", "freeze"];
const ENGINE_ABILITIES = [
  "adaptability", "air-lock", "battle-armor", "chlorophyll", "cloud-nine", "dry-skin", "flash-fire", "guts",
  "huge-power", "hustle", "ice-body", "immunity", "levitate", "lightning-rod", "limber", "magic-guard",
  "marvel-scale", "mold-breaker", "normalize", "overcoat", "poison-heal", "quick-feet", "rain-dish", "sand-force",
  "sap-sipper", "scrappy", "simple", "sniper", "solar-power", "solid-rock", "soundproof", "sturdy", "swift-swim",
  "thick-fat", "tinted-lens", "volt-absorb", "water-absorb", "water-veil", "wind-rider", "wonder-guard",
];
const SPECIAL_MOVES = [
  "acrobatics", "body-press", "counter", "dragon-rage", "dream-eater", "endeavor", "facade", "final-gambit",
  "fissure", "foul-play", "hex", "hurricane", "hyper-voice", "icy-wind", "night-shade", "psyshock", "psywave",
  "seismic-toss", "sheer-cold", "snore", "solar-beam", "sonic-boom", "super-fang", "venoshock", "wake-up-slap",
  "weather-ball",
];

const readJson = async (name) => JSON.parse(await readFile(path.join(dataDir, name), "utf8"));
const allPokemon = await readJson("pokemon.json");
const moves = (await readJson("moves.json")).filter((move) => move.category !== "status" && move.power !== null);
const movesByName = new Map(moves.map((move) => [move.name, move]));
const withoutFairy = (types) => {
  const kept = types.filter((type) => type !== "fairy");
  return kept.length ? kept : ["normal"];
};

const server = await createServer({
  root: frontendDir,
  server: { middlewareMode: true },
  appType: "custom",
  logLevel: "error",
  // Only a few modules are loaded, so skip the browser dependency scan: it would still be running,
  // and fail noisily, when the server closes.
  optimizeDeps: { noDiscovery: true },
});
try {
  const engine = await server.ssrLoadModule("/src/utils/pokemmoDamage.ts");
  const chart = await server.ssrLoadModule("/src/constants/typeEffectiveness.ts");
  const { POKEMON_NATURES } = await server.ssrLoadModule("/src/constants/natures.ts");

  const randomPokemon = () => {
    const { name, types, stats } = pick(allPokemon);
    return { name, types: withoutFairy(types), stats };
  };
  const randomSide = () => {
    const nature = chance(0.5) ? pick(POKEMON_NATURES) : null;
    return {
      level: chance(0.6) ? 50 : integer(1, 100),
      ivs: Object.fromEntries(STATS.filter(() => chance(0.3)).map((stat) => [stat, integer(0, 31)])),
      evs: Object.fromEntries(STATS.filter(() => chance(0.4)).map((stat) => [stat, integer(0, 252)])),
      stages: Object.fromEntries(STATS.slice(1).filter(() => chance(0.2)).map((stat) => [stat, integer(-6, 6)])),
      currentHpPercent: chance(0.6) ? 100 : integer(1, 100),
      nature: nature && { increasedStat: nature.increasedStat, decreasedStat: nature.decreasedStat },
      status: chance(0.35) ? pick(STATUSES) : "none",
      ability: chance(0.75) ? pick(ENGINE_ABILITIES) : null,
      hazards: { spikes: chance(0.25) ? integer(1, 3) : 0, stealthRock: chance(0.25) },
    };
  };

  const cases = Array.from({ length: CASES }, () => {
    const attacker = randomPokemon();
    const defender = randomPokemon();
    const source = chance(0.4) ? movesByName.get(pick(SPECIAL_MOVES)) : pick(moves);
    const move = {
      name: source.name,
      type: source.type === "fairy" ? "normal" : source.type,
      category: source.category,
      power: source.power,
      true_damage: source.true_damage ?? null,
    };
    const weather = pick(WEATHERS);
    const critical = chance(0.25);
    const a = randomSide();
    const b = randomSide();

    // Same wiring as ComparisonPage.vue.
    const weatherSuppressed = engine.isWeatherSuppressedByAbility(a.ability) || engine.isWeatherSuppressedByAbility(b.ability);
    const profile = engine.getMoveDamageProfile(move, weather, a.status, b.status, a.ability, b.ability, weatherSuppressed);
    const result = profile.type === null || profile.power === null
      ? null
      : engine.calculateMoveDamage(
        attacker,
        defender,
        move,
        chart.getAttackMultiplierForTypes(profile.type, defender.types),
        { ...a, weather, weatherSuppressed },
        { ...b, weather, weatherSuppressed },
        { critical }
      );
    const speed = engine.calculatePokemonStat(attacker, "speed", {
      level: a.level,
      iv: a.ivs.speed ?? engine.DAMAGE_IV,
      ev: a.evs.speed ?? engine.DAMAGE_EV,
      stage: a.stages.speed ?? 0,
      nature: a.nature,
      weather,
      weatherSuppressed,
      status: a.status,
      ability: a.ability,
    });
    return {
      attacker,
      defender,
      move,
      weather,
      critical,
      attackerSettings: a,
      defenderSettings: b,
      attackerSpeed: speed,
      expected: result && {
        kind: result.damageKind,
        attacker_stat: result.attackerStat,
        defender_stat: result.defenderStat,
        defender_hp: result.defenderHp,
        defender_current_hp: result.defenderCurrentHp,
        effective_power: result.effectivePower,
        effective_type: result.effectiveType,
        weather: result.weather,
        weather_multiplier: result.weatherMultiplier,
        critical: result.critical,
        critical_multiplier: result.criticalMultiplier,
        critical_blocked_by: result.criticalBlockedBy,
        status_damage_multiplier: result.statusDamageMultiplier,
        ability_blocked_by: result.abilityBlockedBy,
        sturdy_blocked_ohko: result.sturdyBlockedOhko,
        spikes_damage: result.spikesDamage,
        stealth_rock_damage: result.stealthRockDamage,
        entry_hazard_damage: result.entryHazardDamage,
        weather_residual_damage: result.weatherResidualDamage,
        status_residual_damage: result.statusResidualDamage,
        ability_residual_damage: result.abilityResidualDamage,
        stab: result.stab,
        type_effectiveness: result.typeEffectiveness,
        rolls: result.rolls,
        ohko_chance: result.ohkoChance,
        two_hko_chance: result.twoHkoChance,
      },
    };
  });

  const types = [...new Set(allPokemon.flatMap((pokemon) => withoutFairy(pokemon.types)))].sort();
  const typeChart = Object.fromEntries(
    types.map((attack) => [attack, Object.fromEntries(types.map((defend) => [defend, chart.getAttackMultiplierForTypes(attack, [defend])]))])
  );
  const natures = Object.fromEntries(POKEMON_NATURES.map((nature) => [nature.id, [nature.increasedStat, nature.decreasedStat]]));

  const lines = cases.map((entry) => `    ${JSON.stringify(entry)}`).join(",\n");
  await writeFile(
    outputPath,
    `{\n  "typeChart": ${JSON.stringify(typeChart)},\n  "natures": ${JSON.stringify(natures)},\n  "cases": [\n${lines}\n  ]\n}\n`
  );
  console.log(`Wrote ${cases.length} cases to ${path.relative(process.cwd(), outputPath)}`);
} finally {
  await server.close();
}
