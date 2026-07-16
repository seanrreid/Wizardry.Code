"""Generate items.json from snafaru's Wizardry 1 item list (zimlab.com).

Source: https://www.zimlab.com/wizardry/walk/wizardry-1-items-list.htm
(v1.1e, extracted from SCENARIO.DATA).  Run: python3 gen_items.py

Row format:
(name, unk, type, price, classuse, armormod, tohit, dmg, swings, flags)
  type: w=weapon a=armor s=shield h=helmet g=gauntlet p=special(usable) m=misc
  flags dict: cursed, align (1 good/2 neutral/3 evil), spell (id it casts),
  decay (chgchanc %), special (invoke power id), heal (healpts),
  prot (protection monster-class indexes -> wepvsty2),
  purp (purposed monster-class indexes -> wepvstyp),
  resist (element indexes -> wepvsty3), boltac (stock override)
"""

import json
from pathlib import Path

W, A, S, H, G, P, M = "w", "a", "s", "h", "g", "p", "m"
ALLC = "fmptbsln"

# monster classes: 0 fighter 1 mage 2 priest 3 thief 4 midget 5 giant
# 6 mythical 7 dragon 8 animal 9 were 10 undead 11 demon 12 insect 13 enchanted
# elements (wepvsty3): 0 fire 1 cold 2 poison 3 leveldrain 4 stone 5 magic

