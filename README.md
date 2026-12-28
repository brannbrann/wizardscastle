Wizard's Castle (Python)
=========================

A small Python reimplementation of the classic Wizard's Castle game.

Quick usage (from the `wizardscastle` directory):

- Run the interactive game:

```powershell
python .\wizardscastle.py
```

  Each game prints its seed at the start, e.g. `(GAME SEED: 182345)`. To play that castle again:

```powershell
python .\wizardscastle.py --seed 182345
```

  To see the dice behind every fight (attack rolls against armor class, damage dice, saving throws,
  initiative), add `--dice`, or type `DICE` at the command prompt to switch it on and off mid-game.
  Showing the dice never changes the game: the same seed and moves play out the same either way.

```powershell
python .\wizardscastle.py --seed 182345 --dice
```

- Run a smoke test that initializes and prints one level + the player's room (deterministic):

```powershell
python .\wizardscastle.py --test-display
```

- Provide a specific RNG seed for repeatable maps:

```powershell
python .\wizardscastle.py --test-display --seed 42
```

- Enable debug logging for more verbose placement details:

```powershell
python .\wizardscastle.py --test-display --seed 42 --debug
```

Optional dependency for colored output
------------------------------------

The map display uses `colorama` for colored glyphs if it is available. It's optional — the game will work without it, but colored output looks nicer.

Install it with:

```powershell
pip install colorama
```

Notes / Flags
--------------
- `--test-display` initializes and prints a single level and the detailed player room. It does not start the interactive gameplay loop.
- `--seed N` makes the test deterministic; useful when debugging or sharing reproducible maps.
- `--debug` enables extra console logging during map initialization and population (placements of RuneStaff, Orb, monsters, vendors, etc.).

In-game reveal commands
-----------------------

During interactive play you can reveal or hide all rooms with the following commands:

- `RV` : Reveal (unhide) all rooms on all levels.
- `RH` : Hide all rooms again (set them back to unrevealed).

These are useful for debugging or exploring the full map while experimenting.

- To see every floor of a generated castle at once (spoilers!):

```powershell
python .\wizardscastle.py --test-display --all-levels --seed 42
```

Tests
-----

The tests use Python's built-in `unittest`, so there's nothing to install. From the `wizardscastle` directory:

```powershell
python -m unittest discover tests
```

They take a few seconds. Some of them play hundreds of quick fights to check the odds (dodge rates,
spell saves and so on) come out as designed; the random seed is fixed, so results are repeatable.
`pytest tests` works too, if you have pytest.

Bots
----

`tests/bots.py` has two bots that play the real game by answering its prompts:

- the **random bot** answers everything at random, which is good for shaking out crashes;
- the **smart bot** plays to win: it lights rooms before entering, picks its fights, eats and rests,
  shops, hunts the Runestaff, then teleports after the Orb. It only uses what a player could know.

```powershell
python tests\bots.py                          # 50 games of each character build, with a summary
python tests\bots.py --games 200 --build mage # builds: fighter, dwarf, hobbit, mage
python tests\bots.py --bot random --games 100
python tests\bots.py --show 7 --build hobbit  # full transcript of one game
```

The summary gives win rates, how far the bot got, and what killed it: handy for tuning balance.
