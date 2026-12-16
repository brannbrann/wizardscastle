"""Whole games played by the bots: nothing should crash, hang, or ask a question the bots don't recognise.

For balance numbers (win rates and so on) run the bots directly:  python tests/bots.py
"""
import unittest

import bots


class BotGamesTest(unittest.TestCase):
    def test_random_bot_games_never_crash(self):
        for seed in range(8):
            r = bots.play_game(bots.RandomBot, seed=seed)
            self.assertNotEqual(r['outcome'], 'crash', f"seed {seed}:\n{r['error']}")

    def test_smart_bot_games_finish_cleanly(self):
        for build in bots.BUILDS:
            for seed in range(3):
                r = bots.play_game(bots.SmartBot, build, seed)
                where = f'{build}, seed {seed}'
                self.assertNotEqual(r['outcome'], 'crash', f"{where}:\n{r['error']}")
                self.assertNotEqual(r['outcome'], 'timeout', f'{where}: the bot got stuck')
                self.assertFalse(r['unknown_prompts'], f'{where}: {dict(r["unknown_prompts"])}')


if __name__ == '__main__':
    unittest.main()
