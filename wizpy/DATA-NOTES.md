# wizpy data provenance & fidelity notes

The engine code is a faithful 1:1 port of the v3.2 Pascal in this repo
(each module header cites its source `.TEXT` file and the `WCxxx` fixes it
carries). The *game data* had to be reassembled from community
extractions, because this repo contains source code only — `SCENARIO.DATA`
and `SCENARIO.MESGS` are not present on the five dev disks (verified by
parsing the UCSD Pascal volume directories of `latest-disk-images-*/*.DSK`).

## Data files

| File | Source | Confidence |
|------|--------|------------|
| `scenario_toc.json` | Spell list/groups from the Pascal itself (MINMAG/MINPRI ranges, SHOWMP hashes — all 50 verified against the hash function); XP tables from community documentation | High; XP tables unverified against a real disk |
| `items.json` | snafaru's item list (zimlab.com/wizardry, v1.1e — extracted from SCENARIO.DATA by this repo's own author) via `gen_items.py` | High for names/prices/AC/damage/class-use; flag arrays (resists/purpose) hand-mapped |
| `monsters.json` | Data Driven Gamer "The bestiary of Wizardry" (SCENARIO.DATA extraction, scenario order ids 0-100) via `gen_monsters.py` | High; `unique` defaults to -1 (see note in generator) |
| `rewards.json` | Data Driven Gamer "The treasury of Wizardry" via `gen_rewards.py` | High for gold dice/trap sets; item draws flattened to ranges (mfactor/maxtimes collapsed — equivalent odds) |
| `maze.json` | davemoore22/sorcery `dat/maps.json` (Grid Cartographer extraction of the original dungeon) via `gen_maze.py` | Walls/doors/markers/teleport-chute-stairs destinations high; `fights` (lair rooms) heuristic; `enmycalc` (encounter tables) authored defaults |

## Known deviations / open verification items

- **ENMYCALC** per-level encounter tables are authored (min id grows ~10
  per level, 3 tiers). The originals live only in SCENARIO.DATA.
- **FIGHTS grids** (lair rooms) are recomputed as door-bounded regions
  ≤30 squares; the original ships explicit grids.
- **Special-square messages** are faithful paraphrases; the originals are
  in SCENARIO.MESGS. Mechanics (item-to-pass, bounce-back, search-to-get,
  teleport-to-castle, alarm) follow SPECIALS2.TEXT exactly.
- **Spell hash**: camp/combat casting uses the computed hash for every
  spell (`length + Σ(ord(ch)-64)² · position`). The v3.2 data table still
  carries the historical KANDI value 1885; the code constant is the
  corrected 1185 (as in CAMP.TEXT), which this port uses everywhere.
- **Monster pictures** are not ported (hi-res assets live on the game
  disks); the picture window stays blank in combat.
- **TWIZLONG** (3×4-digit BCD long) is a Python int saturated at
  999,999,999,999 — same ceiling as ADDLONGS.

## Verifying against a real scenario disk

If you have an original `SCENARIO.DATA`, the record layouts in
`Wiz1A.DSK/WIZ.TEXT.txt` (TMAZE, TENEMY, TOBJREC, TSCNTOC, TEXP) plus the
disk-geometry code in `wizpy/data/` generators (UCSD volume parsing was
already prototyped during development) are everything needed to write an
extractor and replace the community-sourced JSON wholesale.
