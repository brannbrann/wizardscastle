"""Combat: rounds, misses, initiative, armor, monster traits and spell saving throws.

Several tests run a few hundred fights and check the odds come out as designed. The random
seed is fixed (see GameTest), so they give the same answer every run.
"""
import random
import re
import unittest
from unittest import mock

from helpers import GameTest, w

MONSTER_MISSES = r"misses!|You dodge|glances off harmlessly"
PLAYER_MISSES = r"You miss the|twists away|Your blow glances"


class CombatRulesTest(GameTest):
    def test_failed_run_costs_your_attack(self):
        out, _, _ = self.fight('DRAGON', ['R'], dex=-30)
        self.assertIn('fail to escape', out)
        self.assertNotIn('You hit the', out)

    def test_potion_buffs_end_with_the_fight(self):
        _, p, _ = self.fight('KOBOLD', ['U', 'POTION', 'strength'] + ['F'] * 40,
                             potions={'strength': 1, 'intelligence': 0, 'dexterity': 0})
        self.assertEqual(p['temp_buffs'], {})

    def test_typos_ask_again_instead_of_wasting_the_turn(self):
        out, _, _ = self.fight('KOBOLD', ['x', 'S', 'Q', 'F'] + ['F'] * 40)
        self.assertIn('** CHOOSE F, R, U OR S.', out)
        self.assertIn('** CHOOSE W, F OR D.', out)

    def test_death_returns_false_and_says_so_once(self):
        out, _, res = self.fight('DRAGON', ['F'] * 20, hp=1, armor='NO ARMOR')
        self.assertIs(res, False)
        self.assertEqual(out.count('YOU HAVE DIED!'), 1)

    def test_fireball_backlash_can_kill_you_even_as_you_win(self):
        seq = iter([0.1])  # the blast reaches you...
        with mock.patch.object(random, 'random', lambda: next(seq, 0.9)), \
             mock.patch.object(w, 'roll_d20', lambda mode=0: 1):  # ...and every save fails
            out, p, res = self.fight('KOBOLD', ['S', 'F'], hp=1, int=12, mana=10)
        self.assertIs(res, False)
        self.assertLessEqual(p['hp'], 0)

    def test_int_potion_powers_up_fireball(self):
        def avg_fireball(drink):
            total = 0
            for _ in range(200):
                out, _, _ = self.fight('OGRE', (['U', 'POTION', 'intelligence'] if drink else []) + ['S', 'F'],
                                       int=15, mana=20, hp=999, max_hp=999,
                                       potions={'strength': 0, 'intelligence': 1, 'dexterity': 0})
                total += sum(int(x) for x in re.findall(r'burns the OGRE for (\d+)', out))
            return total / 200
        self.assertGreater(avg_fireball(True), avg_fireball(False) + 2)


class ArmorTest(GameTest):
    def test_plate_soaks_three_a_hit_for_seven_hits(self):
        p = self.player(armor='PLATE', armorhealth=3 * w.ARMOR_DURABILITY)
        taken = []
        self.quiet(lambda: taken.extend(self.g.armor_absorb(p, 5) for _ in range(7)))
        self.assertEqual(taken, [2] * 7)
        self.assertEqual(p['armor'], 'NO ARMOR')

    def test_a_fully_blocked_hit_still_wears_armor(self):
        p = self.player(armor='LEATHER', armorhealth=7)
        self.assertEqual(self.g.armor_absorb(p, 1), 0)
        self.assertEqual(p['armorhealth'], 6)


