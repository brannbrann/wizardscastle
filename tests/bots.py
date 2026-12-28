"""Bots that play Wizard's Castle: for finding crashes and measuring balance.

From the wizardscastle folder:
    python tests/bots.py                          # 50 games of each build with the smart bot
    python tests/bots.py --games 200 --build mage
    python tests/bots.py --bot random --games 100 # the random bot, for shaking out crashes
    python tests/bots.py --show 7 --build hobbit  # print the full transcript of one game

The bots play the real game through its prompts: they stand in for input() and answer each
question. The smart bot decides using only what a player could know: its own stats, its own
room, rooms marked on the map (or that it has walked through), and the game's printed messages.
"""
import argparse
import builtins
import collections
import contextlib
import heapq
import io
import os
import random
import re
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wizardscastle as w  # noqa: E402

MOVES = {'N': (-1, 0), 'S': (1, 0), 'W': (0, -1), 'E': (0, 1)}


class GameOver(Exception):
    """Raised to stop a game that has run too long."""


class Bot:
    max_inputs = 8000

    def __init__(self, game, rng, output, build='fighter'):
        self.g, self.rng, self.output = game, rng, output
        self.build_name = build
        self.inputs = 0
        self.deepest = 0
        self.unknown_prompts = collections.Counter()

    def __call__(self, prompt=''):
        self.inputs += 1
        if self.inputs > self.max_inputs:
            raise GameOver('timeout')
        pos = getattr(self.g, 'playerpos', None)
        if pos:
            self.deepest = max(self.deepest, pos[0])
        answer = self.answer(prompt)
        print(f'{prompt}{answer}')  # echo, so transcripts read like a real session
        return answer

    def answer(self, prompt):
        raise NotImplementedError


class RandomBot(Bot):
    """Answers every prompt with a random valid choice. Great at finding crashes and dead ends."""

    def answer(self, prompt):
        r = self.rng.choice
        setup = {'ENTER E, D, HU, or HO': ['E', 'D', 'HU', 'HO'], 'ENTER M or F': ['M', 'F'],
                 'WHICH ATTRIBUTE': ['S', 'I', 'D']}
        for key, options in setup.items():
            if key in prompt:
                return r(options)
        if 'OR DONE' in prompt:
            return r(['ARMOR', 'WEAPON', 'LAMP', 'FLARE', 'DONE', 'DONE', 'DONE'])
        if 'OR QUIT' in prompt:
            return r(['ARMOR', 'WEAPON', 'LAMP', 'FLARE', 'POTION', 'QUIT', 'QUIT', 'QUIT'])
        if 'WHICH ARMOR' in prompt:
            return r(['LEATHER', 'CHAINMAIL', 'PLATE'])
        if 'WHICH WEAPON' in prompt:
            return r(['DAGGER', 'MACE', 'SWORD'])
        if 'HOW MANY FLARES' in prompt:
            return r(['0', '3', '-5', 'x'])
        if 'ENTER YOUR COMMAND' in prompt:
            return r(['N', 'S', 'E', 'W', 'U', 'D', 'M', 'I', 'G', 'O', 'R', 'DR', 'F', 'L', 'x'])
        if 'F)ight' in prompt:
            return r(['F', 'F', 'F', 'R', 'U', 'S'])
        if 'Choose spell' in prompt:
            return r(['W', 'F', 'D'])
        if 'CHEST HERE' in prompt:
            return r(['OPEN', 'PICK', 'SMASH', 'LEAVE'])
        if 'POOL HERE' in prompt:
            return r(['DRINK', 'LEAVE'])
        if 'BOOK HERE' in prompt:
            return r(['OPEN', 'LEAVE'])
        if 'GNORE' in prompt:
            return r(['T', 'A', 'I', 'I'])
        if 'Y/N' in prompt:
            return r(['Y', 'N'])
        if 'COORDINATE' in prompt:
            return str(self.rng.randint(0, 7))
        if 'direction' in prompt:
            return r(['N', 'S', 'E', 'W'])
        if 'POTION or FOOD' in prompt:
            return r(['POTION', 'FOOD'])
        return ''


