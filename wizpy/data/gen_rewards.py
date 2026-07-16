"""Generate rewards.json (TREWARD tables 0-21) from Data Driven Gamer's
"The treasury of Wizardry" (extracted from SCENARIO.DATA).

Source: https://datadrivengamer.blogspot.com/2019/08/the-treasury-of-wizardry.html
Usage: python3 gen_rewards.py [path-to-saved-treasury.html]

Note: DDG publishes each item reward as a flat index range, so
mfactor/maxtimes/percbigr collapse to 0 here (equivalent draw odds).
"""

import html
import json
import re
import sys
import urllib.request
from pathlib import Path

URL = ("https://datadrivengamer.blogspot.com/2019/08/"
       "the-treasury-of-wizardry.html")

TRAP_BITS = {"Trapless": 0, "Poison needle": 1, "Gas bomb": 2, "Type3": 3,
             "Teleporter": 4, "AntiMage": 5, "AntiPriest": 6, "Alarm": 7}
NAMED_ITEMS = {"Werdna's amulet": 94, "Latumofis pot.": 16,
               "Deadly ring": 93, "Rod of flame": 61}


def parse_reward(text):
    m = re.match(r"\[(\d+)d(\d+)\](?:\s*\*\s*\[(\d+)d(\d+)\])?"
                 r"\s*\*\s*(\d+)\s+gold", text)
    if m:
        t2 = int(m.group(3)) if m.group(3) else 0
        a2 = int(m.group(4)) if m.group(4) else 1
        return {"kind": "gold", "tries": int(m.group(1)),
                "aveamt": int(m.group(2)), "minadd": 0,
                "multx": int(m.group(5)), "tries2": t2, "aveamt2": a2,
                "minadd2": 0 if t2 else 1}
    m = re.match(r"Item (\d+)-(\d+)", text)
    if m:
        lo, hi = int(m.group(1)), int(m.group(2))
        return {"kind": "item", "minindx": lo, "mfactor": 0,
                "maxtimes": 0, "range": hi - lo, "percbigr": 0}
    if text in NAMED_ITEMS:
        return {"kind": "item", "minindx": NAMED_ITEMS[text], "mfactor": 0,
                "maxtimes": 0, "range": 0, "percbigr": 0}
    raise ValueError(f"unparsed reward: {text!r}")


def main():
    if len(sys.argv) > 1:
        raw = open(sys.argv[1], encoding="utf-8", errors="replace").read()
    else:
        raw = urllib.request.urlopen(URL).read().decode("utf-8", "replace")
    tables = re.findall(r"<table.*?</table>", raw, re.S)

    def parse(t):
        rows = []
        for tr in re.findall(r"<tr.*?</tr>", t, re.S):
            cells = re.findall(r"<t[dh].*?</t[dh]>", tr, re.S)
            rows.append([html.unescape(re.sub(r"<[^>]+>", "", c)).strip()
                         for c in cells])
        return rows

    # the reward listing is the table whose rows include Percent/Reward
    # headers between numbered table-id rows
    big = max((rows for rows in (parse(t) for t in tables)
               if ["", "Percent", "Reward"] in rows), key=len)
    out = {}
    cur = None
    for row in big:
        if row and row[0].isdigit():
            rid = int(row[0])
            bchest = len(row) > 1 and "Chest" in row[1]
            traps = [False] * 8
            if bchest:
                inner = re.search(r"\[(.*)\]", row[1])
                if inner:
                    for name in inner.group(1).split("|"):
                        traps[TRAP_BITS[name.strip()]] = True
            cur = {"id": rid, "bchest": bchest, "traps": traps,
                   "rewards": []}
            out[rid] = cur
        elif cur is not None and len(row) == 3 and row[1].endswith("%"):
            r = parse_reward(row[2])
            r["percent"] = int(row[1].rstrip("%"))
            cur["rewards"].append(r)

    # fill any gaps (e.g. table 3) with a plain gold table
    for rid in range(max(out) + 1):
        if rid not in out:
            out[rid] = {"id": rid, "bchest": False, "traps": [False] * 8,
                        "rewards": [{"kind": "gold", "percent": 100,
                                     "tries": 6, "aveamt": 5, "minadd": 0,
                                     "multx": 10, "tries2": 0, "aveamt2": 1,
                                     "minadd2": 1}],
                        "note": "gap-filled; not in DDG's tables"}

    tables_list = [out[i] for i in sorted(out)]
    path = Path(__file__).parent / "rewards.json"
    with open(path, "w") as f:
        json.dump(tables_list, f, indent=1)
    print(f"wrote {len(tables_list)} reward tables to {path}")


if __name__ == "__main__":
    main()
