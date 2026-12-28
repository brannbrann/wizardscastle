"""Atmosphere messages and magic pools."""
import random
import types
import unittest
from unittest import mock

from helpers import GameTest, w


class AtmosphereTest(GameTest):
    def lines(self, blind=False, n=3000):
        out = []
        for _ in range(n):
            text = self.quiet(self.g.atmosphere, self.player(blind=blind), list(w.MONSTERS))
            out.append([l for l in text.splitlines() if l.strip()])
        return out

    def test_one_line_per_event_about_one_move_in_five(self):
        events = self.lines()
        self.assertTrue(all(len(e) <= 1 for e in events))
        fired = sum(1 for e in events if e)
        self.assertTrue(500 <= fired <= 700, fired)

    def test_never_both_see_and_hear(self):
        for e in self.lines():
            for line in e:
                self.assertFalse('SEE' in line and 'HEAR' in line, line)
                self.assertNotIn('SEE FAINT', line)
                self.assertNotIn('SEE A WUMPUS', line)

    def test_blind_player_sees_nothing(self):
        for e in self.lines(blind=True):
            for line in e:
                self.assertNotIn('SEE', line)

    def test_smell_uses_the_right_article(self):
        smells = [l for e in self.lines(n=6000) for l in e if 'SMELL' in l]
        self.assertTrue(smells)
        for line in smells:
            name = line.split(' ', 3)[3].rsplit(' FRYING', 1)[0]
            art = line.split()[2]
            self.assertEqual(art, 'AN' if name[0] in 'AEIOU' else 'A', line)


class PoolRaceTest(GameTest):
    def test_race_change_keeps_stats_and_hp(self):
        p = self.player(str=16, int=10, dex=12, hp=20, max_hp=22)
        room = types.SimpleNamespace(pool=('race', 'ELF'))
        out = self.quiet(self.g.drink_from_pool, p, room)
        self.assertIn('ELF', out)
        self.assertEqual(p['race'], 'ELF')
        self.assertEqual((p['str'], p['int'], p['dex'], p['hp'], p['max_hp']), (16, 10, 12, 20, 22))


class StartingHpTest(GameTest):
    def test_max_hp_is_strength_plus_four(self):
        self.assertEqual(w.max_hp_for(8), 12)    # a weak elf can take a few kobold hits
        self.assertEqual(w.max_hp_for(18), 22)


class BigMonsterOpeningTest(GameTest):
    def test_rest_wanderers_are_never_lair_beasts(self):
        for level in range(w.LEVELS):
            for _ in range(200):
                self.assertNotIn(self.g.pick_wanderer(level), w.HOARD_GUARDIANS)

    def test_no_fire_breath_on_the_opening_strike(self):
        breathed_later = 0
        for seed in range(300):
            random.seed(seed)
            out, p, _ = self.fight('DRAGON', ['R'] * 30, dex=1, hp=500, max_hp=500)
            opening = out.split('F)ight, R)un')[0]
            self.assertNotIn('BREATHES FIRE', opening)
            breathed_later += 'BREATHES FIRE' in out
        self.assertGreater(breathed_later, 0)   # but it still breathes later on

    def test_lair_signs_next_to_a_great_beast_only(self):
        m = self.blank_map()
        m[3][2][3].monster = 'DRAGON'
        m[3][4][4].monster = 'KOBOLD'
        self.assertIn('BREATHING', self.quiet(self.g.lair_signs, m, [3, 2, 4]))
        self.assertEqual(self.quiet(self.g.lair_signs, m, [3, 4, 5]).strip(), '')   # kobolds don't warn you
        self.assertEqual(self.quiet(self.g.lair_signs, m, [3, 3, 4]).strip(), '')   # diagonal doesn't count


class FireballBacklashTest(GameTest):
    def test_chance_falls_with_skill(self):
        self.assertEqual(w.fireball_backlash_chance(10), 0.25)
        self.assertEqual(w.fireball_backlash_chance(15), 0.25)
        self.assertAlmostEqual(w.fireball_backlash_chance(17), 0.15)
        self.assertEqual(w.fireball_backlash_chance(25), 0.05)

    def test_backlash_never_exceeds_half_the_base_dice(self):
        worst = 0
        for seed in range(400):
            random.seed(seed)
            out, p, _ = self.fight('DRAGON', ['S', 'F'], int=20, dex=1, mana=30, max_mana=30, hp=500, max_hp=500)
            for line in out.splitlines():
                if 'backlashes and hits you for' in line:
                    worst = max(worst, int(line.split('for ')[1].split()[0]))
        self.assertTrue(0 < worst <= 6, worst)