# What each smart-bot character does at creation and how bold it is in a fight
BUILDS = {
    'fighter': dict(race='HU', points='SSSSSS', style='melee', melee_tier=5, potion='strength',
                    gate=['ARMOR', 'PLATE', 'WEAPON', 'SWORD', 'DONE']),
    'dwarf':   dict(race='D', points='SSSSSS', style='melee', melee_tier=5, potion='strength',
                    gate=['ARMOR', 'PLATE', 'WEAPON', 'SWORD', 'DONE']),
    'hobbit':  dict(race='HO', points='DDDDDD', style='melee', melee_tier=4, potion='dexterity', keep_dagger=True,
                    gate=['ARMOR', 'CHAINMAIL', 'WEAPON', 'DAGGER', 'LAMP', 'FLARE', '10', 'DONE']),
    'mage':    dict(race='E', points='IIIIII', style='magic', melee_tier=2, potion='intelligence', keep_dagger=True,
                    gate=['ARMOR', 'LEATHER', 'WEAPON', 'DAGGER', 'LAMP', 'FLARE', '20', 'DONE']),
}
NO_BENEFIT = {'NORN STONE', 'PALANTIR', 'SILMARIL'}


class SmartBot(Bot):
    """Explores carefully, picks its fights, eats and rests, shops, and goes after the Runestaff and Orb.

    Strategy:
      - Light (lamp, or a flare) before stepping into the unknown, and route around known monsters,
        warps and sinkholes.
      - Explore everything reachable; then hunt the monsters it skipped (one has the Runestaff).
      - Fight what its build can handle, cast spells if it's a mage, run from the rest.
      - Eat or rest below 70% HP; drink potions as soon as it gets them (a permanent +1).
      - Sell treasures with no benefit; buy armor, a lamp, flares and potions from vendors.
      - With the Runestaff: teleport into rooms that look like warps until one is the Orb
        (or straight to it, if a crystal orb has shown where it is). Then walk out.
    """

    def __init__(self, game, rng, output, build='fighter'):
        super().__init__(game, rng, output, build)
        self.b = BUILDS[build]
        self.queue = collections.deque(self.b['gate'])
        self.points = collections.deque(self.b['points'])
        self.visited = set()         # rooms we've stood in (we remember them even if blind or cursed)
        self.seen = set()            # rooms we've ever seen on the map (forgetfulness can't wipe our memory)
        self.fled = collections.Counter()  # monster rooms we ran from, and how often
        self.tried_warps = set()     # warp-looking rooms we've teleported into
        self.orb_at = None           # where a crystal orb showed us the Orb of Zot
        self.gazed = set()
        self.chest_tries = collections.Counter()
        self.vendor_planned = False
        self.read_upto = 0

    # ---- what the bot can see ----
    @property
    def p(self):
        return self.g.player

    def room_at(self, L, x, y):
        return self.g.castlemap[L][x][y]

    def known(self, node):
        return node in self.visited or node in self.seen or self.room_at(*node).revealed

    def remember(self):
        # Every floor: a sinkhole or warp reveals its room just as it moves you to another one
        self.seen.update(n for n in self.all_nodes() if self.room_at(*n).revealed)

    def looks_like_warp(self, room):
        return room.misc == 'WARP' or room.OrbOfZot

    def new_output(self):
        text = self.output.getvalue()[self.read_upto:]
        self.read_upto = len(self.output.getvalue())
        return text

    def read_messages(self):
        text = self.new_output()
        # A crystal orb vision of the Orb of Zot says where it is
        m = re.search(r'\*\*\*THE ORB OF ZOT\*\*\*\s*It reveals level (\d) room \((\d),(\d)\)', text)
        if m:
            self.orb_at = tuple(int(v) for v in m.groups())

    # ---- answering prompts ----
    def answer(self, prompt):
        self.read_messages()
        p = prompt
        if 'ENTER E, D, HU, or HO' in p:
            return self.b['race']
        if 'ENTER M or F' in p:
            return 'M'
        if 'WHICH ATTRIBUTE' in p:
            return self.points.popleft() if self.points else 'S'
        if 'ENTER YOUR COMMAND' in p:
            self.queue.clear()
            self.visited.add(tuple(self.g.playerpos))
            self.remember()
            return self.command()
        if 'F)ight' in p:
            self.queue.clear()
            return self.combat()
        if 'DO YOU WANT TO SELL THE' in p:
            treasure = re.search(r'SELL THE ([A-Z ]+) FOR', p).group(1)
            return 'Y' if treasure in NO_BENEFIT else 'N'
        if 'GNORE' in p:
            self.vendor_planned = False
            return 'T'
        if 'OR QUIT' in p and not self.vendor_planned:
            self.vendor_planned = True
            self.queue = collections.deque(self.shopping_list())
        if 'CHEST HERE' in p:
            return self.chest()
        if 'POOL HERE' in p:
            return 'LEAVE'
        if 'BOOK HERE' in p:
            safe = {'OPAL EYE', 'BLUE FLAME'} <= set(self.p['Treasures'])
            return 'OPEN' if safe else 'LEAVE'
        if 'PICK UP' in p:
            return 'Y'
        if 'PRESS ENTER' in p:
            return ''
        if self.queue:
            return self.queue.popleft()
        if 'OR QUIT' in p:
            return 'QUIT'
        if 'OR DONE' in p:
            return 'DONE'
        self.unknown_prompts[p.strip()[:40]] += 1
        return ''

    # ---- the main decision ----
    def command(self):
        p, pos = self.p, tuple(self.g.playerpos)
        room = self.room_at(*pos)
        hp_frac = p['hp'] / max(1, p['max_hp'])
        can_drink = room.misc != 'POOL'  # DR in a pool room drinks the pool

        # Potions are a permanent +1 when drunk outside a fight
        potions = [k for k, v in p['potions'].items() if v > 0]
        if potions and can_drink:
            self.queue.extend(['POTION', potions[0]])
            return 'DR'
        # Patch up before going on
        if hp_frac < 0.7:
            if p['food'] and can_drink:
                self.queue.append('FOOD')
                return 'DR'
            if not room.monster or room.monster == 'VENDOR':
                return 'R'
        # Look into a crystal orb, in case it shows the Orb of Zot
        if room.misc == 'CRYSTAL ORB' and pos not in self.gazed and not p['OrbOfZot']:
            self.gazed.add(pos)
            return 'G'

        # Got both? Walk home (or teleport if there's no known way)
        if p['OrbOfZot'] and p['RuneStaff']:
            step = self.route(lambda n: n == w.WizardsCastle.ENTRANCE)
            if step:
                return step
            return self.teleport_to(w.WizardsCastle.ENTRANCE)
        # Got the Runestaff: teleport into the Orb's room (if seen) or a warp-looking room
        if p['RuneStaff']:
            target = self.orb_at if self.orb_at and self.orb_at not in self.tried_warps else None
            if target is None:
                warps = [n for n in self.all_nodes() if self.known(n)
                         and self.looks_like_warp(self.room_at(*n)) and n not in self.tried_warps]
                # Every teleport risks a mishap, so while there's a guess to make, first walk to
                # any crystal orb we know of: a gaze may show exactly where the Orb is
                if len(warps) > 1:
                    step = self.route(self.ungazed_crystal_orb)
                    if step:
                        return step
                target = min(warps, key=lambda n: abs(n[0] - pos[0])) if warps else None
            if target:
                self.tried_warps.add(target)
                return self.teleport_to(target)

        # Explore; then hunt the monsters we skipped; then give up
        step = self.route(lambda n: not self.known(n), peek=True)
        if step:
            return step
        if not p['RuneStaff'] and hp_frac >= 0.95:
            step = self.route(self.huntable)
            if step:
                return step
        if hp_frac < 1 and (not room.monster or room.monster == 'VENDOR'):
            return 'R'
        return 'Q'

    def ungazed_crystal_orb(self, node):
        return (self.known(node) and self.room_at(*node).misc == 'CRYSTAL ORB'
                and node not in self.gazed and node != tuple(self.g.playerpos))

    def huntable(self, node):
        room = self.room_at(*node)
        # Our own memory counts: the forgetfulness curse can hide a room we already saw
        return ((room.revealed or node in self.seen or node in self.visited)
                and room.monster and room.monster != 'VENDOR'
                and room.monster not in w.HOARD_GUARDIANS   # they never hold the Runestaff
                and self.fled[node] < 3 and node != tuple(self.g.playerpos))

    def teleport_to(self, node):
        L, x, y = node
        self.queue.extend([str(x), str(y), str(L)])
        return 'T'

    def all_nodes(self):
        return [(L, x, y) for L in range(w.LEVELS) for x in range(w.SIZE) for y in range(w.SIZE)]

    def cost_to_enter(self, node, is_goal):
        if is_goal or not (self.room_at(*node).revealed or node in self.seen):
            return 2
        room = self.room_at(*node)
        if room.monster == 'VENDOR':
            return 30 if self.p.get('vendors_angry') else 1
        if room.monster in w.HOARD_GUARDIANS or self.fled[node] >= 2:
            return 1000   # a lair beast, or one we keep running from: only if there's truly no other way
        if room.monster:
            return 40
        if self.looks_like_warp(room) or room.sinkhole:
            return 300
        return 1

    def route(self, is_goal, peek=False):
        """Cheapest path (Dijkstra) over known rooms and stairs to the nearest goal room.
        Returns the first command to take, or None if no goal is reachable.
        With peek=True, it lights an unknown room before stepping into it."""
        start = tuple(self.g.playerpos)
        dist, first = {start: 0}, {start: None}
        heap = [(0, start)]
        while heap:
            d, node = heapq.heappop(heap)
            if d > dist[node]:
                continue
            if node != start and is_goal(node):
                return self.take_step(first[node], peek)
            if node != start and not self.known(node):
                continue  # can't see past an unknown room
            if node != start and self.fled[node] >= 3:
                continue  # we've run from this one three times: stop trying to get past it
            if node != start and (self.room_at(*node).sinkhole or self.looks_like_warp(self.room_at(*node))):
                continue  # a sinkhole or warp moves you on: you can never walk through one
            L, x, y = node
            room = self.room_at(*node)
            steps = [(cmd, (L, x + dx, y + dy)) for cmd, (dx, dy) in MOVES.items()
                     if 0 <= x + dx < w.SIZE and 0 <= y + dy < w.SIZE]
            if room.revealed or node in self.seen or node in self.visited:
                if room.stairdown:
                    steps.append(('D', room.stairdown))
                if room.stairup:
                    steps.append(('U', room.stairup))
            for cmd, nxt in steps:
                nd = d + self.cost_to_enter(nxt, is_goal(nxt))
                if nd < dist.get(nxt, 1e18):
                    dist[nxt] = nd
                    first[nxt] = first[node] or (cmd, nxt)
                    heapq.heappush(heap, (nd, nxt))
        return None

    def take_step(self, step, peek):
        cmd, node = step
        if peek and cmd in MOVES and not self.known(node):
            if self.p.get('haslamp'):
                self.queue.append(cmd)
                return 'L'
            if self.p.get('flares', 0) > 0:
                return 'F'
        return cmd

    # ---- fights ----
    def combat(self):
        p, pos = self.p, tuple(self.g.playerpos)
        name = self.room_at(*pos).monster
        mt = w.MONSTERS.get(name, w.DEFAULT_MONSTER)
        hp_frac = p['hp'] / max(1, p['max_hp'])
        if hp_frac < 0.3:
            if p['food']:
                self.queue.append('FOOD')
                return 'U'
            self.fled[pos] += 1
            return 'R'
        if self.b['style'] == 'magic':
            if mt.tier >= 3 and p['mana'] >= 15 and p['int'] >= 17:
                self.queue.append('D')
                return 'S'
            # A Fireball's backlash is half its base 2d6 (6 at most): only cast it if you'd survive that
            if mt.tier >= 2 and p['mana'] >= 3 and p['hp'] > 6:
                self.queue.append('F')
                return 'S'
        if mt.tier <= self.b['melee_tier'] or name == 'VENDOR':
            return 'F'
        self.fled[pos] += 1
        return 'R'

    def chest(self):
        pos = tuple(self.g.playerpos)
        room = self.room_at(*pos)
        self.chest_tries[pos] += 1
        if self.chest_tries[pos] > 3 or self.p['hp'] / max(1, self.p['max_hp']) < 0.5:
            return 'LEAVE'
        if room.locked:
            return 'PICK' if self.p['dex'] >= 14 else 'SMASH'
        return 'OPEN'

    def shopping_list(self):
        p, gold, buy = self.p, self.p['gold'], []
        prices = w.VENDOR_PRICES
        full = w.ARMOR_REDUCTION.get(p['armor'], 0) * w.ARMOR_DURABILITY
        if p['armor'] == 'NO ARMOR' or p.get('armorhealth', 0) < full / 2:
            for armor in ('PLATE', 'CHAINMAIL', 'LEATHER'):
                if gold >= prices['ARMOR'][armor] + 50:
                    buy += ['ARMOR', armor]
                    gold -= prices['ARMOR'][armor]
                    break
        if not self.b.get('keep_dagger') and p['weapon'] != 'SWORD' and gold >= prices['WEAPON']['SWORD'] + 50:
            buy += ['WEAPON', 'SWORD']
            gold -= prices['WEAPON']['SWORD']
        if not p['haslamp'] and gold >= prices['LAMP']:
            buy += ['LAMP']
            gold -= prices['LAMP']
        room = self.room_at(*self.g.playerpos)
        stock = dict(room.stock or {})
        for potion in (self.b['potion'], 'strength', 'dexterity', 'intelligence'):
            while stock.get(potion, 0) > 0 and gold >= prices['POTION'] + 100:
                buy += ['POTION', potion]
                stock[potion] -= 1
                gold -= prices['POTION']
        if p['flares'] < 5 and gold >= 10 * prices['FLARE'] + 50:
            buy += ['FLARE', '10']
        return buy + ['QUIT']


