"""Move side effects the duel simulator understands, keyed by dataset move slug.

Deliberately small: only guaranteed effects that change who wins a straight damage race.
Chance-based secondaries (flinches, burns, stat-drop rolls) are not simulated.
"""

from __future__ import annotations

# Power depends on weight, speed, HP, happiness, PP or items; the dataset stores 1 for these.
VARIABLE_POWER_MOVES = {
    "beat-up",
    "electro-ball",
    "flail",
    "fling",
    "frustration",
    "grass-knot",
    "gyro-ball",
    "hard-press",
    "heat-crash",
    "heavy-slam",
    "low-kick",
    "magnitude",
    "natural-gift",
    "present",
    "punishment",
    "return",
    "reversal",
    "spit-up",
    "trump-card",
    "wring-out",
}

# Moves the duel simulator refuses to use, with the reason reported to the caller.
NOT_SIMULATED: dict[str, str] = {
    **dict.fromkeys(VARIABLE_POWER_MOVES, "variable base power"),
    **dict.fromkeys(("counter", "mirror-coat", "metal-burst", "bide"), "depends on damage taken"),
    **dict.fromkeys(
        ("explosion", "selfdestruct", "misty-explosion", "final-gambit", "steel-beam"),
        "the user sacrifices itself",
    ),
    **dict.fromkeys(("future-sight", "doom-desire"), "delayed damage"),
    **dict.fromkeys(("fake-out", "first-impression"), "only works on the first turn"),
    **dict.fromkeys(("dream-eater", "snore"), "requires sleep"),
    **dict.fromkeys(
        (
            "belch",
            "focus-punch",
            "last-resort",
            "poltergeist",
            "steel-roller",
            "synchronoise",
            "upper-hand",
        ),
        "conditional move that usually fails in a damage race",
    ),
    "endeavor": "cannot knock out",
    "false-swipe": "cannot knock out",
    "hidden-power": "type and power depend on IVs",
    "sky-drop": "multi-turn grab",
    "triple-axel": "power changes per hit",
}

CHARGE_MOVES = {
    "bounce",
    "dig",
    "dive",
    "fly",
    "meteor-beam",
    "phantom-force",
    "razor-wind",
    "skull-bash",
    "sky-attack",
    "solar-beam",
    "solar-blade",
}
SEMI_INVULNERABLE_MOVES = {"bounce", "dig", "dive", "fly", "phantom-force"}
SUN_CHARGED_MOVES = {"solar-beam", "solar-blade"}
RECHARGE_MOVES = {"blast-burn", "frenzy-plant", "giga-impact", "hydro-cannon", "hyper-beam"}

ALWAYS_CRITICAL_MOVES = {"frost-breath", "storm-throw"}
HIGH_CRITICAL_MOVES = {
    "air-cutter",
    "blaze-kick",
    "crabhammer",
    "cross-chop",
    "cross-poison",
    "drill-run",
    "karate-chop",
    "leaf-blade",
    "night-slash",
    "poison-tail",
    "psycho-cut",
    "razor-leaf",
    "razor-wind",
    "shadow-claw",
    "sky-attack",
    "slash",
    "stone-edge",
}

TWO_HIT_MOVES = {"double-hit", "double-kick", "dual-chop", "dual-wingbeat"}
MULTI_HIT_MOVES = {
    "arm-thrust",
    "bullet-seed",
    "comet-punch",
    "double-slap",
    "fury-attack",
    "fury-swipes",
    "icicle-spear",
    "pin-missile",
    "rock-blast",
    "scale-shot",
    "spike-cannon",
    "tail-slap",
}
# Gen 5 distribution for 2-5 hit moves.
MULTI_HIT_DISTRIBUTION = ((2, 0.35), (3, 0.35), (4, 0.15), (5, 0.15))

# Fractions of the damage dealt.
RECOIL_MOVES = {
    "brave-bird": 1 / 3,
    "double-edge": 1 / 3,
    "flare-blitz": 1 / 3,
    "volt-tackle": 1 / 3,
    "head-smash": 1 / 2,
    "submission": 1 / 4,
    "take-down": 1 / 4,
    "wild-charge": 1 / 4,
}
CRASH_MOVES = {"hi-jump-kick", "jump-kick"}
DRAIN_MOVES = {
    "absorb": 1 / 2,
    "drain-punch": 1 / 2,
    "draining-kiss": 3 / 4,
    "giga-drain": 1 / 2,
    "leech-life": 1 / 2,
    "mega-drain": 1 / 2,
}

USER_STAGE_CHANGES: dict[str, dict[str, int]] = {
    "close-combat": {"defense": -1, "special-defense": -1},
    "dragon-ascent": {"defense": -1, "special-defense": -1},
    "headlong-rush": {"defense": -1, "special-defense": -1},
    "v-create": {"defense": -1, "special-defense": -1, "speed": -1},
    "superpower": {"attack": -1, "defense": -1},
    "hammer-arm": {"speed": -1},
    "draco-meteor": {"special-attack": -2},
    "leaf-storm": {"special-attack": -2},
    "overheat": {"special-attack": -2},
    "psycho-boost": {"special-attack": -2},
    "power-up-punch": {"attack": 1},
    "flame-charge": {"speed": 1},
    "trailblaze": {"speed": 1},
    "scale-shot": {"defense": -1, "speed": 1},
}
CHARGE_STAGE_CHANGES: dict[str, dict[str, int]] = {
    "meteor-beam": {"special-attack": 1},
    "skull-bash": {"defense": 1},
}
TARGET_STAGE_CHANGES: dict[str, dict[str, int]] = {
    "acid-spray": {"special-defense": -2},
    "breaking-swipe": {"attack": -1},
    "bulldoze": {"speed": -1},
    "chilling-water": {"attack": -1},
    "electroweb": {"speed": -1},
    "icy-wind": {"speed": -1},
    "low-sweep": {"speed": -1},
    "lunge": {"attack": -1},
    "mud-shot": {"speed": -1},
    "mystical-fire": {"special-attack": -1},
    "pounce": {"speed": -1},
    "rock-tomb": {"speed": -1},
    "skitter-smack": {"special-attack": -1},
    "snarl": {"special-attack": -1},
    "struggle-bug": {"special-attack": -1},
}
