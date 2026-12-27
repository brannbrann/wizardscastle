"""Vendors: trading, selling treasures, and what happens if you attack one."""
import re
import unittest

from helpers import GameTest, w


class ShopTest(GameTest):
    def shop(self, answers, room=None, **p):
        p = self.player(**p)
        self.feed(answers)
        out = self.quiet(self.g.vendor_interaction, p, room if room is not None else w.Room())
        return out, p

    def test_negative_flares_are_refused(self):
        out, p = self.shop(['FLARE', '-50', 'QUIT'], gold=100)
        self.assertEqual((p['gold'], p['flares']), (100, 0))
        self.assertIn('VERY FUNNY', out)

    def test_flares_cost_five_each(self):
        _, p = self.shop(['FLARE', '10', 'QUIT'], gold=100)
        self.assertEqual((p['gold'], p['flares']), (50, 10))

    def test_too_many_flares(self):
        out, p = self.shop(['FLARE', '999', 'QUIT'], gold=100)
        self.assertEqual(p['gold'], 100)
        self.assertIn('ONLY AFFORD 20', out)

    def test_potion_stock_does_not_refill(self):
        room = w.Room()
        room.stock = {'strength': 1}
        out1, p = self.shop(['POTION', 's', 'POTION', 'QUIT'], room=room, gold=1000)
        out2, _ = self.shop(['POTION', 'QUIT'], room=room, gold=1000)
        self.assertEqual((p['potions']['strength'], p['gold']), (1, 800))
        self.assertIn('OUT OF POTIONS', out1)
        self.assertIn('OUT OF POTIONS', out2)

    def test_no_free_downgrades(self):
        _, p = self.shop(['ARMOR', 'NO ARMOR', 'WEAPON', 'HANDS', 'QUIT'], gold=1000)
        self.assertEqual((p['armor'], p['weapon'], p['gold']), ('PLATE', 'SWORD', 1000))

    def test_weapon_damage_comes_from_the_weapon_not_the_price(self):
        _, p = self.shop(['WEAPON', 'MACE', 'QUIT'], gold=1000, weapon='DAGGER', weapondamage=2)
        # 150 for the mace, less 25 for the dagger taken in trade
        self.assertEqual((p['weapon'], p['weapondamage'], p['gold']), ('MACE', 3, 875))

    def test_cannot_buy_what_you_have(self):
        out, p = self.shop(['WEAPON', 'SWORD', 'QUIT'], gold=1000)
        self.assertEqual(p['gold'], 1000)
        self.assertIn('ALREADY HAVE', out)

    def test_worn_armor_can_be_replaced(self):
        _, p = self.shop(['ARMOR', 'PLATE', 'QUIT'], gold=1000, armorhealth=5)
        # 500 for new plate, less half-price (250) x condition (5/21) for the battered set: 59
        self.assertEqual((p['armorhealth'], p['gold']), (21, 559))

    def test_trade_in_says_what_you_got(self):
        out, p = self.shop(['ARMOR', 'CHAINMAIL', 'QUIT'], gold=300, armor='LEATHER', armortype='LEATHER',
                           armorhealth=w.ARMOR_REDUCTION['LEATHER'] * w.ARMOR_DURABILITY)
        self.assertIn('OLD LEATHER IS TAKEN IN TRADE FOR 50 GP', out)
        self.assertEqual((p['armor'], p['gold']), ('CHAINMAIL', 100))

    def test_trade_in_can_cover_what_you_are_short(self):
        _, p = self.shop(['WEAPON', 'SWORD', 'QUIT'], gold=350, weapon='MACE', weapondamage=3)
        self.assertEqual((p['weapon'], p['gold']), ('SWORD', 25))   # 350 + 75 for the mace - 400

    def test_still_too_poor_even_with_trade_in(self):
        out, p = self.shop(['WEAPON', 'SWORD', 'QUIT'], gold=100, weapon='MACE', weapondamage=3)
        self.assertEqual((p['weapon'], p['gold']), ('MACE', 100))
        self.assertIn('EVEN TRADING IN YOUR MACE', out)

    def test_bare_hands_are_worth_nothing(self):
        _, p = self.shop(['WEAPON', 'DAGGER', 'QUIT'], gold=100, weapon='HANDS', weapondamage=1)
        self.assertEqual(p['gold'], 50)

    def test_gate_outfitter_keeps_original_prices(self):
        self.feed(['HU', 'M', 'S', 'S', 'S', 'D', 'D', 'D', 'ARMOR', 'PLATE', 'WEAPON', 'SWORD', 'DONE'])
        holder = []
        self.quiet(lambda: holder.append(self.g.makeplayer([], [], [])))
        p = holder[0]
        self.assertEqual((p['gold'], p['armor'], p['weapondamage']), (0, 'PLATE', 4))