class FloorFlavourTest(GameTest):
    def test_every_floor_is_described(self):
        self.assertEqual(len(w.FLOORS), w.LEVELS)
        for f in w.FLOORS:
            self.assertTrue(f['name'] and f['intro'] and f['intro_blind'])
            self.assertTrue(any(not sight for _, sight in f['sounds']))   # something for the blind

    def test_about_half_the_atmosphere_comes_from_the_floor(self):
        own = {'YOU ' + text for text, _ in w.FLOORS[4]['sounds']}
        lines = [self.quiet(self.g.atmosphere, self.player(), list(w.MONSTERS), 4).strip() for _ in range(4000)]
        lines = [l for l in lines if l]
        floor = sum(l in own for l in lines)
        self.assertTrue(0.4 < floor / len(lines) < 0.6, (floor, len(lines)))

    def test_blind_player_gets_no_floor_lines_that_need_eyes(self):
        sighted = {'YOU ' + text for f in w.FLOORS for text, sight in f['sounds'] if sight}
        for level in range(w.LEVELS):
            for _ in range(300):
                out = self.quiet(self.g.atmosphere, self.player(blind=True), list(w.MONSTERS), level).strip()
                self.assertNotIn(out, sighted)

    def test_arrival_describes_a_floor_once_then_names_it(self):
        p = self.player()
        first = self.quiet(self.g.announce_floor, p, 4)
        self.assertIn('LEVEL 4: THE CRYPTS', first)
        self.assertIn(w.FLOORS[4]['intro'], first)
        self.assertEqual(self.quiet(self.g.announce_floor, p, 4).strip(), '')   # same floor: nothing
        self.quiet(self.g.announce_floor, p, 5)
        again = self.quiet(self.g.announce_floor, p, 4)
        self.assertIn('LEVEL 4: THE CRYPTS', again)
        self.assertNotIn(w.FLOORS[4]['intro'], again)

    def test_blind_arrival_uses_the_other_senses(self):
        out = self.quiet(self.g.announce_floor, self.player(blind=True), 2)
        self.assertIn(w.FLOORS[2]['intro_blind'], out)

    def test_map_header_names_the_floor(self):
        out = self.quiet(self.g.displaymap, self.blank_map(), [6, 3, 3], player=self.player())
        self.assertIn('Level 6: The Caverns', out)

    def test_taking_the_stairs_announces_the_new_floor(self):
        m = self.blank_map()
        m[0][2][2].stairdown = (1, 2, 2)
        m[1][2][2].stairup = (0, 2, 2)
        p, pos = self.player(), [0, 2, 2]
        p['floor'] = 0
        out = self.quiet(self.g.handle_command, 'D', m, pos, p, list(w.MONSTERS))
        self.assertIn("LEVEL 1: THE SERVANTS' WING", out)

    def test_no_atmosphere_on_the_move_that_changes_floor(self):
        own = [text for f in w.FLOORS for text, _ in f['sounds']]
        for seed in range(200):
            random.seed(seed)
            m = self.blank_map()
            m[0][2][2].stairdown = (1, 2, 2)
            m[1][2][2].stairup = (0, 2, 2)
            p, pos = self.player(), [0, 2, 2]
            p['floor'] = 0
            out = self.quiet(self.g.handle_command, 'D', m, pos, p, list(w.MONSTERS))
            before = out.split('LEVEL 1:')[0]
            self.assertFalse(any(text in before for text in own), before)


class InventoryTest(GameTest):
    def test_status_lists_potions_and_food(self):
        p = self.player(food=['TACO'])
        p['potions'] = {'strength': 1, 'intelligence': 0, 'dexterity': 2}
        out = self.quiet(self.g.displaystatus, p)
        self.assertIn('Potions: STRENGTH x1, DEXTERITY x2', out)
        self.assertIn('Food: TACO', out)

    def test_status_shows_the_runestaff_and_orb_once_held(self):
        p = self.player()
        out = self.quiet(self.g.displaystatus, p)
        self.assertNotIn('Runestaff', out)
        self.assertNotIn('Orb of Zot', out)
        p['RuneStaff'] = True
        p['OrbOfZot'] = True
        out = self.quiet(self.g.displaystatus, p)
        self.assertIn('Runestaff: OBTAINED', out)
        self.assertIn('Orb of Zot: OBTAINED', out)

    def test_strength_potion_raises_strength_and_max_hp(self):
        p = self.player(str=12, hp=10, max_hp=16)
        p['potions'] = {'strength': 1}
        self.feed(['POTION', 'strength'])
        self.quiet(self.g.use_consumable, p)
        self.assertEqual((p['str'], p['max_hp'], p['hp'], p['potions']['strength']), (13, 17, 11, 0))
        self.assertIn('STRENGTH = 13', self.quiet(self.g.displaystatus, p))


