"""Generate maze.json from the sorcery remake's Grid Cartographer maps.

Source: https://github.com/davemoore22/sorcery (dat/maps.json), itself an
extraction of the original Wizardry I dungeon.  Usage:
    python3 gen_maze.py [path-to-maps.json]

Produces one object per level (1-10) matching TMAZE:
  w/s/e/n[x][y]  wall grids (0 open, 1 wall, 2 door, 3 hidden door)
  fights[x][y]   room/lair flag (heuristic: door-bounded regions — the
                 original FIGHTS grid is not in this source; flagged)
  sqrextra[x][y] index into the 16 square descriptors
  sqretype/aux0/aux1/aux2   square descriptors, aux semantics as in RUNNER:
    STAIRS/CHUTE/TRANSFER: aux0=target level, aux1=target y, aux2=target x
    BUTTONZ (elevator):    aux0=scramble flag, aux1=max level, aux2=min level
    SCNMSG:                aux1=index into the level's "events" list
    ENCOUNTE:              aux0=uses (-1 infinite), aux1=range, aux2=enemy id
  events         list of event names (consumed by the SPECIALS port)
  enmycalc       encounter tables (NOT in this source; defaults, low conf.)
"""

import json
import sys
import urllib.request
from pathlib import Path

URL = ("https://raw.githubusercontent.com/davemoore22/sorcery/main/"
       "dat/maps.json")

OPEN, WALL, DOOR, HIDE = 0, 1, 2, 3

# GC edge value -> (near side, far side); near = this tile's s/e wall
EDGE = {
    0: (OPEN, OPEN),
    1: (WALL, WALL),
    2: (DOOR, DOOR), 12: (DOOR, DOOR), 33: (DOOR, DOOR),
    3: (DOOR, DOOR),                      # locked door (not used by Wiz1)
    4: (HIDE, HIDE),
    5: (WALL, DOOR),                      # one-way door exiting far->near
    6: (WALL, HIDE),                      # one-way hidden door far->near
    7: (WALL, HIDE),                      # one-way wall far->near
    8: (DOOR, WALL),                      # one-way door near->far
    9: (HIDE, WALL),                      # one-way hidden door near->far
    10: (HIDE, WALL),                     # one-way wall near->far
    13: (HIDE, HIDE),                     # secret wall
    22: (WALL, WALL),
    29: (HIDE, HIDE),                     # secret door
}

SQ_NORMAL, SQ_STAIRS, SQ_PIT, SQ_CHUTE, SQ_SPINNER, SQ_DARK, SQ_TRANSFER, \
    SQ_OUCHY, SQ_BUTTONZ, SQ_ROCKWATE, SQ_FIZZLE, SQ_SCNMSG, SQ_ENCOUNTE = \
    range(13)

# forced-encounter events -> (enemy name, uses, range)
COMBAT_EVENTS = {
    "MURPHYS_GHOSTS": ("MURPHY'S GHOST", -1, 1),
    "FIRE_DRAGONS_COMBAT": ("FIRE DRAGON", 1, 1),
    "DEADLY_RING_COMBAT": ("WILL O' WISP", 1, 1),
    "WERDNA_COMBAT": ("W E R D N A", 1, 1),
    "GUARANTEED_COMBAT": (None, 1, 1),
    "THREE_HUMANOIDS": (None, 1, 1),
}


