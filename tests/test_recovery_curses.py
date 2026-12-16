"""HP recovery, resting, and the three curses."""
import unittest

from helpers import GameTest, w


class RecoveryTest(GameTest):
    def turns(self, n, castlemap, pos, p):
        for _ in range(n):
            self.quiet(self.g.pass_turn, castlemap, pos, p)

    def test_mana_regenerates_without_any_pool_effect(self):
        p = self.player(mana=0, max_mana=12)
        self.turns(1, self.blank_map(), [0, 0, 4], p)
        self.assertEqual(p['mana'], 1)

    def test_hp_regenerates_one_per_five_moves_and_half_that_when_lethargic(self):
        p = self.player(hp=10, max_hp=50)
        self.turns(20, self.blank_map(), [0, 0, 4], p)
        self.assertEqual(p['hp'], 14)
        p = self.player(hp=10, max_hp=50, curses=['LETHARGY'])
        self.turns(20, self.blank_map(), [0, 0, 4], p)
        self.assertEqual(p['hp'], 12)

    def test_no_rest_at_full_hp(self):
        self.assertIn("AREN'T TIRED", self.quiet(self.g.rest, self.blank_map(), [0, 0, 4], self.player()))

    def test_rest_heals_or_draws_a_wanderer(self):
        healed = wanderers = 0
        for _ in range(300):
            p = self.player(hp=10, max_hp=40)
            self.feed(['F'] * 80)
            out = self.quiet(self.g.rest, self.blank_map(), [1, 4, 4], p)
            if 'WAKE REFRESHED' in out:
                healed += 1
                self.assertEqual(p['hp'], 10 + 40 // 4 + 1)  # a quarter of max, plus 5 moves of natural recovery
            if 'WANDERING' in out:
                wanderers += 1
        self.assertGreater(healed, 0)
        self.assertTrue(25 <= wanderers <= 80, wanderers)  # about 1 in 6

    def test_resting_by_a_vendor_is_safe(self):
        m = self.blank_map()
        m[0][0][5].monster = 'VENDOR'
        for _ in range(60):
            out = self.quiet(self.g.rest, m, [0, 0, 5], self.player(hp=10, max_hp=40))
            self.assertIn('KEEPS AN EYE', out)
            self.assertNotIn('WANDERING', out)


class CurseTest(GameTest):
    def turns(self, n, castlemap, pos, p):
        for _ in range(n):
            self.quiet(self.g.pass_turn, castlemap, pos, p)

    def test_a_curse_latches_on_once(self):
        m, pos, p = self.blank_map(), [0, 0, 4], self.player(gold=500)
        m[0][0][5].curse = 'LEECH'
        out = self.move('E', m, pos, p) + self.move('W', m, pos, p) + self.move('E', m, pos, p)
        self.assertEqual(p['curses'], ['LEECH'])
        self.assertEqual(out.count('CURSED BY THE LEECH'), 1)

    def test_leech_and_what_holds_it_off(self):
        m, pos, p = self.blank_map(), [0, 0, 4], self.player(gold=500, curses=['LEECH'])
        self.turns(10, m, pos, p)
        self.assertTrue(450 <= p['gold'] <= 490)
        before = p['gold']
        p['Treasures'].append('PALE PEARL')
        self.turns(10, m, pos, p)
        p['Treasures'].remove('PALE PEARL')
        p['RuneStaff'] = True
        self.turns(10, m, pos, p)
        self.assertEqual(p['gold'], before)
        self.assertIn('CURSE: LEECH (held at bay by the power you carry)', self.quiet(self.g.displaystatus, p))

    def test_ward_glows_when_you_walk_in(self):
        m, pos, p = self.blank_map(), [0, 0, 4], self.player(Treasures=['GREEN GEM'])
        m[0][0][5].curse = 'FORGETFULNESS'
        self.assertIn('YOUR GREEN GEM GLOWS', self.move('E', m, pos, p))

    def test_forgetfulness_fades_this_floor_only(self):
        m, p = self.blank_map(), self.player(curses=['FORGETFULNESS'])
        self.g.reveal_map(m, True)
        self.turns(10, m, [2, 3, 3], p)
        hidden = sum(not m[2][x][y].revealed for x in range(8) for y in range(8))
        self.assertTrue(5 <= hidden <= 10, hidden)
        self.assertTrue(m[2][3][3].revealed)
        self.assertTrue(all(m[1][x][y].revealed for x in range(8) for y in range(8)))

    def test_lethargy_lets_monsters_strike_first(self):
        def rate(curses):
            return sum('strikes first' in self.fight('KOBOLD', [], dex=12, curses=curses)[0]
                       for _ in range(400)) / 400
        self.assertGreater(rate(['LETHARGY']), rate([]) + 0.12)


if __name__ == '__main__':
    unittest.main()
