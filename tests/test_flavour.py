"""Atmosphere messages and magic pools."""
import random
import types
import unittest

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


if __name__ == '__main__':
    unittest.main()
