"""SEGMENT PROCEDURE CAMP — camp/inspect, camp spellcasting, trade, disband.

From Wiz1C/CAMP.TEXT + CAMP2.TEXT.
Fixes carried: WC017 (refresh items after use), WC026 ('BAD AMOUNT'),
WC029 (cannot-cast guards), WC038 (live gold/HP/status refresh),
WC040 (pool/divide gold).  CALFO is disabled in camp (hash 0), and
KANDI uses the corrected hash (1185).
"""

from __future__ import annotations

from wizpy.engine.game import ExitSegment, Game
from wizpy.engine.rng import random
from wizpy.engine.types import (
    Attrib, CClass, Status, XGoto, clamp_long,
)
from wizpy.ui.console import CR


def spell_hash(name: str) -> int:
    """The CASTSPEL hash: length + sum((ord(ch)-64)^2 * position)."""
    h = len(name)
    for i, ch in enumerate(name.upper(), start=1):
        v = ord(ch) - 64
        h += v * v * i
    return h


# hash constants as in CAMP.TEXT (CALFO deliberately 0 = uncastable in camp)
H_DIOS = spell_hash("DIOS")
H_MILWA = spell_hash("MILWA")
H_DUMAPIC = spell_hash("DUMAPIC")
H_KANDI = spell_hash("KANDI")          # 1185 — v3.2 corrected value
H_LOMILWA = spell_hash("LOMILWA")
H_LATUMOFIS = spell_hash("LATUMOFIS")
H_DIALKO = spell_hash("DIALKO")
H_DIAL = spell_hash("DIAL")
H_MAPORFIC = spell_hash("MAPORFIC")
H_DIALMA = spell_hash("DIALMA")
H_DI = spell_hash("DI")
H_MADI = spell_hash("MADI")
H_KADORTO = spell_hash("KADORTO")
H_MALOR = spell_hash("MALOR")


class _ExitCamp(ExitSegment):
    pass


class _ExitCastspel(Exception):
    pass


class _ExitUseItem(Exception):
    pass


class _ExitDropItem(Exception):
    pass


class _ExitIdentify(Exception):
    pass


class _ExitDoTrade(Exception):
    pass


class _ExitCampDo(Exception):
    pass


class _ExitDisband(Exception):
    pass