class HitAndInitiativeTest(GameTest):
    def monster_hit_rate(self, monster, dex, fights=150):
        hits = misses = 0
        for _ in range(fights):
            out, _, _ = self.fight(monster, ['U'] * 3, dex=dex, hp=999, max_hp=999, armor='NO ARMOR')
            hits += out.count('hits you')
            misses += len(re.findall(MONSTER_MISSES, out))
        return hits / (hits + misses)

    def player_hit_rate(self, monster, fights=150, **p):
        hits = misses = 0
        for _ in range(fights):
            out, _, _ = self.fight(monster, ['F'] * 4, hp=999, max_hp=999, **p)
            hits += out.count('You hit the')
            misses += len(re.findall(PLAYER_MISSES, out))
        return hits / (hits + misses)

    def test_monsters_can_miss_and_dexterity_helps(self):
        kobold_vs_12 = self.monster_hit_rate('KOBOLD', 12)
        kobold_vs_18 = self.monster_hit_rate('KOBOLD', 18)
        dragon_vs_12 = self.monster_hit_rate('DRAGON', 12)
        self.assertTrue(0.40 < kobold_vs_12 < 0.70, kobold_vs_12)
        self.assertLess(kobold_vs_18, kobold_vs_12 - 0.08)
        self.assertTrue(0.6 < dragon_vs_12 < 1, dragon_vs_12)

    def test_player_can_miss_and_armor_class_matters(self):
        kobold = self.player_hit_rate('KOBOLD', str=14)
        dragon = self.player_hit_rate('DRAGON', str=14)
        self.assertTrue(0.5 < kobold < 0.85, kobold)
        self.assertTrue(0.2 < dragon < 0.5, dragon)

    def test_dagger_uses_dexterity(self):
        sword = self.player_hit_rate('GOBLIN', str=9, dex=18, weapon='SWORD')
        dagger = self.player_hit_rate('GOBLIN', str=9, dex=18, weapon='DAGGER', weapondamage=2)
        self.assertGreater(dagger, sword + 0.12)

    def test_dagger_damage_still_comes_from_strength(self):
        out, _, _ = self.fight('DRAGON', ['F'] * 40, str=10, dex=25, weapon='DAGGER', weapondamage=3,
                               hp=999, max_hp=999)
        hits = [int(n) for n in re.findall(r'You hit the DRAGON for (\d+) damage', out)]
        self.assertTrue(hits)
        self.assertLessEqual(max(hits), 6)   # 1d3, doubled on a critical; no DEX bonus

    def first_strike_rate(self, monster, fights=400, **p):
        return sum('strikes first' in self.fight(monster, [], dex=12, **p)[0] for _ in range(fights)) / fights

    def test_quick_and_slow_monsters_at_initiative(self):
        wolf, kobold, ogre = (self.first_strike_rate(m) for m in ('WOLF', 'KOBOLD', 'OGRE'))
        self.assertGreater(wolf, kobold)
        self.assertGreater(kobold, ogre)
        self.assertGreater(ogre, 0.05)

    def test_wolves_are_hard_to_outrun(self):
        def escape_rate(monster):
            return sum('escape successfully' in self.fight(monster, ['R'], dex=12, hp=999, max_hp=999)[0]
                       for _ in range(300)) / 300
        self.assertLess(escape_rate('WOLF'), escape_rate('KOBOLD') - 0.2)


class MonsterTraitTest(GameTest):
    big = dict(hp=999, max_hp=999)

    def test_orc_refuses_to_fall_once(self):
        out, _, res = self.fight('ORC', ['F'] * 60, weapondamage=30, **self.big)
        self.assertEqual(out.count('refuses to fall'), 1)
        self.assertIs(res, True)

    def test_deathspell_ignores_relentless(self):
        out, _, res = self.fight('ORC', ['S', 'D'], int=40, mana=20, **self.big)
        self.assertNotIn('refuses to fall', out)
        self.assertIs(res, True)

    def test_troll_regenerates_unless_burned(self):
        out, _, _ = self.fight('TROLL', ['F'] * 6, weapondamage=1, str=10, **self.big)
        self.assertIn('knit closed', out)
        with mock.patch.object(random, 'random', lambda: 0.9):  # no backlash
            out, _, _ = self.fight('TROLL', ['S', 'F', 'U'], mana=10, **self.big)
        self.assertIn('will not close', out)

    def test_gargoyle_stone_skin(self):
        out = self.fight('GARGOYLE', ['F'] * 10, weapon='SWORD', weapondamage=4, **self.big)[0]
        self.assertIn('skitters off', out)

    def test_a_mace_crushes_stone_skin(self):
        out = self.fight('GARGOYLE', ['F'] * 10, weapon='MACE', weapondamage=3, **self.big)[0]
        self.assertIn('mace cracks', out)
        self.assertNotIn('skitters off', out)

    def test_balrog_burns_attackers(self):
        self.assertIn('Flames lick', self.fight('BALROG', ['F'] * 10, **self.big)[0])

    def test_dragon_resists_fire_and_breathes(self):
        self.assertIn('shrugs off', self.fight('DRAGON', ['S', 'F'], mana=10, **self.big)[0])
        breaths = sum('BREATHES FIRE' in self.fight('DRAGON', ['U'] * 6, **self.big)[0] for _ in range(60))
        self.assertGreater(breaths, 20)
        self.assertNotIn('BREATHES', ''.join(self.fight('KOBOLD', ['U'] * 6, **self.big)[0] for _ in range(20)))

    def test_minotaur_charges_only_with_its_opening_blow(self):
        outs = [self.fight('MINOTAUR', ['U'] * 4, dex=1, **self.big)[0] for _ in range(150)]
        self.assertTrue(any('CHARGES' in o for o in outs))
        self.assertTrue(all(o.count('CHARGES') <= 1 for o in outs))

    def test_bear_attacks_twice(self):
        out, _, _ = self.fight('BEAR', ['U'], dex=1, **self.big)
        self.assertGreaterEqual(len(re.findall(MONSTER_MISSES + r'|hits you', out)), 2)


