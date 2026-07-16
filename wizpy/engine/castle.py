"""SEGMENT PROCEDURE CASTLE — market, Gilgamesh's Tavern, Adventurer's Inn.

From Wiz1C/CASTLE.TEXT + CASTLE2.TEXT.  Copy-protection probes removed.
Fixes carried: WC004 (Gilgamesh's spelling), WC040 (pool gold at inn).

SETSPELS / CHNEWLEV (spell-point recalc and level-up) live here as
module functions because REWARDS also levels characters up.
"""

from __future__ import annotations

import time

from wizpy.engine.game import ExitSegment, Game
from wizpy.engine.rng import random
from wizpy.engine.types import (
    Align, Attrib, CClass, Status, XGoto, clamp_long,
)
from wizpy.ui.console import CR


class _ExitGilgamsh(Exception):
    pass


class _ExitAddParty(Exception):
    pass


class _ExitAdvntInn(Exception):
    pass


# ---- shared character-progression helpers (used by REWARDS too) ------------

def splperlv(spelgrps: list[int], charlev: int, levelmod: int,
             levmod2: int) -> None:
    """SPLPERLV — spell points per level from character level."""
    spellcnt = charlev - levelmod
    if spellcnt <= 0:
        return
    spgrpi = 0                       # group 1 (0-based list)
    while 0 <= spgrpi <= 6 and spellcnt > 0:
        if spellcnt > spelgrps[spgrpi]:
            spelgrps[spgrpi] = spellcnt
        spgrpi += 1
        spellcnt -= levmod2
    for spgrpi in range(7):
        if spelgrps[spgrpi] > 9:
            spelgrps[spgrpi] = 9


# spell-id ranges per group: mage groups 1..7, priest groups 1..7 (MINMAG/MINPRI)
MAGE_GROUPS = [(1, 4), (5, 6), (7, 8), (9, 11), (12, 14), (15, 18), (19, 21)]
PRIEST_GROUPS = [(22, 26), (27, 30), (31, 34), (35, 38), (39, 44),
                 (45, 48), (49, 50)]


def setspels(char) -> None:
    """SETSPELS — recompute spell points from spells known + class levels."""
    for gi, (lo, hi) in enumerate(MAGE_GROUPS):
        char.magesp[gi] = sum(
            1 for s in range(lo, hi + 1) if char.spells_known[s])
    for gi, (lo, hi) in enumerate(PRIEST_GROUPS):
        char.priestsp[gi] = sum(
            1 for s in range(lo, hi + 1) if char.spells_known[s])
    if char.cclass == CClass.PRIEST:
        splperlv(char.priestsp, char.charlev, 0, 2)
    elif char.cclass == CClass.MAGE:
        splperlv(char.magesp, char.charlev, 0, 2)
    elif char.cclass == CClass.BISHOP:
        splperlv(char.priestsp, char.charlev, 3, 4)
        splperlv(char.magesp, char.charlev, 0, 4)
    elif char.cclass == CClass.LORD:
        splperlv(char.priestsp, char.charlev, 3, 2)
    elif char.cclass == CClass.SAMURAI:
        splperlv(char.magesp, char.charlev, 3, 3)


def morehp(char) -> int:
    """MOREHP — one level's worth of hit dice."""
    if char.cclass in (CClass.FIGHTER, CClass.LORD):
        hitpts = random() % 10
    elif char.cclass in (CClass.PRIEST, CClass.SAMURAI):
        hitpts = random() % 8
    elif char.cclass in (CClass.THIEF, CClass.BISHOP, CClass.NINJA):
        hitpts = random() % 6
    else:                            # MAGE
        hitpts = random() % 4
    hitpts += 1
    hitpts += {3: -2, 4: -1, 5: -1, 16: 1, 17: 2, 18: 3}.get(
        char.attrib[Attrib.VITALITY], 0)
    return max(hitpts, 1)


def trylearn(g: Game, char) -> None:
    """TRYLEARN — chance to learn unknown spells in reachable groups."""
    learned = False

    def try2lrn(lo: int, hi: int, iqpiety_val: int) -> None:
        nonlocal learned
        splknown = any(char.spells_known[s] for s in range(lo, hi + 1))
        for s in range(lo, hi + 1):
            if not char.spells_known[s]:
                if (random() % 30) < iqpiety_val or not splknown:
                    learned = True
                    splknown = True
                    char.spells_known[s] = True

    for gi, (lo, hi) in enumerate(MAGE_GROUPS):
        if char.magesp[gi] > 0:
            try2lrn(lo, hi, char.attrib[Attrib.IQ])
    for gi, (lo, hi) in enumerate(PRIEST_GROUPS):
        if char.priestsp[gi] > 0:
            try2lrn(lo, hi, char.attrib[Attrib.PIETY])
    if learned:
        g.con.writeln("YOU LEARNED NEW SPELLS!!!!")
    setspels(char)


