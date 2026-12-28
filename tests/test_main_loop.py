"""Moving around, entering rooms, and picking things up."""
import random
import unittest
from unittest import mock

from helpers import GameTest, w


class MainLoopTest(GameTest):
    def test_gaze_without_orb_on_first_turn(self):
        out = self.move('G', self.blank_map(), [0, 0, 4], self.player())
        self.assertIn("HARD TO GAZE", out)

    def test_commands_are_case_insensitive(self):
        self.feed(['n'])
        self.assertEqual(self.g.test_input('? ', self.g.MAIN_CMDS), 'N')

    def test_walking_into_a_monster_fights_it_then_takes_the_runestaff(self):
        m, pos, p = self.blank_map(), [0, 0, 4], self.player()
        m[0][1][4].monster = 'KOBOLD'
        m[0][1][4].RuneStaff = True
        self.feed(['F'] * 30)
        self.move('S', m, pos, p)
        self.assertEqual(m[0][1][4].monster, '')
        self.assertTrue(p['RuneStaff'])
        self.assertEqual(pos, [0, 1, 4])

    def test_guarded_chest_waits_until_the_guard_is_dead(self):
        m, pos, p = self.blank_map(), [0, 0, 4], self.player()
        r = m[0][0][5]
        r.monster, r.misc, r.gold, r.treasure = 'ORC', 'CHEST', 500, 'SILMARIL'
        self.feed(['F'] * 30 + ['LEAVE'])
        out = self.move('E', m, pos, p)
        self.assertLess(out.index('FACING AN ORC'), out.index('CHEST HERE'))
        self.assertEqual((r.misc, r.gold), ('CHEST', 500))  # left the chest alone: no double gold
        self.assertNotIn('SILMARIL', p['Treasures'])

    def test_loose_items_are_picked_up(self):
        m, pos, p = self.blank_map(), [0, 0, 4], self.player()
        m[0][0][3].treasure, m[0][0][3].gold = 'OPAL EYE', 42
        m[0][0][2].misc = 'FLARES'
        m[0][0][1].misc = 'LAMP'
        for _ in range(3):
            self.move('W', m, pos, p)
        self.assertIn('OPAL EYE', p['Treasures'])
        self.assertEqual(p['gold'], 42)
        self.assertGreater(p['flares'], 0)
        self.assertTrue(p['haslamp'])

    def test_sinkhole_drops_you_and_warp_moves_you(self):
        m, pos, p = self.blank_map(), [1, 3, 3], self.player()
        m[1][3][4].sinkhole = (2, 3, 4)
        self.move('E', m, pos, p)
        self.assertEqual(pos, [2, 3, 4])
        m[2][3][5].misc = 'WARP'
        self.move('E', m, pos, p)
        self.assertNotEqual(pos, [2, 3, 5])

    def test_orb_room_warps_walkers_but_rewards_teleporters(self):
        m, pos, p = self.blank_map(), [0, 0, 4], self.player(RuneStaff=True)
        m[0][0][5].OrbOfZot = True
        self.move('E', m, pos, p)
        self.assertNotEqual(pos, [0, 0, 5])
        self.assertFalse(p['OrbOfZot'])
        self.feed(['0', '5', '0'])
        with mock.patch.object(random, 'random', lambda: 0.5):  # no teleport mishap
            self.move('T', m, pos, p)
        self.assertTrue(p['OrbOfZot'])
        self.assertEqual(pos, [0, 0, 5])

    def test_running_away_takes_you_back(self):
        m, pos, p = self.blank_map(), [0, 0, 4], self.player(dex=40)
        m[0][1][4].monster = 'DRAGON'
        self.feed(['R'])
        self.move('S', m, pos, p)
        self.assertEqual(pos, [0, 0, 4])
        self.assertEqual(m[0][1][4].monster, 'DRAGON')

    def test_walls_block(self):
        pos = [0, 0, 4]
        out = self.move('N', self.blank_map(), pos, self.player())
        self.assertEqual(pos, [0, 0, 4])
        self.assertIn("THERE'S A WALL", out)

    def test_teleport_death_chance(self):
        self.assertEqual(w.TELEPORT_DEATH_CHANCE, 0.05)


class LightTest(GameTest):
    def test_flare_lights_the_eight_rooms_around_you(self):
        m, p = self.blank_map(), self.player(flares=1)
        self.quiet(self.g.use_light_source, m, [2, 4, 4], p, consume_flare=True)
        lit = {(x, y) for x in range(8) for y in range(8) if m[2][x][y].revealed}
        self.assertEqual(lit, {(x, y) for x in (3, 4, 5) for y in (3, 4, 5)})
        self.assertEqual(p['flares'], 0)

    def test_lamp_lights_one_room_and_marks_it(self):
        m, p = self.blank_map(), self.player(haslamp=True)
        m[2][4][5].monster = 'OGRE'
        self.feed(['E'])
        out = self.quiet(self.g.use_light_source, m, [2, 4, 4], p)
        self.assertTrue(m[2][4][5].revealed)
        self.assertIn('OGRE', out)


if __name__ == '__main__':
    unittest.main()