ITEMS = [
    ("BROKEN ITEM", "BROKEN ITEM", M, 0, "", 0, 0, None, 0, {}),
    ("LONG SWORD", "SWORD", W, 25, "fsln", 0, 4, "1d8+0", 0, {}),
    ("SHORT SWORD", "SWORD", W, 15, "ftsln", 0, 3, "1d6+0", 0, {}),
    ("ANOINTED MACE", "MACE", W, 30, "fpbsln", 0, 2, "2d3+0", 0, {}),
    ("ANOINTED FLAIL", "FLAIL", W, 150, "fpsln", 0, 3, "1d7+0", 0, {}),
    ("STAFF", "STAFF", W, 10, ALLC, 0, 0, "1d5+0", 0, {}),
    ("DAGGER", "DAGGER", W, 5, "fmtsln", 0, 1, "1d4+0", 0, {}),
    ("SMALL SHIELD", "SHIELD", S, 20, "fptbsln", 2, 0, None, 0, {}),
    ("LARGE SHIELD", "SHIELD", S, 40, "fpsln", 3, 0, None, 0, {}),
    ("ROBES", "ARMOR", A, 15, ALLC, 1, 0, None, 0, {}),
    ("LEATHER ARMOR", "ARMOR", A, 50, "fptbsln", 2, 0, None, 0, {}),
    ("CHAIN MAIL", "ARMOR", A, 90, "fpsln", 3, 0, None, 0, {}),
    ("BREAST PLATE", "ARMOR", A, 200, "fpsln", 4, 0, None, 0, {}),
    ("PLATE MAIL", "ARMOR", A, 750, "fsln", 5, 0, None, 0, {}),
    ("HELM", "HELMET", H, 100, "fsln", 1, 0, None, 0, {}),
    ("POTION OF DIOS", "POTION", P, 500, ALLC, 0, 0, None, 0,
     {"spell": 23, "decay": 100}),
    ("POTION OF LATUMOFIS", "POTION", P, 300, ALLC, 0, 0, None, 0,
     {"spell": 37, "decay": 100}),
    ("LONG SWORD +1", "SWORD", W, 10000, "fsln", 0, 5, "1d8+1", 2, {}),
    ("SHORT SWORD +1", "SWORD", W, 15000, "ftsln", 0, 4, "1d6+1", 2, {}),
    ("MACE +1", "MACE", W, 12500, "fpbsln", 0, 3, "2d4+1", 2, {}),
    ("STAFF OF MOGREF", "STAFF", W, 3000, "mb", 0, 1, "1d6+0", 0,
     {"spell": 2, "decay": 25}),
    ("SCROLL OF KATINO", "SCROLL", P, 500, ALLC, 0, 0, None, 0,
     {"spell": 3, "decay": 100}),
    ("LEATHER +1", "ARMOR", A, 1500, "fptbsln", 3, 0, None, 0, {}),
    ("CHAIN MAIL +1", "ARMOR", A, 1500, "fpsln", 4, 0, None, 0, {}),
    ("PLATE MAIL +1", "ARMOR", A, 1500, "fsln", 6, 0, None, 0, {}),
    ("SHIELD +1", "SHIELD", S, 1500, "fptsln", 4, 0, None, 0, {}),
    ("BREAST PLATE +1", "ARMOR", A, 1500, "fpsln", 5, 0, None, 0, {}),
    ("SCROLL OF BADIOS", "SCROLL", P, 500, ALLC, 0, 0, None, 0,
     {"spell": 24, "decay": 25}),
    ("SCROLL OF HALITO", "SCROLL", P, 500, ALLC, 0, 0, None, 0,
     {"spell": 1, "decay": 100}),
    ("LONG SWORD -1", "SWORD", W, 1000, "fsln", 0, -1, "1d8+0", 0,
     {"cursed": True}),
    ("SHORT SWORD -1", "SWORD", W, 1000, "ftsln", 0, -1, "1d6+0", 1,
     {"cursed": True}),
    ("MACE -1", "MACE", W, 1000, "fpbsln", 0, -1, "2d3+0", 1,
     {"cursed": True}),
    ("STAFF +2", "STAFF", W, 2500, ALLC, 0, 2, "1d4+2", 1, {}),
    ("DRAGON SLAYER", "SWORD", W, 10000, "fsln", 0, 1, "1d10+1", 1,
     {"prot": [7], "purp": [7]}),
    ("HELM +1", "HELMET", H, 3000, "fsln", 2, 0, None, 0, {}),
    ("LEATHER -1", "ARMOR", A, 1500, "fptbsl", 1, 0, None, 0,
     {"cursed": True}),
    ("CHAIN -1", "ARMOR", A, 1500, "fpsln", 2, 0, None, 0, {"cursed": True}),
    ("BREAST PLATE -1", "ARMOR", A, 1500, "fpsln", 3, 0, None, 0,
     {"cursed": True}),
    ("SHIELD -1", "SHIELD", S, 1500, "fptsl", -1, 0, None, 0,
     {"cursed": True}),
    ("JEWELED AMULET", "AMULET", M, 5000, ALLC, 0, 0, None, 0,
     {"spell": 4, "decay": 0}),
    ("SCROLL OF BADIOS", "SCROLL", P, 500, ALLC, 0, 0, None, 0,
     {"spell": 24, "decay": 100}),
    ("POTION OF SOPIC", "POTION", P, 1500, ALLC, 0, 0, None, 0,
     {"spell": 6, "decay": 100}),
    ("LONG SWORD +2", "SWORD", W, 4000, "fsln", 0, 6, "1d10+2", 3, {}),
    ("SHORT SWORD +2", "SWORD", W, 4000, "ftsln", 0, 5, "1d6+2", 3, {}),
    ("MACE +2", "MACE", W, 4000, "fpbsln", 0, 4, "1d8+2", 2, {}),
    ("SCROLL OF LOMILWA", "SCROLL", P, 2500, ALLC, 0, 0, None, 0,
     {"spell": 31, "decay": 100}),
    ("SCROLL OF DILTO", "SCROLL", P, 2500, ALLC, 0, 0, None, 0,
     {"spell": 5, "decay": 100}),
    ("COPPER GLOVES", "GLOVES", G, 6000, "fsln", 1, 0, None, 0, {}),
    ("LEATHER +2", "ARMOR", A, 6000, "fptbsln", 4, 0, None, 0, {}),
    ("CHAIN +2", "ARMOR", A, 6000, "fpsln", 5, 0, None, 0, {}),
    ("PLATE MAIL +2", "ARMOR", A, 6000, "fpsln", 7, 0, None, 0, {}),
    ("SHIELD +2", "SHIELD", S, 7000, "fptsln", 5, 0, None, 0, {}),
    ("HELM +2 (EVIL)", "HELMET", H, 8000, "fsln", 3, 0, None, 0,
     {"align": 3}),
    ("POTION OF DIAL", "POTION", P, 5000, ALLC, 0, 0, None, 0,
     {"spell": 35, "decay": 100}),
    ("RING OF PORFIC", "RING", M, 10000, ALLC, 0, 0, None, 0,
     {"spell": 26, "decay": 5}),
    ("WERE SLAYER", "SWORD", W, 10000, "fsln", 0, 5, "1d10+1", 2,
     {"prot": [9], "purp": [9]}),
    ("MAGE MASHER", "SWORD", W, 10000, "ftsln", 0, 5, "1d6+1", 2,
     {"prot": [1], "purp": [1]}),
    ("MACE PRO POISON", "MACE", W, 10000, "fpbsln", 0, 3, "1d8+0", 2,
     {"resist": [2]}),
    ("STAFF OF MONTINO", "STAFF", W, 15000, ALLC, 0, 1, "1d5+1", 1,
     {"spell": 30, "decay": 10}),
    ("BLADE CUSINART'", "SWORD", W, 15000, "fsln", 0, 6, "1d3+9", 4, {}),
    ("AMULET OF MANIFO", "AMULET", M, 15000, "p", 0, 0, None, 0,
     {"spell": 29, "decay": 10}),
    ("ROD OF FLAME", "ROD", M, 25000, "mbs", 0, 0, None, 0,
     {"spell": 7, "decay": 10, "resist": [0]}),
    ("EVIL CHAIN +2", "ARMOR", A, 8000, "fpsln", 5, 0, None, 0,
     {"align": 3}),
    ("NEUT P-MAIL +2", "ARMOR", A, 8000, "fpsln", 7, 0, None, 0,
     {"align": 2}),
    ("EVIL SHIELD +3", "SHIELD", S, 25000, "fptsln", 5, 0, None, 0,
     {"align": 3}),
    ("AMULET MAKANITO", "AMULET", M, 20000, ALLC, 0, 0, None, 0,
     {"spell": 13, "decay": 5}),
    ("DIADEM OF MALOR", "DIADEM", H, 25000, ALLC, 2, 0, None, 0,
     {"spell": 19, "decay": 100}),
    ("SCROLL OF BADIAL", "SCROLL", P, 8000, ALLC, 0, 0, None, 0,
     {"spell": 36, "decay": 100}),
    ("SHORT SWORD -2", "SWORD", W, 8000, "ftsln", 0, 1, "1d6+0", 1,
     {"cursed": True}),
    ("DAGGER +2", "DAGGER", W, 8000, "fmtsln", 0, 3, "1d4+2", 2, {}),
    ("MACE -2", "MACE", W, 8000, "fpbsln", 0, 0, "1d8+0", 0,
     {"cursed": True}),
    ("STAFF -2", "STAFF", W, 8000, ALLC, 0, -2, "1d4+0", 1,
     {"cursed": True}),
    ("DAGGER OF SPEED", "DAGGER", W, 30000, "mn", -3, -1, "1d4+0", 7, {}),
    ("CURSED ROBE", "ROBE", A, 8000, ALLC, -2, 0, None, 0,
     {"cursed": True}),
    ("LEATHER -2", "ARMOR", A, 8000, "fptbsln", 0, 0, None, 0,
     {"cursed": True}),
    ("CHAIN -2", "ARMOR", A, 8000, "fpsln", 1, 0, None, 0,
     {"cursed": True}),
    ("BREAST PLATE -2", "ARMOR", A, 8000, "fpsln", 2, 0, None, 0,
     {"cursed": True}),
    ("SHIELD -2", "SHIELD", S, 8000, "fptsln", 0, 0, None, 0,
     {"cursed": True}),
    ("CURSED HELMET", "HELMET", H, 50000, "fsln", -2, 0, None, 0,
     {"cursed": True}),
    ("BREAST PLATE +2", "ARMOR", A, 10000, "fpsln", 6, 0, None, 0, {}),
    ("SILVER GLOVES", "GLOVES", G, 60000, "fsln", 3, 0, None, 0, {}),
    ("EVIL SWORD +3", "SWORD", W, 50000, "fsln", 0, 7, "1d10+3", 4,
     {"align": 3}),
    ("EVIL SSWORD +3", "SWORD", W, 50000, "ftsln", 0, 6, "1d6+0", 4,
     {"align": 3}),
    ("THIEVES DAGGER", "DAGGER", W, 50000, "tn", 0, 5, "1d6+0", 4,
     {"special": 17, "decay": 100}),
    ("BREAST PLATE +3", "ARMOR", A, 100000, "fpsln", 7, 0, None, 0, {}),
    ("LORDS GARB", "ARMOR", A, 1000000, "l", 10, 0, None, 0,
     {"special": 23, "decay": 50, "heal": 1, "prot": [6, 7]}),
    ("MURASAMA BLADE", "SWORD", W, 1000000, "s", 0, 8, "10d5+0", 3,
     {"special": 1, "decay": 50}),
    ("SHURIKEN", "WEAPON", W, 50000, "n", 0, 7, "1d5+10", 3,
     {"special": 22, "decay": 50, "align": 3, "resist": [2, 3]}),
    ("CHAIN PRO FIRE", "ARMOR", A, 150000, "fpsln", 6, 0, None, 0,
     {"resist": [0]}),
    ("EVIL PLATE +3", "ARMOR", A, 150000, "fpsln", 9, 0, None, 0,
     {"align": 3}),
    ("SHIELD +3", "SHIELD", S, 250000, "fptsln", 6, 0, None, 0, {}),
    ("RING OF HEALING", "RING", M, 300000, ALLC, 0, 0, None, 0,
     {"heal": 1}),
    ("RING PRO UNDEAD", "RING", M, 500000, ALLC, 0, 0, None, 0,
     {"prot": [10]}),
    ("DEADLY RING", "RING", M, 500000, ALLC, 0, 0, None, 0,
     {"cursed": True, "heal": -3}),
    ("WERDNA'S AMULET", "AMULET", M, 999999999999, ALLC, 10, 0, None, 0,
     {"cursed": True, "align": 3, "special": 23, "heal": 5}),
    ("STATUETTE/BEAR", "STATUETTE", P, 0, "", 0, 0, None, 0, {}),
    ("STATUETTE/FROG", "STATUETTE", P, 0, "", 0, 0, None, 0, {}),
    ("BRONZE KEY", "KEY", P, 0, "", 0, 0, None, 0, {}),
    ("SILVER KEY", "KEY", P, 0, "", 0, 0, None, 0, {}),
    ("GOLD KEY", "KEY", P, 0, "", 0, 0, None, 0, {}),
    ("BLUE RIBBON", "RIBBON", P, 0, "", 0, 0, None, 0, {}),
]

