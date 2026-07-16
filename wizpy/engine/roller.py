"""SEGMENT PROCEDURE ROLLER — the Training Grounds (Wiz1C/ROLLER.TEXT).

Character creation, inspection, deletion, reroll, class change.
Fixes carried over: WC019/WC030 (ninja requirements 15), WC032
(roster 'OUT' check uses LOCATION[3]).
"""

from __future__ import annotations

from wizpy.engine.game import ExitSegment, Game
from wizpy.engine.rng import random
from wizpy.engine.types import (
    Align, Attrib, CClass, Character, Race, Status, XGoto,
)
from wizpy.ui.console import CR, ESC


class _ExitMakechar(Exception):
    pass


class _ExitCreate(Exception):
    pass


class _ExitTraining(Exception):
    pass


# Base attributes per race (SETBASE) — S, I, P, V, A, L
BASEATTR_BY_RACE = {
    Race.HUMAN:  [8, 8, 5, 8, 8, 9],
    Race.ELF:    [7, 10, 10, 6, 9, 6],
    Race.DWARF:  [10, 7, 10, 10, 5, 6],
    Race.GNOME:  [7, 7, 10, 8, 10, 7],
    Race.HOBBIT: [5, 7, 7, 6, 10, 15],
}


def gtchglst(sixattr2: list[int], align: Align) -> dict[CClass, bool]:
    """GTCHGLST — which classes the attribute set qualifies for."""
    s, i, p, v, a, l = sixattr2
    chg = {
        CClass.FIGHTER: s >= 11,
        CClass.MAGE: i >= 11,
        CClass.PRIEST: p >= 11 and align != Align.NEUTRAL,
        CClass.THIEF: a >= 11 and align != Align.GOOD,
        CClass.BISHOP: i >= 12 and p >= 12 and align != Align.NEUTRAL,
        CClass.SAMURAI: (s >= 15 and i >= 11 and p >= 10 and v >= 14
                         and a >= 10 and align != Align.EVIL),
        CClass.LORD: (s >= 15 and i >= 12 and p >= 12 and v >= 15
                      and a >= 14 and l >= 15 and align == Align.GOOD),
        # WC030: ninja requirements 15 in all attributes (was 17)
        CClass.NINJA: (s >= 15 and i >= 15 and p >= 15 and v >= 15
                       and a >= 15 and l >= 15 and align == Align.EVIL),
    }
    return chg