class SellTreasureTest(GameTest):
    def visit(self, answers, **p):
        p = self.player(**p)
        self.feed(answers)
        return self.quiet(self.g.vendor_interaction, p, w.Room()), p

    def test_offers_come_cheapest_first_and_you_can_pick(self):
        out, p = self.visit(['Y', 'N', 'QUIT'], Treasures=['SILMARIL', 'RUBY RED'])
        offers = re.findall(r'SELL THE ([A-Z ]+) FOR (\d+) GP', out)
        self.assertEqual([o[0] for o in offers], ['RUBY RED', 'SILMARIL'])
        self.assertEqual(p['Treasures'], ['SILMARIL'])
        self.assertEqual(p['gold'], int(offers[0][1]))

    def test_bad_answer_asks_again(self):
        out, p = self.visit(['maybe', 'N', 'QUIT'], Treasures=['OPAL EYE'])
        self.assertIn('PLEASE ANSWER YES OR NO', out)
        self.assertEqual(p['Treasures'], ['OPAL EYE'])

    def test_no_treasures_no_offers(self):
        self.assertNotIn('SELL', self.visit(['QUIT'])[0])

    def test_offer_ranges(self):
        def offers(t):
            return [int(re.search(r'FOR (\d+)', self.visit(['N', 'QUIT'], Treasures=[t])[0]).group(1))
                    for _ in range(200)]
        self.assertLessEqual(max(offers('RUBY RED')), 1 * w.TREASURE_PRICE_STEP)
        silmaril = offers('SILMARIL')
        self.assertLessEqual(max(silmaril), 8 * w.TREASURE_PRICE_STEP)
        self.assertGreater(max(silmaril), 4 * w.TREASURE_PRICE_STEP)

    def test_a_sold_gem_stops_protecting_you(self):
        p = self.player(Treasures=['PALE PEARL'])
        room = w.Room(misc='POOL', pool=('str', -1))
        self.quiet(self.g.drink_from_pool, p, room)
        self.assertEqual(p['str'], 14)
        p['Treasures'].remove('PALE PEARL')
        self.quiet(self.g.drink_from_pool, p, room)
        self.assertEqual(p['str'], 13)


class VendorEncounterTest(GameTest):
    def enter_vendor_room(self, answers, **p):
        m, p, pos = self.blank_map(), self.player(**p), [0, 0, 4]
        m[0][0][5].monster = 'VENDOR'
        self.feed(answers)
        return self.move('E', m, pos, p), p, m

    def test_ignore(self):
        out, p, m = self.enter_vendor_room(['I'])
        self.assertEqual(m[0][0][5].monster, 'VENDOR')
        self.assertFalse(p['vendors_angry'])
        self.assertNotIn('FACING', out)

    def test_trade(self):
        self.assertIn('SPREADS OUT HIS WARES', self.enter_vendor_room(['T', 'QUIT'])[0])

    def test_attack_angers_all_vendors_and_pays_out_his_wares(self):
        out, p, m = self.enter_vendor_room(['A'] + ['F'] * 80, weapon='DAGGER', weapondamage=2,
                                           hp=999, max_hp=999)
        self.assertIn('SORRY', out)
        self.assertTrue(p['vendors_angry'])
        self.assertEqual(m[0][0][5].monster, '')
        self.assertEqual(p['weapon'], 'SWORD')
        self.assertTrue(p['haslamp'])
        self.assertEqual(p['potions']['strength'], 1)

    def test_vendor_drinks_a_potion_when_hurt(self):
        swigs = sum('gulps down a potion' in self.enter_vendor_room(['A'] + ['F'] * 80, hp=999, max_hp=999)[0]
                    for _ in range(20))
        self.assertGreater(swigs, 10)

    def test_angry_vendors_attack_on_sight(self):
        out, _, _ = self.enter_vendor_room(['F'] * 80, vendors_angry=True, hp=999, max_hp=999)
        self.assertIn('MURDERER', out)
        self.assertIn('FACING A VENDOR', out)


if __name__ == '__main__':
    unittest.main()