def play_game(bot_class, build='fighter', seed=0):
    """Play one game. Returns a dict describing how it went (and the full transcript)."""
    random.seed(seed)
    game = w.WizardsCastle()
    out = io.StringIO()
    bot = bot_class(game, random.Random(seed + 100_000), out, build)
    real_input = builtins.input
    builtins.input = bot
    outcome, error = None, None
    try:
        with contextlib.redirect_stdout(out):
            game.play()
    except GameOver:
        outcome = 'timeout'
    except Exception:
        outcome, error = 'crash', traceback.format_exc()
    finally:
        builtins.input = real_input
    text = out.getvalue()
    if outcome is None:
        if 'YOU WIN!' in text:
            outcome = 'won'
        elif 'WHEN YOU LEFT THE CASTLE' in text:
            outcome = 'gave up'
        else:
            outcome = 'died'
    p = getattr(game, 'player', {}) or {}
    return {
        'seed': seed, 'build': build, 'outcome': outcome, 'error': error,
        'cause': death_cause(text) if outcome == 'died' else '',
        'deepest': bot.deepest, 'inputs': bot.inputs,
        'turns': text.count('ENTER YOUR COMMAND'),
        'runestaff': bool(p.get('RuneStaff')) or 'FOUND THE RUNESTAFF' in text,
        'orb': bool(p.get('OrbOfZot')),
        'gold': p.get('gold', 0), 'unknown_prompts': getattr(bot, 'unknown_prompts', {}),
        'transcript': text,
    }