def roller(g: Game) -> None:  # noqa: C901 — mirrors the Pascal structure
    con = g.con
    scn = g.scn

    charrec = Character()
    characx = -1
    charname = ""
    baseattr = [0] * 6
    sixattr2 = [0] * 6
    chg2lst: dict[CClass, bool] = {c: False for c in CClass}

    def setbase() -> None:
        nonlocal baseattr
        baseattr = list(BASEATTR_BY_RACE[charrec.race])

    # ---- MAKECHAR -----------------------------------------------------------

    def initchar() -> None:
        nonlocal charrec
        charrec = Character()
        charrec.name = charname
        charrec.age = (18 * 52) + (random() % 300)
        charrec.gold = 90 + (random() % 100)
        charrec.status = Status.OK
        charrec.luckskil = [16] * 5
        charrec.maxlevac = 1
        charrec.charlev = 1
        charrec.armorcl = 10

    def clr_from_15() -> None:      # P010B0B
        con.gotoxy(0, 15)
        con.write(chr(11))

    def clr_line_15() -> None:      # P010B0C
        con.gotoxy(0, 15)
        con.write(chr(29))

    def makemenu() -> None:
        con.write(chr(12))
        con.write("NAME ", 10)
        con.writeln(charrec.name)
        con.writeln("", 9)
        con.writeln("RACE", 9)
        con.writeln("POINTS", 9)
        con.writeln()
        con.writeln("STRENGTH", 9)
        con.writeln("I.Q.", 9)
        con.writeln("PIETY", 9)
        con.writeln("VITALITY", 9)
        con.writeln("AGILITY", 9)
        con.writeln("LUCK", 9)
        con.writeln()
        con.writeln("ALIGNMENT")
        con.writeln("CLASS", 9)
        con.writeln()

    def chosrace() -> None:
        clr_from_15()
        con.gotoxy(0, 17)
        for racei in range(Race.HUMAN, Race.HOBBIT + 1):
            con.write(chr(ord("@") + racei))
            con.write(") ")
            con.writeln(scn.race_names[racei])
        while True:
            clr_line_15()
            con.write("CHOOSE A RACE >")
            g.getkey()
            if "A" <= g.inchar <= "E":
                break
        con.gotoxy(10, 2)
        charrec.race = Race(Race.HUMAN + (ord(g.inchar) - ord("A")))
        con.write(scn.race_names[charrec.race])
        setbase()

    def givepts() -> None:
        nonlocal sixattr2, chg2lst
        ptsleft = 0
        canchg = False
        attribx = 0

        def ptsmenu() -> None:
            nonlocal ptsleft, sixattr2, attribx, canchg
            con.gotoxy(0, 15)
            con.write(chr(11))
            con.writeln("ENTER [+,-] TO ALTER A SCORE,")
            con.writeln("      [RET] TO GO TO NEXT SCORE,")
            con.writeln("      [ESC] TO GO ON WHEN POINTS USED UP")
            ptsleft = 7 + (random() % 4)
            while ptsleft < 20 and (random() % 11) == 10:
                ptsleft += 10
            sixattr2 = list(baseattr)
            for ax in range(6):
                con.gotoxy(10, 5 + ax)
                con.write_num(sixattr2[ax], 2)
            attribx = 0
            canchg = False

        ptsmenu()
        while True:
            con.gotoxy(13, 5 + attribx)
            con.write("<--")
            while True:
                con.gotoxy(10, 3)
                con.write_num(ptsleft, 2)
                con.gotoxy(41, 0)
                g.getkey()
                if (g.inchar in ("+", ";") and sixattr2[attribx] < 18
                        and ptsleft > 0):
                    sixattr2[attribx] += 1
                    ptsleft -= 1
                elif (g.inchar in ("-", "=")
                        and sixattr2[attribx] > baseattr[attribx]):
                    sixattr2[attribx] -= 1
                    ptsleft += 1
                if g.inchar in ("+", "-", ";", "="):
                    con.gotoxy(10, 5 + attribx)
                    con.write_num(sixattr2[attribx], 2)
                    chg2lst.update(gtchglst(sixattr2, charrec.align))
                    canchg = any(chg2lst.values())
                    for classx in CClass:
                        con.gotoxy(20, 5 + classx)
                        if chg2lst[classx]:
                            con.write(chr(ord("A") + classx))
                            con.write(") ")
                            con.write(scn.class_names[classx])
                        else:
                            con.write(chr(29))
                if g.inchar in (ESC, CR):
                    break
            if g.inchar == CR:
                con.gotoxy(13, 5 + attribx)
                con.write("   ")
                attribx = attribx + 1 if attribx < 5 else 0
            if g.inchar == ESC and canchg and ptsleft == 0:
                break

        while True:
            while True:
                clr_from_15()
                con.write("CHOOSE A CLASS >")
                g.getkey()
                if "A" <= g.inchar <= "H":
                    break
            classx = CClass(ord(g.inchar) - ord("A"))
            if chg2lst[classx]:
                break
        con.gotoxy(10, 13)
        con.write(scn.class_names[classx])
        charrec.cclass = classx
        charrec.attrib = list(sixattr2)

    def chosalig() -> None:
        clr_from_15()
        con.gotoxy(0, 17)
        for alignx in range(Align.GOOD, Align.EVIL + 1):
            con.write(chr(ord("@") + alignx))
            con.write(") ")
            con.writeln(scn.align_names[alignx])
        while True:
            clr_line_15()
            con.write("CHOOSE AN ALIGNMENT >")
            g.getkey()
            if "A" <= g.inchar <= "C":
                break
        charrec.align = {
            "A": Align.GOOD, "B": Align.NEUTRAL, "C": Align.EVIL,
        }[g.inchar]
        con.gotoxy(10, 12)
        con.write(scn.align_names[charrec.align])

    def keepchyn() -> None:
        while True:
            clr_from_15()
            con.write("KEEP THIS CHARACTER (Y/N)? >")
            g.getkey()
            if g.inchar in ("Y", "N"):
                break
        if g.inchar == "N":
            raise _ExitMakechar
        if charrec.cclass in (CClass.MAGE, CClass.BISHOP):
            charrec.spells_known[3] = True   # KATINO
            charrec.spells_known[1] = True   # HALITO
            charrec.magesp[0] = 2            # MAGESP[1] in Pascal (1-based)
        if charrec.cclass == CClass.PRIEST:
            charrec.spells_known[23] = True  # DIOS
            charrec.spells_known[24] = True  # BADIOS
            charrec.priestsp[0] = 2
        clshpmod = {
            CClass.FIGHTER: 10, CClass.LORD: 10,
            CClass.PRIEST: 8,
            CClass.THIEF: 6, CClass.BISHOP: 6, CClass.NINJA: 6,
            CClass.MAGE: 4,
            CClass.SAMURAI: 16,
        }[charrec.cclass]
        vithpmod = {3: -2, 4: -1, 5: -1, 16: 1, 17: 2, 18: 3}.get(
            charrec.attrib[Attrib.VITALITY], 0)
        clshpmod += vithpmod
        for _ in range(2):
            if (random() % 2) == 1:
                clshpmod = (9 * clshpmod) // 10
        if clshpmod < 2:
            clshpmod = 2
        charrec.hpmax = clshpmod
        charrec.hpleft = clshpmod

    def makechar() -> None:
        try:
            initchar()
            makemenu()
            chosrace()
            chosalig()
            givepts()
            keepchyn()
            g.put_char(charrec, characx)
        except _ExitMakechar:
            pass

    # ---- CREATE -------------------------------------------------------------

    def create() -> None:
        nonlocal characx, charrec
        try:
            characx = -1
            for i in range(scn.roster_size):
                if characx < 0:
                    charrec = g.get_char(i)
                    if charrec.status == Status.LOST:
                        characx = i
            if characx == -1:
                con.writeln()
                con.writeln()
                con.writeln("THERE IS NO ROOM LEFT - TRY DELETING")
                con.writeln()
                con.writeln("PRESS ANY KEY TO CONTINUE")
                con.gotoxy(41, 0)
                g.getkey()
                raise _ExitCreate
            con.writeln()
            con.writeln()
            con.writeln("THAT CHARACTER DOES NOT EXIST. DO YOU")
            con.write("WANT TO CREATE IT (Y/N) ?> ")
            while True:
                con.write(chr(8))
                g.getkey()
                if g.inchar in ("Y", "N"):
                    break
            if g.inchar == "N":
                raise _ExitCreate
            makechar()
        except _ExitCreate:
            pass

    # ---- DSP20NM (roster) -----------------------------------------------------

    def dsp20nm() -> None:
        nonlocal charrec
        con.write(chr(12))
        con.writeln("NAMES IN USE:")
        con.writeln("-" * 40)
        linecnt = 0
        for i in range(scn.roster_size):
            charrec = g.get_char(i)
            if charrec.status != Status.LOST:
                linecnt += 1
                con.gotoxy(0, linecnt + 1)
                con.write(charrec.name)
                con.write(" LEVEL ")
                con.write_num(charrec.charlev)
                con.write(" ")
                con.write(scn.race_names[charrec.race])
                con.write(" ")
                con.write(scn.class_names[charrec.cclass])
                con.write(" (")
                con.write(scn.status_names[charrec.status])
                con.write(")")
                # WC032: LOCATION[3] (the level), not LOCATION[1]
                if charrec.in_maze or charrec.lostxyl[2] != 0:
                    con.write(" OUT")
        con.gotoxy(0, 22)
        con.writeln("-" * 40)
        con.write("YOU MAY L)EAVE WHEN READY")
        while True:
            con.gotoxy(41, 0)
            g.getkey()
            if g.inchar == "L":
                break
        g.inchar = chr(0)

    # ---- TRAINING -------------------------------------------------------------

    def losechar() -> None:
        charrec.status = Status.LOST
        charrec.in_maze = False
        g.put_char(charrec, characx)

    def inspect() -> None:
        g.partycnt = 1
        g.charactr[0] = charrec
        g.chardisk[0] = characx
        g.xgoto = XGoto.XINSPCT3
        raise ExitSegment

    def rusureyn(delstr: str) -> None:
        while True:
            con.write(chr(12))
            con.write("ARE YOU SURE YOU WANT TO ")
            con.write(delstr)
            con.write(" (Y/N) ?")
            g.getkey()
            if g.inchar in ("Y", "N"):
                return

    def delchar() -> None:
        rusureyn("DELETE")
        if g.inchar == "N":
            return
        losechar()
        raise _ExitTraining

    def chgclass() -> None:
        nonlocal sixattr2
        con.gotoxy(0, 2)
        con.writeln(chr(11))
        sixattr2 = list(charrec.attrib)
        chg2lst.update(gtchglst(sixattr2, charrec.align))
        for classx in CClass:
            if chg2lst[classx] and classx != charrec.cclass:
                con.write(chr(ord("A") + classx))
                con.write(") ")
                con.writeln(scn.class_names[classx])
        con.writeln()
        con.writeln("PRESS [LETTER] TO CHANGE CLASS")
        con.writeln("[RET] TO NOT CHANGE CLASS", 34)
        while True:
            while True:
                con.gotoxy(41, 0)
                g.getkey()
                if g.inchar == CR or "A" <= g.inchar <= "H":
                    break
            if g.inchar == CR:
                return
            classx = CClass(ord(g.inchar) - ord("A"))
            if chg2lst[classx] and classx != charrec.cclass:
                break
        setbase()
        charrec.attrib = list(baseattr)
        charrec.cclass = classx
        charrec.charlev = 1
        charrec.exp = 0
        charrec.age = charrec.age + 52 * (random() % 3) + 252
        if classx == CClass.MAGE:
            charrec.spells_known[3] = True    # KATINO
        elif classx == CClass.PRIEST:
            charrec.spells_known[23] = True   # DIOS
        charrec.magesp = [0] * 7
        charrec.priestsp = [0] * 7
        for p in charrec.possessions:
            if not p.cursed:
                p.equipped = False
        g.put_char(charrec, characx)

    def training() -> None:
        nonlocal charrec, characx
        g.partycnt = 0
        if g.xgoto == XGoto.XBCK2ROL:
            g.xgoto = XGoto.XTRAININ
            charrec = g.charactr[0]
            characx = g.chardisk[0]
        try:
            while True:
                con.write(chr(12))
                con.write(charrec.name)
                con.write(" LEVEL ")
                con.write_num(charrec.charlev)
                con.write(" ")
                con.write(scn.race_names[charrec.race])
                con.write(" ")
                con.write(scn.class_names[charrec.cclass])
                con.write(" (")
                con.write(scn.status_names[charrec.status])
                con.writeln(")")
                con.writeln()
                con.writeln("YOU MAY I)NSPECT THIS CHARACTER,")
                con.writeln("D)ELETE  THIS CHARACTER,", 32)
                con.writeln("R)EROLL  THIS CHARACTER,", 32)
                con.writeln("C)HANGE  CLASS, OR", 26)
                con.writeln("  PRESS [RET] TO LEAVE")
                con.gotoxy(41, 0)
                g.getkey()
                if g.inchar == CR:
                    return
                if g.inchar == "I":
                    inspect()
                elif g.inchar == "D":
                    delchar()
                elif g.inchar == "C":
                    chgclass()
                elif g.inchar == "R":
                    rusureyn("REROLL")
                    if g.inchar == "Y":
                        nonlocal_charname_reroll()
        except _ExitTraining:
            pass

    def nonlocal_charname_reroll() -> None:
        nonlocal charname
        charname = charrec.name
        losechar()
        makechar()

    # ---- ROLLER mainline --------------------------------------------------------

    if g.xgoto == XGoto.XBCK2ROL:
        training()
    while True:
        con.write(chr(12))
        con.write(" ", 12)
        con.writeln("TRAINING GROUNDS")
        con.writeln()
        con.writeln("YOU MAY ENTER A CHARACTER NAME TO ADD,")
        con.write(" ", 8)
        con.writeln("INSPECT OR EDIT,")
        con.writeln()
        con.write(" ", 8)
        con.writeln('"*ROSTER" TO SEE ROSTER,')
        con.writeln()
        con.writeln("OR PRESS [RET] FOR CASTLE.", 33)
        while True:
            con.gotoxy(13, 9)
            con.write(chr(11))
            con.write("NAME >")
            charname = g.getline()
            if charname == "":
                con.write(chr(12))
                g.xgoto = XGoto.XCASTLE
                raise ExitSegment
            if len(charname) <= 15:
                break
        if charname == "*ROSTER":
            dsp20nm()
        else:
            characx = -1
            for i in range(scn.roster_size):
                if characx < 0:
                    charrec = g.get_char(i)
                    if (charrec.status != Status.LOST
                            and charrec.name == charname):
                        characx = i
            if characx < 0:
                create()
            else:
                training()