def gainlost(g: Game, char) -> None:
    """GAINLOST — attribute drift with age at level-up."""
    con = g.con
    names = ["STRENGTH", "I.Q.", "PIETY", "VITALITY", "AGILITY", "LUCK"]
    for ax in range(6):
        if (random() % 4) != 0:
            attrval = char.attrib[ax]
            if (random() % 130) < (char.age // 52):
                if attrval == 18 and (random() % 6) != 4:
                    pass
                else:
                    attrval -= 1
                    con.write("YOU LOST ")
                    con.writeln(names[ax])
                    if ax == Attrib.VITALITY and attrval == 2:
                        con.writeln("** YOU HAVE DIED OF OLD AGE **")
                        char.status = Status.LOST
                        char.hpleft = 0
                        return
            else:
                if attrval != 18:
                    attrval += 1
                    con.write("YOU GAINED ")
                    con.writeln(names[ax])
            char.attrib[ax] = attrval


def madelev(g: Game, char) -> None:
    """MADELEV — apply a level-up."""
    con = g.con
    con.writeln("YOU MADE A LEVEL!")
    char.charlev += 1
    if char.charlev > char.maxlevac:
        char.maxlevac = char.charlev
    setspels(char)
    trylearn(g, char)
    gainlost(g, char)
    newhpmax = sum(morehp(char) for _ in range(char.charlev))
    if char.cclass == CClass.SAMURAI:
        newhpmax += morehp(char)
    if newhpmax <= char.hpmax:
        newhpmax = char.hpmax + 1
    char.hpmax = newhpmax


def chnewlev(g: Game, char) -> None:
    """CHNEWLEV — check for (and apply) a pending level-up."""
    con = g.con
    expnxtlv = g.exp_for_next_level(char)
    if expnxtlv <= char.exp:
        madelev(g, char)
    else:
        con.write("YOU NEED ")
        con.write(str(expnxtlv - char.exp))
        con.writeln(" MORE")
        con.writeln("EXPERIENCE POINTS TO MAKE LEVEL")


# ---- the CASTLE segment -------------------------------------------------------

def charinfo(g: Game, charx: int) -> None:
    """CHARINFO — one party-roster status line."""
    con = g.con
    c = g.charactr[charx]
    con.gotoxy(0, 5 + charx)
    con.write(chr(29))
    con.write_num(charx + 1, 2)
    con.write(" ")
    con.write(c.name)
    con.gotoxy(19, 5 + charx)
    con.write(g.scn.align_names[c.align][:1])
    con.write("-")
    con.write(g.scn.class_names[c.cclass][:3])
    con.write(" ")
    if c.armorcl > -10:
        con.write_num(c.armorcl, 2)
    else:
        con.write("LO")
    con.write_num(c.hpleft, 5)
    con.write(" ")
    if c.status == Status.OK:
        if c.lostxyl[0] != 0:        # POISNAMT[1]
            con.writeln("POISON")
        else:
            con.write_num(c.hpmax, 4)
            con.writeln()
    else:
        con.writeln(g.scn.status_names[c.status])


def dsptitle(g: Game, titlestr: str) -> None:
    g.con.gotoxy(0, 1)
    g.con.write("! CASTLE")
    g.con.write(titlestr, 30)
    g.con.write(" !")


def dspparty(g: Game, title: str) -> None:
    con = g.con
    con.gotoxy(0, 0)
    con.writeln("+--------------------------------------+")
    dsptitle(g, title)
    con.writeln()
    con.writeln("+----------- CURRENT PARTY: -----------+")
    con.writeln()
    con.writeln(" # CHARACTER NAME  CLASS AC HITS STATUS")
    for charx in range(6):
        if charx < g.partycnt:
            charinfo(g, charx)
        else:
            con.writeln(chr(29))
    con.writeln("+--------------------------------------+")
    con.write(chr(11))


def castle(g: Game) -> None:  # noqa: C901 — mirrors the Pascal structure
    con = g.con
    prtyalgn = Align.NEUTRAL

    def getalign() -> None:
        nonlocal prtyalgn
        prtyalgn = Align.NEUTRAL
        for i in range(g.partycnt):
            if g.charactr[i].align != Align.NEUTRAL:
                prtyalgn = g.charactr[i].align

    def gilgmenu() -> None:
        con.gotoxy(0, 13)
        con.write(chr(11))
        con.write("YOU MAY ")
        if g.partycnt < 6:
            con.write("A)DD A MEMBER")
            con.writeln("" if g.partycnt == 0 else ",")
            con.write(" ", 8)
        if g.partycnt > 0:
            con.writeln("R)EMOVE A MEMBER,")
            con.write(" ", 8)
            con.writeln("#) SEE A MEMBER,")
        else:
            con.writeln(chr(29))
            con.writeln(chr(29))
        con.writeln()
        con.writeln("OR PRESS [RETURN] TO LEAVE")
        con.write(chr(11))

    def addparty() -> None:
        try:
            con.gotoxy(0, 19)
            con.write("WHO WILL JOIN ? >")
            charname = g.getline()
            if charname == "" or len(charname) > 15:
                return
            chari = -1
            for i in range(g.scn.roster_size):
                rec = g.get_char(i)
                if rec.name == charname and rec.status != Status.LOST:
                    chari = i
                    break
            if chari < 0:
                g.centstr("** WHO? **")
                raise _ExitAddParty
            rec = g.get_char(chari)
            if rec.in_maze or rec.lostxyl[2] != 0:
                g.centstr("** OUT **")
                raise _ExitAddParty
            if (prtyalgn != Align.NEUTRAL and rec.align != Align.NEUTRAL
                    and prtyalgn != rec.align):
                g.centstr("** BAD ALIGNMENT **")
                raise _ExitAddParty
            g.charactr[g.partycnt] = rec
            g.chardisk[g.partycnt] = chari
            g.charactr[g.partycnt].in_maze = True
            g.put_char(g.charactr[g.partycnt], chari)
            g.partycnt += 1
            getalign()
            charinfo(g, g.partycnt - 1)
        except _ExitAddParty:
            pass

    def remove() -> None:
        chari = g.getcharx(False, "WHO WILL LEAVE")
        if chari < 0 or chari == g.partycnt:
            return
        g.charactr[chari].in_maze = False
        g.put_char(g.charactr[chari], g.chardisk[chari])
        for x in range(chari + 1, g.partycnt):
            g.charactr[x - 1] = g.charactr[x]
            g.chardisk[x - 1] = g.chardisk[x]
        g.partycnt -= 1
        getalign()
        dspparty(g, "TAVERN")

    def exitcasl() -> None:
        n = ord(g.inchar) - ord("1")
        if n < 0 or n >= g.partycnt:
            return
        g.llbase04 = n
        g.mazelev = -1
        g.xgoto = XGoto.XINSPECT
        raise ExitSegment

    def gilgamsh() -> None:
        getalign()
        dsptitle(g, "TAVERN")
        try:
            while True:
                gilgmenu()
                con.gotoxy(41, 0)
                g.getkey()
                if g.inchar == CR:
                    raise _ExitGilgamsh
                if g.inchar == "A" and g.partycnt < 6:
                    addparty()
                elif g.inchar == "R" and g.partycnt > 0:
                    remove()
                elif g.inchar in "123456" and g.partycnt > 0:
                    exitcasl()
        except _ExitGilgamsh:
            pass

    # -- Adventurer's Inn -----------------------------------------------------

    def advntinn() -> None:
        partyx = -1

        def getwho() -> None:
            nonlocal partyx
            dsptitle(g, "INN")
            con.gotoxy(0, 13)
            con.write(chr(11))
            partyx = g.getcharx(False, "WHO WILL STAY")
            if partyx < 0:
                raise _ExitAdvntInn

        def innmenu() -> None:
            c = g.charactr[partyx]
            con.gotoxy(0, 13)
            con.write(chr(11))
            con.write("   WELCOME ")
            con.write(c.name)
            con.writeln(". WE HAVE:")
            con.writeln()
            con.writeln("[A] THE STABLES (FREE!)")
            con.writeln("[B] COTS. 10 GP/WEEK.")
            con.writeln("[C] ECONOMY ROOMS. 50 GP/WEEK.")
            con.writeln("[D] MERCHANT SUITES. 200 GP/WEEK.")
            con.writeln("[E] ROYAL SUITES. 500 GP/WEEK.")
            con.writeln()
            con.writeln("[G] POOL PARTY GOLD.")      # WC040
            con.writeln()
            con.write("    OR [RETURN] TO LEAVE")

        def takenap(hpadd: int, goldamt: int) -> None:
            c = g.charactr[partyx]
            con.gotoxy(0, 13)
            con.write(chr(11))
            if goldamt > 0:
                while (c.gold >= goldamt and c.hpleft < c.hpmax
                        and not con.keyavail()):
                    # HEALHP
                    con.gotoxy(0, 13)
                    c.hpleft = min(c.hpleft + hpadd, c.hpmax)
                    c.gold = clamp_long(c.gold - goldamt)
                    c.age += 1        # a week passes per heal tick
                    con.write(c.name)
                    con.writeln(" IS HEALING UP")
                    con.writeln()
                    con.writeln()
                    con.write("         HIT POINTS (")
                    con.write_num(c.hpleft)
                    con.write("/")
                    con.write_num(c.hpmax)
                    con.write(")")
                    con.writeln()
                    con.writeln()
                    con.write("               GOLD  ")
                    con.write_num(c.gold, 12)
                    con.gotoxy(41, 10)
                    time.sleep(0.02)
            else:
                con.write(c.name)
                con.writeln(" IS NAPPING")
            if con.keyavail():
                con.gotoxy(41, 0)
                g.getkey()
            con.gotoxy(0, 13)
            con.write(chr(11))
            chnewlev(g, c)
            setspels(c)
            con.gotoxy(0, 23)
            con.write("PRESS [RETURN] TO LEAVE")
            con.gotoxy(41, 0)
            while g.getkey() != CR:
                pass
            g.inchar = chr(0)

        try:
            while True:
                getwho()
                if g.charactr[partyx].status == Status.OK:
                    while True:
                        innmenu()
                        con.gotoxy(41, 0)
                        g.getkey()
                        if g.inchar == "A":
                            takenap(0, 0)
                        elif g.inchar == "B":
                            takenap(1, 10)
                        elif g.inchar == "C":
                            takenap(3, 50)
                        elif g.inchar == "D":
                            takenap(7, 200)
                        elif g.inchar == "E":
                            takenap(10, 500)
                        elif g.inchar == "G":
                            g.pool_all_gold(partyx)   # WC040
                        charinfo(g, partyx)
                        if (g.inchar == CR
                                or g.charactr[partyx].status != Status.OK):
                            break
        except _ExitAdvntInn:
            pass

    # -- destinations -----------------------------------------------------------

    def goboltac() -> None:
        dsptitle(g, "SHOP")
        g.xgoto = XGoto.XBOLTAC
        g.xgoto2 = XGoto.XBOLTAC
        raise ExitSegment

    def gotemple() -> None:
        dsptitle(g, "TEMPLE")
        g.xgoto = XGoto.XCANT
        g.xgoto2 = XGoto.XBOLTAC
        raise ExitSegment

    def extcastl() -> None:
        dsptitle(g, "EXIT")
        g.xgoto = XGoto.XEDGTOWN
        raise ExitSegment

    def market_menu() -> None:      # P010A26
        con.gotoxy(0, 13)
        con.write(chr(11))
        con.write(" ", 13)
        con.writeln("YOU MAY GO TO:")
        con.writeln()
        # WC004: G)ILGAMESH'S
        con.writeln("THE A)DVENTURER'S INN, G)ILGAMESH'S")
        con.writeln("TAVERN, B)OLTAC'S TRADING POST, THE")
        con.writeln("TEMPLE OF C)ANT, OR THE E)DGE OF TOWN.")

    # -- CASTLE mainline ----------------------------------------------------------

    g.acmod2 = 0
    g.light = 0
    g.chstalrm = 0
    g.attk012 = 0
    g.fizzles = 0
    con.textmode()
    if g.xgoto2 != XGoto.XBOLTAC:
        dspparty(g, "")
    g.xgoto2 = XGoto.XGILGAMS
    if g.xgoto == XGoto.XGILGAMS:
        gilgamsh()
    while True:
        dsptitle(g, "MARKET")
        market_menu()
        while True:
            while True:
                con.gotoxy(41, 0)
                g.getkey()
                if g.inchar in ("A", "G", "B", "C", "E"):
                    break
            if g.partycnt > 0 or g.inchar in ("E", "G"):
                break
        if g.inchar == "G":
            gilgamsh()
        elif g.inchar == "A":
            advntinn()
        elif g.inchar == "C":
            gotemple()
        elif g.inchar == "B":
            goboltac()
        elif g.inchar == "E":
            extcastl()