def death_cause(text):
    """Work out what killed the player from the end of the transcript."""
    markers = {
        'own Deathspell': 'MISFIRES AND CONSUMES YOU', 'own Fireball': 'Fireball backlashes',
        'teleport mishap': 'PLANAR FORCES', 'teleported into a sinkhole': 'MATERIALIZE DIRECTLY OVER A SINKHOLE',
        "teleported into Zot's TV": 'TRAPPED INSIDE A TELEVISION', 'chest explosion': 'killed by the explosion',
    }
    best, where = 'unknown', -1
    for cause, marker in markers.items():
        i = text.rfind(marker)
        if i > where:
            best, where = cause, i
    for m in re.finditer(r"YOU'RE FACING AN? (\w+)", text):
        if m.start() > where:
            best, where = m.group(1), m.start()
    return best


def report(results):
    n = len(results)
    outcomes = collections.Counter(r['outcome'] for r in results)
    print(f"  games: {n}   " + '   '.join(f'{k}: {v} ({v / n:.0%})' for k, v in outcomes.most_common()))
    staff = sum(r['runestaff'] for r in results)
    orb = sum(r['orb'] for r in results)
    print(f"  found the Runestaff: {staff / n:.0%}   claimed the Orb: {orb / n:.0%}   "
          f"avg deepest floor: {sum(r['deepest'] for r in results) / n:.1f}   "
          f"avg turns: {sum(r['turns'] for r in results) / n:.0f}")
    causes = collections.Counter(r['cause'] for r in results if r['outcome'] == 'died')
    if causes:
        print('  killed by: ' + ', '.join(f'{k} {v}' for k, v in causes.most_common()))
    crashes = [r for r in results if r['outcome'] == 'crash']
    for r in crashes[:3]:
        print(f"  CRASH (seed {r['seed']}):\n" + r['error'])
    unknown = collections.Counter()
    for r in results:
        unknown.update(r['unknown_prompts'])
    if unknown:
        print('  prompts the bot did not understand: ' + ', '.join(f'{k!r} x{v}' for k, v in unknown.most_common(5)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--bot', choices=['smart', 'random'], default='smart')
    ap.add_argument('--build', choices=list(BUILDS) + ['all'], default='all')
    ap.add_argument('--games', type=int, default=50)
    ap.add_argument('--seed', type=int, default=0, help='first seed; games use seed, seed+1, ...')
    ap.add_argument('--show', type=int, metavar='SEED', help='print the transcript of the game with this seed')
    args = ap.parse_args()
    bot_class = SmartBot if args.bot == 'smart' else RandomBot
    builds = list(BUILDS) if args.build == 'all' else [args.build]
    if args.show is not None:
        r = play_game(bot_class, builds[0], args.show)
        print(r['transcript'])
        print(f"--- {r['outcome']} {r['cause']}")
        return
    for build in builds:
        print(f'{args.bot} bot, {build}:')
        report([play_game(bot_class, build, s) for s in range(args.seed, args.seed + args.games)])


if __name__ == '__main__':
    main()