class StatCapTest(GameTest):
    def test_potions_stop_at_25(self):
        p = self.player(str=25, dex=24, hp=29, max_hp=29)
        p['potions'] = {'strength': 1, 'dexterity': 2}
        self.feed(['POTION', 'strength'])
        out = self.quiet(self.g.use_consumable, p)
        self.assertEqual((p['str'], p['max_hp'], p['potions']['strength']), (25, 29, 0))
        self.assertIn('already as strong', out)
        for _ in range(2):
            self.feed(['POTION', 'd'])
            self.quiet(self.g.use_consumable, p)
        self.assertEqual(p['dex'], 25)

    def test_pool_at_the_cap_changes_nothing_and_undoes_nothing(self):
        p = self.player(int=25)
        room = w.Room(misc='POOL', pool=('int', 1))
        self.quiet(self.g.drink_from_pool, p, room)
        self.assertEqual(p['int'], 25)
        for _ in range(10):
            self.quiet(self.g.decrement_timed_effects, p)
        self.assertEqual(p['int'], 25)

    def test_bonuses_keep_climbing_to_the_cap(self):
        self.assertEqual([w.ability_mod(s) for s in (18, 20, 25)], [4, 5, 7])


class ChestTrapTest(GameTest):
    def test_gas_springs_the_trap_once_and_the_loot_waits(self):
        castlemap = self.blank_map()
        room = castlemap[5][4][2]
        room.misc, room.gold, room.treasure = 'CHEST', 833, 'SILMARIL'
        p = self.player(hp=17, max_hp=17)
        pos = [5, 4, 2]
        with mock.patch.object(random, 'random', lambda: 0.2):   # the gas trap
            self.feed(['OPEN'])
            self.assertIn('GAS!', self.quiet(self.g.handle_chest, castlemap, pos, p, room))
        self.assertEqual((p['hp'], room.misc, room.treasure), (1, 'CHEST', 'SILMARIL'))
        with mock.patch.object(random, 'random', lambda: 0.0):   # would explode, if it could
            self.feed(['OPEN'])
            out = self.quiet(self.g.handle_chest, castlemap, [5, 4, 2], p, room)
        self.assertIn('already gone off', out)
        self.assertNotIn('KABOOM', out)
        self.assertIn('SILMARIL', p['Treasures'])
        self.assertEqual(room.misc, '')


class ColorTest(GameTest):
    def test_plain_text_unless_color_is_switched_on(self):
        self.assertEqual(w.paint('HIT', w.C_RED), 'HIT')
        self.assertFalse(w.enable_color())   # tests write to a buffer, not a terminal
        self.assertEqual(w.C_RESET, '')

    def test_no_color_is_respected(self):
        with mock.patch.dict(w.os.environ, {'NO_COLOR': '1'}), \
             mock.patch.object(w.sys.stdout, 'isatty', lambda: True, create=True):
            self.assertFalse(w.enable_color())

    def test_paint_wraps_in_ansi_codes_when_on(self):
        with mock.patch.multiple(w, **w.ANSI_CODES):
            self.assertEqual(w.paint('HIT', w.C_BOLD, w.C_RED), '\033[1m\033[31mHIT\033[0m')


class ArticleTest(GameTest):
    def test_an_before_a_vowel(self):
        self.assertEqual([w.a_or_an(m) for m in ('ORC', 'OGRE', 'KOBOLD', 'INTELLIGENCE')],
                         ['AN ORC', 'AN OGRE', 'A KOBOLD', 'AN INTELLIGENCE'])
        self.assertIn("YOU'RE FACING AN ORC!", self.fight('ORC', ['R'] * 5, hp=99, max_hp=99)[0])


class EndScreenTest(GameTest):
    def test_spoils_list_each_thing_once_and_show_the_seed(self):
        p = self.player(haslamp=True, food=['PIE'], flares=3)
        p['potions'] = {'strength': 2}
        self.g.seed = 1234
        out = self.quiet(self.g.print_spoils, p)
        self.assertEqual(out.count('Potions:'), 1)
        self.assertEqual(out.count('Food:'), 1)
        self.assertEqual(out.count('LAMP'), 1)
        self.assertIn('GAME SEED: 1234', out)


if __name__ == '__main__':
    unittest.main()