class SavingThrowTest(GameTest):
    big = dict(hp=999, max_hp=999, mana=99)

    def rate(self, monster, spell, phrase, intel=18, fights=300):
        return sum(phrase in self.fight(monster, ['S', spell], int=intel, dex=1, **self.big)[0]
                   for _ in range(fights)) / fights

    def test_deathspell_con_save_and_magic_resistance(self):
        kobold = self.rate('KOBOLD', 'D', 'enemy collapses')
        troll = self.rate('TROLL', 'D', 'enemy collapses')
        balrog = self.rate('BALROG', 'D', 'enemy collapses')
        self.assertGreater(kobold, troll)
        self.assertGreater(troll, balrog)
        self.assertIn('shudders but endures', ''.join(
            self.fight('TROLL', ['S', 'D'], int=18, **self.big)[0] for _ in range(30)))

    def test_web_dex_save_to_dodge(self):
        self.assertGreater(self.rate('OGRE', 'W', 'caught fast'), self.rate('WOLF', 'W', 'caught fast'))

    def test_web_str_save_to_break_free(self):
        def turns_held(monster):
            turns = caught = 0
            for _ in range(300):
                out, _, _ = self.fight(monster, ['S', 'W', 'U', 'U', 'U'], int=16, **self.big)
                if 'caught fast' in out:
                    caught += 1
                    turns += out.count('cannot attack this turn')
            return turns / caught
        self.assertGreater(turns_held('KOBOLD'), turns_held('BEAR'))

    def test_fireball_dex_save_for_half(self):
        def avg(monster):
            outs = [self.fight(monster, ['S', 'F'], int=14, **self.big)[0] for _ in range(300)]
            return sum(int(re.search(r'burns the \w+ for (\d+)', o).group(1)) for o in outs) / len(outs)
        self.assertGreater(avg('OGRE'), avg('GOBLIN'))



class DiceDisplayTest(GameTest):
    answers = ['S', 'F', 'F', 'S', 'F', 'R', 'F', 'F', 'F', 'F']
    stats = dict(str=13, int=19, dex=22, hp=60, max_hp=60, mana=19, weapon='DAGGER', weapondamage=3)

    def balrog(self, show):
        random.seed(11)
        self.g.show_dice = show
        return self.fight('BALROG', self.answers, **self.stats)[0]

    def test_dice_are_hidden_unless_asked_for(self):
        self.assertNotIn('>>', self.balrog(False))
        shown = self.balrog(True)
        for what in ('d20 [', 'vs your AC', 'Fireball: 2d6', "BALROG's DEX save", 'run: d20'):
            self.assertIn(what, shown)

    def test_showing_the_dice_never_changes_the_fight(self):
        hidden = self.balrog(False)
        shown = '\n'.join(l for l in self.balrog(True).splitlines() if not l.startswith('   >>'))
        self.assertEqual(hidden.strip(), shown.strip())

    def test_dice_command_toggles(self):
        castlemap = self.blank_map()
        self.g.show_dice = False
        out = self.quiet(self.g.handle_command, 'DICE', castlemap, [0, 0, 4], self.player(), [])
        self.assertTrue(self.g.show_dice)
        self.assertIn('WILL BE SHOWN', out)
        self.quiet(self.g.handle_command, 'DICE', castlemap, [0, 0, 4], self.player(), [])
        self.assertFalse(self.g.show_dice)


if __name__ == '__main__':
    unittest.main()
