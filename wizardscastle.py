#!/usr/bin/python
# Wizard's Castle!
'''
*****************************************************
*                                                   *
* WIZARD'S CASTLE GAME FROM JULY/AUGUST 1980        *
* ISSUE OF RECREATIONAL COMPUTING MAGAZINE          *
* WRITTEN FOR EXIDY SORCERER BY JOSEPH R. POWER     *
* MODIFIED FOR HEATH MICROSOFT BASIC BY J.F.STETSON *
* NOW RE-WRITTEN IN PYTHON BY BRANN MITCHELL        *
*                                                   *
*****************************************************
'''
from __future__ import annotations
import os
import random
import sys
import functools
from dataclasses import dataclass, field

# ---- Color ----
# Plain ANSI escape codes, no library needed. They stay empty (no color) unless
# enable_color() switches them on when the game starts in a real terminal, so tests,
# bots and piped output see plain text.
C_RED = C_GREEN = C_BLUE = C_YELLOW = C_CYAN = C_MAGENTA = C_WHITE = C_DIM = C_BOLD = C_RESET = ''
ANSI_CODES = dict(C_RED='\033[31m', C_GREEN='\033[32m', C_YELLOW='\033[33m', C_BLUE='\033[34m',
                  C_MAGENTA='\033[35m', C_CYAN='\033[36m', C_WHITE='\033[37m',
                  C_DIM='\033[2m', C_BOLD='\033[1m', C_RESET='\033[0m')


def enable_color():
    """Turn on color if the output is a terminal and nobody asked for plain text
    (the NO_COLOR environment variable, or --no-color). Returns True if color is on."""
    if os.environ.get('NO_COLOR') or '--no-color' in sys.argv or not sys.stdout.isatty():
        return False
    if os.name == 'nt':
        # Windows 10+ understands ANSI codes once "virtual terminal processing" is switched on
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)          # standard output
            mode = ctypes.c_uint32()
            if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                return False
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
        except Exception:
            return False
    globals().update(ANSI_CODES)
    return True


def a_or_an(word, upper=True):
    """'AN ORC', 'A KOBOLD': the word with its article (lower-case article if upper is False)."""
    art = 'an' if word[:1].upper() in 'AEIOU' else 'a'
    return f'{art.upper() if upper else art} {word}'


def paint(text, *styles):
    """Wrap text in color codes (a no-op while color is off)."""
    codes = ''.join(styles)
    return f'{codes}{text}{C_RESET}' if codes else text


# Game tuning constants
# Armor mitigation values used both in combat and for explosion traps.
ARMOR_REDUCTION = {
    'PLATE': 3,
    'CHAINMAIL': 2,
    'LEATHER': 1,
    'NO ARMOR': 0,
}
# Armor durability, as in the original: armor starts with 7 points of health
# per point of protection, and loses health equal to the damage it soaks up.
ARMOR_DURABILITY = 7

# Chance that any teleport goes horribly wrong and kills the player.
TELEPORT_DEATH_CHANCE = 0.05


# ---- Dice ----
ADVANTAGE, NORMAL, DISADVANTAGE = 1, 0, -1

def d20_with_text(mode=NORMAL):
    """Roll a d20 and describe it. With advantage roll two and keep the higher, with
    disadvantage the lower. Always rolls twice, so showing the dice never changes the game."""
    a, b = random.randint(1, 20), random.randint(1, 20)
    if mode == ADVANTAGE:
        return max(a, b), f'd20 [{a},{b}, best]'
    if mode == DISADVANTAGE:
        return min(a, b), f'd20 [{a},{b}, worst]'
    return a, f'd20 [{a}]'


def roll_d20(mode=NORMAL):
    return d20_with_text(mode)[0]


def roll_dice(n, sides):
    """Roll n dice with the given number of sides; return the list of results."""
    return [random.randint(1, sides) for _ in range(n)]


def dice_text(n, sides, rolls):
    return f"{n}d{sides} [{','.join(map(str, rolls))}]"

FIREBALL_BACKLASH_DC = 12


def floor_name(level):
    return ' '.join(word.capitalize() for word in FLOORS[level]['name'].split()) if 0 <= level < len(FLOORS) else '?'


def fireball_backlash_chance(intelligence):
    """25% at INT 15 or less, 5% less per point above, never below 5%."""
    return max(0.05, 0.25 - 0.05 * max(0, intelligence - 15))


def max_hp_for(strength):
    """Maximum hit points for a given strength."""
    return strength + 4   # the original used ST itself as hit points


# No stat climbs past 25, the godlike ceiling of 1st edition's Deities & Demigods (+7 modifier)
STAT_MAX = 25


def raise_stat(player, stat, amount):
    """Raise a stat by up to `amount` without passing STAT_MAX; return how much it actually rose."""
    gain = max(0, min(amount, STAT_MAX - player.get(stat, 10)))
    player[stat] = player.get(stat, 10) + gain
    return gain


def ability_mod(score):
    """D&D-style ability modifier: 10-11 is +0, 12-13 is +1, 8-9 is -1, and so on."""
    return (score - 10) // 2


# Bonus every adventurer adds to weapon attack rolls (like 5e proficiency at low level)
PROFICIENCY = 2


# ---- Shops ----
# Damage die for each weapon (attack rolls 1..this)
WEAPON_DAMAGE = {'HANDS': 1, 'DAGGER': 3, 'MACE': 3, 'SWORD': 4}
# The outfitter at the castle gate, where you spend your starting 60 gold
START_PRICES = {
    'ARMOR': {'LEATHER': 10, 'CHAINMAIL': 20, 'PLATE': 30},
    'WEAPON': {'DAGGER': 10, 'MACE': 20, 'SWORD': 30},
    'LAMP': 20,
    'FLARE': 1,
}
# Vendors inside the castle know you're desperate, and price accordingly
VENDOR_PRICES = {
    'ARMOR': {'LEATHER': 100, 'CHAINMAIL': 250, 'PLATE': 500},
    'WEAPON': {'DAGGER': 50, 'MACE': 150, 'SWORD': 400},
    'LAMP': 100,
    'FLARE': 5,
    'POTION': 200,
}


# Treasures, from least to most valuable. A vendor offers a random 1..(rank x step) gold for
# one, as in the original (which used 1500 per rank; prices here are 1/4 of the original's).
TREASURES = ['RUBY RED', 'NORN STONE', 'PALE PEARL', 'OPAL EYE', 'GREEN GEM', 'BLUE FLAME', 'PALANTIR',
             'SILMARIL']
TREASURE_PRICE_STEP = 375


# ---- Monsters ----
@dataclass(frozen=True)
class MonsterType:
    tier: int                 # danger, 1 (kobold) to 8 (dragon); decides how deep it lives. 0 = never placed at random
    hp: int
    dmg: int                  # damage die for each attack (1..dmg, plus 0..2)
    to_hit: int               # bonus added to the monster's d20 attack roll
    ac: int                   # armor class: your d20 attack roll must reach this to hit it
    dex: int                  # used for initiative, stopping you running away, and dodging spells
    gold: int                 # loot when killed
    attacks: int = 1          # attacks per turn
    strength: int = 10        # saving throw to break free of a Web
    constitution: int = 10    # saving throw against the Deathspell
    traits: frozenset = frozenset()
    breath: tuple | None = None   # (number of d6, save DC): fire breath, used 1 turn in 3
    intro: str = ''           # flavor line when the fight starts

# Traits:
#   quick       - advantage on initiative
#   slow        - disadvantage on initiative
#   pursuer     - you roll with disadvantage when you try to run
#   relentless  - the first blow that would kill it leaves it at 1 HP instead (Deathspell excepted)
#   regenerates - heals 3 HP at the start of each of its turns, unless burned by a Fireball last round
#   charge      - if it wins initiative, its opening attack does an extra 1d6
#   stone skin  - weapon blows do 2 less damage (spells are unaffected)
#   fire resistant - Fireball does half damage
#   fire aura   - hitting it with a weapon burns you for 1d4 (armor doesn't help)
#   magic resistant - advantage on saving throws against your spells
#   potion swig - once per fight, when below half HP, spends its turn drinking a 2d6 healing potion
MONSTERS = {
    'KOBOLD':   MonsterType(tier=1, hp=6,  dmg=2, to_hit=1, ac=12, dex=10, strength=7, constitution=9, gold=5,
                            intro='A scrawny kobold squeaks a challenge and waves a rusty knife.'),
    'ORC':      MonsterType(tier=2, hp=8,  dmg=3, to_hit=3, ac=13, dex=10, strength=16, constitution=16, gold=10, traits=frozenset({'relentless'}),
                            intro='The orc bares its tusks. It looks too stubborn to die.'),
    'WOLF':     MonsterType(tier=2, hp=6,  dmg=3, to_hit=3, ac=13, dex=15, strength=12, constitution=12, gold=8, traits=frozenset({'quick', 'pursuer'}),
                            intro='A gaunt wolf circles you, low and fast. There will be no outrunning it.'),
    'GOBLIN':   MonsterType(tier=1, hp=6,  dmg=2, to_hit=2, ac=14, dex=14, strength=8, constitution=10, gold=6, traits=frozenset({'quick'}),
                            intro='A goblin darts out of the shadows, quicker than you expected.'),
    'OGRE':     MonsterType(tier=3, hp=12, dmg=5, to_hit=3, ac=11, dex=8, strength=19, constitution=16,  gold=25, traits=frozenset({'slow'}),
                            intro='An ogre lumbers toward you, dragging a club the size of a man.'),
    'TROLL':    MonsterType(tier=5, hp=14, dmg=5, to_hit=4, ac=13, dex=11, strength=18, constitution=20, gold=30, traits=frozenset({'regenerates'}),
                            intro='A troll lurches forward. Old wounds on its hide are still closing.'),
    'BEAR':     MonsterType(tier=3, hp=12, dmg=3, to_hit=4, ac=11, dex=10, strength=19, constitution=16, gold=20, attacks=2,
                            intro='A cave bear rears up on its hind legs, claws spread wide.'),
    'MINOTAUR': MonsterType(tier=4, hp=12, dmg=4, to_hit=5, ac=14, dex=11, strength=18, constitution=16, gold=40, traits=frozenset({'charge'}),
                            intro='A minotaur paws the floor and lowers its horns.'),
    'GARGOYLE': MonsterType(tier=5, hp=16, dmg=5, to_hit=5, ac=16, dex=11, strength=15, constitution=16, gold=80, traits=frozenset({'stone skin'}),
                            intro='What you took for a statue unfolds its stone wings.'),
    'CHIMERA':  MonsterType(tier=6, hp=18, dmg=4, to_hit=5, ac=14, dex=12, strength=19, constitution=19, gold=120, attacks=2, breath=(2, 12),
                            intro='A chimera snarls from three heads at once. One of them is smoking.'),
    'BALROG':   MonsterType(tier=7, hp=22, dmg=7, to_hit=7, ac=17, dex=12, strength=20, constitution=20, gold=300,
                            traits=frozenset({'fire resistant', 'fire aura', 'magic resistant'}),
                            intro='Shadow and flame fill the room. A balrog cracks its fiery whip.'),
    'DRAGON':   MonsterType(tier=8, hp=28, dmg=8, to_hit=7, ac=18, dex=10, strength=21, constitution=19, gold=500, traits=frozenset({'fire resistant'}),
                            breath=(3, 14),
                            intro='A dragon uncoils from its hoard. The air shimmers with heat.'),
    # Vendors only fight if you attack one (after which they all hold a grudge)
    'VENDOR':   MonsterType(tier=0, hp=15, dmg=6, to_hit=4, ac=15, dex=12, strength=13, constitution=14, gold=250, traits=frozenset({'potion swig'}),
                            intro='The vendor sighs, pulls a sword from behind his wares, and settles into a '
                                  'stance that says he was an adventurer once too.'),
}
DEFAULT_MONSTER = MonsterType(tier=0, hp=8, dmg=3, to_hit=2, ac=12, dex=10, gold=10)

@dataclass
class Room:
    """Represents a single room in the castle."""
    revealed: bool = False
    monster: str = ''
    gold: int = 0
    potions: dict = field(default_factory=dict)
    locked: bool = False
    lock_level: int = 0
    trap_sprung: bool = False  # a chest's trap goes off once; after that it opens safely
    stairup: tuple | None = None  # (level, x, y) or None
    stairdown: tuple | None = None  # (level, x, y) or None
    sinkhole: tuple | None = None  # (level, x, y) or None
    exit: bool = False
    treasure: str = ''
    OrbOfZot: bool = False
    RuneStaff: bool = False
    misc: str = ''
    food: str = ''
    pool: tuple | None = None  # (stat, delta) for a POOL room, else None
    stock: dict | None = None  # a vendor's potions for sale, created on your first visit
    curse: str = ''  # an invisible curse that latches onto whoever enters (see CURSE_WARDS)


# ---- Castle layout ----
LEVELS = 8          # floors, numbered 0 (top, with the entrance) to 7
SIZE = 8            # each floor is SIZE x SIZE rooms
STAIRS_PER_LEVEL = 2  # pairs of stairs linking each floor to the one below (as in the original)

