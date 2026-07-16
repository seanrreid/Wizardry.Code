"""Generate monsters.json from Data Driven Gamer's Wizardry 1 bestiary
(extracted from SCENARIO.DATA; scenario order, ids 0-100).

Source: https://datadrivengamer.blogspot.com/2019/08/the-bestiary-of-wizardry.html
Usage: python3 gen_monsters.py [path-to-saved-bestiary.html]
(downloads the page if no path is given)

Flag encodings used by the port (documented here, mirrored in DATA-NOTES.md):
  wepvsty3 (resistances): 0 physical, 1 fire, 2 cold, 3 poison, 4 drain,
                          5 stone, 6 magic
  sppc (properties): 0 sleepable, 1 can-run, 2 poison touch,
                     3 paralyze touch, 4 critical (decapitate),
                     5 stone touch, 6 calls for help
  breathe: 0 none, 1 flame, 2 cold, 3 poison, 4 drain, 5 stone
  cclass: 0 Fighter 1 Mage 2 Priest 3 Thief 4 Midget 5 Giant 6 Mythical
          7 Dragon 8 Animal 9 Were 10 Undead 11 Demon 12 Insect 13 Enchanted
"""

import html
import json
import re
import sys
import urllib.request
from pathlib import Path

URL = "https://datadrivengamer.blogspot.com/2019/08/the-bestiary-of-wizardry.html"

CLASS_MAP = {
    "Fighter": 0, "Mage": 1, "Priest": 2, "Thief": 3, "Midget": 4,
    "Giant": 5, "Mythical": 6, "Dragon": 7, "Animal": 8, "Were": 9,
    "Undead": 10, "Demon": 11, "Insect": 12, "Enchanted": 13,
}
ELEM_MAP = {"Physical": 0, "Fire": 1, "Cold": 2, "Poison": 3,
            "Drain": 4, "Stone": 5, "Magic": 6}
ABIL_MAP = {"Sleep": 0, "Run": 1, "Poison": 2, "Paralyze": 3,
            "Critical": 4, "Stone": 5, "Call": 6}
BREATH_MAP = {"Flame breath": 1, "Cold breath": 2, "Poison breath": 3,
              "Drain breath": 4, "Stone breath": 5}


def parse_tables(raw):
    tables = re.findall(r"<table.*?</table>", raw, re.S)
    out = []
    for t in tables:
        rows = []
        for tr in re.findall(r"<tr.*?</tr>", t, re.S):
            cells = re.findall(r"<t[dh].*?</t[dh]>", tr, re.S)
            rows.append([html.unescape(re.sub(r"<[^>]+>", "", c)).strip()
                         for c in cells])
        out.append(rows)
    return out


def parse_dice(s):
    s = s.replace(" ", "")
    if not s:
        return {"level": 0, "hpfac": 0, "hpminad": 0}
    m = re.match(r"(\d+)d(\d+)([+-]\d+)?", s)
    return {"level": int(m.group(1)), "hpfac": int(m.group(2)),
            "hpminad": int(m.group(3) or 0)}


def main():
    if len(sys.argv) > 1:
        raw = open(sys.argv[1], encoding="utf-8", errors="replace").read()
    else:
        raw = urllib.request.urlopen(URL).read().decode("utf-8", "replace")
    tables = parse_tables(raw)
    big = [t for t in tables if len(t) == 102]
    assert len(big) == 4, f"expected 4 monster tables, got {len(big)}"
    t_names, t_stats, t_spells, t_misc = big

    monsters = []
    names_by_id = {}
    for r in t_names[1:]:
        names_by_id[int(r[0])] = r

    for mid in range(101):
        rn = names_by_id[mid]
        rs = t_stats[mid + 1]
        rp = t_spells[mid + 1]
        rm = t_misc[mid + 1]
        assert int(rs[0]) == mid and int(rp[0]) == mid and int(rm[0]) == mid

        attacks = re.findall(r"\d+d\d+(?:\s*[+-]\s*\d+)?", rs[4])
        special = rs[5]
        drain = re.search(r"\[Drain (\d+)\]", special)
        heal = re.search(r"\[Heal (\d+)\]", special)
        unique = re.search(r"\[Unique (\d+)\]", special)
        breathe = 0
        for k, v in BREATH_MAP.items():
            if k in special:
                breathe = v

        partner = rp[2]
        teamperc, enmyteam = 0, mid
        pm = re.match(r"(\d+)%\s+(.*)", partner)
        if pm:
            teamperc = int(pm.group(1))
            pname = pm.group(2).strip()
            candidates = [i for i, r in names_by_id.items() if r[4] == pname]
            if candidates:
                enmyteam = min(candidates, key=lambda i: abs(i - mid))

        resist = [False] * 16
        for tok in rm[2].split():
            if tok in ELEM_MAP:
                resist[ELEM_MAP[tok]] = True
        sppc = [False] * 16
        for tok in rm[3].split():
            if tok in ABIL_MAP:
                sppc[ABIL_MAP[tok]] = True

        monsters.append({
            "id": mid,
            "name": rn[4], "name_pl": rn[5],
            "name_unknown": rn[2], "name_unknown_pl": rn[3],
            "pic": mid,   # DDG's table groups by picture; id order tracks it
            "group_size": parse_dice(rn[6]),
            "hprec": parse_dice(rn[7]),
            "cclass": CLASS_MAP[rs[2]],
            "ac": int(rs[3]),
            "recsn": len(attacks),
            "recs": [parse_dice(a) for a in attacks],
            "expamt": int(rm[4].replace(",", "")),
            "drainamt": int(drain.group(1)) if drain else 0,
            "healpts": int(heal.group(1)) if heal else 0,
            "reward1": int(rs[6]),
            "reward2": int(rs[7]),
            "enmyteam": enmyteam,
            "teamperc": teamperc,
            "magspels": int(rp[3]),
            "prispels": int(rp[4]),
            # UNIQUE: ENGROUPS keeps replacing a monster with its partner
            # while UNIQUE = 0, so normal monsters carry -1 (as in the
            # original data); DDG's "[Unique n]" rows keep their value.
            "unique": int(unique.group(1)) if unique else -1,
            "breathe": breathe,
            "unaffct": int(rp[5].rstrip("%")),
            "wepvsty3": resist,
            "sppc": sppc,
        })

    path = Path(__file__).parent / "monsters.json"
    with open(path, "w") as f:
        json.dump(monsters, f, indent=1)
    print(f"wrote {len(monsters)} monsters to {path}")


if __name__ == "__main__":
    main()
