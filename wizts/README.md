# wizts — Wizardry: Proving Grounds of the Mad Overlord, in TypeScript/HTML

A faithful port of **Wizardry Proving Grounds v3.2** from the UCSD Pascal
source in this repository to TypeScript, playable in the browser. It is a
line-for-line translation of the tested Python port in `wizpy/` (which in
turn mirrors the Pascal segments one-to-one), sharing the same JSON game
data and the same dual-page Apple II screen model.

## Run

```bash
cd wizts
npm install
npm run serve     # builds and serves http://localhost:8000
```

or `npm run build` and open `public/index.html` from any static server.

Keys are the original's: menu letters, `Return`, `Esc`. In the maze:
`F/W` forward, `A/L` left, `D/R` right, `K` kick, `C` camp, `S` status,
`I` inspect, `Q` quick plot, `T` time delay.

The character roster persists in `localStorage`.

## Tests

```bash
npm test          # bundles tests with esbuild, runs node:test
npm run typecheck
```

Headless tests drive the real engine through scripted keystrokes: RNG
determinism, spell-hash verification against the Pascal constants,
boot → castle → training grounds, full character creation → party →
maze walk → camp, and a complete combat (orders → melee → XP/loot).

## Architecture

```
wizts/src/
├── engine/            # pure logic — mirrors the Pascal segments
│   ├── game.ts        #   PROGRAM WIZARDRY mainline + WIZ2 helpers + startup
│   ├── rng.ts         #   RANDOM.TEXT (6502 LFSR, byte-exact)
│   ├── roller.ts      #   ROLLER   — training grounds
│   ├── castle.ts      #   CASTLE   — market, tavern, inn (+ level-up)
│   ├── shops.ts       #   SHOPS    — temple, Boltac's, cemetery, edge of town
│   ├── camp.ts        #   CAMP     — inspect, camp spells, trade, disband
│   ├── utilitie.ts    #   UTILITIE — equip, reorder, camp spell utilities
│   ├── runner.ts      #   RUNNER   — maze movement + 3D wireframe
│   ├── combat.ts      #   COMBAT1-5 — the battle engine
│   ├── rewards.ts     #   REWARDS  — XP, chests, traps, loot
│   ├── specials.ts    #   SPECIALS — boot + body search
│   └── specials2.ts   #   SPCMISC  — special squares/events
├── ui/
│   ├── console.ts     # both Apple II pages: 40×24 text + graphics/picture
│   └── dom_ui.ts      # phosphor-green <pre> renderer + canvas wireframe
└── data/              # game data JSON (copied from wizpy/data)
```

Because JavaScript cannot block on input, the engine is async end-to-end:
`getkey(): Promise<string>` replaces the Pascal's blocking `GETKEY`, and
every `EXIT( SEGMENT)` is a thrown `ExitSegment`. Everything else —
screen coordinates, control characters, RNG consumption order, the WCxxx
fix annotations — matches the Python port and, through it, the Pascal.

Game-data provenance and known deviations: see
[../wizpy/DATA-NOTES.md](../wizpy/DATA-NOTES.md).