# What each floor holds: (min, max) of each, rolled separately for every floor.
# The original had 12 monsters, 3 vendors and 3 of every item on every floor; this is sparser,
# because one 5e-style fight can cost you half your hit points.
LEVEL_CONTENTS = {
    'monsters':    (2, 4),   # plus 1 more for every 3 floors down
    'vendors':     (1, 2),
    'gold':        (2, 3),   # loose piles, bigger the deeper you go
    'CHEST':       (1, 2),
    'POOL':        (1, 2),
    'FLARES':      (1, 2),
    'BOOK':        (1, 2),
    'WARP':        (1, 1),
    'CRYSTAL ORB': (0, 1),
    'sinkholes':   (1, 2),   # none on the bottom floor
}
# A floor draws its monsters from tiers (floor - 1) to (floor + 2): kobolds near the top, dragons deep down.
MONSTER_TIER_BELOW = 1
MONSTER_TIER_ABOVE = 2
# Each of these sits on a chest of gold with a treasure in it, on one of the deeper floors
HOARD_GUARDIANS = ['GARGOYLE', 'CHIMERA', 'BALROG', 'DRAGON']
# The Runestaff's keeper is a tough fight but a winnable one: never a hoard guardian, and its
# tier is floor+2 kept within these bounds (ogre/bear up top, minotaur, then troll deeper down)
RUNESTAFF_GUARDIAN_TIERS = (3, 5)
# What you notice in a room next to a great beast's lair (never visual, so it works blind too)
LAIR_SIGNS = {
    'GARGOYLE': 'YOU HEAR STONE GRINDING SLOWLY ON STONE, VERY CLOSE BY.',
    'CHIMERA':  'YOU SMELL SMOKE AND WET FUR. SOMETHING NEARBY IS GROWLING IN THREE VOICES.',
    'BALROG':   'THE AIR GROWS HOT AND REEKS OF BRIMSTONE.',
    'DRAGON':   'A DEEP, SLOW BREATHING ECHOES FROM SOMEWHERE VERY CLOSE.',
}
# Each floor's character: purely cosmetic. 'intro' greets your first visit ('intro_blind' if you
# can't see), and about half of the atmosphere messages come from 'sounds'. A line marked True
# needs eyes, so it's skipped while you're blind. Index 0 is the entrance floor.
FLOORS = [
    dict(name='THE GREAT HALL',
         intro='DUST LIES THICK ON FADED TAPESTRIES. THIS WAS A GRAND PLACE, ONCE.',
         intro_blind='YOUR FOOTSTEPS ECHO AS IF THROUGH A VAST, EMPTY HALL.',
         sounds=[('HEAR A DOOR SLAM FAR OFF IN THE HALLS.', False),
                 ('SEE A PORTRAIT WHOSE EYES SEEM TO FOLLOW YOU.', True),
                 ('HEAR A CHANDELIER CREAK OVERHEAD.', False),
                 ('SMELL CANDLE WAX AND OLD DUST.', False),
                 ('HEAR DISTANT, TINKLING LAUGHTER.', False)]),
    dict(name="THE SERVANTS' WING",
         intro='COLD HEARTHS AND NARROW CORRIDORS. NOBODY HAS COOKED HERE IN A LONG TIME.',
         intro_blind='THE AIR IS COLD AND GREASY, AND THE PASSAGES FEEL NARROW.',
         sounds=[('SMELL STEW THAT WENT BAD A CENTURY AGO.', False),
                 ('HEAR RATS SKITTERING INSIDE THE WALLS.', False),
                 ('HEAR A POT LID RATTLE ALL BY ITSELF.', False),
                 ('SEE A ROW OF BELLS ON THE WALL. ONE IS STILL SWINGING.', True),
                 ('FEEL A COLD DRAFT FROM A CHIMNEY.', False)]),
    dict(name='THE LIBRARY',
         intro='SHELVES RISE INTO THE DARK, SAGGING UNDER BOOKS NOBODY HAS READ IN AGES.',
         intro_blind='THE AIR SMELLS OF LEATHER AND PAPER, AND YOUR VOICE DIES IN IT.',
         sounds=[('HEAR PAGES TURNING. NOBODY IS THERE.', False),
                 ('HEAR SOMEONE WHISPER "SHHH!"', False),
                 ('SMELL OLD PARCHMENT AND MOULD.', False),
                 ('SEE A BOOK SLIDE BACK ONTO ITS SHELF.', True),
                 ('HEAR A LADDER ROLL ALONG ITS RAIL.', False)]),
    dict(name='THE BARRACKS',
         intro='RUSTED WEAPON RACKS LINE THE WALLS. THE GARRISON NEVER CAME BACK.',
         intro_blind='YOU SMELL RUST AND OLD LEATHER, AND YOUR FOOT KNOCKS A HELMET ACROSS THE FLOOR.',
         sounds=[('HEAR MARCHING FEET THAT NEVER ARRIVE.', False),
                 ('HEAR A FAR-OFF VOICE BARKING ORDERS.', False),
                 ('SEE A SUIT OF ARMOR WHOSE HELMET HAS TURNED TOWARD YOU.', True),
                 ('HEAR A WHETSTONE ON A BLADE, SOMEWHERE CLOSE.', False),
                 ('SMELL OLD SWEAT AND LAMP OIL.', False)]),
    dict(name='THE CRYPTS',
         intro='STONE COFFINS LINE THE WALLS. THE LIDS ARE NOT ALL CLOSED.',
         intro_blind='THE AIR TURNS COLD AND STILL, AND SMELLS OF EARTH AND INCENSE.',
         sounds=[('FEEL A DRAFT, AS IF SOMETHING JUST BREATHED OUT.', False),
                 ('HEAR CHANTING, TOO FAINT TO MAKE OUT THE WORDS.', False),
                 ('HEAR STONE SCRAPE ON STONE.', False),
                 ('SEE A CANDLE FLICKER ON A TOMB. WHO LIT IT?', True),
                 ('SMELL INCENSE, AND SOMETHING UNDER IT.', False)]),
    dict(name='THE DUNGEONS',
         intro='IRON DOORS, IRON CHAINS, AND SCRATCHES ON THE WALLS WHERE PRISONERS COUNTED DAYS.',
         intro_blind='CHAINS CLINK AS YOU BRUSH THEM, AND WATER DRIPS SOMEWHERE NEAR.',
         sounds=[('HEAR SOMEONE IN THE NEXT CELL SCRATCHING TALLY MARKS.', False),
                 ('HEAR WATER DRIPPING, SLOW AND STEADY.', False),
                 ('HEAR A LOW MOAN FROM BELOW THE FLOOR.', False),
                 ('HEAR CHAINS RATTLE, THOUGH NOTHING TOUCHED THEM.', False),
                 ('SEE A KEY HANGING ON A HOOK. IT TURNS TO RUST AT YOUR TOUCH.', True)]),
    dict(name='THE CAVERNS',
         intro='THE MASONRY ENDS. BEYOND IS RAW ROCK, ROOTS, AND THE SOUND OF WATER.',
         intro_blind='THE FLOOR TURNS TO ROUGH ROCK UNDERFOOT, AND THE AIR IS DAMP.',
         sounds=[('HEAR WATER RUSHING DEEP BELOW YOUR FEET.', False),
                 ('FEEL THE GROUND TREMBLE, JUST FOR A MOMENT.', False),
                 ('HEAR SOMETHING LARGE SHIFT IN THE DARK.', False),
                 ('SEE PALE FUNGUS GLOWING ON THE WALLS.', True),
                 ('SMELL WET STONE AND SULPHUR.', False)]),
    dict(name="ZOT'S SANCTUM",
         intro='THE AIR IS HOT AND HUMS WITH POWER. YOU ARE CLOSE TO THE HEART OF THE CASTLE.',
         intro_blind='THE AIR IS HOT AND HUMS WITH POWER. YOU ARE CLOSE TO THE HEART OF THE CASTLE.',
         sounds=[('FEEL THE WALLS HUM A NOTE IN YOUR TEETH.', False),
                 ('HEAR A VOICE SAY YOUR NAME. IT ISN\'T YOURS.', False),
                 ('SEE SYMBOLS WRITHING ACROSS THE FLOOR.', True),
                 ('SMELL OZONE, LIKE THE AIR BEFORE A STORM.', False),
                 ('FEEL SOMETHING VAST TURN ITS ATTENTION TOWARD YOU.', False)]),
]
# A wandering monster that finds you resting is a prowler from a couple of floors up,
# never a lair beast: those don't leave their hoards
WANDERER_FLOORS_UP = 2
# Map letters for room items (the rest of the map key lives in display())
MISC_GLYPHS = {'POOL': 'P', 'CHEST': 'C', 'FLARES': 'F', 'WARP': 'W', 'CRYSTAL ORB': 'O',
               'BOOK': 'B', 'LAMP': 'L', 'SOAP': 'X'}
FOOD = ['SANDWICH', 'STEW', 'SOUP', 'BURGER', 'ROAST', 'FILET', 'TACO', 'PIE']
# Hidden effect of each magic pool: a stat +/-1 for a while, a new race, or a sex change
POOL_TYPES = [
    ('str', 1), ('str', -1), ('int', 1), ('int', -1), ('dex', 1), ('dex', -1),
    ('race', 'ELF'), ('race', 'DWARF'), ('race', 'HOBBIT'), ('race', 'HUMAN'),
    ('sex', 'FLIP'),
]


# ---- Recovery and curses ----
HP_REGEN_MOVES = 5          # you recover 1 HP every this many moves (twice as long while lethargic)
REST_TURNS = 5              # R)EST passes this many moves of time...
REST_WANDERER_CHANCE = 1/6  # ...and may draw a wandering monster to you

# The original's three curses, each hidden in an ordinary-looking room. Once one latches on it stays
# for good, but it does nothing while you carry its ward treasure, or the Runestaff or Orb of Zot.
#   LETHARGY      - you roll initiative with disadvantage, and heal half as fast
#   LEECH         - you lose 1-5 gold pieces every move
#   FORGETFULNESS - every move, a room you've explored on this floor fades from your map
CURSE_WARDS = {'LETHARGY': 'RUBY RED', 'LEECH': 'PALE PEARL', 'FORGETFULNESS': 'GREEN GEM'}
CURSE_MESSAGES = {
    'LETHARGY': 'A HEAVY WEARINESS SETTLES INTO YOUR BONES. YOU HAVE BEEN CURSED WITH LETHARGY!',
    'LEECH': 'SOMETHING COLD BRUSHES AGAINST YOUR PURSE. YOU HAVE BEEN CURSED BY THE LEECH!',
    'FORGETFULNESS': 'YOUR THOUGHTS GO FOGGY. YOU HAVE BEEN CURSED WITH FORGETFULNESS!',
}


