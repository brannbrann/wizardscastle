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


if __name__ == '__main__':
    unittest.main()
