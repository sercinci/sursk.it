"""Held items with PokeMMO's own names and numbers.

Effects come from the PokeMMO client's item text. Several differ from the main games: type
boosters and Soul Dew give 20%, and a number of items are renamed. Items whose effect needs data
we do not have (contact flags, switching, status moves) are accepted but reported as not simulated.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class HeldItem:
    name: str
    italian: str
    effect: str
    stats: dict[str, float] = field(default_factory=dict)
    type_power: dict[str, float] = field(default_factory=dict)
    category_power: dict[str, float] = field(default_factory=dict)
    damage: float = 1
    super_effective_damage: float = 1
    # Consumed for a 50% boost to the next damaging move of this type.
    gem: str | None = None
    # Consumed to halve a super effective hit of this type.
    resists: str | None = None
    # Consumed to raise this stat at a quarter of max HP.
    pinch_stat: str | None = None
    holders: frozenset[str] | None = None
    needs_unevolved_holder: bool = False
    simulated: bool = True
    aliases: tuple[str, ...] = ()

    def works_for(self, pokemon_name: str) -> bool:
        species = pokemon_name.split("-")[0]
        if self.holders is not None and species not in self.holders:
            return False
        return not self.needs_unevolved_holder or species in CAN_EVOLVE


# Dataset species that can still evolve, from the PokeMMO client dump (for Eviolite).
CAN_EVOLVE = frozenset(
    """
    pikachu sandshrew vulpix jigglypuff zubat golbat oddish gloom psyduck abra machop tentacool
    geodude graveler magnemite doduo voltorb rhyhorn horsea goldeen staryu magikarp chinchou natu
    marill aipom sunkern gligar slugma houndour phanpy treecko grovyle torchic combusken mudkip
    marshtomp poochyena zigzagoon wurmple silcoon cascoon lotad lombre seedot nuzleaf taillow
    wingull ralts kirlia surskit shroomish slakoth vigoroth nincada whismur loudred makuhita
    azurill nosepass skitty aron lairon meditite electrike roselia gulpin carvanha wailmer numel
    spoink trapinch vibrava cacnea swablu barboach corphish baltoy lileep anorith feebas shuppet
    duskull dusclops wynaut snorunt spheal sealeo clamperl bagon shelgon beldum metang
    """.split()
)

CHOICE_ITEMS = {"choice-band", "choice-scarf", "choice-specs"}
CRITICAL_ITEMS = {"scope-lens", "razor-claw"}
MOVES_LAST_ITEMS = {"lagging-tail", "full-incense"}

_TYPE_BOOSTERS = {
    "bug": ("silver-powder", "Argenpolvere", "insect-plate", "Lastrabaco"),
    "dark": ("black-glasses", "Occhialineri", "dread-plate", "Lastratimore"),
    "dragon": ("dragon-fang", "Dentedidrago", "draco-plate", "Lastradrakon"),
    "electric": ("magnet", "Calamita", "zap-plate", "Lastrasaetta"),
    "fighting": ("black-belt", "Cinturanera", "fist-plate", "Lastrapugno"),
    "fire": ("charcoal", "Carbonella", "flame-plate", "Lastrarogo"),
    "flying": ("sharp-beak", "Beccaffilato", "sky-plate", "Lastracielo"),
    "ghost": ("spell-tag", "Spettrotarga", "spooky-plate", "Lastratetra"),
    "grass": ("miracle-seed", "Miracolseme", "meadow-plate", "Lastraprato"),
    "ground": ("soft-sand", "Sabbia Soffice", "earth-plate", "Lastrageo"),
    "ice": ("never-melt-ice", "Gelomai", "icicle-plate", "Lastragelo"),
    "normal": ("silk-scarf", "Sciarpa Seta", None, None),
    "poison": ("poison-barb", "Velenaculeo", "toxic-plate", "Lastrafiele"),
    "psychic": ("twisted-spoon", "Cucchiaio Torto", "mind-plate", "Lastramente"),
    "rock": ("hard-stone", "Pietradura", "stone-plate", "Lastrapietra"),
    "steel": ("metal-coat", "Metalcoperta", "iron-plate", "Lastraferro"),
    "water": ("mystic-water", "Acqua Magica", "splash-plate", "Lastraidro"),
}
_INCENSES = {
    "sea-incense": ("Marearoma", "water"),
    "wave-incense": ("Ondaroma", "water"),
    "odd-incense": ("Bizzoaroma", "psychic"),
    "rock-incense": ("Roccioaroma", "rock"),
    "rose-incense": ("Rosaroma", "grass"),
}
_GEMS = {
    "bug": "Bijoucoleottero",
    "dark": "Bijoubuio",
    "dragon": "Bijoudrago",
    "electric": "Bijouelettro",
    "fighting": "Bijoulotta",
    "fire": "Bijoufuoco",
    "flying": "Bijouvolante",
    "ghost": "Bijouspettro",
    "grass": "Bijouerba",
    "ground": "Bijouterra",
    "ice": "Bijoughiaccio",
    "normal": "Bijounormale",
    "poison": "Bijouveleno",
    "psychic": "Bijoupsico",
    "rock": "Bijouroccia",
    "steel": "Bijouacciaio",
    "water": "Bijouacqua",
}
_RESIST_BERRIES = {
    "bug": ("tanga-berry", "Baccaitan"),
    "dark": ("colbur-berry", "Baccaxan"),
    "dragon": ("haban-berry", "Baccahaban"),
    "electric": ("wacan-berry", "Baccaparmen"),
    "fighting": ("chople-berry", "Baccarosmel"),
    "fire": ("occa-berry", "Baccacao"),
    "flying": ("coba-berry", "Baccababa"),
    "ghost": ("kasib-berry", "Baccacitrus"),
    "grass": ("rindo-berry", "Baccarindo"),
    "ground": ("shuca-berry", "Baccanaca"),
    "ice": ("yache-berry", "Baccamoya"),
    "normal": ("chilan-berry", "Baccacinlan"),
    "poison": ("kebia-berry", "Baccakebia"),
    "psychic": ("payapa-berry", "Baccapayapa"),
    "rock": ("charti-berry", "Baccaciofo"),
    "steel": ("babiri-berry", "Baccababiri"),
    "water": ("passho-berry", "Baccapasflo"),
}
_PINCH_BERRIES = {
    "liechi-berry": ("Baccalici", "attack"),
    "ganlon-berry": ("Baccalongan", "defense"),
    "salac-berry": ("Baccasalak", "speed"),
    "petaya-berry": ("Baccapitaya", "special-attack"),
    "apicot-berry": ("Baccacocca", "special-defense"),
}


def _not_simulated(name: str, italian: str, effect: str, *aliases: str) -> HeldItem:
    return HeldItem(name, italian, effect, simulated=False, aliases=aliases)


def _build_items() -> list[HeldItem]:
    items = [
        HeldItem(
            "choice-band",
            "Bendascelta",
            "Attack +50%, locked into the first move used",
            stats={"attack": 1.5},
        ),
        HeldItem(
            "choice-specs",
            "Lentiscelta",
            "Special Attack +50%, locked into the first move used",
            stats={"special-attack": 1.5},
        ),
        HeldItem(
            "choice-scarf",
            "Stolascelta",
            "Speed +50%, locked into the first move used",
            stats={"speed": 1.5},
        ),
        HeldItem(
            "assault-gear",
            "Equipaggiamento d'Assalto",
            "Special Defense +50%, status moves cannot be used",
            stats={"special-defense": 1.5},
            aliases=("assault-vest",),
        ),
        HeldItem(
            "eviolite",
            "Evolcondensa",
            "Defense and Special Defense +50% for a Pokemon that can still evolve",
            stats={"defense": 1.5, "special-defense": 1.5},
            needs_unevolved_holder=True,
        ),
        HeldItem(
            "light-ball",
            "Elettropalla",
            "Doubles Pikachu's Attack and Special Attack",
            stats={"attack": 2, "special-attack": 2},
            holders=frozenset({"pikachu"}),
        ),
        HeldItem(
            "deep-sea-tooth",
            "Dente Abissi",
            "Doubles Clamperl's Special Attack",
            stats={"special-attack": 2},
            holders=frozenset({"clamperl"}),
        ),
        HeldItem(
            "deep-sea-scale",
            "Squamabissi",
            "Doubles Clamperl's Special Defense",
            stats={"special-defense": 2},
            holders=frozenset({"clamperl"}),
        ),
        HeldItem(
            "soul-dew",
            "Cuorugiada",
            "Latias and Latios: Psychic and Dragon moves +20%",
            type_power={"psychic": 1.2, "dragon": 1.2},
            holders=frozenset({"latias", "latios"}),
        ),
        HeldItem("macho-brace", "Crescicappa", "Halves Speed", stats={"speed": 0.5}),
        HeldItem(
            "iron-ball",
            "Ferropalla",
            "Halves Speed; the holder also loses its Ground immunity, which is not simulated",
            stats={"speed": 0.5},
        ),
        HeldItem(
            "life-orb",
            "Assorbisfera",
            "Damage +30%, the holder loses 10% of max HP when it hits",
            damage=1.3,
        ),
        HeldItem(
            "expert-belt",
            "Abilcintura",
            "Super effective moves +20%",
            super_effective_damage=1.2,
        ),
        HeldItem(
            "muscle-band", "Muscolbanda", "Physical moves +10%", category_power={"physical": 1.1}
        ),
        HeldItem(
            "wise-glasses", "Saviocchiali", "Special moves +10%", category_power={"special": 1.1}
        ),
        HeldItem("leftovers", "Avanzi", "Restores 6.25% of max HP each turn"),
        HeldItem(
            "black-sludge",
            "Fangopece",
            "Restores 6.25% of max HP each turn for Poison types, hurts others for 12.5%",
        ),
        HeldItem("shell-bell", "Conchinella", "Restores 12.5% of the damage dealt"),
        HeldItem("big-root", "Granradice", "HP-draining moves restore 30% more"),
        HeldItem("focus-sash", "Focalnastro", "Survives a knockout from full HP with 1 HP, once"),
        HeldItem("sitrus-berry", "Baccacedro", "Restores 25% of max HP at half HP or less, once"),
        HeldItem(
            "enigma-berry", "Baccaenigma", "Restores 25% of max HP after a super effective hit, once"
        ),
        HeldItem("white-herb", "Erbachiara", "Undoes lowered stats, once"),
        HeldItem("power-herb", "Vigorerba", "Skips the charge turn of a two-turn move, once"),
        HeldItem(
            "type-policy",
            "Vulneropolizza",
            "Attack and Special Attack +2 stages after a super effective hit, once",
            aliases=("weakness-policy",),
        ),
        HeldItem(
            "pure-amulet",
            "Amuleto Puro",
            "Opponents cannot lower the holder's stats",
            aliases=("clear-amulet",),
        ),
        HeldItem("loaded-dice", "Dado Truccato", "Moves that hit 2-5 times hit at least 4 times"),
        HeldItem("scope-lens", "Mirino", "Critical hit ratio +1 stage"),
        HeldItem("razor-claw", "Affilartigli", "Critical hit ratio +1 stage"),
        HeldItem("wide-lens", "Grandelente", "Accuracy +10%"),
        HeldItem("lagging-tail", "Rallentocoda", "Moves last among moves of the same priority"),
        HeldItem("full-incense", "Gonfioaroma", "Moves last among moves of the same priority"),
        HeldItem("air-balloon", "Palloncino", "Immune to Ground moves until hit by an attack"),
        HeldItem(
            "reinforced-boots",
            "Scarponi Robusti",
            "Immune to entry hazards",
            aliases=("heavy-duty-boots",),
        ),
        HeldItem("flame-orb", "Fiammosfera", "Burns the holder at the end of the first turn"),
        HeldItem("toxic-orb", "Tossicsfera", "Badly poisons the holder at the end of the first turn"),
        _not_simulated("rocky-helmet", "Bitorzolelmo", "Contact moves cost the attacker 16.67% HP"),
        _not_simulated("bright-powder", "Luminpolvere", "Lowers the foe's accuracy"),
        _not_simulated("lax-incense", "Distraroma", "Lowers the foe's accuracy"),
        _not_simulated("quick-claw", "Rapidartigli", "Sometimes moves first"),
        _not_simulated("focus-band", "Bandana", "May survive a knockout with 1 HP"),
        _not_simulated("kings-rock", "Roccia di Re", "May make the foe flinch"),
        _not_simulated("razor-fang", "Affilodente", "May make the foe flinch"),
        _not_simulated("zoom-lens", "Zoomlente", "Better accuracy when moving second"),
        _not_simulated("metronome", "Plessimetro", "Same move repeated: +20% per use, up to +100%"),
        _not_simulated("punching-gloves", "Guantone", "Stronger punches without contact", "punching-glove"),
        _not_simulated("protective-pads", "Smorzaurti", "Attacks count as not making contact"),
        _not_simulated("covert-mantle", "Anonimanto", "Blocks additional effects", "covert-cloak"),
        _not_simulated("safety-goggles", "Visierantisabbia", "Blocks powder moves and sandstorm damage"),
        _not_simulated("utility-umbrella", "Superombrello", "Ignores rain and harsh sunlight"),
        _not_simulated("ability-guard", "Scudo Abilita", "Protects the holder's ability", "ability-shield"),
        _not_simulated("accident-policy", "Fiascopolizza", "Speed rises sharply after a miss", "blunder-policy"),
        _not_simulated("throat-spray", "Spray Gola", "Special Attack rises after a sound move"),
        _not_simulated("mirror-herb", "Foglia Carbone", "Copies the foe's stat boosts, once"),
        _not_simulated("room-service", "Distorservizio", "Speed falls under Trick Room"),
        _not_simulated("eject-button", "Pulsantefuga", "Holder switches out when hit"),
        _not_simulated("eject-pack", "Zainofuga", "Holder switches out when its stats are lowered"),
        _not_simulated("red-card", "Cartelrosso", "Attacker is forced to switch out"),
        _not_simulated("shed-shell", "Disfoguscio", "Holder can always switch out"),
        _not_simulated("ring-target", "Facilsaglio", "Holder loses its type immunities"),
        _not_simulated("float-stone", "Pietralieve", "Halves the holder's weight"),
        _not_simulated("sticky-barb", "Vischiopunta", "Costs 12.5% HP each turn, can stick to a foe"),
        _not_simulated("absorb-bulb", "Bulbo", "Special Attack rises after a Water hit"),
        _not_simulated("cell-battery", "Ricaripila", "Attack rises after an Electric hit"),
        _not_simulated("snowball", "Palla di Neve", "Attack rises after an Ice hit"),
        _not_simulated("glowing-moss", "Muschioluce", "Special Defense rises after a Water hit", "luminous-moss"),
        _not_simulated("light-clay", "Creta Luce", "Reflect and Light Screen last 8 turns"),
        _not_simulated("grip-claw", "Presartigli", "Binding moves last 7 turns"),
        _not_simulated("binding-band", "Legafascia", "Binding moves deal 16.7% instead of 12.5%"),
        _not_simulated("damp-rock", "Rocciaumida", "Rain lasts 8 turns"),
        _not_simulated("heat-rock", "Rocciacalda", "Sun lasts 8 turns"),
        _not_simulated("smooth-rock", "Roccialiscia", "Sandstorm lasts 8 turns"),
        _not_simulated("icy-rock", "Rocciafredda", "Snow lasts 8 turns"),
        _not_simulated("mental-herb", "Mentalerba", "Cures infatuation and move-binding effects, once"),
        _not_simulated("lum-berry", "Baccaprugna", "Cures any status, once"),
        _not_simulated("chesto-berry", "Baccastagna", "Cures sleep, once"),
        _not_simulated("cheri-berry", "Baccaliegia", "Cures paralysis, once"),
        _not_simulated("pecha-berry", "Baccapesca", "Cures poison, once"),
        _not_simulated("rawst-berry", "Baccafrago", "Cures a burn, once"),
        _not_simulated("aspear-berry", "Baccaperina", "Cures freezing, once"),
        _not_simulated("persim-berry", "Baccaki", "Cures confusion, once"),
        _not_simulated("leppa-berry", "Baccamela", "Restores 10 PP, once"),
        _not_simulated("oran-berry", "Baccarancia", "Restores 10 HP, once"),
        _not_simulated("custap-berry", "Baccacrela", "May move first at low HP, once"),
        _not_simulated("lansat-berry", "Baccalangsa", "Critical hits more likely at low HP, once"),
        _not_simulated("starf-berry", "Baccambola", "Sharply raises a random stat at low HP, once"),
        _not_simulated("jaboca-berry", "Baccajaba", "Hurts a physical attacker, once"),
        _not_simulated("rowap-berry", "Baccaroam", "Hurts a special attacker, once"),
    ]
    for type_name, (booster, italian, plate, italian_plate) in _TYPE_BOOSTERS.items():
        effect = f"{type_name.title()} moves +20%"
        items.append(HeldItem(booster, italian, effect, type_power={type_name: 1.2}))
        if plate:
            items.append(HeldItem(plate, italian_plate, effect, type_power={type_name: 1.2}))
    for name, (italian, type_name) in _INCENSES.items():
        effect = f"{type_name.title()} moves +20%"
        items.append(HeldItem(name, italian, effect, type_power={type_name: 1.2}))
    for type_name, italian in _GEMS.items():
        effect = f"First {type_name.title()} move +50%, once"
        items.append(HeldItem(f"{type_name}-gem", italian, effect, gem=type_name))
    for type_name, (name, italian) in _RESIST_BERRIES.items():
        hit = "a Normal hit" if type_name == "normal" else f"a super effective {type_name.title()} hit"
        items.append(HeldItem(name, italian, f"Halves {hit}, once", resists=type_name))
    for name, (italian, stat) in _PINCH_BERRIES.items():
        effect = f"{stat.replace('-', ' ').title()} +1 stage at a quarter of max HP, once"
        items.append(HeldItem(name, italian, effect, pinch_stat=stat))
    return items


ITEMS: dict[str, HeldItem] = {item.name: item for item in _build_items()}


def active_item(name: str | None, holder: str, ability: str | None) -> HeldItem | None:
    """The item when it does something for this holder."""
    if name is None or ability == "klutz":
        return None
    item = ITEMS[name]
    return item if item.works_for(holder) else None
