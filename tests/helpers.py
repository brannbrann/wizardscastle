"""Shared helpers for the Wizard's Castle tests.

Run the whole suite from the wizardscastle folder with:
    python -m unittest discover tests
"""
import builtins
import contextlib
import io
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wizardscastle as w  # noqa: E402


class OutOfInput(Exception):
    """The game asked for more input than the test scripted."""


class GameTest(unittest.TestCase):
    """Base class: a fresh game and a fixed random seed for every test, so results are repeatable."""
    seed = 1

    def setUp(self):
        random.seed(self.seed)
        self.g = w.WizardsCastle()
        self._real_input = builtins.input

    def tearDown(self):
        builtins.input = self._real_input

    def feed(self, answers):
        """Script the player's answers to the game's prompts, in order."""
        it = iter(answers)

        def fake_input(prompt=''):
            try:
                answer = next(it)
            except StopIteration:
                raise OutOfInput from None
            print(f'{prompt}{answer}')  # echo, as a terminal would, so output reads like a real session
            return answer
        builtins.input = fake_input

    def quiet(self, f, *args, **kwargs):
        """Call f with its output captured; returns the output. Running out of scripted input just ends it."""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            try:
                f(*args, **kwargs)
            except OutOfInput:
                pass
        return buf.getvalue()

    def player(self, **overrides):
        """A sturdy default adventurer; override any field."""
        p = {'race': 'HUMAN', 'sex': 'MALE', 'str': 14, 'int': 12, 'dex': 12,
             'armor': 'PLATE', 'armortype': 'PLATE', 'armorhealth': 30,
             'weapon': 'SWORD', 'weapondamage': 4, 'haslamp': False, 'flares': 0, 'gold': 0,
             'bookstuck': False, 'blind': False, 'OrbOfZot': False, 'RuneStaff': False,
             'vendors_angry': False, 'curses': [], 'regen': 0,
             'food': [], 'Treasures': [], 'potions': {'strength': 0, 'intelligence': 0, 'dexterity': 0},
             'max_hp': 50, 'hp': 50, 'timed_effects': {}, 'temp_mods': {}, 'mana': 12, 'max_mana': 12}
        p.update(overrides)
        return p

    @staticmethod
    def blank_map():
        """An empty castle with just the entrance."""
        m = [[[w.Room() for _ in range(w.SIZE)] for _ in range(w.SIZE)] for _ in range(w.LEVELS)]
        m[0][0][4].exit = True
        return m

    def fight(self, monster, answers, **player_overrides):
        """Fight one monster with scripted answers. Returns (output, player, result);
        result is True/False from combat(), or 'unfinished' if the answers ran out."""
        p = self.player(**player_overrides)
        self.feed(answers)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            try:
                res = self.g.combat(p, monster, w.Room(monster=monster))
            except OutOfInput:
                res = 'unfinished'
        return buf.getvalue(), p, res

    def move(self, command, castlemap, pos, p):
        """Carry out one main-prompt command; returns the output."""
        return self.quiet(self.g.handle_command, command, castlemap, pos, p, ['ORC'])