TYPE_MAP = {"w": 0, "a": 1, "s": 2, "h": 3, "g": 4, "p": 5, "m": 6}


def parse_dice(s):
    if not s:
        return {"level": 0, "hpfac": 0, "hpminad": 0}
    dice, rest = s.split("d")
    fac, add = rest.split("+")
    return {"level": int(dice), "hpfac": int(fac), "hpminad": int(add)}


def main():
    out = []
    for i, (name, unk, typ, price, classes, armormod, tohit, dmg, swings,
            fl) in enumerate(ITEMS):
        boltac = fl.get("boltac", -1 if 1 <= i <= 16 else 0)
        wepvsty2 = [False] * 16
        wepvsty3 = [False] * 16
        wepvstyp = [False] * 14
        for ci in fl.get("prot", []):
            wepvsty2[ci] = True
        for ci in fl.get("resist", []):
            wepvsty3[ci] = True
        for ci in fl.get("purp", []):
            wepvstyp[ci] = True
        out.append({
            "id": i,
            "name": name,
            "name_unknown": unk + "?" if unk and unk != name else unk,
            "objtype": TYPE_MAP[typ],
            "align": fl.get("align", 0),
            "cursed": fl.get("cursed", False),
            "special": fl.get("special", 0),
            "changeto": 0,
            "chgchanc": fl.get("decay", 0),
            "price": price,
            "boltacxx": boltac,
            "spellpwr": fl.get("spell", 0),
            "classuse": [c in classes for c in "fmptbsln"],
            "healpts": fl.get("heal", 0),
            "wepvsty2": wepvsty2,
            "wepvsty3": wepvsty3,
            "armormod": armormod,
            "wephitmd": tohit,
            "wephpdam": parse_dice(dmg),
            "xtraswng": swings,
            "crithitm": False,
            "wepvstyp": wepvstyp,
        })
    path = Path(__file__).parent / "items.json"
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
    print(f"wrote {len(out)} items to {path}")


if __name__ == "__main__":
    main()