def main():
    if len(sys.argv) > 1:
        raw = json.load(open(sys.argv[1]))
    else:
        raw = json.loads(urllib.request.urlopen(URL).read())
    monsters = json.load(open(Path(__file__).parent / "monsters.json"))
    mon_id = {m["name"]: m["id"] for m in monsters}

    floors = {f["index"]: f for f in raw["regions"][0]["floors"]}
    levels = []
    for lev in range(1, 11):
        f = floors[-lev]
        x0 = f["tiles"]["bounds"]["x0"]
        grid = {}
        for row in f["tiles"]["rows"]:
            y = row["y"]
            x = x0 + row.get("start", 0)
            for t in row["tdata"]:
                grid[(x, y)] = t
                x += 1

        w = [[OPEN] * 20 for _ in range(20)]
        s = [[OPEN] * 20 for _ in range(20)]
        e = [[OPEN] * 20 for _ in range(20)]
        n = [[OPEN] * 20 for _ in range(20)]

        for (x, y), t in grid.items():
            b_val = t.get("b", 0)
            r_val = t.get("r", 0)
            if b_val:  # wall between (x,y) and (x,y-1)
                near, far = EDGE[b_val]
                if 0 <= x < 20:
                    if 0 <= y < 20:
                        s[x][y] = near
                    if 0 <= (y - 1) % 20 < 20 and (y >= 1 or y == 0):
                        n[x][(y - 1) % 20] = far
                    if y == 20:
                        n[x][19] = far
            if r_val:  # wall between (x,y) and (x+1,y)
                near, far = EDGE[r_val]
                if 0 <= y < 20:
                    if 0 <= x < 20:
                        e[x][y] = near
                    if x + 1 <= 19:
                        w[x + 1][y] = far
                    elif x + 1 == 20:
                        w[0][y] = far
                    if x == -1:
                        w[0][y] = far

        # square descriptors -------------------------------------------------
        sqretype = [SQ_NORMAL]
        aux0, aux1, aux2 = [0], [0], [0]
        events: list[str] = []
        sqrextra = [[0] * 20 for _ in range(20)]

        def add_desc(sq, a0, a1, a2):
            for i in range(len(sqretype)):
                if (sqretype[i], aux0[i], aux1[i], aux2[i]) == \
                        (sq, a0, a1, a2) and i > 0:
                    return i
            sqretype.append(sq)
            aux0.append(a0)
            aux1.append(a1)
            aux2.append(a2)
            return len(sqretype) - 1

        notes = {(nd["x"], nd["y"]): nd["__data"]
                 for nd in f.get("notes", [])
                 if "METADATA" in nd.get("__data", "")}

        for (x, y), t in grid.items():
            if not (0 <= x < 20 and 0 <= y < 20):
                continue
            m = t.get("m", 0)
            dark = t.get("d") == "1"
            note = notes.get((x, y), "")
            parts = note.split()[1:] if note else []
            desc = None
            if parts[:2] == ["TELEPORT", "TO"] or parts[:2] == ["CHUTE", "TO"]:
                tl, tx, ty = int(parts[2]), int(parts[3]), int(parts[4])
                sq = SQ_CHUTE if parts[0] == "CHUTE" or m == 50 else \
                    SQ_TRANSFER
                desc = add_desc(sq, abs(tl), ty, tx)
            elif parts[:2] == ["STAIRS", "TO"]:
                tl, tx, ty = int(parts[2]), int(parts[3]), int(parts[4])
                desc = add_desc(SQ_STAIRS, abs(tl), ty, tx)
            elif parts[:1] == ["ELEVATOR"]:
                lo, hi = abs(int(parts[3])), abs(int(parts[4]))
                if lo > hi:
                    lo, hi = hi, lo
                desc = add_desc(SQ_BUTTONZ, 0, hi, lo)
            elif parts[:1] == ["EVENT"]:
                ev = parts[1]
                if ev in COMBAT_EVENTS:
                    name, uses, rng_n = COMBAT_EVENTS[ev]
                    eid = mon_id.get(name, 0) if name else \
                        min(10 * lev, 100)
                    desc = add_desc(SQ_ENCOUNTE, uses, rng_n, eid)
                else:
                    if ev not in events:
                        events.append(ev)
                    desc = add_desc(SQ_SCNMSG, 0, events.index(ev), 0)
            elif m == 1 and (x, y) == (0, 0) and lev == 1:
                desc = add_desc(SQ_STAIRS, 0, 0, 0)   # up to the castle
            elif m in (1, 26):     # stairs/ladder up, no metadata
                desc = add_desc(SQ_STAIRS, lev - 1, y, x)
            elif m in (2, 27):     # stairs/ladder down, no metadata
                desc = add_desc(SQ_STAIRS, lev + 1, y, x)
            elif m == 7:
                desc = add_desc(SQ_PIT, 0, 8, 2)      # 2d8 pit damage
            elif m == 11:
                desc = add_desc(SQ_SPINNER, 0, 0, 0)
            elif m == 50:
                desc = add_desc(SQ_CHUTE, lev + 1, y, x)
            if dark and desc is None:
                desc = add_desc(SQ_DARK, 0, 0, 0)
            if desc is not None:
                sqrextra[x][y] = desc

        while len(sqretype) < 16:
            sqretype.append(SQ_NORMAL)
            aux0.append(0)
            aux1.append(0)
            aux2.append(0)
        if len(sqretype) > 16:
            print(f"level {lev}: WARNING {len(sqretype)} descriptors > 16")

        # fights heuristic: door-bounded regions of modest size are rooms ----
        fights = [[0] * 20 for _ in range(20)]
        seen = [[False] * 20 for _ in range(20)]
        for sx in range(20):
            for sy in range(20):
                if seen[sx][sy]:
                    continue
                region = []
                has_door = False
                stack = [(sx, sy)]
                seen[sx][sy] = True
                while stack:
                    x, y = stack.pop()
                    region.append((x, y))
                    for wallgrid, dx, dy in ((n[x][y], 0, 1), (e[x][y], 1, 0),
                                             (s[x][y], 0, -1),
                                             (w[x][y], -1, 0)):
                        if wallgrid in (DOOR, HIDE):
                            has_door = True
                        if wallgrid == OPEN:
                            nx, ny = (x + dx) % 20, (y + dy) % 20
                            if not seen[nx][ny]:
                                seen[nx][ny] = True
                                stack.append((nx, ny))
                if has_door and len(region) <= 30:
                    for x, y in region:
                        fights[x][y] = 1

        levels.append({
            "level": lev,
            "w": w, "s": s, "e": e, "n": n,
            "fights": fights,
            "sqrextra": sqrextra,
            "sqretype": sqretype[:16],
            "aux0": aux0[:16], "aux1": aux1[:16], "aux2": aux2[:16],
            "events": events,
            "enmycalc": [
                {"minenemy": min((lev - 1) * 10, 90), "multwors": 4,
                 "worse01": 2, "range0n": 8, "percwors": 15 + 2 * lev},
                {"minenemy": min((lev - 1) * 10 + 4, 92), "multwors": 4,
                 "worse01": 2, "range0n": 8, "percwors": 15 + 2 * lev},
                {"minenemy": min((lev - 1) * 10 + 8, 92), "multwors": 4,
                 "worse01": 2, "range0n": 8, "percwors": 15 + 2 * lev},
            ],
            "confidence": "walls/squares high (sorcery extraction); "
                          "fights + enmycalc heuristic",
        })

    path = Path(__file__).parent / "maze.json"
    with open(path, "w") as fh:
        json.dump(levels, fh)
    print(f"wrote {len(levels)} levels to {path}")
    for lv in levels:
        used = sum(1 for t in lv["sqretype"] if t != 0)
        print(f"  level {lv['level']}: {used} special descriptors, "
              f"events={lv['events']}")


if __name__ == "__main__":
    main()