class WizardsCastle(object):
    def dprint(self, *args):
        """Print only in --debug mode (the map's secrets must not leak to the player)."""
        if self.debug:
            print('DEBUG:', *args)

    def isoccupied(self, castlemap, level, x, y):
        room = castlemap[level][x][y]
        return any([
            room.stairup,
            room.stairdown,
            room.sinkhole,
            room.exit,
            room.monster != '',
            room.treasure != '',
            room.misc != '',
            room.food != '',
            room.gold > 0,
            room.curse != '',
            room.OrbOfZot,
            room.RuneStaff
        ])

    def empty_room_on(self, castlemap, level):
        """A random unoccupied room on one floor, as (level, x, y)."""
        empties = [(level, x, y) for x in range(SIZE) for y in range(SIZE)
                   if not self.isoccupied(castlemap, level, x, y)]
        if not empties:
            raise RuntimeError(f'floor {level} is full; LEVEL_CONTENTS asks for too much')
        return random.choice(empties)

    def get_random_empty_room(self, castlemap, llevel=0):
        """A random unoccupied room on any floor from llevel down, as (level, x, y)."""
        levels = [L for L in range(llevel, LEVELS)
                  if any(not self.isoccupied(castlemap, L, x, y) for x in range(SIZE) for y in range(SIZE))]
        return self.empty_room_on(castlemap, random.choice(levels))

    def pick_monster(self, level):
        """A random monster suited to this floor's depth."""
        return random.choice(self.monster_choices(level))

    def pick_runestaff_guardian(self, level):
        """The monster carrying the Runestaff: stronger deeper down, but never a hoard guardian."""
        low, high = RUNESTAFF_GUARDIAN_TIERS
        top = max(low, min(high, level + 2))
        choices = [name for name, m in MONSTERS.items()
                   if low <= m.tier <= top and name not in HOARD_GUARDIANS]
        return random.choice(choices)

    def announce_floor(self, player, level):
        """On arriving on a different floor: its description the first time, just its name after that."""
        if player.get('floor') == level or level >= len(FLOORS):
            return
        player['floor'] = level
        floor = FLOORS[level]
        seen = player.setdefault('floors_seen', [])
        print(f"LEVEL {level}: {floor['name']}")
        if level not in seen:
            seen.append(level)
            print(floor['intro_blind'] if player.get('blind') else floor['intro'])

    def pick_wanderer(self, level):
        """A monster prowling the halls: shallower than the floor's own, and never a lair beast."""
        for lvl in range(max(0, level - WANDERER_FLOORS_UP), -1, -1):
            choices = [name for name in self.monster_choices(lvl) if name not in HOARD_GUARDIANS]
            if choices:
                return random.choice(choices)
        return 'KOBOLD'

    def monster_choices(self, level):
        low, high = level - MONSTER_TIER_BELOW, level + MONSTER_TIER_ABOVE
        return [name for name, m in MONSTERS.items() if m.tier and low <= m.tier <= high]

    def lair_signs(self, castlemap, playerpos):
        """Print a warning for each lair beast in a room next to this one."""
        level, x, y = playerpos
        seen = set()
        for d in 'NSEW':
            c = self.get_adjacent_coords(level, x, y, d)
            name = c and castlemap[c[0]][c[1]][c[2]].monster
            if name in LAIR_SIGNS and name not in seen:
                seen.add(name)
                print(LAIR_SIGNS[name])

    def build_castle(self):
        """Create and fill the whole castle."""
        castlemap = self.initmap()
        self.populatemap(castlemap)
        return castlemap

    def initmap(self):
        """An empty castle with its entrance and stairs: castlemap[level][x][y], levels 0..LEVELS-1."""
        print("ZOT'S CREATING THE CASTLE...")
        castlemap = [[[Room() for _ in range(SIZE)] for _ in range(SIZE)] for _ in range(LEVELS)]
        x, y = self.ENTRANCE[1:]
        castlemap[0][x][y].exit = True

        # STAIRS_PER_LEVEL stairways down from each floor, arriving at the same (x, y) on the floor below.
        # Both ends must be empty rooms, so no room ever holds two staircases.
        for level in range(LEVELS - 1):
            for _ in range(STAIRS_PER_LEVEL):
                while True:
                    _, x, y = self.empty_room_on(castlemap, level)
                    if not self.isoccupied(castlemap, level + 1, x, y):
                        break
                castlemap[level][x][y].stairdown = (level + 1, x, y)
                castlemap[level + 1][x][y].stairup = (level, x, y)
                self.dprint(f'stairs {level} <-> {level + 1} at ({x},{y})')
        return castlemap

    def populatemap(self, castlemap):
        """Fill the castle: the two great artifacts, hoards, then each floor's monsters and items."""
        def place(level=None, deepest_first=0):
            L, x, y = (self.empty_room_on(castlemap, level) if level is not None
                       else self.get_random_empty_room(castlemap, deepest_first))
            return L, castlemap[L][x][y], x, y

        # The Orb of Zot, disguised as a warp
        L, room, *_ = place()
        room.OrbOfZot = True
        self.dprint(f'Orb of Zot on floor {L}')

        # The Runestaff, carried by a monster suited to its floor
        L, room, *_ = place()
        room.RuneStaff = True
        room.monster = self.pick_runestaff_guardian(L)
        self.dprint(f'Runestaff on floor {L}, guarded by {a_or_an(room.monster, upper=False)}')

        # Hoards: each guardian sits on a chest of gold and a treasure, as deep as its tier demands
        treasures = list(TREASURES)
        random.shuffle(treasures)
        for name in HOARD_GUARDIANS:
            L, room, *_ = place(deepest_first=min(LEVELS - 1, max(4, MONSTERS[name].tier - 2)))
            room.monster = name
            room.misc = 'CHEST'
            room.gold = random.randint(300, 1000)
            room.treasure = treasures.pop()
            self.dprint(f'{name} hoard on floor {L} with the {room.treasure}')

        # Each floor's own contents
        for level in range(LEVELS):
            def count(what):
                lo, hi = LEVEL_CONTENTS[what]
                return random.randint(lo, hi)

            for _ in range(count('monsters') + level // 3):
                _, room, *_ = place(level)
                room.monster = self.pick_monster(level)
            for _ in range(count('vendors')):
                _, room, *_ = place(level)
                room.monster = 'VENDOR'
            for _ in range(count('gold')):
                _, room, *_ = place(level)
                room.gold = random.randint(5, 40 * (level + 1))
            for item in ('CHEST', 'POOL', 'FLARES', 'BOOK', 'WARP', 'CRYSTAL ORB'):
                for _ in range(count(item)):
                    _, room, *_ = place(level)
                    room.misc = item
                    if item == 'POOL':
                        room.pool = random.choice(POOL_TYPES)
            if level < LEVELS - 1:
                for _ in range(count('sinkholes')):
                    # you fall straight down, to the same spot on the floor below
                    _, room, x, y = place(level)
                    room.sinkhole = (level + 1, x, y)
            self.dprint(f'floor {level}: ' + ' '.join(
                ''.join('#' if self.isoccupied(castlemap, level, x, y) else '.' for y in range(SIZE))
                for x in range(SIZE)))

        # One-offs anywhere: the rest of the treasures, the food, a lamp, and Zot's television
        for t in treasures:
            _, room, *_ = place()
            room.treasure = t
        for f in FOOD:
            _, room, *_ = place()
            room.food = f
        for item in ('LAMP', 'SOAP'):
            _, room, *_ = place()
            room.misc = item
        # The three curses, in rooms that look empty
        for curse in CURSE_WARDS:
            L, room, *_ = place()
            room.curse = curse
            self.dprint(f'curse of {curse} on floor {L}')

        # Stock every chest: gold (more the deeper it is), maybe potions, maybe a lock
        for L in range(LEVELS):
            for x in range(SIZE):
                for y in range(SIZE):
                    room = castlemap[L][x][y]
                    if room.misc != 'CHEST':
                        continue
                    if not room.gold:
                        room.gold = random.randint(0, 30 * (L + 1))
                    room.potions = {}
                    for _ in range(random.randint(0, 2)):
                        t = random.choice(['strength', 'intelligence', 'dexterity'])
                        room.potions[t] = room.potions.get(t, 0) + 1
                    if random.random() < 0.4:
                        room.locked = True
                        room.lock_level = random.randint(1, min(3, 1 + L // 3))
        return castlemap

    def __init__(self, max_speed=False, test_mode=False, debug=False):
        self.second_coefficient = 1.0
        self.seed = None   # set by the command line, so the end screen can show it
        self.show_dice = False   # --dice, or the DICE command: show the rolls behind each fight
        self.test_mode = test_mode
        self.debug = debug
        if max_speed:
            self.make_max_speed()

    def make_max_speed(self):
        self.second_coefficient = 0

    def test_input(self, prompt, cmds, preset=None):
        # `input` is a builtin; avoid shadowing it and allow an optional
        # preset value for test mode.
        if self.test_mode:
            return preset
        else:
            command = input(prompt).strip().upper()
            if cmds is not None and command not in cmds:
                raise ValueError
            return command

    # Commands accepted at the main prompt
    MAIN_CMDS = ['N','S','E','W','U','D','DR','I','M','F','L','O','G','T','R','Q','H','RV','RH','DICE']
    MOVE_CMDS = ('N','S','E','W','U','D')
    # Entrance is at level 0, row 0, col 4 in 0-based indexing
    ENTRANCE = (0, 0, 4)

    def play(self, test_arg=None):
        races = ['ELF', 'DWARF', 'HUMAN', 'HOBBIT']
        weapons = ['DAGGER', 'MACE', 'SWORD', 'HANDS']
        armors = ['LEATHER', 'CHAINMAIL', 'PLATE', 'NO ARMOR']
        monsters = list(MONSTERS)  # for atmosphere ("YOU SMELL A ... FRYING!")

        self.playintro()
        castlemap = self.build_castle()

        player = self.makeplayer(races, weapons, armors, test_arg=test_arg)
        playerpos = list(self.ENTRANCE)
        # Kept on the game object so tools (like the test bots) can look at the current game
        self.castlemap, self.player, self.playerpos = castlemap, player, playerpos
        self.displaystatus(player)
        print(f"OK, {player['race']}, YOU ARE NOW ENTERING THE CASTLE!")
        self.announce_floor(player, playerpos[0])
        self.displaymap(castlemap, playerpos, player=player)
        self.displayroom(castlemap, playerpos, player=player)

        while player['hp'] > 0:
            # Win if player returns to the entrance with both items
            if player.get('OrbOfZot') and player.get('RuneStaff') and tuple(playerpos) == self.ENTRANCE:
                print('YOU HAVE RETURNED TO THE ENTRANCE WITH THE ORB AND RUNESTAFF!')
                print('YOU WIN!')
                self.print_spoils(player, won=True)
                return
            try:
                command = self.test_input('ENTER YOUR COMMAND (N/S/E/W/U/D/DR/I/M/F/L/O/G/T/R/Q/H)? ',
                                          self.MAIN_CMDS, test_arg)
            except ValueError:
                print('** THAT ISN\'T A COMMAND. TYPE H FOR HELP.')
                continue
            if command == 'Q':
                self.print_spoils(player, won=False, quitter=True)
                return
            self.handle_command(command, castlemap, playerpos, player, monsters, test_arg=test_arg)

        # Loop ends only when the player has died
        self.print_spoils(player, won=False)

    def handle_command(self, command, castlemap, playerpos, player, monsters, test_arg=None):
        """Carry out one main-prompt command (everything except Q)."""
        room = self.get_room(castlemap, *playerpos)

        if command in self.MOVE_CMDS:
            prevpos = list(playerpos)
            if not self.move(playerpos, command, room):
                return
            self.pass_turn(castlemap, playerpos, player)
            if playerpos[0] == prevpos[0]:   # a new floor gets its own arrival text instead
                self.atmosphere(player, monsters, playerpos[0])
            self.enter_room(castlemap, playerpos, player, prevpos, test_arg=test_arg)
        elif command == 'T':
            if self.teleport(castlemap, playerpos=playerpos, player=player, test_arg=test_arg) is None:
                return
            # teleport counts as movement
            self.pass_turn(castlemap, playerpos, player)
            self.enter_room(castlemap, playerpos, player, None, test_arg=test_arg, via_teleport=True)
        elif command == 'R':
            self.rest(castlemap, playerpos, player, test_arg=test_arg)
        elif command == 'H':
            self.displayhelp(player, test_arg=test_arg)
        elif command == 'I':
            self.displaystatus(player)
        elif command == 'M':
            self.displaymap(castlemap, playerpos, player=player)
        elif command == 'DR':
            # Drink: prefer the pool if one is here, otherwise use a consumable
            if room.misc == 'POOL':
                self.drink_from_pool(player, room, test_arg=test_arg)
            else:
                self.use_consumable(player, in_combat=False, test_arg=test_arg)
        elif command == 'F':
            self.use_light_source(castlemap, playerpos, player, test_arg=test_arg, consume_flare=True)
        elif command == 'L':
            self.use_light_source(castlemap, playerpos, player, test_arg=test_arg, consume_flare=False)
        elif command == 'G':
            self.gaze(castlemap, playerpos, room)
        elif command == 'O':
            if room.misc == 'CHEST':
                if self.handle_chest(castlemap, playerpos, player, room, test_arg=test_arg) == 'moved':
                    self.enter_room(castlemap, playerpos, player, None, test_arg=test_arg)
            elif room.misc == 'BOOK':
                self.open_book(player, room, test_arg=test_arg)
            else:
                print("** THE ONLY THING YOU OPENED WAS YOUR BIG MOUTH!")
        elif command == 'DICE':
            self.show_dice = not self.show_dice
            print('DICE ROLLS WILL BE SHOWN IN FIGHTS.' if self.show_dice
                  else 'DICE ROLLS ARE HIDDEN AGAIN.')
        elif command == 'RV':
            self.reveal_map(castlemap, True)
            print('All rooms revealed.')
        elif command == 'RH':
            self.reveal_map(castlemap, False)
            print('All rooms hidden.')

    def move(self, playerpos, direction, room):
        """Move the player one step (N/S/E/W) or along stairs (U/D).
        Returns True if the player moved, False if the way was blocked."""
        if direction in ('U', 'D'):
            dest = room.stairup if direction == 'U' else room.stairdown
            if not dest:
                print(f"** THERE ARE NO STAIRS GOING {'UP' if direction == 'U' else 'DOWN'} FROM HERE!")
                return False
            playerpos[:] = list(dest)
            return True
        coords = self.get_adjacent_coords(*playerpos, direction)
        if not coords:
            print("** YOU CAN'T GO THAT WAY. THERE'S A WALL!")
            return False
        playerpos[:] = list(coords)
        return True

    def enter_room(self, castlemap, playerpos, player, prevpos, test_arg=None, via_teleport=False):
        """Resolve everything in the room the player just arrived in.
        - prevpos: where the player came from (they flee back there), or None.
        - via_teleport: True if the player teleported in (the only way to claim the Orb of Zot).
        """
        room = self.get_room(castlemap, *playerpos)

        # Hazards that move the player on before they can look around
        if room.sinkhole:
            room.revealed = True
            print('YOU FELL THROUGH A SINKHOLE!')
            playerpos[:] = list(room.sinkhole)
            return self.enter_room(castlemap, playerpos, player, None, test_arg=test_arg)
        # The Orb of Zot's room looks and acts like a warp unless you teleport straight into it
        if room.misc == 'WARP' or (room.OrbOfZot and not via_teleport):
            room.revealed = True
            print('YOU STEPPED INTO A WARP!')
            playerpos[:] = list(self.get_random_empty_room(castlemap))
            return self.enter_room(castlemap, playerpos, player, None, test_arg=test_arg)

        self.announce_floor(player, playerpos[0])
        self.displaymap(castlemap, playerpos, player=player)
        self.displayroom(castlemap, playerpos, player=player)

        if room.curse and room.curse not in player.setdefault('curses', []):
            player['curses'].append(room.curse)
            print(CURSE_MESSAGES[room.curse])
            if not self.curse_active(player, room.curse):
                ward = CURSE_WARDS[room.curse]
                holder = f'YOUR {ward}' if ward in player.get('Treasures', []) else 'THE POWER YOU CARRY'
                print(f'...BUT {holder} GLOWS WARMLY AND HOLDS IT AT BAY.')

        if room.OrbOfZot:
            print('GREAT UNMITIGATED ZOT!')
            print('YOU JUST FOUND ***THE ORB OF ZOT***!')
            player['OrbOfZot'] = True
            room.OrbOfZot = False

        if not room.monster:
            self.lair_signs(castlemap, playerpos)

        # Monsters and vendors
        if room.monster == 'VENDOR' and not player.get('vendors_angry'):
            fight = self.meet_vendor(player, room, test_arg=test_arg)
        else:
            fight = bool(room.monster)
            if room.monster == 'VENDOR':
                print('THE VENDOR RECOGNIZES YOU. "MURDERER! MY COUSIN WAS A VENDOR TOO!"')
        if fight:
            foe = room.monster
            self.combat(player, foe, room, test_arg=test_arg)
            if player['hp'] <= 0:
                return
            if room.monster:
                # The monster is still here, so the player ran away
                self.flee(castlemap, playerpos, player, prevpos, test_arg=test_arg)
                return
            if foe == 'VENDOR':
                self.loot_vendor(player)

        # Interactive features
        if room.misc == 'CHEST':
            result = self.handle_chest(castlemap, playerpos, player, room, test_arg=test_arg)
            if player['hp'] <= 0:
                return
            if result == 'moved':
                return self.enter_room(castlemap, playerpos, player, None, test_arg=test_arg)
        if room.misc == 'POOL':
            pool_phrases = [
                'The pool glows softly and the air above it seems warmer. It calls to you.',
                'The water shimmers as if something alive is moving beneath the surface.',
                'A delicious coolness rises from the pool; it looks like the answer to every ache.',
                'The still pool seems almost too inviting, as though it wants to be touched.'
            ]
            print(random.choice(pool_phrases))
            try:
                action = self.test_input('THERE IS A POOL HERE. (DRINK/LEAVE): ', ['DRINK', 'LEAVE'], test_arg)
            except ValueError:
                action = 'LEAVE'
            if action == 'DRINK':
                self.drink_from_pool(player, room, test_arg=test_arg)
        if room.misc == 'BOOK':
            book_phrases = [
                'A dusty tome lies on the floor, its cover pulsing with a faint inner light.',
                'You hear a whisper from the book that sounds almost like a promise.',
                'The book seems to hum softly, as though it knows secrets you do not.',
                'The leather cover of the book is warm to the touch and strangely inviting.'
            ]
            print(random.choice(book_phrases))
            try:
                action = self.test_input('THERE IS A BOOK HERE. (OPEN/LEAVE): ', ['OPEN', 'LEAVE'], test_arg)
            except ValueError:
                action = 'LEAVE'
            if action == 'OPEN':
                self.open_book(player, room, test_arg=test_arg)

        self.pick_up_items(player, room, test_arg=test_arg)

        # Things that just sit here
        if room.misc == 'CRYSTAL ORB':
            print('THERE IS A CRYSTAL ORB HERE. (G TO GAZE)')
        elif room.misc == 'SOAP':
            print('A TINY TELEVISION FLICKERS IN THE CORNER, PLAYING A SOAP OPERA.')
        if room.stairup:
            print('THERE ARE STAIRS GOING UP HERE.')
        if room.stairdown:
            print('THERE ARE STAIRS GOING DOWN HERE.')
        if room.exit:
            print('YOU ARE AT THE ENTRANCE.')

    def meet_vendor(self, player, room, test_arg=None):
        """A friendly vendor: trade, attack, or ignore. Returns True if the player attacks."""
        print('THERE IS A VENDOR HERE. YOU MAY TRADE WITH, ATTACK, OR IGNORE THE VENDOR.')
        while True:
            try:
                choice = self.test_input('T)RADE, A)TTACK, OR I)GNORE? ', ['T', 'A', 'I'], test_arg)
                break
            except ValueError:
                print(f"** NICE SHOT, {player.get('race', 'ADVENTURER')}!")
        if choice == 'T':
            self.vendor_interaction(player, room, test_arg=test_arg)
        elif choice == 'A':
            player['vendors_angry'] = True
            print("YOU'LL BE SORRY THAT YOU DID THAT!")
            return True
        return False

    def loot_vendor(self, player):
        """Killing a vendor gets you all his wares, as in the original."""
        print('YOU GET ALL HIS WARES:')
        print('PLATE ARMOR')
        player['armor'] = player['armortype'] = 'PLATE'
        player['armorhealth'] = ARMOR_REDUCTION['PLATE'] * ARMOR_DURABILITY
        print('A SWORD')
        player['weapon'] = 'SWORD'
        player['weapondamage'] = WEAPON_DAMAGE['SWORD']
        for p in ('strength', 'intelligence', 'dexterity'):
            print(f'A {p.upper()} POTION')
            player['potions'][p] = player['potions'].get(p, 0) + 1
        if not player.get('haslamp'):
            print('A LAMP')
            player['haslamp'] = True

    def pick_up_items(self, player, room, test_arg=None):
        """Collect loose items in the room. A chest's gold and treasure stay put until it's opened."""
        if room.food:
            f = room.food
            print(f'You see {f} here.')
            try:
                take = self.test_input(f'PICK UP {f}? (Y/N): ', ['Y', 'N'], None)
            except ValueError:
                take = 'N'
            if take == 'Y':
                player.setdefault('food', []).append(f)
                room.food = ''
                print(f'You picked up {f}.')
        if room.misc != 'CHEST':
            if room.gold:
                print(f'YOU HAVE FOUND {room.gold} GOLD PIECES!')
                player['gold'] += room.gold
                room.gold = 0
            if room.treasure:
                t = room.treasure
                print(f'HERE IS A TREASURE: THE {t}! IT\'S NOW YOURS.')
                player['Treasures'].append(t)
                room.treasure = ''
                self.apply_treasure_effects(player, t)
        if room.misc == 'FLARES':
            n = random.randint(1, 5)
            print(f'YOU HAVE FOUND {n} FLARES!')
            player['flares'] = player.get('flares', 0) + n
            room.misc = ''
        if room.misc == 'LAMP' and not player.get('haslamp'):
            print('YOU HAVE FOUND A LAMP!')
            player['haslamp'] = True
            room.misc = ''
        if room.RuneStaff and not room.monster:
            print('GREAT ZOT! YOU HAVE FOUND THE RUNESTAFF!')
            player['RuneStaff'] = True
            room.RuneStaff = False

    def flee(self, castlemap, playerpos, player, prevpos, test_arg=None):
        """Move a player who escaped combat back where they came from, or to a random adjacent room."""
        if prevpos is None or prevpos[0] != playerpos[0]:
            adj = [c for d in ('N', 'S', 'E', 'W')
                   if (c := self.get_adjacent_coords(*playerpos, d))]
            prevpos = random.choice(adj)
        print('YOU FLEE THE ROOM!')
        playerpos[:] = list(prevpos)
        self.enter_room(castlemap, playerpos, player, None, test_arg=test_arg)

    def iter_rooms(self, castlemap):
        """Yield (level, x, y, room) for every room in the castle."""
        for L in range(len(castlemap)):
            for X in range(8):
                for Y in range(8):
                    yield L, X, Y, castlemap[L][X][Y]

    def gaze(self, castlemap, playerpos, room):
        """Gaze into a Crystal Orb if present in the room."""
        if room.misc != 'CRYSTAL ORB':
            print("** IT'S HARD TO GAZE WITHOUT AN ORB!")
            return

        def reveal_and_show(coords, note=None):
            l, x, y = coords
            targ = self.get_room(castlemap, l, x, y)
            targ.revealed = True
            if note:
                print(note)
            print(f'It reveals level {l} room ({x},{y}):')
            self.describe_room(targ)

        def finish():
            # The crystal orb moves to a new empty room after every gaze
            self.teleport(castlemap, playerpos=playerpos, is_orb=True)
            print('The crystal orb winks and vanishes to another room.')

        choice = random.choice(['ITEM', 'BLOODY', 'POOL', 'MONSTER', 'ORB', 'SOAP'])

        if choice == 'SOAP':
            print('YOU SEE A SOAP OPERA RERUN!')
        elif choice == 'BLOODY':
            print('YOU SEE YOURSELF IN A BLOODY HEAP!')
            reveal_and_show(tuple(playerpos))
        elif choice == 'ORB':
            print('YOU SEE ***THE ORB OF ZOT***!')
            found = next(((L, X, Y) for L, X, Y, r in self.iter_rooms(castlemap) if r.OrbOfZot), None)
            if found:
                reveal_and_show(found)
            else:
                print('The orb shows nothing of interest.')
        elif choice == 'MONSTER':
            mons = [(L, X, Y, r.monster) for L, X, Y, r in self.iter_rooms(castlemap) if r.monster]
            if mons:
                L, X, Y, mon = random.choice(mons)
                print(f'YOU SEE {a_or_an(mon)} GAZING BACK AT YOU!')
                reveal_and_show((L, X, Y))
            else:
                print('The orb shows only emptiness.')
        elif choice == 'ITEM':
            # look for treasures/books/good food
            candidates = []
            for L, X, Y, r in self.iter_rooms(castlemap):
                if r.treasure:
                    candidates.append((L, X, Y, r.treasure))
                if r.misc == 'BOOK':
                    candidates.append((L, X, Y, 'BOOK'))
                if r.food:
                    candidates.append((L, X, Y, r.food))
            if candidates:
                L, X, Y, item = random.choice(candidates)
                print('YOU SEE ' + str(item) + '!')
                reveal_and_show((L, X, Y))
            else:
                print('The orb shows only emptiness.')
        elif choice == 'POOL':
            pools = [(L, X, Y, r) for L, X, Y, r in self.iter_rooms(castlemap) if r.misc == 'POOL']
            if pools:
                L, X, Y, r = random.choice(pools)
                if r.pool:
                    stat, delta = r.pool
                    if stat == 'sex':
                        effect = 'sex-flip'
                    elif stat == 'race':
                        effect = f'transforming into {delta}'
                    else:
                        effect = ('stronger' if delta > 0 else 'weaker') + ' (' + stat + ')'
                else:
                    effect = 'some strange change'
                print('YOU SEE YOURSELF DRINKING FROM A POOL AND BECOMING ' + str(effect).upper())
                reveal_and_show((L, X, Y))
            else:
                print('The orb shows only emptiness.')
        finish()

    def handle_chest(self, castlemap, playerpos, player, room, test_arg=None):
        """Offer to open/pick/smash a chest in the room.
        Returns 'moved' if a gas trap staggered the player into another room, else None.
        Check player['hp'] afterwards: an explosion can kill."""
        try:
            action = self.test_input('THERE IS A CHEST HERE. (OPEN/PICK/SMASH/LEAVE): ',
                                     ['OPEN', 'PICK', 'SMASH', 'LEAVE'], None)
        except ValueError:
            action = 'LEAVE'

        def trigger_trap():
            """Random chance for chest traps: explosion (10%) or gas (15%).
            Returns 'exploded', 'gassed', 'moved', or None if no trap."""
            if room.trap_sprung:
                print('The trap has already gone off. The chest opens safely.')
                return None
            r = random.random()
            # Explosion: destroy contents, random 1d10 damage mitigated
            if r < 0.10:
                print('KABOOM! IT EXPLODES!!')
                dmg = random.randint(1, 10)
                # mitigation: a quick dodge (positive dexterity modifier), then armor as in combat
                dex_red = max(0, (player.get('dex', 10) - 10) // 2)
                taken = self.armor_absorb(player, max(0, dmg - dex_red), source='blast')
                player['hp'] -= taken
                # discard contents
                room.gold = 0
                room.treasure = ''
                room.potions = {}
                room.misc = ''
                print(f'You take {taken} damage.')
                if player['hp'] <= 0:
                    print('You are killed by the explosion!')
                return 'exploded'
            # Gas: reduce you to 1 HP and stagger to a random adjacent room
            if r < 0.25:
                print('GAS! YOU STAGGER FROM THE ROOM!')
                room.trap_sprung = True   # the chest survives, and opens safely when you come back
                player['hp'] = 1
                adj = [c for d in ('N', 'S', 'E', 'W')
                       if (c := self.get_adjacent_coords(*playerpos, d))]
                if not adj:
                    print('You stagger but there is nowhere to go.')
                    return 'gassed'
                playerpos[:] = list(random.choice(adj))
                # moving counts as movement round
                self.pass_turn(castlemap, playerpos, player)
                return 'moved'
            return None

        def grant_contents():
            if not (room.gold or room.treasure or room.potions):
                print('The chest is empty. Someone got here first.')
            if room.gold:
                player['gold'] += room.gold
                print(f'You find {room.gold} gold in the chest.')
                room.gold = 0
            if room.treasure:
                t = room.treasure
                player['Treasures'].append(t)
                room.treasure = ''
                print(f'You find a treasure: {t}')
                self.apply_treasure_effects(player, t)
            if room.potions:
                for k, v in room.potions.items():
                    player['potions'][k] = player['potions'].get(k, 0) + v
                print('You also find potions: ' + ', '.join([f"{k}:{v}" for k, v in room.potions.items()]))
                room.potions = {}
            room.misc = ''

        def open_it():
            outcome = trigger_trap()
            if outcome is None:
                grant_contents()
            return 'moved' if outcome == 'moved' else None

        if action == 'OPEN':
            if room.locked:
                print('The chest is locked.')
                return None
            return open_it()
        if action == 'PICK':
            if not room.locked:
                print('The chest is not locked; you open it.')
                return open_it()
            # Lockpicking skill check
            race = player.get('race', '').upper()
            race_mod = 1 if race == 'HOBBIT' else -1 if race == 'DWARF' else 0
            dex_mod = (player.get('dex', 10) - 10) // 2
            roll = random.randint(1, 20) + dex_mod + race_mod
            required = 10 + (room.lock_level or 1) * 2
            if roll < required:
                print('You fail to pick the lock.')
                return None
            print('You successfully pick the lock.')
            room.locked = False
            return open_it()
        if action == 'SMASH':
            # Smash attempt; strength-based with dwarf bonus
            smash_mod = 1 if player.get('race', '').upper() == 'DWARF' else 0
            str_mod = (player.get('str', 10) - 10) // 2
            roll = random.randint(1, 20) + str_mod + smash_mod
            if roll < 10:
                print('You fail to smash the chest.')
                return None
            print('You smash the chest open!')
            outcome = trigger_trap()
            if outcome is not None:
                return 'moved' if outcome == 'moved' else None
            # gold is safe
            if room.gold:
                player['gold'] += room.gold
                print(f'You find {room.gold} gold in the chest.')
                room.gold = 0
            # treasures and potions may be destroyed
            if room.treasure:
                if random.random() < 0.5:
                    print('The treasure was crushed and destroyed!')
                    room.treasure = ''
                else:
                    t = room.treasure
                    player['Treasures'].append(t)
                    room.treasure = ''
                    print(f'You salvage a treasure: {t}')
                    self.apply_treasure_effects(player, t)
            if room.potions:
                salvaged = {}
                for k, v in room.potions.items():
                    kept = sum(1 for _ in range(v) if random.random() < 0.5)
                    if kept:
                        salvaged[k] = kept
                        player['potions'][k] = player['potions'].get(k, 0) + kept
                if salvaged:
                    print('You salvage some potions: ' + ', '.join([f"{k}:{v}" for k, v in salvaged.items()]))
                else:
                    print('All potions were ruined in the smashing.')
                room.potions = {}
            room.misc = ''
        # LEAVE
        return None

    def displaymap(self, castlemap, playerpos, player=None):
        # Backwards-compatible wrapper: display the level map containing playerpos
        return self.display(castlemap, playerpos=playerpos, show_room=False, detail=False, player=player)

    def displayroom(self, castlemap, playerpos, player=None):
        # Backwards-compatible wrapper: display the player's room in detail
        return self.display(castlemap, playerpos=playerpos, show_room=True, detail=True, player=player)

    def get_room(self, castlemap, level, x, y):
        """Return room object given 3D list castlemap (levels indexed 0..7)."""
        return castlemap[level][x][y]

    def display(self, castlemap, playerpos=None, show_room=False, detail=False, player=None):
        """Combined display: show level map or single room.
        - playerpos: tuple (level, x, y)
        - show_room: if True, print detailed room view for player's location
        - detail: when showing a single room, include verbose fields
        - player: optional player state used for blindness effects
        """
        if playerpos is None:
            print("No player position provided")
            return
        if player and player.get('blind', False):
            level, px, py = playerpos
            if show_room:
                print(f"Level {level} Room ({px},{py}): ?")
                print('You are blind and cannot see the room.')
            else:
                print(f"Level {level}: {floor_name(level)} (blind)")
                for _ in range(8):
                    print(' '.join('?' for _ in range(8)))
            return

        level, px, py = playerpos
        # mark player's room revealed
        try:
            prow = self.get_room(castlemap, level, px, py)
            prow.revealed = True
        except Exception:
            pass

        def glyph_for(room, is_player=False):
            if not getattr(room, 'revealed', True) and not is_player:
                return '?'
            # The Orb of Zot hides as a warp, and the RuneStaff's room just shows its
            # guardian monster, so the map never gives either one away.
            if getattr(room, 'OrbOfZot', False):
                return 'W'
            mon = getattr(room, 'monster', '')
            if mon:
                return 'V' if mon == 'VENDOR' else 'M'
            if room.exit:
                return 'E'
            if room.treasure and room.misc != 'CHEST':
                return 'T'
            if room.misc:
                return MISC_GLYPHS.get(room.misc, room.misc[0])
            if room.gold:
                return 'G'
            if room.food:
                return 'R'
            if room.sinkhole:
                return 'S'
            if room.stairup:
                return 'U'
            if room.stairdown:
                return 'D'
            return '.'

        def color_for_char(ch, is_player=False):
            # Map glyphs to colors
            if is_player:
                return f"{C_GREEN}{ch}{C_RESET}"
            if ch == 'M':
                return f"{C_RED}{ch}{C_RESET}"
            if ch == 'V':
                return f"{C_CYAN}{ch}{C_RESET}"
            if ch in ('O', 'W', 'P', 'B'):
                return f"{C_MAGENTA}{ch}{C_RESET}"
            if ch in ('T', 'G', 'C'):
                return f"{C_YELLOW}{ch}{C_RESET}"
            if ch in ('R', 'F', 'L'):
                return f"{C_GREEN}{ch}{C_RESET}"
            if ch in ('S', 'X'):
                return f"{C_RED}{ch}{C_RESET}"
            if ch in ('U', 'D', 'E'):
                return f"{C_BLUE}{ch}{C_RESET}"
            if ch == '?':
                return f"{C_WHITE}{ch}{C_RESET}"
            # default
            return ch

        def room_detail(room):
            lines = []
            lines.append(f"Monster: {getattr(room,'monster','') or 'None'}")
            lines.append(f"Treasure: {getattr(room,'treasure','') or 'None'}")
            lines.append(f"Food: {getattr(room,'food','') or 'None'}")
            flags = []
            if getattr(room,'OrbOfZot',False): flags.append('Warp')  # the Orb hides as a warp
            if getattr(room,'sinkhole',False): flags.append('Sinkhole')
            if getattr(room,'stairup',False): flags.append('StairsUp')
            if getattr(room,'stairdown',False): flags.append('StairsDown')
            if getattr(room,'pool',False): flags.append('Pool')
            if getattr(room,'vendor',False): flags.append('Vendor')
            if getattr(room,'locked',False): flags.append('Locked')
            lines.append('Flags: ' + (', '.join(flags) if flags else 'None'))
            if getattr(room,'gold',None) is not None:
                lines.append(f"Gold: {room.gold}")
            if getattr(room,'misc', ''):
                lines.append(f"Misc: {room.misc}")
            return '\n'.join(lines)

        # If single room view requested
        if show_room:
            try:
                room = self.get_room(castlemap, level, px, py)
                base = glyph_for(room, True)
                print(f"Level {level} Room ({px},{py}): {color_for_char(base, True)}")
                if detail:
                    print(room_detail(room))
            except Exception:
                print("Unable to display room")
            return

        # Otherwise display the whole level map (8x8)
        print(f"Level {level}: {floor_name(level)}")
        for r in range(8):
            row_chars = []
            for c in range(8):
                try:
                    room = self.get_room(castlemap, level, r, c)
                except Exception:
                    # If lookup fails, print unknown
                    base = '?'
                else:
                    base = glyph_for(room, is_player=(r==px and c==py))
                if r == px and c == py:
                    ch = color_for_char('@', True)
                else:
                    ch = color_for_char(base, False)
                row_chars.append(ch)
            print(' '.join(row_chars))

    def get_adjacent_coords(self, level, x, y, direction):
        if direction == 'N' and x > 0:
            return level, x - 1, y
        if direction == 'S' and x < 7:
            return level, x + 1, y
        if direction == 'W' and y > 0:
            return level, x, y - 1
        if direction == 'E' and y < 7:
            return level, x, y + 1
        return None

    def describe_room(self, room):
        if not room:
            print('There is nothing there.')
            return
        print(f'Monster: {getattr(room,"monster","") or "None"}')
        print(f'Treasure: {getattr(room,"treasure","") or "None"}')
        print(f'Food: {getattr(room,"food","") or "None"}')
        flags = []
        if getattr(room,'OrbOfZot',False): flags.append('Warp')  # the Orb hides as a warp
        if getattr(room,'sinkhole',False): flags.append('Sinkhole')
        if getattr(room,'stairup',False): flags.append('StairsUp')
        if getattr(room,'stairdown',False): flags.append('StairsDown')
        if getattr(room,'pool',False): flags.append('Pool')
        if getattr(room,'monster','') == 'VENDOR': flags.append('Vendor')
        if getattr(room,'locked',False): flags.append('Locked')
        misc = getattr(room,'misc','')
        if misc and misc not in flags:
            flags.append(misc)
        print('Flags: ' + (', '.join(flags) if flags else 'None'))
        if getattr(room,'gold',None) is not None:
            print(f'Gold: {room.gold}')

    def teleport(self, castlemap, playerpos=None, player=None, test_arg=None, dest=None, is_orb=False):
        """Teleport helper: moves the player or the crystal orb.
        - If is_orb=True: moves the CRYSTAL ORB in the room at `playerpos` to `dest` or a random empty room.
        - If is_orb=False: teleports the player to coordinates (prompted or `dest`), with perilous consequences possible.
        """
        if is_orb:
            # Move only this orb; the castle has others
            here = self.get_room(castlemap, *playerpos)
            if here.misc == 'CRYSTAL ORB':
                here.misc = ''
            if dest:
                nl, nx, ny = dest
            else:
                nl, nx, ny = self.get_random_empty_room(castlemap)
            castlemap[nl][nx][ny].misc = 'CRYSTAL ORB'
            return (nl, nx, ny)

        # Player teleport: requires the RuneStaff (as in the original). Teleporting
        # straight into the Orb of Zot's room is the only way to claim the Orb.
        if not player or not player.get('RuneStaff'):
            print("** YOU CAN'T TELEPORT WITHOUT THE RUNESTAFF!")
            return None

        # If dest provided, use it, otherwise prompt for coordinates
        if dest:
            nl, nx, ny = dest
        else:
            try:
                sx = self.test_input('X-COORDINATE (0-7): ', None, test_arg)
                nx = int(sx)
            except Exception:
                print('Invalid X coordinate.')
                return None
            try:
                sy = self.test_input('Y-COORDINATE (0-7): ', None, test_arg)
                ny = int(sy)
            except Exception:
                print('Invalid Y coordinate.')
                return None
            try:
                sz = self.test_input('Z-COORDINATE (0-7): ', None, test_arg)
                nl = int(sz)
            except Exception:
                print('Invalid Z coordinate.')
                return None
        # clamp/validate
        if not (0 <= nl <= 7 and 0 <= nx <= 7 and 0 <= ny <= 7):
            print('Coordinates out of range.')
            return None
        
        # CRITICAL FAILURE: Small chance the teleport goes horribly wrong
        if random.random() < TELEPORT_DEATH_CHANCE:
            print('THE TELEPORT ENERGY SURGES OUT OF CONTROL!')
            print('YOU ARE RIPPED APART BY PLANAR FORCES AND SCATTERED ACROSS THE DIMENSIONS!')
            player['hp'] = 0
            return None
        
        # Check if destination room is occupied (but allow sinkhole for peril)
        dest_room = castlemap[nl][nx][ny]
        blocked_by = []
        if getattr(dest_room, 'stairup', False):
            blocked_by.append('stairs')
        if getattr(dest_room, 'stairdown', False):
            blocked_by.append('stairs')
        if getattr(dest_room, 'exit', False):
            if not (player.get('OrbOfZot') and player.get('RuneStaff') and (nl, nx, ny) == (0, 0, 4)):
                blocked_by.append('the exit')
        if getattr(dest_room, 'monster', ''):
            blocked_by.append('a monster')
        if getattr(dest_room, 'treasure', ''):
            blocked_by.append('treasure')
        if blocked_by:
            print(f'That room is occupied by {" and ".join(blocked_by)}.')
            return None
        
        # PERIL: Check for sinkhole - instant doom!
        if getattr(dest_room, 'sinkhole', False):
            print('YOU MATERIALIZE DIRECTLY OVER A SINKHOLE!')
            print('YOU PLUMMET INTO THE DARKNESS, FALLING FOREVER...')
            print('*** YOUR ADVENTURE HAS ENDED ***')
            player['hp'] = 0
            return None
        
        # PERIL: Check for SOAP trap - eternal imprisonment
        if getattr(dest_room, 'misc', '') == 'SOAP':
            print('YOU FIND YOURSELF TRAPPED INSIDE A TELEVISION SET!')
            print('THE SOAP OPERA PLAYS ON... AND ON... AND ON...')
            print('YOU ARE DOOMED TO WATCH IT FOR ALL ETERNITY!')
            print('*** YOUR ADVENTURE HAS ENDED ***')
            player['hp'] = 0
            return None
        
        # perform teleport; the caller resolves the new room with enter_room()
        playerpos[:] = [nl, nx, ny]
        return (nl, nx, ny)

    def use_light_source(self, castlemap, playerpos, player, test_arg=None, consume_flare=False):
        """As in the original: a flare lights up all 8 rooms around you, the lamp one room you choose.
        Whatever is lit is marked on your map."""
        lvl, rx, ry = playerpos
        if consume_flare:
            if player.get('flares', 0) <= 0:
                print("** HEY BRIGHT ONE, YOU'RE OUT OF FLARES!")
                return
            player['flares'] -= 1
            print('YOU LIGHT A FLARE. ITS GLARE FILLS THE ROOMS AROUND YOU.')
            for x in range(max(0, rx - 1), min(SIZE, rx + 2)):
                for y in range(max(0, ry - 1), min(SIZE, ry + 2)):
                    castlemap[lvl][x][y].revealed = True
            self.displaymap(castlemap, playerpos, player=player)
            return
        if not player.get('haslamp', False):
            print("** YOU DON'T HAVE A LAMP!")
            return
        print('You lift your lamp and aim its glow into an adjacent room.')
        try:
            direction = self.test_input('Which direction? (N/S/E/W): ', ['N','S','E','W'], test_arg)
        except ValueError:
            print('You hesitate and decide not to look.')
            return
        coords = self.get_adjacent_coords(lvl, rx, ry, direction)
        if not coords:
            print('There is no adjacent room in that direction.')
            return
        _, nx, ny = coords
        room = self.get_room(castlemap, lvl, nx, ny)
        room.revealed = True
        print('The light reveals the adjacent room:')
        self.describe_room(room)

    def makeplayer(self, races, weapons, armors, test_arg=None):
        # Set up player dictionary with default values
        # Works when races/weapons/armors are simple lists of strings
        playerone = {
            'race': 'HUMAN',
            'sex': 'MALE',
            'str': 12,
            'int': 11,
            'dex': 11,
            'armortype': 'NO ARMOR',
            'armorhealth': 1,
            'armor': 'NO ARMOR',
            'weapon': 'HANDS',
            'weapondamage': 1,
            'haslamp': False,
            'flares': 0,
            'gold': 60,
            'bookstuck': False,
            'blind': False,
            'OrbOfZot': False,
            'RuneStaff': False,
            'vendors_angry': False,  # set for good once you attack any vendor
            'curses': [],            # curses that have latched on (see CURSE_WARDS)
            'regen': 0,              # moves since your last natural HP recovery
            'food': [],
            'Treasures': [],
            'potions': {'strength': 0, 'intelligence': 0, 'dexterity': 0},
            'max_hp': 10,
            'hp': 10,
            # timed movement-based effects: keys are 'str','int','dex' -> remaining moves
            'timed_effects': {},
            # temporary stat modifiers applied by pools { 'str': +1, 'int': -1 }
            'temp_mods': {},
        }

        print('\nALL RIGHT, BOLD ONE.\nYOU MAY BE AN ELF, DWARF, HUMAN, OR HOBBIT.\n')
        cmds = ['E', 'D', 'HU', 'HO']
        while True:
            try:
                command = self.test_input("ENTER E, D, HU, or HO: ", cmds, test_arg)
                break
            except ValueError:
                print("** THAT WAS INCORRECT. PLEASE TYPE E, D, HU, OR HO.")
                continue

        # Set up player attributes. 34 is the base points, with 6 more to be allocated.
        if command == 'E':
            playerone['race'] = 'ELF'
            playerone['str'] = 8
            playerone['int'] = 13
            playerone['dex'] = 13
        elif command == 'D':
            playerone['race'] = 'DWARF'
            playerone['str'] = 14
            playerone['int'] = 13
            playerone['dex'] = 8
        elif command == 'HO':
            playerone['race'] = 'HOBBIT'
            playerone['str'] = 9
            playerone['int'] = 11
            playerone['dex'] = 14

        print(f"\nOK, {playerone['race']}, WHICH SEX DO YOU PREFER (M/F): ")
        cmds = ['M', 'F']
        while True:
            try:
                command = self.test_input("\nENTER M or F: ", cmds, test_arg)
                break
            except ValueError:
                print(f"** CUTE {playerone['race']}, REAL CUTE. TRY M OR F.")
                continue
        if command == 'F':
            playerone['sex'] = 'FEMALE'

        print(f"OK, {playerone['race']}, YOU HAVE THE FOLLOWING ATTRIBUTES: \n                STRENGTH = {playerone['str']} INTELLIGENCE = {playerone['int']} DEXTERITY = {playerone['dex']}")
        print('YOU HAVE 6 OTHER POINTS TO ALLOCATE AS YOU WISH.')

        # Allocate points
        points = 6
        commands = ['S', 'I', 'D']
        while points > 0:
            print(f'YOU HAVE {points} POINTS LEFT TO ALLOCATE.')
            try:
                command = self.test_input('\nWHICH ATTRIBUTE (S/I/D)? ', commands, test_arg)
                if command == 'S':
                    playerone['str'] += 1
                    print(f"\nSTRENGTH INCREASED TO {playerone['str']}\n")
                elif command == 'I':
                    playerone['int'] += 1
                    print(f"\nINTELLIGENCE INCREASED TO {playerone['int']}\n")
                elif command == 'D':
                    playerone['dex'] += 1
                    print(f"\nDEXTERITY INCREASED TO {playerone['dex']}\n")
                points -= 1
            except ValueError:
                print('\n** THAT WAS INCORRECT. PLEASE TYPE S, I, OR D.\n')
                continue

        # Buy gear at the outfitter by the castle gate
        print("YOU MAY BUY ARMOR, WEAPONS, A LAMP, OR FLARES BEFORE YOU GO IN.")
        self.run_shop(playerone, START_PRICES, test_arg=test_arg)

        # finalize HP based on strength
        playerone['max_hp'] = max_hp_for(playerone['str'])
        playerone['hp'] = playerone['max_hp']
        # Mana system: initial mana equals intelligence
        playerone['max_mana'] = playerone.get('int', 10)
        playerone['mana'] = playerone['max_mana']

        return playerone

    def adjust_mana_for_int(self, player):
        """Adjust player's mana pool to match current intelligence."""
        new_max = max(0, player.get('int', 10))
        player['max_mana'] = new_max
        player['mana'] = min(player.get('mana', new_max), new_max)

    def displaystatus(self, player):
        print(f"STRENGTH = {player['str']} INTELLIGENCE = {player['int']} DEXTERITY = {player['dex']}")
        print(f"HP = {player.get('hp',0)}/{player.get('max_hp',0)}  MANA = {player.get('mana',0)}/{player.get('max_mana',0)}  FLARES = {player['flares']}  GOLD = {player['gold']}")
        print(f"WEAPON = {player['weapon']}  ARMOR = {player.get('armor','NO ARMOR')}")
        print(f"Treasures: {', '.join(player['Treasures']) or 'None'}")
        potions = [f'{k.upper()} x{v}' for k, v in player.get('potions', {}).items() if v > 0]
        print('Potions: ' + (', '.join(potions) or 'None'))
        print('Food: ' + (', '.join(player.get('food', [])) or 'None'))
        print(f"Lamp: {'Yes' if player.get('haslamp') else 'No'}")
        if player.get('RuneStaff'):
            print('Runestaff: OBTAINED')
        if player.get('OrbOfZot'):
            print('Orb of Zot: OBTAINED')
        if player.get('blind'):
            print('STATUS: You are BLIND.')
        if player.get('bookstuck'):
            print('STATUS: Your weapon is stuck and you cannot draw it.')
        for curse in player.get('curses', []):
            ward = CURSE_WARDS[curse]
            if self.curse_active(player, curse):
                state = 'ACTIVE'
            elif ward in player.get('Treasures', []):
                state = f'held at bay by your {ward}'
            else:
                state = 'held at bay by the power you carry'
            print(f'CURSE: {curse} ({state})')
        # show timed movement-based effects
        te = player.get('timed_effects', {})
        if te:
            parts = []
            names = {'str':'STR','int':'INT','dex':'DEX'}
            for k,v in te.items():
                parts.append(f"{names.get(k,k)}:{v} moves")
            print('Timed effects: ' + ', '.join(parts))

    def print_spoils(self, player, won=False, quitter=False):
        print('\nYOUR ADVENTURE IS OVER.')
        if won:
            print('AN INCREDIBLY GLORIOUS VICTORY!!')
            print('YOU HAVE ESCAPED! HERE ARE YOUR SPOILS:')
        elif quitter:
            print('WHEN YOU LEFT THE CASTLE, YOU HAD :')
            print("YOUR MISERABLE LIFE!")
            print('HERE ARE THE THINGS YOU END UP WITH:')
        else:
            defeat_msgs = [
                'A LESS THAN AWE-INSPIRING DEFEAT.',
                f'A NOBLE EFFORT, OH FORMERLY LIVING {player.get("race", "ADVENTURER")}'
            ]
            print(random.choice(defeat_msgs))
            print('HERE ARE THE THINGS YOU END UP WITH:')
        print(f'Gold: {player.get("gold", 0)}')
        if player.get('Treasures'):
            print('Treasures: ' + ', '.join(player.get('Treasures', [])))
        if player.get('food'):
            print('Food: ' + ', '.join(player.get('food', [])))
        potion_list = [f"{k}:{v}" for k,v in player.get('potions', {}).items() if v > 0]
        if potion_list:
            print('Potions: ' + ', '.join(potion_list))
        if player.get('RuneStaff'):
            print('Runestaff: OBTAINED')
        if player.get('OrbOfZot'):
            print('OrbOfZot: OBTAINED')
        if player.get('flares', 0) > 0:
            print(f'Flares: {player.get("flares", 0)}')
        if player.get('haslamp'):
            print('AND A LAMP.')
        print('')
        if self.seed is not None:
            print(f'(GAME SEED: {self.seed} - PLAY THIS CASTLE AGAIN WITH --seed {self.seed})')

    def atmosphere(self, player, monsters, level=None):
        """One flavour line on 1 move in 5, as in the original (lines 2020-2160).

        Exactly one sense per event: a blind player can't see the bat, so the
        roll is shifted past it (Q=FNA(7)+BL, Q>7 -> frog).
        """
        if random.randint(1, 5) != 1:
            return
        # Half the time, something particular to this floor
        if level is not None and level < len(FLOORS) and random.random() < 0.5:
            blind = player.get('blind', False)
            lines = [text for text, needs_sight in FLOORS[level]['sounds'] if not (blind and needs_sight)]
            print('YOU ' + random.choice(lines))
            return
        q = random.randint(1, 7) + (1 if player.get('blind', False) else 0)
        if q > 7:
            q = 4
        if q == 1:
            msg = 'SEE A BAT FLY BY!'
        elif q == 2:
            msg = 'HEAR ' + random.choice(['A SCREAM!', 'FOOTSTEPS!', 'A WUMPUS!', 'THUNDER!'])
        elif q == 3:
            msg = 'SNEEZED!'
        elif q == 4:
            msg = 'STEPPED ON A FROG!'
        elif q == 5:
            name = random.choice(list(monsters) or ['KOBOLD'])   # vendors fry too, as in 1980
            msg = f'SMELL {a_or_an(name)} FRYING!'
        elif q == 6:
            msg = "FEEL LIKE YOU'RE BEING WATCHED!"
        else:
            msg = 'HEAR FAINT RUSTLING NOISES!'
        print('YOU ' + msg)

            

    def playintro(self):
        print(
            '''
                        * * * THE WIZARD'S CASTLE * * *
            MANY CYCLES AGO, IN THE KINGDOM OF N'DIC, THE GNOMIC
            WIZARD ZOT FORGED HIS GREAT *ORB OF POWER*. HE SOON
            VANISHED, LEAVING BEHIND HIS VAST SUBTERRANEAN CASTLE
            FILLED WITH ESURIENT MONSTERS, FABULOUS TREASURES, AND
            THE INCREDIBLE *ORB OF ZOT*. FROM THAT TIME HENCE, MANY
            A BOLD YOUTH HAS VENTURED INTO THE WIZARD'S CASTLE. AS
            OF NOW, *NONE* HAS EVER EMERGED VICTORIOUSLY! BEWARE!!
            '''
        )

    def vendor_interaction(self, player, room=None, test_arg=None):
        """Trade with a vendor. His potion stock is kept on the room, so it doesn't refill between visits."""
        if room is not None and room.stock is None:
            room.stock = {}
            for _ in range(random.randint(0, 3)):
                t = random.choice(['strength', 'intelligence', 'dexterity'])
                room.stock[t] = room.stock.get(t, 0) + 1
        stock = room.stock if room is not None else {}
        self.sell_treasures(player, test_arg=test_arg)
        print('THE VENDOR SPREADS OUT HIS WARES.')
        self.run_shop(player, VENDOR_PRICES, potion_stock=stock, done_word='QUIT', test_arg=test_arg)
        print('The vendor nods and goes back to his wares.')

    def sell_treasures(self, player, test_arg=None):
        """The vendor makes an offer for each treasure you carry, as in the original.
        Offers are random (1..rank x TREASURE_PRICE_STEP) and re-rolled every visit.
        Selling a treasure also gives up whatever protection it was giving you."""
        owned = [t for t in TREASURES if t in player.get('Treasures', [])]
        for t in owned:
            offer = random.randint(1, (TREASURES.index(t) + 1) * TREASURE_PRICE_STEP)
            while True:
                try:
                    answer = self.test_input(f'DO YOU WANT TO SELL THE {t} FOR {offer} GP? (Y/N) ', ['Y', 'N'], test_arg)
                    break
                except ValueError:
                    print('** PLEASE ANSWER YES OR NO')
            if answer == 'Y':
                player['Treasures'].remove(t)
                player['gold'] += offer
                print(f'SOLD. THE VENDOR TUCKS THE {t} AWAY.')

    @staticmethod
    def trade_in_value(player, kind, table):
        """What a shop pays for your current armor or weapon: half its own price for it,
        and for armor, scaled by how battered it is. Returns (item name, gold)."""
        if kind == 'ARMOR':
            old = player.get('armor', 'NO ARMOR')
            if old not in table:
                return old, 0
            full = ARMOR_REDUCTION[old] * ARMOR_DURABILITY
            condition = max(0, min(1, player.get('armorhealth', 0) / full))
            return old, int(table[old] // 2 * condition)
        old = player.get('weapon', 'HANDS')
        return old, table[old] // 2 if old in table else 0

    def run_shop(self, player, prices, potion_stock=None, done_word='DONE', test_arg=None):
        """Buy armor, weapons, a lamp, flares and (if potion_stock is given) potions.
        Used both by the outfitter at the castle gate and by vendors inside."""
        items = ['ARMOR', 'WEAPON', 'LAMP', 'FLARE'] + (['POTION'] if potion_stock is not None else [])
        while True:
            print(f"YOU HAVE {player['gold']} GOLD PIECES.")
            try:
                cmd = self.test_input(f"BUY ({'/'.join(items)}) OR {done_word}: ", items + [done_word], test_arg)
            except ValueError:
                print(f"** PLEASE ENTER {', '.join(items)} OR {done_word}.")
                continue
            if cmd is None or cmd == done_word:
                return

            if cmd in ('ARMOR', 'WEAPON'):
                table = prices[cmd]
                print(f'{cmd} FOR SALE: ' + ', '.join(f'{k} ({v} GP)' for k, v in table.items()))
                try:
                    item = self.test_input(f'WHICH {cmd}? ', list(table), test_arg)
                except ValueError:
                    print("** I DON'T SELL THAT.")
                    continue
                if item is None:
                    continue
                cost = table[item]
                if cmd == 'ARMOR':
                    full = ARMOR_REDUCTION[item] * ARMOR_DURABILITY
                    if player.get('armor') == item and player.get('armorhealth', 0) >= full:
                        print(f"** YOU'RE ALREADY WEARING {item} IN PERFECT CONDITION.")
                        continue
                elif player.get('weapon') == item:
                    print(f'** YOU ALREADY HAVE A {item}.')
                    continue
                old, credit = self.trade_in_value(player, cmd, table)
                if cost > player['gold'] + credit:
                    print("** YOU CAN'T AFFORD THAT" + (f', EVEN TRADING IN YOUR {old}.' if credit else '.'))
                    continue
                if cmd == 'ARMOR':
                    player['armor'] = player['armortype'] = item
                    player['armorhealth'] = full
                else:
                    player['weapon'] = item
                    player['weapondamage'] = WEAPON_DAMAGE[item]
                if credit:
                    print(f'YOUR OLD {old} IS TAKEN IN TRADE FOR {credit} GP.')
                player['gold'] += credit - cost
                print(f'BOUGHT {item} FOR {cost} GP.')

            elif cmd == 'LAMP':
                if player.get('haslamp'):
                    print('** YOU ALREADY HAVE A LAMP.')
                elif player['gold'] < prices['LAMP']:
                    print("** YOU CAN'T AFFORD A LAMP.")
                else:
                    player['gold'] -= prices['LAMP']
                    player['haslamp'] = True
                    print(f"BOUGHT A LAMP FOR {prices['LAMP']} GP.")

            elif cmd == 'FLARE':
                each = prices['FLARE']
                try:
                    amount = int(self.test_input(f'HOW MANY FLARES ({each} GP EACH)? ', None, test_arg) or 0)
                except (ValueError, TypeError):
                    print('** THAT ISN\'T A NUMBER.')
                    continue
                if amount < 0:
                    print("** VERY FUNNY. I DON'T BUY FLARES.")
                    continue
                if amount * each > player['gold']:
                    print(f"** YOU CAN ONLY AFFORD {player['gold'] // each} FLARES.")
                    continue
                if amount:
                    player['flares'] = player.get('flares', 0) + amount
                    player['gold'] -= amount * each
                    print(f'BOUGHT {amount} FLARES FOR {amount * each} GP.')

            elif cmd == 'POTION':
                avail = {k: v for k, v in potion_stock.items() if v > 0}
                if not avail:
                    print("SORRY, I'M OUT OF POTIONS.")
                    continue
                price = prices['POTION']
                print(f'POTIONS FOR SALE ({price} GP EACH): ' + ', '.join(f'{k.upper()} x{v}' for k, v in avail.items()))
                p = (self.test_input('WHICH POTION? ', None, test_arg) or '').strip().lower()
                # accept the full name or just its first letter(s)
                p = next((k for k in avail if p and k.startswith(p)), None)
                if p is None:
                    print("** I DON'T HAVE THAT POTION.")
                    continue
                if player['gold'] < price:
                    print("** YOU CAN'T AFFORD THAT POTION.")
                    continue
                potion_stock[p] -= 1
                player['potions'][p] = player['potions'].get(p, 0) + 1
                player['gold'] -= price
                print(f'BOUGHT {a_or_an(p.upper())} POTION FOR {price} GP.')

    def armor_absorb(self, player, raw, source='blow'):
        """Let the player's armor soak up a hit. Returns the damage that gets through.
        Armor loses health equal to what it absorbed, and is destroyed at 0."""
        armor = player.get('armor', 'NO ARMOR')
        protection = ARMOR_REDUCTION.get(armor, 0)
        if protection == 0 or raw <= 0:
            return max(0, raw)
        absorbed = min(raw, protection)
        player['armorhealth'] = player.get('armorhealth', 0) - absorbed
        if player['armorhealth'] <= 0:
            print(paint(f'YOUR {armor} IS DESTROYED BY THE {source.upper()}!', C_BOLD, C_RED))
            player['armor'] = 'NO ARMOR'
            player['armortype'] = 'NO ARMOR'
            player['armorhealth'] = 0
        return raw - absorbed

    def combat(self, player, monster_name, room=None, test_arg=None):
        """Run a turn-based combat between player and a monster.
        Returns True if the player survives (won or ran away), False on death.
        The caller can tell a win from an escape: a win clears room.monster.
        """
        mt = MONSTERS.get(monster_name, DEFAULT_MONSTER)
        traits = mt.traits
        m_hp = mt.hp
        print(paint(f"YOU'RE FACING {a_or_an(monster_name)}!", C_BOLD))
        if mt.intro:
            print(mt.intro)

        # Potion buffs drunk during this fight; cleared when the fight ends, however it ends.
        player['temp_buffs'] = {}
        player.setdefault('mana', player.get('int', 10))
        entangled = 0           # rounds of Web left on the monster
        burned = False          # hit by a Fireball since its last turn (stops regeneration)
        relentless_used = False
        swigged = False         # potion swig used
        web_dc = 0              # save DC of the web currently holding it

        def note(text):
            """Show the dice behind what just happened, if the player asked to see them."""
            if self.show_dice:
                print(paint(f'   >> {text}', C_DIM))

        def monster_saves(score, dc, what):
            """The monster's saving throw: d20 + ability modifier, against your spell's DC."""
            mode = ADVANTAGE if 'magic resistant' in traits else NORMAL
            roll, text = d20_with_text(mode)
            mod = ability_mod(score)
            saved = roll + mod >= dc
            note(f"{monster_name}'s {what} save: {text} {mod:+d} = {roll + mod} vs DC {dc}"
                 f"{' (magic resistant)' if mode == ADVANTAGE else ''}: {'SAVED' if saved else 'failed'}")
            return saved

        def buff(stat):
            return max(0, min(player['temp_buffs'].get(stat, 0), STAT_MAX - player.get(stat, 10)))

        def player_dex():
            return player.get('dex', 10) + buff('dex')

        def player_died():
            print(paint('YOU HAVE DIED!', C_BOLD, C_RED))
            return False

        def monster_turn(opening=False):
            """The monster acts: regenerate, struggle against a web, breathe fire, or attack."""
            nonlocal m_hp, entangled, burned, swigged
            if 'regenerates' in traits and m_hp < mt.hp:
                if burned:
                    print(f"The {monster_name}'s burns smoke and will not close!")
                else:
                    healed = min(3, mt.hp - m_hp)
                    m_hp += healed
                    print(paint(f"The {monster_name}'s wounds knit closed before your eyes! (+{healed} HP)", C_YELLOW))
            burned = False

            if entangled > 0:
                # Each turn it tries to tear free: STR save against the DC the web was cast at
                if monster_saves(mt.strength, web_dc, 'STR'):
                    print(f'The {monster_name} tears free of the web!')
                    entangled = 0
                else:
                    entangled -= 1
                    print(f'The {monster_name} is entangled and cannot attack this turn!')
                    return

            if 'potion swig' in traits and not swigged and m_hp <= mt.hp // 2:
                swigged = True
                rolls = roll_dice(2, 6)
                healed = min(mt.hp - m_hp, sum(rolls))
                note(f'potion: {dice_text(2, 6, rolls)} = {sum(rolls)}, healing {healed}')
                m_hp += healed
                print(paint(f'The {monster_name} steps back, gulps down a potion from his stock, and grins. (+{healed} HP)', C_YELLOW))
                return

            # Rearing back to breathe takes a moment, so never on the opening strike
            if mt.breath and not opening and random.random() < 1/3:
                dice, dc = mt.breath
                rolls = roll_dice(dice, 6)
                dmg = sum(rolls)
                print(paint(f'The {monster_name} rears back and BREATHES FIRE!', C_BOLD, C_RED))
                note(f'breath: {dice_text(dice, 6, rolls)} = {dmg}')
                # Dexterity saving throw for half damage; armor doesn't help against flame
                roll, text = d20_with_text()
                mod = ability_mod(player_dex())
                saved = roll + mod >= dc
                note(f"your DEX save: {text} {mod:+d} = {roll + mod} vs DC {dc}: "
                     f"{'SAVED, half damage' if saved else 'failed'}")
                if saved:
                    dmg //= 2
                    print('You throw yourself aside and only some of the flames catch you.')
                player['hp'] -= dmg
                print(paint(f'You are burned for {dmg} damage (you have {max(0,player["hp"])} hp left).', C_RED))
                return

            defense = 10 + ability_mod(player_dex())
            for n in range(mt.attacks):
                # A blind player can't see blows coming: the monster attacks with advantage
                roll, text = d20_with_text(ADVANTAGE if player.get('blind') else NORMAL)
                missed = roll == 1 or (roll != 20 and roll + mt.to_hit < defense)
                verdict = ('natural 1, MISS' if roll == 1 else 'natural 20, CRITICAL' if roll == 20
                           else 'miss' if missed else 'HIT')
                note(f'{monster_name} attacks: {text} {mt.to_hit:+d} = {roll + mt.to_hit} vs your AC {defense}: {verdict}')
                if missed:
                    print(random.choice([f'The {monster_name} misses!',
                                         f'You dodge the {monster_name}\'s attack!',
                                         f'The {monster_name}\'s blow glances off harmlessly.']))
                    continue
                hit_die, bonus = random.randint(1, mt.dmg), random.randint(0, 2)
                raw = hit_die + bonus
                parts = [f'1d{mt.dmg} [{hit_die}]', f'0-2 [{bonus}]']
                if roll == 20:
                    extra = random.randint(1, mt.dmg)
                    raw += extra
                    parts.append(f'crit 1d{mt.dmg} [{extra}]')
                    print(paint('A CRITICAL HIT!', C_BOLD, C_RED))
                if opening and n == 0 and 'charge' in traits:
                    extra = random.randint(1, 6)
                    raw += extra
                    parts.append(f'charge 1d6 [{extra}]')
                    print(paint(f'The {monster_name} lowers its head and CHARGES!', C_BOLD, C_RED))
                armor = player.get('armor', 'NO ARMOR')
                dmg = self.armor_absorb(player, raw)
                note(f"damage: {' + '.join(parts)} = {raw}"
                     + (f', your {armor} absorbs {raw - dmg}' if raw != dmg else ''))
                player['hp'] -= dmg
                if dmg == 0:
                    print(f'The {monster_name} hits you, but your {armor} takes the whole blow!')
                else:
                    print(paint(f'The {monster_name} hits you for {dmg} damage (you have {max(0,player["hp"])} hp left).', C_RED))
                if player['hp'] <= 0:
                    return

        try:
            # ---- Initiative: d20 + DEX modifier each; ties go to the higher DEX, then to you ----
            # Blind or lethargic, you're slow to react
            sluggish = player.get('blind') or self.curse_active(player, 'LETHARGY')
            p_roll, p_text = d20_with_text(DISADVANTAGE if sluggish else NORMAL)
            p_init = p_roll + ability_mod(player_dex())
            m_mode = ADVANTAGE if 'quick' in traits else DISADVANTAGE if 'slow' in traits else NORMAL
            m_roll, m_text = d20_with_text(m_mode)
            m_init = m_roll + ability_mod(mt.dex)
            monster_first = m_init > p_init or (m_init == p_init and mt.dex > player_dex())
            print(f'INITIATIVE: YOU {p_init}, THE {monster_name} {m_init}.')
            note(f'you: {p_text} {ability_mod(player_dex()):+d} DEX = {p_init};  '
                 f'{monster_name}: {m_text} {ability_mod(mt.dex):+d} DEX = {m_init}')
            if monster_first:
                print(f'The {monster_name} strikes first!')
                monster_turn(opening=True)
                if player['hp'] <= 0:
                    return player_died()
            else:
                print('You act first!')

            while True:
                hp, max_hp = player['hp'], player.get('max_hp', 0)
                mana, max_mana = player['mana'], player.get('max_mana', 0)
                hp_color = C_GREEN if hp > max_hp / 2 else C_YELLOW if hp > max_hp / 4 else C_RED
                print(paint(f'HP {hp}/{max_hp}', C_BOLD, hp_color) + '  '
                      + paint(f'MANA {mana}/{max_mana}', C_CYAN) + f'  ENEMY HP {m_hp}')

                # ---- Player's turn ----
                try:
                    choice = self.test_input('F)ight, R)un, U)se item, or S)pell? ', ['F','R','U','S'], test_arg) or 'F'
                except ValueError:
                    print('** CHOOSE F, R, U OR S.')
                    continue

                slain_outright = False
                if choice == 'R':
                    # Beat 10 + the monster's DEX modifier; pursuers make it harder
                    r, text = d20_with_text(DISADVANTAGE if 'pursuer' in traits else NORMAL)
                    roll = r + (player_dex() - 10)
                    need = 10 + ability_mod(mt.dex)
                    note(f'run: {text} {player_dex() - 10:+d} (DEX - 10) = {roll} vs {need}: '
                         f"{'ESCAPED' if roll >= need else 'caught'}")
                    if roll >= need:
                        print(paint('You escape successfully!', C_GREEN))
                        return True
                    print('You fail to escape!' if 'pursuer' not in traits
                          else f'You run, but the {monster_name} cuts you off!')

                elif choice == 'U':
                    if not self.use_consumable(player, in_combat=True, test_arg=test_arg):
                        print('You fumble and lose your chance to act.')

                elif choice == 'S':
                    try:
                        sc = self.test_input('Choose spell W)eb (1 mana), F)ireball (3 mana), D)eathspell (15 mana): ',
                                             ['W','F','D'], test_arg)
                    except ValueError:
                        print('** CHOOSE W, F OR D.')
                        continue
                    eff_int = player.get('int', 10) + buff('int')
                    # Spell save DC (as in 5e): 8 + proficiency + your INT modifier.
                    # The monster rolls d20 + the matching ability modifier and resists if it reaches it.
                    spell_dc = 8 + PROFICIENCY + ability_mod(eff_int)
                    cost = {'W': 1, 'F': 3, 'D': 15}.get(sc)
                    if cost is None:
                        print('You fail to cast anything.')
                    elif player['mana'] < cost:
                        print('You reach for the magic, but your mana is spent. You lose your chance to act.')
                    elif sc == 'W':
                        player['mana'] -= cost
                        print('You cast Web! Sticky strands fill the room.')
                        if monster_saves(mt.dex, spell_dc, 'DEX'):
                            print(f'The {monster_name} leaps clear of the web!')
                        else:
                            entangled = 3
                            web_dc = spell_dc
                            print(paint(f'The {monster_name} is caught fast in the web!', C_GREEN))
                    elif sc == 'F':
                        player['mana'] -= cost
                        # 2d6, plus 1d6 per point of intelligence over 15
                        base_rolls = roll_dice(2, 6)
                        base = sum(base_rolls)
                        extra = roll_dice(max(0, eff_int - 15), 6)
                        dmg = base + sum(extra)
                        print('You hurl a Fireball!')
                        note(f'Fireball: {dice_text(2, 6, base_rolls)}'
                             + (f' + {dice_text(len(extra), 6, extra)} for INT over 15' if extra else '')
                             + f' = {dmg}')
                        dodged = monster_saves(mt.dex, spell_dc, 'DEX')
                        if dodged:
                            dmg //= 2
                            print(f'The {monster_name} twists aside from the worst of the blast.')
                            note(f'halved: {dmg}')
                        if 'fire resistant' in traits:
                            dmg //= 2
                            print(f'The {monster_name} shrugs off much of the flame.')
                            note(f"fire resistant, halved{' again' if dodged else ''}: {dmg}")
                        m_hp -= dmg
                        burned = True
                        print(paint(f'The Fireball burns the {monster_name} for {dmg} damage! (monster hp {max(0,m_hp)})', C_GREEN))
                        # A chance of the blast reaching you, smaller the more skilled you are.
                        # Only the base 2d6 can blow back: the extra dice are your skill, aimed
                        # at the monster. A DEX save against a fixed DC halves it.
                        chance = fireball_backlash_chance(eff_int)
                        backlash = random.random() < chance
                        note(f'backlash chance {chance:.0%}: {"it BACKFIRES" if backlash else "safe"}')
                        if backlash:
                            print(paint('The fireball blooms wider than you meant it to!', C_BOLD, C_RED))
                            pdmg = max(1, base // 2)
                            roll, text = d20_with_text()
                            mod = ability_mod(player_dex())
                            dodged = roll + mod >= FIREBALL_BACKLASH_DC
                            note(f'backlash {pdmg} (half the 2d6); your DEX dodge: {text} {mod:+d} = {roll + mod} '
                                 f"vs DC {FIREBALL_BACKLASH_DC}: {'DODGED, halved' if dodged else 'failed'}")
                            if dodged:
                                pdmg //= 2
                                print('You dive aside and the backlash only singes you.')
                            if pdmg:
                                player['hp'] -= pdmg
                                print(paint(f'The Fireball backlashes and hits you for {pdmg} damage!', C_RED))
                    elif sc == 'D':
                        player['mana'] -= cost
                        # backfire chance: 20% at INT 15, worse below, better above
                        if eff_int >= 15:
                            chance = 0.20 - 0.05 * (eff_int - 15)
                        else:
                            chance = 0.20 + 0.10 * (15 - eff_int)
                        chance = max(0.0, min(1.0, chance))
                        misfire = random.random() < chance
                        note(f'misfire chance {chance:.0%}: {"it MISFIRES" if misfire else "safe"}')
                        if misfire:
                            print(paint('THE DEATHSPELL MISFIRES AND CONSUMES YOU!', C_BOLD, C_RED))
                            player['hp'] = 0
                        elif monster_saves(mt.constitution, spell_dc, 'CON'):
                            # A tough enough creature clings to life, but the spell still tears at it
                            rolls = roll_dice(3, 6)
                            dmg = sum(rolls)
                            note(f'damage: {dice_text(3, 6, rolls)} = {dmg}')
                            m_hp -= dmg
                            print(paint(f'You utter the Deathspell... the {monster_name} shudders but endures! '
                                        f'({dmg} damage, monster hp {max(0,m_hp)})', C_GREEN))
                        else:
                            print(paint('You utter the Deathspell... the enemy collapses!', C_BOLD, C_GREEN))
                            m_hp = 0
                            slain_outright = True

                else:  # 'F'
                    attack_base = max(1, player.get('weapondamage', 1))
                    weapon = player.get('weapon', 'HANDS')
                    if player.get('bookstuck', False):
                        print('Your weapon is stuck; you fight with your fists!')
                        attack_base = 1
                        weapon = 'HANDS'
                    # Damage always comes from STR. A dagger is light and quick, so it can use
                    # DEX to hit instead, if that's better: accurate, but no harder-hitting.
                    dmg_mod = ability_mod(player.get('str', 10) + buff('str'))
                    atk_mod = dmg_mod
                    if weapon == 'DAGGER':
                        atk_mod = max(atk_mod, ability_mod(player_dex()))
                    # Roll to hit: d20 + proficiency + modifier must reach the monster's armor class.
                    # Blind, you attack with disadvantage. A natural 20 always hits (double dice), a 1 always misses.
                    if player.get('blind', False):
                        print('You swing blindly!')
                    roll, text = d20_with_text(DISADVANTAGE if player.get('blind') else NORMAL)
                    missed = roll == 1 or (roll != 20 and roll + PROFICIENCY + atk_mod < mt.ac)
                    verdict = ('natural 1, MISS' if roll == 1 else 'natural 20, CRITICAL' if roll == 20
                               else 'miss' if missed else 'HIT')
                    note(f'your attack: {text} +{PROFICIENCY} skill {atk_mod:+d} '
                         f"{'DEX' if atk_mod != dmg_mod else 'STR'} = {roll + PROFICIENCY + atk_mod} "
                         f'vs AC {mt.ac}: {verdict}')
                    if missed:
                        print(random.choice([f'You miss the {monster_name}!',
                                             f'The {monster_name} twists away from your blow!',
                                             f'Your blow glances off the {monster_name}.']))
                    else:
                        hit_die = random.randint(1, attack_base)
                        player_attack = hit_die + max(0, dmg_mod)
                        parts = [f'1d{attack_base} [{hit_die}]', f'{max(0, dmg_mod):+d} STR']
                        if roll == 20:
                            extra = random.randint(1, attack_base)
                            player_attack += extra
                            parts.append(f'crit 1d{attack_base} [{extra}]')
                            print(paint('A CRITICAL HIT!', C_BOLD, C_YELLOW))
                        if 'stone skin' in traits:
                            if weapon == 'MACE':
                                print(f'Your mace cracks the {monster_name}\'s stony hide!')
                            else:
                                player_attack = max(0, player_attack - 2)
                                parts.append('-2 stone skin')
                                print(f'Your blow skitters off the {monster_name}\'s stony hide.')
                        note(f"damage: {' '.join(parts)} = {player_attack}")
                        m_hp -= player_attack
                        print(paint(f'You hit the {monster_name} for {player_attack} damage (monster hp {max(0,m_hp)}).', C_GREEN))
                        if 'fire aura' in traits:
                            burn = random.randint(1, 4)
                            note(f'fire aura: 1d4 [{burn}]')
                            player['hp'] -= burn
                            print(paint(f'Flames lick up your arm as you strike! You take {burn} damage.', C_RED))

                # Your own spell (or a burning foe) can kill you, even in the act of winning
                if player['hp'] <= 0:
                    return player_died()

                if m_hp <= 0 and 'relentless' in traits and not relentless_used and not slain_outright:
                    relentless_used = True
                    m_hp = 1
                    print(paint(f'The {monster_name} staggers... but refuses to fall!', C_YELLOW))

                if m_hp <= 0:
                    print(paint(f'You defeated the {monster_name}!', C_BOLD, C_GREEN))
                    # The monster's own loot. Whatever else is in the room (gold, treasure,
                    # a chest, the Runestaff) is collected by enter_room() afterwards.
                    player['gold'] += mt.gold
                    print(paint(f'You gain {mt.gold} gold.', C_YELLOW))
                    if room:
                        room.monster = ''
                    return True

                # ---- Monster's turn ----
                monster_turn()
                if player['hp'] <= 0:
                    return player_died()
        finally:
            player['temp_buffs'] = {}

    def displayhelp(self, player, test_arg=None):
        print(
            '''
            *** WIZARD'S CASTLE COMMAND AND INFORMATION SUMMARY ***
            
            THE FOLLOWING COMMANDS ARE AVAILABLE :

            H/ELP     N/ORTH    S/OUTH    E/AST     W/EST     U/P
            D/OWN     DR/INK    M/AP      F/LARE    L/AMP     O/PEN
            G/AZE     T/ELEPORT R/EST     Q/UIT
            DICE      (SHOW OR HIDE THE DICE ROLLS IN FIGHTS)
            
            THE CONTENTS OF ROOMS ARE AS FOLLOWS :

            . = EMPTY ROOM      B = BOOK            C = CHEST
            D = STAIRS DOWN     E = ENTRANCE/EXIT   F = FLARES
            G = GOLD PIECES     M = MONSTER         O = CRYSTAL ORB
            P = MAGIC POOL      S = SINKHOLE        T = TREASURE
            U = STAIRS UP       V = VENDOR          W = WARP/ORB
            R = RATIONS (FOOD)  L = LAMP            X = ZOT'S TELEVISION
            @ = YOU             ? = UNEXPLORED

            THE BENEFITS OF HAVING TREASURES ARE :

            RUBY RED  - AVOID LETHARGY AND CLUMSINESS
            PALE PEARL - AVOID LEECH AND WEAKNESS
            GREEN GEM - AVOID FORGETTING AND DULLNESS
            OPAL EYE  - CURES BLINDNESS   BLUE FLAME - DISSOLVES BOOKS
            NORN STONE, PALANTIR, SILMARIL - NO BENEFIT (BUT VENDORS PAY WELL)
            ********************************************************
            '''
        )
        try:
            self.test_input(f"\nPRESS ENTER WHEN READY TO RESUME, {player['race']}.", None, test_arg)
        except (ValueError, TypeError):
            print(f"\n** SILLY {player['race']}, THAT WASN'T A VALID COMMAND!\n")
            pass

    def use_consumable(self, player, in_combat=False, test_arg=None):
        """Use a potion or food outside or inside combat.
        Returns True if something was used.
        """
        potions = player.get('potions', {})
        options = []
        if any(v>0 for v in potions.values()):
            options.append('POTION')
        if player.get('food'):
            options.append('FOOD')
        if not options:
            print('You have no consumables.')
            return False
        print('Consumable options: ' + ', '.join(options))
        choice = None
        try:
            choice = self.test_input('Use POTION or FOOD? ', options if options else None, test_arg)
            if choice:
                choice = choice.strip().upper()
            else:
                choice = ''
        except Exception:
            return False
        if choice == 'POTION' and any(v>0 for v in potions.values()):
            print('Potions available: ' + ', '.join(f'{k.upper()} x{v}' for k, v in potions.items() if v > 0))
            p = self.test_input('Which potion? ', None, test_arg)
            if p:
                p = p.strip().lower()
            else:
                p = ''
            # accept the full name or just its first letter(s), as the shop does
            p = next((k for k, v in potions.items() if v > 0 and p and k.startswith(p)), p)
            if p in potions and potions[p] > 0:
                potions[p] -= 1
                if p == 'strength':
                    if in_combat:
                        player.setdefault('temp_buffs', {})
                        player['temp_buffs']['str'] = player['temp_buffs'].get('str',0) + 2
                        print('You feel stronger! (+2 STR this combat)')
                    elif raise_stat(player, 'str', 1):
                        player['max_hp'] = player.get('max_hp', 0) + 1   # max HP is STR + 4
                        player['hp'] = player.get('hp', 0) + 1
                        print(f"You feel permanently stronger (+1 STR, max HP now {player['max_hp']}).")
                    else:
                        print(f'You are already as strong as a mortal can be (STR {STAT_MAX}).')
                elif p == 'intelligence':
                    if in_combat:
                        player.setdefault('temp_buffs', {})
                        player['temp_buffs']['int'] = player['temp_buffs'].get('int',0) + 2
                        print('Your mind sharpens! (+2 INT this combat)')
                    elif not raise_stat(player, 'int', 1):
                        print(f'You are already as wise as a mortal can be (INT {STAT_MAX}).')
                    else:
                        print('You feel permanently smarter (+1 INT).')
                        try:
                            self.adjust_mana_for_int(player)
                        except Exception:
                            pass
                elif p == 'dexterity':
                    if in_combat:
                        player.setdefault('temp_buffs', {})
                        player['temp_buffs']['dex'] = player['temp_buffs'].get('dex',0) + 2
                        print('You move more quickly! (+2 DEX this combat)')
                    elif raise_stat(player, 'dex', 1):
                        print('You feel permanently quicker (+1 DEX).')
                    else:
                        print(f'You are already as quick as a mortal can be (DEX {STAT_MAX}).')
                return True
            else:
                print('No such potion available.')
                return False
        elif choice == 'FOOD' and player.get('food'):
            item = player['food'].pop(0)
            heal_map = {'TACO':6, 'SANDWICH':5, 'STEW':4, 'SOUP':3, 'BURGER':6, 'ROAST':7, 'PIE':5, 'FILET':6}
            heal = heal_map.get(item.upper(), 3)
            old = player.get('hp', 0)
            player['hp'] = min(player.get('max_hp', 0), old + heal)
            print(f'You eat the {item} and restore {player["hp"]-old} HP.')
            return True
        else:
            print('No consumable used.')
            return False

    def apply_treasure_effects(self, player, treasure):
        if treasure == 'OPAL EYE' and player.get('blind', False):
            player['blind'] = False
            print('Your Opal Eye glows and cures your blindness!')
        if treasure == 'BLUE FLAME' and player.get('bookstuck', False):
            player['bookstuck'] = False
            print('The Blue Flame dissolves the book and frees your hands!')
        # Gems that cure temporary pool effects
        if treasure == 'PALE PEARL':
            # cures WEAKER (-1 STR)
            if player.get('temp_mods', {}).get('str', 0) < 0:
                delta = player['temp_mods'].pop('str')
                player['str'] -= delta  # delta is negative, subtracting reverts
                player.get('timed_effects', {}).pop('str', None)
                print('Your Pale Pearl glows and cures your weakness!')
        if treasure == 'GREEN GEM':
            if player.get('temp_mods', {}).get('int', 0) < 0:
                delta = player['temp_mods'].pop('int')
                player['int'] -= delta
                player.get('timed_effects', {}).pop('int', None)
                print('Your Green Gem glows and cures your stupidity!')
                try:
                    self.adjust_mana_for_int(player)
                except Exception:
                    pass
        if treasure == 'RUBY RED':
            if player.get('temp_mods', {}).get('dex', 0) < 0:
                delta = player['temp_mods'].pop('dex')
                player['dex'] -= delta
                player.get('timed_effects', {}).pop('dex', None)
                print('Your Ruby Red glows and restores your nimbleness!')

    def curse_active(self, player, curse):
        """A curse bites only if you have it, lack its ward treasure, and carry neither the Runestaff nor the Orb."""
        return (curse in player.get('curses', ())
                and CURSE_WARDS[curse] not in player.get('Treasures', ())
                and not (player.get('RuneStaff') or player.get('OrbOfZot')))

    def pass_turn(self, castlemap, playerpos, player):
        """One move's worth of time: timed effects wear off, mana and HP recover, and curses bite."""
        self.decrement_timed_effects(player)

        # Natural recovery: 1 HP every HP_REGEN_MOVES moves, half as fast while lethargic
        every = HP_REGEN_MOVES * (2 if self.curse_active(player, 'LETHARGY') else 1)
        if player['hp'] < player.get('max_hp', 0):
            player['regen'] = player.get('regen', 0) + 1
            if player['regen'] >= every:
                player['regen'] = 0
                player['hp'] += 1
        else:
            player['regen'] = 0

        # The curses work silently, as in the original
        if self.curse_active(player, 'LEECH'):
            player['gold'] = max(0, player.get('gold', 0) - random.randint(1, 5))
        if self.curse_active(player, 'FORGETFULNESS'):
            level = playerpos[0]
            known = [(x, y) for x in range(SIZE) for y in range(SIZE)
                     if castlemap[level][x][y].revealed and (level, x, y) != tuple(playerpos)]
            if known:
                x, y = random.choice(known)
                castlemap[level][x][y].revealed = False

    def rest(self, castlemap, playerpos, player, test_arg=None):
        """R)EST: pass some time to recover HP, at the risk of a wandering monster finding you."""
        if player['hp'] >= player.get('max_hp', 0):
            print("** YOU AREN'T TIRED.")
            return
        room = self.get_room(castlemap, *playerpos)
        if room.monster == 'VENDOR':
            print('THE VENDOR KEEPS AN EYE ON THINGS WHILE YOU SLEEP.')
        else:
            print('YOU SETTLE DOWN IN A CORNER TO REST...')
        for _ in range(REST_TURNS):
            self.pass_turn(castlemap, playerpos, player)
        if not room.monster and random.random() < REST_WANDERER_CHANCE:
            name = self.pick_wanderer(playerpos[0])
            print(f'A NOISE WAKES YOU! A WANDERING {name} HAS FOUND YOU!')
            room.monster = name  # if you run, it stays here
            self.combat(player, name, room, test_arg=test_arg)
            if player['hp'] > 0 and room.monster:
                self.flee(castlemap, playerpos, player, None, test_arg=test_arg)
            return
        healed = min(player['max_hp'] - player['hp'], max(2, player['max_hp'] // 4))
        player['hp'] += healed
        print(f"YOU WAKE REFRESHED. (+{healed} HP, now {player['hp']}/{player['max_hp']})")

    def decrement_timed_effects(self, player):
        """Called on player movement to reduce remaining timed effects and revert when they expire."""
        names = {'str':'strength','int':'intelligence','dex':'dexterity'}
        for stat in list(player.get('timed_effects', {}).keys()):
            player['timed_effects'][stat] -= 1
            if player['timed_effects'][stat] <= 0:
                delta = player.get('temp_mods', {}).pop(stat, 0)
                # revert the stat change
                if delta:
                    player[stat] -= delta
                player['timed_effects'].pop(stat, None)
                print(f'Your {names.get(stat,stat)} returns to normal.')
                # If intelligence changed, adjust mana pool
                if stat == 'int':
                    try:
                        self.adjust_mana_for_int(player)
                    except Exception:
                        pass
        # Regenerate mana by 1 on each movement round
        try:
            player['mana'] = min(player.get('max_mana', player.get('int', 10)), player.get('mana', 0) + 1)
        except Exception:
            pass

    def drink_from_pool(self, player, room, test_arg=None):
        """Handle drinking from a magic pool: apply +/-1 to stats for 10 movement rounds."""
        # Prefer using the pool's assigned type if present
        if room and getattr(room, 'pool', False):
            stat, delta = room.pool
            msg_map = {
                ('str', 1): 'You drink from the pool and feel a surge of strength.',
                ('str', -1): 'You drink from the pool and suddenly feel weak.',
                ('int', 1): 'You drink from the pool and your thoughts sharpen.',
                ('int', -1): 'You drink from the pool and your mind goes foggy.',
                ('dex', 1): 'You drink from the pool and your body moves with uncanny ease.',
                ('dex', -1): 'You drink from the pool and your limbs feel sluggish.',
            }
            message = msg_map.get((stat, delta), 'You drink deeply; the water is ice-cold and strange.')
        else:
            options = [
                ('str', 1, 'You take a drink and feel stronger.'),
                ('str', -1, 'You take a drink and feel weaker.'),
                ('int', 1, 'You take a drink and feel smarter.'),
                ('int', -1, 'You take a drink and feel dumber.'),
                ('dex', 1, 'You take a drink and feel nimbler.'),
                ('dex', -1, 'You take a drink and feel clumsier.'),
            ]
            stat, delta, message = random.choice(options)
        print(message)
        # Map negative effects to curing treasures
        cure_map = {'str':'PALE PEARL', 'int':'GREEN GEM', 'dex':'RUBY RED'}
        # If pool is a stat change
        if stat in ('str','int','dex'):
            if delta < 0 and cure_map.get(stat) in player.get('Treasures', []):
                print(f'Your {cure_map[stat]} glows and protects you from the effect!')
                return
            # Revert any existing temporary mod on this stat before applying new
            existing = player.get('temp_mods', {}).get(stat, 0)
            if existing:
                player[stat] -= existing
            # Apply temporary modifier and set duration (10 movement rounds)
            if delta > 0:
                delta = raise_stat(player, stat, delta)
            else:
                player[stat] = player.get(stat, 0) + delta
            player.setdefault('temp_mods', {})[stat] = delta
            player.setdefault('timed_effects', {})[stat] = 10
            # If intelligence changed, adjust mana pool (temporary)
            if stat == 'int':
                try:
                    self.adjust_mana_for_int(player)
                except Exception:
                    pass
            return

        # If pool changes race
        if stat == 'race':
            newrace = delta
            oldrace = player.get('race','HUMAN')
            if newrace == oldrace:
                print('A cold ripple passes through you, but you remain the same.')
                return
            # As in the original (line 2940), only the race changes: stats,
            # HP and everything earned along the way are kept.
            player['race'] = newrace
            print('A terrible tide surges through your bones — you have become a ' + newrace + '!')
            try:
                self.adjust_mana_for_int(player)
            except Exception:
                pass
            return

        # If pool flips sex
        if stat == 'sex':
            old = player.get('sex', 'MALE')
            new = 'FEMALE' if old.upper().startswith('M') else 'MALE'
            player['sex'] = new
            print('A strange warmth spreads through you, and when you look down the world has shifted. You are now ' + new + '.')
            return

    def open_book(self, player, room, test_arg=None):
        options = [
            ('blind', 'FLASH! OH NO! YOU ARE NOW BLIND!'),
            ('poetry', "IT'S ANOTHER VOLUME OF ZOT'S POETRY! - YECH!!"),
            ('play', f"IT'S AN OLD COPY OF PLAY{player['race']}"),
            ('bookstuck', 'THE BOOK STICKS TO YOUR HANDS - YOU ARE NOW UNABLE TO DRAW YOUR WEAPON!'),
            ('dex', "IT'S A MANUAL OF DEXTERITY!"),
            ('str', "IT'S A MANUAL OF STRENGTH!")
        ]
        kind, message = random.choice(options)
        print(message)
        if kind == 'blind':
            if 'OPAL EYE' in player.get('Treasures', []):
                print('Your Opal Eye flares brilliantly and shields you from the blindness!')
            else:
                player['blind'] = True
        elif kind == 'bookstuck':
            if 'BLUE FLAME' in player.get('Treasures', []):
                print('The Blue Flame ignites and dissolves the book binding before it can take hold!')
            else:
                player['bookstuck'] = True
        elif kind == 'dex':
            if player.get('dex', 0) < 18:
                player['dex'] = 18
            print(f"Your dexterity is now {player['dex']} for the rest of your quest.")
        elif kind == 'str':
            old_str = player.get('str', 10)
            if old_str < 18:
                player['str'] = 18
            new_max = max_hp_for(player['str'])
            hp_diff = new_max - player.get('max_hp', new_max)
            player['max_hp'] = new_max
            player['hp'] = min(player.get('hp', new_max) + max(0, hp_diff), new_max)
            print(f"Your strength is now {player['str']} for the rest of your quest.")
        room.misc = ''

    def reveal_map(self, castlemap, reveal=True):
        """Set `.revealed` for every room in the castlemap to `reveal`.
        Use `reveal=True` to unhide all rooms, `reveal=False` to hide them.
        """
        for level in range(len(castlemap)):
            for x in range(8):
                for y in range(8):
                    try:
                        castlemap[level][x][y].revealed = bool(reveal)
                    except Exception:
                        # ignore malformed cells
                        pass
        if getattr(self, 'debug', False):
            print(f"DEBUG: reveal_map set to {reveal} for all rooms")

if __name__ == "__main__":
    # If run with --test-display, initialize and show a single level and room for testing
    if '--test-display' in sys.argv:
        try:
            debug = '--debug' in sys.argv
            if debug:
                print('DEBUG mode enabled')
            wc = WizardsCastle(debug=debug)
            # Parse optional seed argument: `--seed N` to make test reproducible
            seed = None
            if '--seed' in sys.argv:
                try:
                    si = sys.argv.index('--seed')
                    seed = int(sys.argv[si + 1])
                except Exception:
                    print('Invalid --seed value; falling back to default seed 0')
                    seed = 0

            # Use provided seed if given, otherwise default to 0 for --test-display
            if seed is not None:
                random.seed(seed)
                enable_color()
                print(f'Seeding RNG with {seed} for deterministic test')
            else:
                random.seed(0)
                print('Seeding RNG with 0 for deterministic test')

            castlemap = wc.build_castle()
            if '--all-levels' in sys.argv:
                # Show every floor fully revealed, to see what the generator made
                wc.reveal_map(castlemap, True)
                for level in range(LEVELS):
                    print()
                    wc.display(castlemap, playerpos=(level, *WizardsCastle.ENTRANCE[1:]) if level == 0
                               else (level, -1, -1))
                raise SystemExit

            # Entrance is level 0, row 0, col 4 in 0-based indexing
            playerpos = (0, 0, 4)
            print('\nDisplaying level with player (compact):')
            wc.display(castlemap, playerpos=playerpos, show_room=False, detail=False)

            print('\nDisplaying player room (detailed):')
            wc.display(castlemap, playerpos=playerpos, show_room=True, detail=True)
        except KeyboardInterrupt:
            print('\nInterrupted by user')
    else:
        debug = '--debug' in sys.argv
        if debug:
            print('DEBUG mode enabled')
        # Every game has a seed, shown at the start: `--seed N` builds the same castle again
        # (and, given the same answers, plays out exactly the same way)
        seed = None
        if '--seed' in sys.argv:
            try:
                seed = int(sys.argv[sys.argv.index('--seed') + 1])
            except (IndexError, ValueError):
                print('** --SEED NEEDS A NUMBER. PICKING ONE FOR YOU.')
        if seed is None:
            seed = random.SystemRandom().randrange(1, 1_000_000)
        random.seed(seed)
        enable_color()
        print(f'(GAME SEED: {seed})')
        game = WizardsCastle(debug=debug)
        game.seed = seed
        game.show_dice = '--dice' in sys.argv
        if game.show_dice:
            print('(DICE ROLLS WILL BE SHOWN IN FIGHTS. TYPE DICE TO HIDE THEM.)')
        game.play()