# wizpy — Wizardry: Proving Grounds of the Mad Overlord, in Python 3

A faithful port of **Wizardry Proving Grounds v3.2** from the UCSD Pascal
source in this repository (Thomas William Ewers' re-engineered code with
snafaru's 50+ fixes) to Python 3 with a pygame front end.

## Run

```bash
pip install pygame-ce    # NOT `pygame` — classic pygame's font module is
                         # broken on Python 3.13+; pygame-ce is a drop-in
python3 -m wizpy.main
```

Keys are the original's: letters shown in each menu, `[RETURN]`, `[ESC]`.
In the maze: `F/W` forward, `A/L` left, `D/R` right, `K` kick, `C` camp,
`S` status, `I` inspect, `Q` quick plot, `T` time delay.

## Tests

```bash
python3 -m unittest wizpy.tests.test_smoke -v
```

Headless smoke tests drive the real engine through scripted keystrokes:
boot → castle, full character creation, party formation, maze entry and
movement, and a complete combat (encounter → orders → melee → XP/loot).

## Architecture

```
wizpy/
├── engine/            # pure logic, no pygame — mirrors the Pascal segments
│   ├── game.py        #   PROGRAM WIZARDRY mainline + WIZ2 helpers
│   ├── rng.py         #   RANDOM.TEXT (6502 LFSR, byte-exact)
│   ├── roller.py      #   ROLLER   — training grounds
│   ├── castle.py      #   CASTLE   — market, tavern, inn (+ level-up)
│   ├── shops.py       #   SHOPS    — temple, Boltac's, cemetery, edge of town
│   ├── camp.py        #   CAMP     — inspect, camp spells, trade, disband
│   ├── utilitie.py    #   UTILITIE — equip, reorder, camp spell utilities
│   ├── runner.py      #   RUNNER   — maze movement + 3D wireframe
│   ├── combat.py      #   COMBAT1-5 — the battle engine
│   ├── rewards.py     #   REWARDS  — XP, chests, traps, loot
│   ├── specials.py    #   SPECIALS — boot + body search
│   └── specials2.py   #   SPCMISC  — special squares/events
├── ui/
│   ├── console.py     # virtual 40×24 Apple II screen + 82×80 picture layer
│   └── pygame_ui.py   # phosphor-green renderer, engine runs on a thread
├── data/              # game data (JSON) + the generators that built it
└── saves/roster.json  # the character roster (replaces the disk records)
```

The engine calls `write/gotoxy/getkey` exactly where the Pascal called
`WRITE/GOTOXY/GETKEY`, so any behavior question can be answered by diffing
a module against its `.TEXT` source. Carried-over fix annotations
(`WC003` etc.) are preserved as comments.

Data provenance and known deviations: see [DATA-NOTES.md](DATA-NOTES.md).
