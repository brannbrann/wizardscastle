"""Castle generation: checks the rules hold across many randomly generated castles."""
import contextlib
import io
import random
import unittest

from helpers import GameTest, w

CASTLES = 200


class MapGenerationTest(GameTest):
    @classmethod
    def setUpClass(cls):
        """Build the castles once and share them between the tests, keeping what each printed."""
        cls.castles, cls.outputs = [], []
        g = w.WizardsCastle()
        for seed in range(CASTLES):
            random.seed(seed)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                cls.castles.append(g.build_castle())
            cls.outputs.append(buf.getvalue())

    def rooms(self, m, level=None):
        return [(L, x, y, m[L][x][y]) for L in range(w.LEVELS) if level in (None, L)
                for x in range(w.SIZE) for y in range(w.SIZE)]

    def test_no_secrets_printed(self):
        for out in self.outputs:
            self.assertEqual(out.strip(), "ZOT'S CREATING THE CASTLE...")

    def test_one_of_each_unique_thing(self):
        for m in self.castles:
            rooms = [r for *_, r in self.rooms(m)]
            self.assertEqual(sorted(r.treasure for r in rooms if r.treasure), sorted(w.TREASURES))
            self.assertEqual(sorted(r.food for r in rooms if r.food), sorted(w.FOOD))
            self.assertEqual(sorted(r.curse for r in rooms if r.curse), sorted(w.CURSE_WARDS))
            self.assertEqual(sum(r.OrbOfZot for r in rooms), 1)
            staff = [r for r in rooms if r.RuneStaff]
            self.assertEqual(len(staff), 1)
            self.assertTrue(staff[0].monster and staff[0].monster != 'VENDOR')
            self.assertEqual(sum(r.misc == 'LAMP' for r in rooms), 1)
            self.assertEqual(sum(r.misc == 'SOAP' for r in rooms), 1)

    def test_runestaff_guardian_is_tough_but_beatable(self):
        for m in self.castles:
            (L, _, _, room), = [t for t in self.rooms(m) if t[-1].RuneStaff]
            mt = w.MONSTERS[room.monster]
            self.assertNotIn(room.monster, w.HOARD_GUARDIANS)
            self.assertTrue(3 <= mt.tier <= max(3, min(5, L + 2)), (L, room.monster))

    def test_entrance_is_otherwise_empty(self):
        for m in self.castles:
            e = m[0][0][4]
            self.assertTrue(e.exit)
            self.assertFalse(any([e.monster, e.misc, e.gold, e.stairdown, e.stairup, e.sinkhole,
                                  e.treasure, e.food, e.curse, e.OrbOfZot, e.RuneStaff]))

    def test_stairs(self):
        for m in self.castles:
            for L in range(w.LEVELS):
                downs = [(x, y, r) for _, x, y, r in self.rooms(m, L) if r.stairdown]
                self.assertEqual(len(downs), w.STAIRS_PER_LEVEL if L < w.LEVELS - 1 else 0)
                for x, y, r in downs:
                    self.assertEqual(r.stairdown, (L + 1, x, y))
                    self.assertEqual(m[L + 1][x][y].stairup, (L, x, y))
                self.assertFalse(any(r.stairup and r.stairdown for *_, r in self.rooms(m, L)))

    def test_sinkholes_drop_straight_down_and_not_from_the_bottom(self):
        for m in self.castles:
            for L, x, y, r in self.rooms(m):
                if r.sinkhole:
                    self.assertLess(L, w.LEVELS - 1)
                    self.assertEqual(r.sinkhole, (L + 1, x, y))

    def test_monsters_suit_their_floor(self):
        shallowest = {}
        for m in self.castles:
            for L in range(w.LEVELS):
                for _, x, y, r in self.rooms(m, L):
                    if not r.monster or r.monster == 'VENDOR':
                        continue
                    shallowest[r.monster] = min(shallowest.get(r.monster, 99), L)
                    is_hoard = r.monster in w.HOARD_GUARDIANS and r.misc == 'CHEST' and r.treasure
                    if not is_hoard and not r.RuneStaff:   # the Runestaff keeper has its own rule
                        tier = w.MONSTERS[r.monster].tier
                        self.assertTrue(L - w.MONSTER_TIER_BELOW <= tier <= L + w.MONSTER_TIER_ABOVE,
                                        f'{r.monster} on floor {L}')
        self.assertGreaterEqual(shallowest['DRAGON'], 6)
        self.assertGreaterEqual(shallowest['BALROG'], 5)

    def test_item_counts_per_floor(self):
        for m in self.castles:
            for L in range(w.LEVELS):
                rooms = [r for *_, r in self.rooms(m, L)]
                for item in ('POOL', 'FLARES', 'BOOK', 'WARP', 'CRYSTAL ORB'):
                    lo, hi = w.LEVEL_CONTENTS[item]
                    self.assertTrue(lo <= sum(r.misc == item for r in rooms) <= hi, (item, L))
                self.assertTrue(all(r.pool for r in rooms if r.misc == 'POOL'))

    def test_gazing_moves_only_that_orb(self):
        m, pos = self.blank_map(), [0, 0, 5]
        m[0][0][5].misc = m[3][3][3].misc = 'CRYSTAL ORB'
        self.quiet(self.g.gaze, m, pos, m[0][0][5])
        orbs = [(L, x, y) for L, x, y, r in self.rooms(m) if r.misc == 'CRYSTAL ORB']
        self.assertEqual(len(orbs), 2)
        self.assertIn((3, 3, 3), orbs)
        self.assertNotIn((0, 0, 5), orbs)


if __name__ == '__main__':
    unittest.main()