def camp(g: Game) -> None:  # noqa: C901 — mirrors the Pascal structure
    con = g.con
    con.textmode()

    dispstat = True
    campchar = 0

    def aastraa(s: str) -> None:
        g.centstr(f"** {s} **")

    # ---- INSPECT ------------------------------------------------------------

    def dspspels() -> None:
        c = g.charactr[campchar]
        # WC038 — live gold/HP/status
        con.gotoxy(24, 2)
        con.write_num(c.gold)
        con.gotoxy(24, 6)
        con.write_num(c.hpleft, 3)
        con.gotoxy(24, 7)
        con.write(g.scn.status_names[c.status])
        con.write(" & POISONED" if c.lostxyl[0] > 0 else "           ")
        con.gotoxy(0, 9)
        con.write(" ", 7)
        con.write(" MAGE ")
        con.write("/".join(str(n) for n in c.magesp))
        con.writeln()
        con.write(" ", 6)
        con.write("PRIEST ")
        con.write("/".join(str(n) for n in c.priestsp))

    def dspitems() -> None:
        c = g.charactr[campchar]
        con.gotoxy(0, 12)
        con.write("*=EQUIP, -=CURSED, ?=UNKNOWN, #=UNUSABLE")
        for itemy in range(14, 18):
            con.gotoxy(0, itemy)
            con.write(chr(29))
        if not c.possessions:
            return
        for itemx, poss in enumerate(c.possessions, start=1):
            con.gotoxy(20 - 20 * (itemx % 2), 14 + (itemx - 1) // 2)
            obj = g.scn.objects[poss.eqindex]
            con.write(str(itemx))
            con.write(")")
            if poss.equipped:
                con.write("-" if obj.cursed else "*")
            elif poss.identified:
                con.write(" " if obj.classuse[c.cclass] else "#")
            else:
                con.write("?")
            con.write(obj.name if poss.identified else obj.name_unknown)

    def dspstats() -> None:
        c = g.charactr[campchar]
        con.write(chr(12))
        con.write(c.name)
        con.write(" ")
        if c.lostxyl[3] > 0:
            # CHEVRONS
            con.write('"')
            for indx in range(16):
                if (c.lostxyl[3] >> indx) & 1:
                    con.write('>!$#&*<?BCPKODG@'[indx])
            con.write('" ')
        con.write(g.scn.race_names[c.race])
        con.write(" ")
        con.write(g.scn.align_names[c.align][:1])
        con.write("-")
        con.write(g.scn.class_names[c.cclass])
        con.writeln()
        con.writeln()
        con.write("STRENGTH", 12)
        con.write_num(c.attrib[Attrib.STRENGTH], 3)
        con.write("GOLD ", 9)
        con.write_num(c.gold)
        con.writeln()
        con.write("I.Q.", 12)
        con.write_num(c.attrib[Attrib.IQ], 3)
        con.write("EXP ", 9)
        con.write_num(c.exp)
        con.writeln()
        con.write("PIETY", 12)
        con.write_num(c.attrib[Attrib.PIETY], 3)
        con.writeln()
        con.write("VITALITY", 12)
        con.write_num(c.attrib[Attrib.VITALITY], 3)
        con.write("LEVEL ", 9)
        con.write_num(c.charlev, 3)
        con.write("AGE ", 9)
        con.write_num(c.age // 52, 3)
        con.writeln()
        con.write("AGILITY", 12)
        con.write_num(c.attrib[Attrib.AGILITY], 3)
        con.write("HITS ", 9)
        con.write_num(c.hpleft, 3)
        con.write("/")
        con.write_num(c.hpmax, 3)
        con.write("AC", 4)
        con.write_num(c.armorcl - g.acmod2, 4)
        con.writeln()
        con.write("LUCK", 12)
        con.write_num(c.attrib[Attrib.LUCK], 3)
        con.write("STATUS ", 9)
        con.write(g.scn.status_names[c.status])
        if c.lostxyl[0] > 0:
            con.write(" & POISONED")
        con.writeln()
        dspspels()
        dspitems()

    # ---- CASTSPEL -------------------------------------------------------------

    def castspel(spelhash: int) -> None:
        nonlocal dispstat
        dispstat = False
        use_item = spelhash > 0
        healme = -1
        c = g.charactr[campchar]

        def exitcast(s: str) -> None:
            aastraa(s)
            dspspels()
            raise _ExitCastspel

        def healwho() -> None:
            nonlocal healme
            healme = g.getcharx(True, "CAST ON WHO")
            if healme == -1:
                exitcast("NOT IN THE PARTY")

        def chkspcnt(priestgr: int, spellidx: int) -> None:
            if use_item:
                return
            if (c.priestsp[priestgr - 1] <= 0
                    or not c.spells_known[spellidx]):
                exitcast("YOU CANNOT CAST IT")   # WC029

        def decpriest(priestgr: int) -> None:
            if not use_item:
                c.priestsp[priestgr - 1] -= 1
            if g.fizzles > 0:
                exitcast("SPELL HAS NO EFFECT")

        def doheal(hptries: int, maxhptry: int, priestgr: int,
                   spellidx: int) -> None:
            chkspcnt(priestgr, spellidx)
            healwho()
            decpriest(priestgr)
            target = g.charactr[healme]
            hphealed = 0
            if hptries == -1:              # MADI
                hphealed = target.hpmax
                target.lostxyl[0] = 0
                if target.status < Status.DEAD:
                    target.status = Status.OK
            else:
                for _ in range(hptries):
                    hphealed += (random() % maxhptry) + 1
            target.hpleft = min(target.hpleft + hphealed, target.hpmax)
            con.gotoxy(0, 23)
            con.write("CURED ")
            con.write_num(hphealed)
            con.write(" HP - NOW ")
            con.write_num(target.hpleft)
            con.write("/")
            con.write_num(target.hpmax)
            con.gotoxy(41, 0)
            g.pause2()
            dspspels()
            raise _ExitCastspel

        def dodikado(dikadoxx: int) -> None:
            chkspcnt(dikadoxx, 43 if dikadoxx == 5 else 50)
            healwho()
            decpriest(dikadoxx)
            target = g.charactr[healme]

            def dikadort() -> None:
                if (random() % 100) <= 4 * target.attrib[Attrib.VITALITY]:
                    target.status = Status.OK
                    target.hpleft = 1 if dikadoxx == 5 else target.hpmax
                    if target.attrib[Attrib.VITALITY] == 3:
                        target.status = Status.LOST
                    else:
                        target.attrib[Attrib.VITALITY] -= 1
                if target.status == Status.OK:
                    exitcast("EXCELSIOR")
                else:
                    target.status = Status(target.status + 1)
                    exitcast("OOPPS!")

            if dikadoxx == 5:              # DI
                if target.status == Status.DEAD:
                    dikadort()
                elif target.status == Status.ASHES:
                    exitcast('"KADORTO" NEEDED')
            else:                          # KADORTO
                if target.status in (Status.DEAD, Status.ASHES):
                    dikadort()
                elif target.status == Status.LOST:
                    exitcast("LOST")
            exitcast("NOT DEAD")

        def dodumapi() -> None:
            if not use_item:
                if c.magesp[0] == 0 or not c.spells_known[4]:
                    exitcast("YOU CANNOT CAST IT")   # WC029
            if g.fizzles > 0:
                exitcast("SPELL FAILS")
            if not use_item:
                c.magesp[0] -= 1
            g.llbase04 = campchar
            g.base12_gotox = XGoto.XGILGAMS
            g.xgoto = XGoto.XCAMPSTF
            raise _ExitCamp

        def domalor() -> None:
            if not use_item:
                if c.magesp[6] == 0 or not c.spells_known[19]:
                    exitcast("YOU CANNOT CAST IT")   # WC029
            if g.fizzles > 0:
                exitcast("SPELL FAILS")
            if not use_item:
                c.magesp[6] -= 1
            g.llbase04 = campchar
            g.base12_gotox = XGoto.XINSPECT
            g.xgoto = XGoto.XCAMPSTF
            raise _ExitCamp

        def dokandi() -> None:
            nonlocal dispstat
            chkspcnt(5, 42)
            decpriest(5)
            dispstat = True
            g.llbase04 = campchar
            g.base12_gotox = XGoto.XCASTLE
            g.xgoto = XGoto.XCAMPSTF
            raise _ExitCamp

        try:
            if spelhash == -1:
                con.gotoxy(0, 18)
                con.write(chr(11))
                con.write("WHAT SPELL ? >", 24)
                spelname = g.getline()
                spelhash = spell_hash(spelname)
            con.gotoxy(41, 0)

            if spelhash == H_DIOS:
                doheal(1, 8, 1, 23)
            elif spelhash == H_MILWA:
                chkspcnt(1, 25)
                decpriest(1)
                g.light = 15 + (random() % 15)
            elif spelhash == H_DUMAPIC:
                dodumapi()
            elif spelhash == H_KANDI:
                dokandi()
            elif spelhash == H_LOMILWA:
                chkspcnt(3, 31)
                decpriest(3)
                g.light = 32000
            elif spelhash == H_LATUMOFIS:
                chkspcnt(4, 37)
                healwho()
                decpriest(4)
                g.charactr[healme].lostxyl[0] = 0
            elif spelhash == H_DIALKO:
                chkspcnt(3, 32)
                healwho()
                decpriest(3)
                if g.charactr[healme].status in (Status.PLYZE,
                                                 Status.ASLEEP):
                    g.charactr[healme].status = Status.OK
            elif spelhash == H_DIAL:
                doheal(2, 8, 4, 35)
            elif spelhash == H_MAPORFIC:
                chkspcnt(4, 38)
                decpriest(4)
                g.acmod2 = 2
            elif spelhash == H_DIALMA:
                doheal(3, 8, 5, 39)
            elif spelhash == H_DI:
                dodikado(5)
            elif spelhash == H_MADI:
                doheal(-1, -1, 6, 46)
            elif spelhash == H_KADORTO:
                dodikado(7)
            elif spelhash == H_MALOR:
                domalor()
            else:
                exitcast("WHAT?")
            exitcast("DONE!")
        except _ExitCastspel:
            pass

    # ---- USEITEM / DROPITEM / IDENTIFY / DOTRADE --------------------------------

    def useitem() -> None:
        nonlocal dispstat
        dispstat = False
        c = g.charactr[campchar]
        try:
            while True:
                con.gotoxy(0, 18)
                con.write(chr(11))
                con.write("USE ITEM (0=EXIT) ? >")
                g.getkey()
                con.writeln()
                itemx = ord(g.inchar) - ord("0")
                if itemx == 0:
                    return
                if 0 < itemx <= len(c.possessions):
                    break
            poss = c.possessions[itemx - 1]
            theitem = g.scn.objects[poss.eqindex]
            if theitem.spellpwr == 0:
                aastraa("POWERLESS")
                raise _ExitUseItem
            from wizpy.engine.types import ObjType
            if theitem.objtype != ObjType.SPECIAL and not poss.equipped:
                aastraa("NOT EQUIPPED")
                raise _ExitUseItem
            if (random() % 100) < theitem.chgchanc:
                poss.eqindex = theitem.changeto
            castspel(spell_hash(g.scn.spell_name[theitem.spellpwr]))
            dspitems()   # WC017
        except _ExitUseItem:
            pass

    def dropitem() -> None:
        nonlocal dispstat
        dispstat = False
        c = g.charactr[campchar]
        try:
            while True:
                con.gotoxy(0, 18)
                con.write(chr(11))
                con.write("DROP ITEM (0=EXIT) ? >")
                g.getkey()
                possi = ord(g.inchar) - ord("0")
                if possi == 0:
                    return
                if 0 < possi <= len(c.possessions):
                    break
            poss = c.possessions[possi - 1]
            if poss.cursed:
                aastraa("CURSED")
                raise _ExitDropItem
            if poss.equipped:
                aastraa("EQUIPPED")
                raise _ExitDropItem
            c.possessions.pop(possi - 1)
            dspitems()
            aastraa("DROPPED")
        except _ExitDropItem:
            pass

    def identify() -> None:
        nonlocal dispstat
        dispstat = False
        if g.charactr[campchar].cclass != CClass.BISHOP:
            aastraa("NOT BISHOP")
            return
        g.llbase04 = campchar
        g.base12_gotox = XGoto.XTRAININ
        g.xgoto = XGoto.XCAMPSTF
        raise _ExitCamp

    def dotrade() -> None:
        nonlocal dispstat
        dispstat = False
        c = g.charactr[campchar]
        try:
            while True:
                tradeto = g.getcharx(True, "TRADE WITH")
                if tradeto == -1:
                    return
                if tradeto != campchar:
                    break
            # TRADGOLD
            con.gotoxy(0, 18)
            con.write(chr(11))
            con.write("AMT OF GOLD ? >")
            goldstr = g.getline()
            if goldstr and (not goldstr.isdigit() or len(goldstr) > 12):
                aastraa("BAD AMOUNT")       # WC026
                raise _ExitDoTrade
            gold2tra = int(goldstr) if goldstr else 0
            if gold2tra > c.gold:
                aastraa("NOT ENOUGH $")
                raise _ExitDoTrade
            g.charactr[tradeto].gold = clamp_long(
                g.charactr[tradeto].gold + gold2tra)
            c.gold = clamp_long(c.gold - gold2tra)
            dspspels()   # WC038
            # TRADITEM
            while True:
                while True:
                    con.gotoxy(0, 18)
                    con.write(chr(11))
                    con.write("WHAT ITEM ([RET] EXITS) ? >")
                    g.getkey()
                    if g.inchar == CR:
                        return
                    itemx = ord(g.inchar) - ord("0")
                    if 0 < itemx <= len(c.possessions):
                        break
                if len(g.charactr[tradeto].possessions) == 8:
                    aastraa("FULL")
                    raise _ExitDoTrade
                poss = c.possessions[itemx - 1]
                if poss.cursed:
                    aastraa("CURSED")
                    raise _ExitDoTrade
                if poss.equipped:
                    aastraa("EQUIPPED")
                    raise _ExitDoTrade
                g.charactr[tradeto].possessions.append(poss)
                c.possessions.pop(itemx - 1)
                dspitems()
        except _ExitDoTrade:
            pass

    def divallg(char4gld: int) -> None:
        """DIVALLG (WC040) — pool then split evenly."""
        g.pool_all_gold(char4gld)
        gold2div = g.charactr[char4gld].gold // g.partycnt
        g.charactr[char4gld].gold -= gold2div * g.partycnt
        for i in range(g.partycnt):
            g.charactr[i].gold = clamp_long(g.charactr[i].gold + gold2div)

    # ---- CAMPDO / CAMPMENU ----------------------------------------------------

    def campdo() -> None:
        nonlocal dispstat
        c = g.charactr[campchar]
        # CAMPMENU
        if dispstat:
            dspstats()
        con.gotoxy(0, 18)
        if g.xgoto == XGoto.XINSPCT3:
            menutype = 0
        elif g.xgoto == XGoto.XINSPECT:
            menutype = 1
        elif c.status == Status.OK:
            menutype = 2
        else:
            menutype = 1

        def menulst4() -> None:
            con.write(chr(11))
            con.writeln("YOU MAY E)QUIP, D)ROP AN ITEM, T)RADE,")
            con.write(" ", 8)
            con.writeln("POOL G)OLD, DIV)IDE GOLD,")
            con.write(" ", 8)

        def menulst5() -> None:
            con.writeln("R)EAD SPELL BOOKS, OR L)EAVE.")

        if menutype == 2:
            menulst4()
            con.writeln("U)SE AN ITEM, I)DENTIFY AN ITEM,")
            con.write(" ", 8)
            con.writeln("CAST S)PELLS,")
            con.write(" ", 8)
            menulst5()
        elif menutype == 1:
            menulst4()
            menulst5()
        else:
            con.write(chr(11))
            con.write("YOU MAY ")
            menulst5()

        dispstat = True
        while True:
            con.gotoxy(41, 0)
            g.getkey()
            if g.inchar in ("R", "L"):
                break
            if menutype > 0 and g.inchar in ("T", "D", "E", "G", "V"):
                break
            if menutype > 1 and g.inchar in ("I", "S", "U"):
                break
        if g.inchar == "L":
            raise _ExitCampDo
        if g.inchar == "E":
            if menutype > 0:
                g.xgoto = XGoto.XEQPDSP
                g.llbase04 = campchar
                raise _ExitCamp
        elif g.inchar == "R":
            g.xgoto = XGoto.XCAMPSTF
            g.base12_gotox = XGoto.XDONE
            g.llbase04 = campchar
            raise _ExitCamp
        elif g.inchar == "D":
            if menutype > 0:
                dropitem()
        elif g.inchar == "G":
            if menutype > 0:
                g.pool_all_gold(campchar)   # WC040
        elif g.inchar == "V":
            if menutype > 0:
                divallg(campchar)           # WC040
        elif g.inchar == "I":
            if menutype == 2:
                identify()
        elif g.inchar == "S":
            if menutype == 2:
                castspel(-1)
        elif g.inchar == "U":
            if menutype == 2:
                useitem()
        elif g.inchar == "T":
            dotrade()

    def inspect() -> None:
        nonlocal campchar
        campchar = g.llbase04
        g.xgoto2 = g.xgoto
        con.write(chr(12))
        try:
            while True:
                campdo()
        except _ExitCampDo:
            pass
        con.write(chr(12))

    # ---- CAMPMEN2 / DISBAND ------------------------------------------------------

    def dsp1line(charx: int) -> None:
        c = g.charactr[charx]
        con.gotoxy(0, 3 + charx)
        con.write(chr(29))
        con.write_num(charx + 1, 2)
        con.write(" ")
        con.write(c.name)
        con.gotoxy(19, 3 + charx)
        con.write(g.scn.align_names[c.align][:1])
        con.write("-")
        con.write(g.scn.class_names[c.cclass][:3])
        con.write(" ")
        ac = c.armorcl - g.acmod2
        if ac > -10:
            con.write_num(ac, 2)
        else:
            con.write("LO")
        con.write_num(c.hpleft, 5)
        net = c.healpts - c.lostxyl[0]
        con.write("+" if net > 0 else ("-" if net < 0 else " "))
        if c.status == Status.OK:
            if c.lostxyl[0] != 0:
                con.writeln("POISON")
            else:
                con.write_num(c.hpmax, 4)
                con.writeln()
        else:
            con.writeln(g.scn.status_names[c.status])

    def campmen2() -> None:
        con.write(chr(12))
        con.writeln("CAMP", 22)
        con.writeln()
        con.writeln(" # CHARACTER NAME  CLASS AC HITS STATUS")
        for charx in range(g.partycnt):
            dsp1line(charx)
        con.gotoxy(0, 12)
        con.writeln("YOU MAY R)EORDER, E)QUIP, D)ISBAND,")
        con.write(" ", 8)
        con.writeln("#) TO INSPECT, OR")
        con.write(" ", 8)
        con.writeln("L)EAVE THE CAMP.")

    def disband() -> None:
        def confirm(nullre: str) -> None:
            con.write(chr(12))
            con.write(nullre)
            con.write("CONFIRM (Y/N) ?")
            while True:
                con.gotoxy(41, 0)
                g.getkey()
                if g.inchar in ("Y", "N"):
                    break
            if g.inchar == "N":
                raise _ExitDisband

        try:
            confirm("")
            confirm("RE-")
        except _ExitDisband:
            return
        for i in range(g.partycnt):
            c = g.charactr[i]
            c.in_maze = False
            c.lostxyl[0] = g.mazex
            c.lostxyl[1] = g.mazey
            c.lostxyl[2] = g.mazelev
            c.age += 25
            g.put_char(c, g.chardisk[i])
        g.llbase04 = -2
        g.xgoto = XGoto.XSCNMSG
        raise _ExitCamp

    # ---- CAMP mainline --------------------------------------------------------------

    try:
        dispstat = True
        if g.xgoto in (XGoto.XBCK2CMP, XGoto.XBK2CMP2):
            g.xgoto = g.xgoto2
            if g.xgoto == XGoto.XINSPCT2:
                inspect()
        if g.xgoto == XGoto.XINSPECT:
            inspect()
            g.xgoto = XGoto.XGILGAMS
            raise _ExitCamp
        if g.xgoto == XGoto.XINSPCT3:
            g.llbase04 = 0
            inspect()
            g.xgoto = XGoto.XBCK2ROL
            raise _ExitCamp

        while True:
            campmen2()
            con.gotoxy(41, 0)
            g.getkey()
            if "0" < g.inchar <= chr(ord("0") + g.partycnt):
                g.llbase04 = ord(g.inchar) - ord("1")
                inspect()
            elif g.inchar == "R":
                g.xgoto = XGoto.XREORDER
                raise _ExitCamp
            elif g.inchar == "L":
                g.xgoto = XGoto.XCMP2EQ6
                raise _ExitCamp
            elif g.inchar == "E":
                g.xgoto = XGoto.XEQPDSP
                g.llbase04 = -1
                raise _ExitCamp
            elif g.inchar == "D":
                disband()
    except _ExitCamp:
        raise
