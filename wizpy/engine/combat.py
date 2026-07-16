"""SEGMENT PROCEDURE COMBAT — the battle engine (Wiz1B/COMBAT1-5).

COMBAT:  mainline + CINIT (encounter setup, surprise, friendly check)
CUTIL:   per-round upkeep (HEAL), party/enemy windows, monster AI
         (ENATTACK), player orders (CACTION)
MELEE:   initiative-ordered resolution; SWINGASW (fight/breath/run/help/
         dispel) and CASTASPE (every combat spell effect)

Fixes carried: WC002/003/005/006/008/009/011/012/013/014/015/018 (hit
probability display), WC020 (show spell names), WC021, WC023 (no spells
in surprise round), WC027 (drain once per combat), WC029/030, WC035,
WC044 (show silenced), WC046 (monster call-for-help gated on surprise).

sppc flag indexes (see DATA-NOTES.md): 0 sleepable*, 1 can-run*, 2 poison
touch, 3 paralyze touch, 4 critical, 5 stone touch, 6 calls for help.
*The Pascal uses SPPC[0]=stone,1=poison,2=paralyze,3=critical,4=sleep,
5=run,6=help; monsters.json is stored in that original order via the
ABIL_MAP below matching gen_monsters.py.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from wizpy.engine import camp as camp_mod
from wizpy.engine.game import ExitSegment, Game
from wizpy.engine.rng import random
from wizpy.engine.types import (
    Attrib, CClass, Enemy, HPRec, Status, XGoto,
)
from wizpy.ui.console import CR

H = camp_mod.spell_hash
HALITO, MOGREF, KATINO, DUMAPIC = H("HALITO"), H("MOGREF"), H("KATINO"), \
    H("DUMAPIC")
DILTO, SOPIC = H("DILTO"), H("SOPIC")
MAHALITO, MOLITO = H("MAHALITO"), H("MOLITO")
MORLIS, DALTO, LAHALITO = H("MORLIS"), H("DALTO"), H("LAHALITO")
MAMORLIS, MAKANITO, MADALTO = H("MAMORLIS"), H("MAKANITO"), H("MADALTO")
LAKANITO, ZILWAN, MASOPIC, HAMAN = H("LAKANITO"), H("ZILWAN"), \
    H("MASOPIC"), H("HAMAN")
MALOR, MAHAMAN, TILTOWAI = H("MALOR"), H("MAHAMAN"), H("TILTOWAIT")
KALKI, DIOS, BADIOS, MILWA, PORFIC = H("KALKI"), H("DIOS"), H("BADIOS"), \
    H("MILWA"), H("PORFIC")
MATU, CALFO, MANIFO, MONTINO = H("MATU"), 0, H("MANIFO"), H("MONTINO")
LOMILWA, DIALKO, LATUMAPI, BAMATU = H("LOMILWA"), H("DIALKO"), \
    H("LATUMAPIC"), H("BAMATU")
DIAL, BADIAL, LATUMOFI, MAPORFIC = H("DIAL"), H("BADIAL"), \
    H("LATUMOFIS"), H("MAPORFIC")
DIALMA, BADIALMA, LITOKAN, KANDI = H("DIALMA"), H("BADIALMA"), \
    H("LITOKAN"), H("KANDI")
DI, BADI = H("DI"), H("BADI")
LORTO, MADI, MABADI, LOKTOFEI = H("LORTO"), H("MADI"), H("MABADI"), \
    H("LOKTOFEIT")
MALIKTO, KADORTO = H("MALIKTO"), H("KADORTO")

# original SPPC bit meanings (gen_monsters ABIL_MAP order:
# Sleep=0 Run=1 Poison=2 Paralyze=3 Critical=4 Stone=5 Call=6)
SP_SLEEP, SP_RUN, SP_POISON, SP_PLYZE, SP_CRIT, SP_STONE, SP_CALL = \
    0, 1, 2, 3, 4, 5, 6
# elemental resistance indexes (gen_monsters ELEM_MAP):
# 0 physical 1 fire 2 cold 3 poison 4 drain 5 stone 6 magic
EL_PHYS, EL_FIRE, EL_COLD, EL_POISON, EL_DRAIN, EL_STONE, EL_MAGIC = \
    range(7)


@dataclass
class Slot:
    """TEMP04 entry — one combatant's per-round state."""
    victim: int = 0
    spellhsh: int = 0
    agility: int = 0
    hpleft: int = 0
    armorcl: int = 0
    inaudcnt: int = 0
    status: Status = Status.OK


@dataclass
class Group:
    """TENEMY2 — party (index 0) or an enemy group (1-4)."""
    identifi: bool = False
    alivecnt: int = 0
    enmycnt: int = 0
    enemyid: int = -1
    temp04: list[Slot] = field(
        default_factory=lambda: [Slot() for _ in range(10)])
    b: Enemy = field(default_factory=Enemy)


class _ExitCombat(ExitSegment):
    pass


class _ExitCutil(Exception):
    pass


class _ExitCaction(Exception):
    pass


class _ExitGetSpell(Exception):
    pass


def calchp(rec: HPRec) -> int:
    """CALCHP/ENEMYCNT/CALCPTS — roll level d hpfac + hpminad."""
    pts = rec.hpminad
    for _ in range(rec.level):
        pts += (random() % max(rec.hpfac, 1)) + 1
    return pts


def combat(g: Game) -> None:  # noqa: C901 — mirrors the Pascal structure
    con = g.con.gfx
    scn = g.scn

    surprise = 0
    donefigh = False
    prebator = [0] * 6
    drained = [False] * 6
    battlerc = [Group() for _ in range(5)]

    def prname(groupi: int, charx: int) -> None:
        if groupi == 0:
            con.write(g.charactr[charx].name)
        elif battlerc[groupi].identifi:
            con.write(battlerc[groupi].b.name)
        else:
            con.write(battlerc[groupi].b.name_unknown)
        con.write(" ")

    # ======================= CINIT =========================================

    def engroups(enmyi: int, enmygrup: int) -> None:
        hops = 0
        while True:
            battlerc[enmygrup].b = scn.enemies[enmyi]
            if battlerc[enmygrup].b.unique == 0 and hops < 20:
                enmyi = battlerc[enmygrup].b.enmyteam
                hops += 1
            else:
                break
        battlerc[enmygrup].enemyid = enmyi
        if enmygrup < 4 and battlerc[enmygrup].b.enmyteam >= 0 \
                and enmygrup <= g.mazelev \
                and (random() % 100) < battlerc[enmygrup].b.teamperc:
            engroups(battlerc[enmygrup].b.enmyteam, enmygrup + 1)

    def initgrup() -> None:
        for grp in range(1, 5):
            battlerc[grp].enmycnt = 0
            battlerc[grp].alivecnt = 0
            battlerc[grp].enemyid = -1
        engroups(g.enemyinx, 1)
        g.enemyinx = battlerc[1].enemyid
        con.clearpic()   # ENEMYPIC placeholder (monster art not ported)
        for grp in range(1, 5):
            if battlerc[grp].enemyid != -1:
                cnt = calchp(battlerc[grp].b.calc1)
                cnt = min(cnt, 4 + g.mazelev, 9)
                cnt = max(cnt, 1)
                battlerc[grp].enmycnt = cnt
                battlerc[grp].alivecnt = cnt
                battlerc[grp].identifi = False
                for cx in range(cnt):
                    slot = battlerc[grp].temp04[cx]
                    slot.armorcl = 0
                    slot.inaudcnt = 0
                    slot.hpleft = calchp(battlerc[grp].b.hprec)
                    slot.status = Status.OK

    def intparty() -> None:
        battlerc[0].enmycnt = g.partycnt
        battlerc[0].alivecnt = g.partycnt
        for cx in range(g.partycnt):
            slot = battlerc[0].temp04[cx]
            slot.armorcl = 0
            slot.inaudcnt = 0
            slot.hpleft = g.charactr[cx].hpleft
            slot.status = g.charactr[cx].status
            g.charactr[cx].wepvsty3[1] = list(g.charactr[cx].wepvsty3[0])
            g.charactr[cx].wepvsty2[1] = list(g.charactr[cx].wepvsty2[0])

    def friendly() -> None:
        nonlocal surprise
        # WC005 — first group can resist befriending
        if battlerc[1].b.wepvsty3[0]:
            return
        if not any(g.charactr[i].align == 1 for i in range(g.partycnt)):
            return
        zero99 = random() % 100
        index = {0: 60, 1: 55, 2: 65, 3: 53, 4: 80, 7: 75}.get(
            battlerc[1].b.cclass, 50)
        if zero99 > index or zero99 < 50:
            return
        for i in range(1, 5):
            battlerc[i].identifi = True
        con.clrrect(1, 11, 38, 4)
        con.gotoxy(1, 11)
        con.write("A FRIENDLY GROUP OF ")
        con.write(battlerc[1].b.name_pl)
        con.write(".")
        con.gotoxy(1, 12)
        con.write("THEY HAIL YOU IN WELCOME!")
        con.gotoxy(1, 14)
        con.write("YOU MAY F)IGHT OR L)EAVE IN PEACE.")
        surprise = 0
        while True:
            g.getkey()
            if g.inchar in ("F", "L"):
                break
        if g.inchar == "L":
            g.xgoto = XGoto.XRUNNER
            raise _ExitCombat
        for i in range(g.partycnt):
            if g.charactr[i].align == 1 and (random() % 2000) == 565:
                g.charactr[i].align = 3   # good deed punished

    def initattk() -> None:
        nonlocal surprise
        con.clrrect(13, 1, 26, 4)
        con.clrrect(13, 6, 26, 4)
        con.clrrect(1, 11, 38, 4)
        initgrup()
        intparty()
        for i in range(6):
            drained[i] = False
        for i in range(g.partycnt):
            prebator[i] = g.chardisk[i]
        if (random() % 100) > 80:
            surprise = 1
        elif (random() % 100) > 80:
            surprise = 2
        else:
            surprise = 0
        friendly()

    def svreward() -> None:
        for x in range(g.partycnt):
            if g.charactr[x].status in (Status.ASLEEP, Status.AFRAID):
                g.charactr[x].status = Status.OK
        g.batreslt = {
            "drained": list(drained),
            "enmyid": [battlerc[x].enemyid for x in range(1, 5)],
            "enmycnt": [battlerc[x].enmycnt for x in range(1, 5)],
        }

    # ======================= CUTIL: HEAL ====================================

    def tryheal(t2: int, t1: int, healchan: int) -> None:
        if healchan > 50:
            healchan = 50
        if (random() % 100) <= healchan:
            battlerc[t2].temp04[t1].status = Status.OK

    def healenmy() -> None:
        nonlocal donefigh
        for t2 in range(1, 5):
            if battlerc[t2].alivecnt > 0:
                t1 = 0
                for mvuplive in range(battlerc[t2].alivecnt):
                    battlerc[t2].temp04[t1] = battlerc[t2].temp04[mvuplive]
                    if battlerc[t2].temp04[t1].status < Status.DEAD:
                        st = battlerc[t2].temp04[t1].status
                        lev = battlerc[t2].b.hprec.level
                        if st == Status.AFRAID:
                            tryheal(t2, t1, 10 * lev)
                        elif st == Status.ASLEEP:
                            tryheal(t2, t1, 20 * lev)
                        elif st == Status.PLYZE:
                            tryheal(t2, t1, 7 * lev)
                        battlerc[t2].temp04[t1].hpleft += \
                            battlerc[t2].b.healpts
                        t1 += 1
                battlerc[t2].alivecnt = t1
        for t1 in range(1, 4):
            for t2 in range(t1 + 1, 5):
                if battlerc[t1].alivecnt == 0 and battlerc[t2].alivecnt > 0:
                    battlerc[t1], battlerc[t2] = battlerc[t2], battlerc[t1]
        donefigh = all(battlerc[t].alivecnt == 0 for t in range(1, 5))

    def healprty() -> None:
        for t1 in range(g.partycnt):
            slot = battlerc[0].temp04[t1]
            c = g.charactr[t1]
            if slot.status < Status.DEAD:
                if (random() % 4) == 2:
                    slot.hpleft += c.healpts - c.lostxyl[0]
                if slot.hpleft > c.hpmax:
                    slot.hpleft = c.hpmax
                if slot.hpleft <= 0:
                    slot.status = Status.DEAD
                    slot.hpleft = 0
                    con.gotoxy(1, 12)
                    con.write(c.name)
                    con.write(" JUST DIED!")
                    g.pause2()
                    con.clrrect(1, 12, 38, 1)
                if slot.status == Status.ASLEEP:
                    tryheal(0, t1, 10 * c.charlev)
                elif slot.status == Status.AFRAID:
                    tryheal(0, t1, 5 * c.charlev)
        for t1 in range(g.partycnt):
            g.charactr[t1].hpleft = battlerc[0].temp04[t1].hpleft
            g.charactr[t1].status = battlerc[0].temp04[t1].status

    def healhear() -> None:
        def decinaud(groupi: int, alivecnt: int) -> None:
            for x in range(alivecnt):
                # WC009: index x, not alivecnt
                if battlerc[groupi].temp04[x].inaudcnt > 0:
                    battlerc[groupi].temp04[x].inaudcnt -= 1

        decinaud(0, g.partycnt)
        for grp in range(1, 5):     # WC009: group 4 was missing
            decinaud(grp, battlerc[grp].alivecnt)

    # ======================= CUTIL: windows =================================

    def dspenemy() -> None:
        g.enstreng = 0
        for gi in range(1, 5):
            con.clrrect(13, gi, 26, 1)
            if battlerc[gi].alivecnt > 0:
                grok = sum(1 for i in range(battlerc[gi].alivecnt)
                           if battlerc[gi].temp04[i].status == Status.OK)
                g.enstreng += grok * battlerc[gi].b.hprec.level
                con.gotoxy(13, gi)
                con.write(str(gi))
                con.write(") ")
                con.write(str(battlerc[gi].alivecnt))
                con.write(" ")
                b = battlerc[gi].b
                if battlerc[gi].identifi:
                    con.write(b.name_pl if battlerc[gi].alivecnt > 1
                              else b.name)
                else:
                    con.write(b.name_unknown_pl if battlerc[gi].alivecnt > 1
                              else b.name_unknown)
                con.write(" (")
                con.write(str(grok))
                con.write(")")

    def swap2chr(x: int, y: int) -> None:
        g.charactr[x], g.charactr[y] = g.charactr[y], g.charactr[x]
        g.chardisk[x], g.chardisk[y] = g.chardisk[y], g.chardisk[x]
        drained[x], drained[y] = drained[y], drained[x]
        battlerc[0].temp04[x], battlerc[0].temp04[y] = \
            battlerc[0].temp04[y], battlerc[0].temp04[x]

    def dspparty() -> None:
        for pi in range(g.partycnt - 1):
            for tx in range(pi + 1, g.partycnt):
                if prebator[pi] == g.chardisk[tx]:
                    swap2chr(pi, tx)
        for pi in range(g.partycnt - 1):
            for tx in range(pi + 1, g.partycnt):
                if g.charactr[pi].status > g.charactr[tx].status:
                    swap2chr(pi, tx)
        g.base12_mystreng = 0
        battlerc[0].alivecnt = 0
        for pi in range(g.partycnt):
            if g.charactr[pi].status == Status.OK:
                g.base12_mystreng += g.charactr[pi].charlev
            if g.charactr[pi].status < Status.DEAD:
                battlerc[0].alivecnt += 1
        con.clrrect(1, 17, 38, 6)
        statusok = False
        for pi in range(g.partycnt):
            c = g.charactr[pi]
            if (random() % 99) < (c.attrib[Attrib.IQ]
                                  + c.attrib[Attrib.PIETY] + c.charlev):
                battlerc[(random() % 4) + 1].identifi = True
            con.gotoxy(1, 17 + pi)
            con.write(str(pi + 1))
            con.write(" ")
            con.write(c.name)
            con.gotoxy(19, 17 + pi)
            con.write(scn.align_names[c.align][:1])
            con.write("-")
            con.write(scn.class_names[c.cclass][:3])
            ac = c.armorcl - g.acmod2 - battlerc[0].temp04[pi].armorcl
            if ac >= 0:
                con.write_num(ac, 3)
            elif ac > -10:
                con.write(" -")
                con.write_num(abs(ac), 1)
            else:
                con.write(" LO")
            con.write_num(c.hpleft, 5)
            net = c.healpts - c.lostxyl[0]
            con.write(" " if net == 0 else ("-" if net < 0 else "+"))
            # PRSTATUS (WC044 silenced display)
            statusok = statusok or c.status < Status.DEAD
            if c.status == Status.OK:
                if battlerc[0].temp04[pi].inaudcnt > 0:
                    con.write("SILENC")
                elif c.lostxyl[0] > 0:
                    con.write("POISON")
                else:
                    con.write_num(c.hpmax, 4)
            else:
                con.write(scn.status_names[c.status])
        if not statusok:
            raise _ExitCombat

    # ======================= ENATTACK (monster AI) ==========================

    def enattack() -> None:
        def advance() -> None:
            advstren = [0] * 5
            for gi in range(1, 5):
                for ex in range(battlerc[gi].alivecnt):
                    if battlerc[gi].temp04[ex].status == Status.OK:
                        advstren[gi] += battlerc[gi].temp04[ex].hpleft \
                            - 3 * (battlerc[gi].b.magspels
                                   + battlerc[gi].b.prispels)
                advstren[gi] = max(1, min(advstren[gi], 1000))
            for gi in range(4, 1, -1):
                if battlerc[gi].alivecnt > 0:
                    if (random() % 100) <= 30 + (
                            (20 * advstren[gi]) // advstren[gi - 1]):
                        con.gotoxy(1, 15 - gi)
                        con.write("THE ")
                        con.write(battlerc[gi].b.name_pl
                                  if battlerc[gi].identifi
                                  else battlerc[gi].b.name_unknown_pl)
                        con.write(" ADVANCE!")
                        g.pause1()
                        advstren[gi], advstren[gi - 1] = \
                            advstren[gi - 1], advstren[gi]
                        battlerc[gi], battlerc[gi - 1] = \
                            battlerc[gi - 1], battlerc[gi]
            con.clrrect(1, 11, 38, 4)

        def canattck(charx: int, groupi: int) -> bool:
            return (not g.charactr[charx].wepvsty2[1][
                battlerc[groupi].b.cclass]) or (random() % 100) < 50

        advance()
        for groupi in range(1, 5):
            if battlerc[groupi].alivecnt <= 0:
                continue
            for enemyx in range(battlerc[groupi].alivecnt):
                a = battlerc[groupi].temp04[enemyx]
                if a.status == Status.OK and surprise != 1:
                    a.agility = (random() % 8) + 2
                    if g.partycnt == 1:
                        charx = 0
                    else:
                        charx = g.partycnt - 1
                        while battlerc[0].temp04[charx].status >= \
                                Status.DEAD:
                            charx -= 1
                        charx = random() % (charx + 1)
                    a.victim = charx
                    a.spellhsh = 0
                    attcktyp = 0
                    if canattck(charx, groupi):
                        b = battlerc[groupi].b
                        # ENEMYSPL (WC023: not in surprise round)
                        if surprise == 0 and b.magspels > 0 \
                                and (random() % 100) < 75:
                            spelllev = b.magspels
                            while spelllev > 1 and (random() % 100) > 70:
                                spelllev -= 1
                            twothird = (random() % 100) > 33
                            if random() % (battlerc[groupi].alivecnt + 2) \
                                    == 0:
                                b.magspels -= 1
                            attcktyp = {
                                1: KATINO if twothird else HALITO,
                                2: DILTO if twothird else HALITO,
                                3: MOLITO if twothird else MAHALITO,
                                4: DALTO if twothird else LAHALITO,
                                5: LAHALITO if twothird else MADALTO,
                                6: MADALTO,          # WC021 (was ZILWAN)
                                7: TILTOWAI,
                            }[max(1, min(spelllev, 7))]
                        if surprise == 0 and attcktyp == 0 \
                                and b.prispels > 0 \
                                and (random() % 100) < 75:
                            twothird = (random() % 100) > 33
                            if random() % (battlerc[groupi].alivecnt + 2) \
                                    == 0:
                                b.prispels -= 1
                            attcktyp = {
                                1: BADIOS,
                                2: MONTINO,
                                3: BADIOS if twothird else BADIAL,
                                4: BADIAL,
                                5: BADIALMA if twothird else BADI,
                                6: LORTO if twothird else MABADI,
                                7: MABADI,
                            }[max(1, min(b.prispels, 7))]
                        if surprise == 0 and attcktyp == 0 \
                                and b.breathe > 0 and (random() % 100) < 60:
                            attcktyp = -3            # BREATHES
                        if surprise == 0 and attcktyp == 0 \
                                and b.sppc[SP_CALL] \
                                and battlerc[groupi].alivecnt < 5 \
                                and (random() % 100) < 75:
                            attcktyp = -4            # YELLHELP (WC046)
                        if attcktyp == 0 and b.sppc[SP_RUN] \
                                and g.base12_mystreng > g.enstreng \
                                and (random() % 100) < 65:
                            attcktyp = -2            # RUNENMY
                        if attcktyp > 0 and \
                                g.charactr[charx].wepvsty3[1][EL_MAGIC]:
                            a.agility = -1
                        if attcktyp == 0:
                            if enemyx <= 4 - groupi or \
                                    (60 - 10 * groupi) <= (random() % 100):
                                charx = charx % 3
                                if canattck(charx, groupi):
                                    attcktyp = -1
                                    a.victim = charx
                                else:
                                    a.agility = -1
                    a.spellhsh = attcktyp
                else:
                    a.agility = -1

    # ======================= CACTION (player orders) ========================

    def caction() -> None:
        nonlocal donefigh
        # DOSUPRIS
        con.clrrect(13, 6, 26, 4)
        con.clrrect(1, 11, 38, 4)
        con.gotoxy(1, 12)
        if surprise == 1:
            con.write("YOU SURPRISED THE MONSTERS!")
        elif surprise == 2:
            con.write("THE MONSTERS SURPRISED YOU!")
        if surprise != 0:
            g.pause2()
            g.pause2()

        splgrcnt = [0] * 6

        def whichgrp(mycharx: int, solicit: str, spellhsh: int) -> None:
            if battlerc[2].alivecnt == 0:
                battlerc[0].temp04[mycharx].victim = 1
                battlerc[0].temp04[mycharx].spellhsh = spellhsh
                return
            con.gotoxy(26 - len(solicit) // 2, 8)
            con.write(solicit)
            while True:
                g.getkey()
                if ("1" <= g.inchar < "5") or g.inchar == CR:
                    break
            if g.inchar == CR:
                battlerc[0].temp04[mycharx].spellhsh = -999
                return
            grp = ord(g.inchar) - ord("0")
            if battlerc[grp].alivecnt == 0:
                battlerc[0].temp04[mycharx].spellhsh = -999
                return
            battlerc[0].temp04[mycharx].victim = grp
            battlerc[0].temp04[mycharx].spellhsh = spellhsh
            con.clrrect(13, 8, 26, 2)

        def useitem(mycharx: int) -> None:
            c = g.charactr[mycharx]
            if not c.possessions:
                return
            # DSPITEMS
            con.clrrect(1, 11, 38, 4)
            buseable = [False] * 9
            itemcnt = 0
            for px, poss in enumerate(c.possessions, start=1):
                obj = scn.objects[poss.eqindex]
                con.gotoxy(1 + 19 * ((px - 1) % 2), 11 + (px - 1) // 2)
                from wizpy.engine.types import ObjType
                if obj.spellpwr > 0 and (
                        obj.objtype == ObjType.SPECIAL or poss.equipped):
                    itemcnt += 1
                    buseable[px] = True
                    con.write(str(px))
                    con.write(") ")
                    con.write(obj.name if poss.identified
                              else obj.name_unknown)
            if itemcnt == 0:
                return
            con.gotoxy(13, 8)
            con.write("WHICH ITEM (RETURN EXITS)?")
            while True:
                g.getkey()
                if g.inchar == CR:
                    return
                px = ord(g.inchar) - ord("0")
                if 0 < px <= len(c.possessions) and buseable[px]:
                    break
            poss = c.possessions[px - 1]
            obj = scn.objects[poss.eqindex]
            con.clrrect(13, 6, 26, 4)
            spellhsh = H(scn.spell_name[obj.spellpwr])
            target = scn.spell_target[obj.spellpwr]

            def chgitem() -> None:
                if (random() % 100) >= obj.chgchanc:
                    return
                poss.eqindex = obj.changeto
                poss.identified = False

            if target == 0:      # GENERIC
                battlerc[0].temp04[mycharx].spellhsh = spellhsh
                battlerc[0].temp04[mycharx].victim = -1
                chgitem()
            elif target == 1:    # PERSON
                con.gotoxy(15, 8)
                con.write("USE ITEM ON PERSON # ?")
                while True:
                    g.getkey()
                    if "1" <= g.inchar <= chr(ord("0") + g.partycnt):
                        break
                battlerc[0].temp04[mycharx].victim = \
                    ord(g.inchar) - ord("0") - 1
                battlerc[0].temp04[mycharx].spellhsh = spellhsh
                chgitem()
            else:                # GROUP
                whichgrp(mycharx, "USE ITEM ON WHAT GROUP # ?", spellhsh)
                chgitem()

        def getspell(mycharx: int) -> None:
            con.gotoxy(13, 8)
            con.write("SPELL NAME ? >")
            spellnam = con.getline()
            if not spellnam:
                return
            spellcst = H(spellnam)
            con.clrrect(13, 8, 26, 1)

            def castchk(spelli: int, spellgr: int) -> None:
                c = g.charactr[mycharx]
                if c.spells_known[spelli]:
                    if spelli < 22 and c.magesp[spellgr - 1] > 0:
                        splgrcnt[mycharx] = spellgr
                    elif c.priestsp[spellgr - 1] > 0:
                        splgrcnt[mycharx] = spellgr + 10
                con.gotoxy(13, 9)
                if splgrcnt[mycharx] > 0:
                    return
                if c.spells_known[spelli]:
                    con.write("SPELL POINTS EXHAUSTED")
                else:
                    con.write("YOU DO NOT KNOW THAT SPELL")   # WC029
                g.pause1()
                raise _ExitGetSpell

            try:
                for spellx in range(1, 51):
                    if spellcst == H(scn.spell_name[spellx]):
                        grp = scn.spell_group[spellx]
                        tgt = scn.spell_target[spellx]
                        if tgt == 0:
                            castchk(spellx, grp)
                            battlerc[0].temp04[mycharx].spellhsh = spellcst
                            battlerc[0].temp04[mycharx].victim = -1
                        elif tgt == 1:
                            castchk(spellx, grp)
                            con.gotoxy(13, 8)
                            con.write(" CAST SPELL ON PERSON # ?")
                            while True:
                                g.getkey()
                                if "1" <= g.inchar <= \
                                        chr(ord("0") + g.partycnt):
                                    break
                            battlerc[0].temp04[mycharx].victim = \
                                ord(g.inchar) - ord("0") - 1
                            battlerc[0].temp04[mycharx].spellhsh = spellcst
                            con.clrrect(13, 8, 26, 1)
                        else:
                            castchk(spellx, grp)
                            whichgrp(mycharx, "CAST SPELL ON GROUP # ?",
                                     spellcst)
                        return
            except _ExitGetSpell:
                return

        def runaway() -> None:
            nonlocal donefigh
            con.clrrect(13, 6, 26, 4)
            temp = 38 - 3 * g.mazelev
            if g.partycnt < 4:
                temp += 20 - 5 * g.partycnt
            if g.base12_mystreng > g.enstreng:
                temp += 20
            if g.mazelev == 10:
                temp = -1
            if (random() % 100) > temp:
                for t in range(g.partycnt):
                    battlerc[0].temp04[t].agility = -1
                raise _ExitCaction    # RUNFAILD
            for t in range(1, 5):
                battlerc[t].alivecnt = 0
                battlerc[t].enmycnt = 0
            g.xgoto = XGoto.XREWARD2
            donefigh = True
            raise _ExitCutil

        mycharx = 0
        while mycharx < g.partycnt:
            while True:
                if battlerc[0].temp04[mycharx].status == Status.OK \
                        and surprise != 2:
                    battlerc[0].temp04[mycharx].spellhsh = -999
                    while battlerc[0].temp04[mycharx].spellhsh == -999:
                        c = g.charactr[mycharx]
                        agil1ten = random() % 10
                        agil1ten += {3: 3, 4: 2, 5: 2, 6: 1, 7: 1, 15: -1,
                                     16: -2, 17: -3, 18: -4}.get(
                            c.attrib[Attrib.AGILITY], 0)
                        # WC030: unarmed ninja initiative bonus
                        if c.cclass == CClass.NINJA:
                            if not any(p.equipped for p in c.possessions):
                                agil1ten -= c.charlev // 3
                        agil1ten = max(1, min(agil1ten, 10))
                        battlerc[0].temp04[mycharx].agility = agil1ten
                        con.gotoxy(13, 6)
                        con.write(c.name)
                        con.write("'S OPTIONS")
                        con.gotoxy(13, 8)
                        if mycharx < 3:
                            con.write("F)IGHT  ")
                        if surprise == 0:
                            con.write("S)PELL  P)ARRY")
                        else:
                            con.write("P)ARRY")     # WC023
                        con.gotoxy(13, 9)
                        con.write("R)UN    U)SE    ")
                        bdispell = (
                            c.cclass == CClass.PRIEST
                            or (c.cclass == CClass.LORD and c.charlev > 8)
                            or (c.cclass == CClass.BISHOP
                                and c.charlev > 3))
                        if bdispell:
                            con.write("D)ISPEL  ")   # WC002
                        while True:
                            g.getkey()
                            if g.inchar in ("F", "S", "P", "U", "D", "R",
                                            "B"):
                                break
                        con.clrrect(13, 8, 26, 2)
                        splgrcnt[mycharx] = 0
                        if g.inchar == "D":
                            if bdispell:
                                whichgrp(mycharx,
                                         "DISPEL WHICH GROUP # ?", -5)
                        elif g.inchar == "R":
                            runaway()
                        elif g.inchar == "F":
                            if mycharx < 3:
                                whichgrp(mycharx,
                                         "FIGHT AGAINST GROUP # ?", -1)
                        elif g.inchar == "P":
                            battlerc[0].temp04[mycharx].spellhsh = 0
                            battlerc[0].temp04[mycharx].agility = -1
                        elif g.inchar == "S":
                            if surprise == 0:
                                getspell(mycharx)   # WC023
                        elif g.inchar == "U":
                            useitem(mycharx)
                            con.clrrect(1, 11, 38, 4)
                        elif g.inchar == "B":
                            if mycharx > 0:
                                battlerc[0].temp04[mycharx].spellhsh = -100
                        con.clrrect(13, 6, 26, 4)
                    if battlerc[0].temp04[mycharx].spellhsh == -100:
                        mycharx = -1
                else:
                    battlerc[0].temp04[mycharx].agility = -1
                mycharx += 1
                if mycharx == g.partycnt:
                    break
            if surprise != 2:
                con.gotoxy(14, 6)
                con.write("PRESS [RETURN] TO FIGHT,")
                con.gotoxy(25, 7)
                con.write("OR")
                con.gotoxy(14, 8)
                con.write("GO B)ACK TO REDO OPTIONS")
                while True:
                    g.getkey()
                    if g.inchar in (CR, "B"):
                        break
                if g.inchar == "B":
                    mycharx = 0
            con.clrrect(13, 6, 26, 4)
            con.clrrect(1, 11, 38, 4)

        for mx in range(g.partycnt):
            if splgrcnt[mx] > 0:
                if splgrcnt[mx] > 10:
                    g.charactr[mx].priestsp[splgrcnt[mx] - 11] -= 1
                else:
                    g.charactr[mx].magesp[splgrcnt[mx] - 1] -= 1

    # ======================= MELEE / SWINGASW / CASTASPE ====================

    def melee() -> None:
        def armattk() -> None:
            con.write(("SWINGS", "THRUSTS", "STABS", "SLASHES", "CHOPS")
                      [random() % 5])

        def ripbitcl() -> None:
            con.write(("TEARS", "RIPS", "GNAWS", "BITES", "CLAWS")
                      [random() % 5])

        def unaffect(groupi: int, chari: int, hitdam: int) -> None:
            con.clrrect(1, 12, 38, 3)
            slot = battlerc[groupi].temp04[chari]
            if slot.status >= Status.DEAD:
                return
            con.gotoxy(1, 12)
            prname(groupi, chari)
            if groupi != 0:
                if battlerc[groupi].b.unaffct > (random() % 100):
                    hitdam = 0
            if hitdam == 0:
                con.write("IS UNAFFECTED!")
            else:
                con.write("TAKES ")
                con.write_num(hitdam, 4)
                con.write(" DAMAGE")
                slot.hpleft -= hitdam
                if slot.hpleft <= 0:
                    slot.hpleft = 0
                    slot.status = Status.DEAD
                    con.gotoxy(1, 14)
                    prname(groupi, chari)
                    con.write("DIES!" if groupi else "IS SLAIN!")
            g.pause1()

        def isisnot(groupi: int, chari: int, isnotchn: int,
                    sdamtype: str, damtype: int) -> None:
            con.gotoxy(1, 13)
            prname(groupi, chari)
            slot = battlerc[groupi].temp04[chari]
            if (random() % 100) < isnotchn:
                con.write("IS NOT ")
            else:
                con.write("IS ")
                if damtype == 0:        # WC014 paralyze
                    slot.status = Status.PLYZE
                elif damtype == 1:
                    slot.inaudcnt = (random() % 4) + 2
                elif damtype == 2:
                    slot.status = Status.DEAD
                    slot.hpleft = 0
                elif damtype == 3:
                    slot.status = Status.ASLEEP
            con.write(sdamtype)
            g.pause1()
            con.clrrect(1, 13, 38, 1)

        def dofight(batg: int, bati: int, victim: int) -> None:
            if batg == 0:
                dam2enmy(bati, victim)
            else:
                dam2me(batg, bati, victim)

        def hitprob(hitp: int) -> None:     # WC018
            con.write("WITH A HIT PROB OF ")
            con.write_num((20 - hitp) * 5, 2)
            con.write("%")

        def dam2me(batg: int, bati: int, victim: int) -> None:
            if battlerc[0].temp04[victim].status >= Status.DEAD:
                return
            b = battlerc[batg].b
            prname(batg, bati)
            # ATTKSTRG
            if b.cclass in (0, 1, 2, 3, 4, 5, 10, 11):
                armattk()
            elif b.cclass in (6, 8, 12, 13):
                ripbitcl()
            else:
                (ripbitcl if (random() % 2) == 1 else armattk)()
            con.write(" AT")
            con.gotoxy(1, 12)
            con.write(g.charactr[victim].name)
            myvictim = victim
            vs = battlerc[0].temp04[myvictim]
            if vs.status >= Status.DEAD:
                return
            parry = 1 if battlerc[batg].temp04[
                min(myvictim, 9)].spellhsh == 0 else 0
            hpcalcpc = (20 - g.charactr[myvictim].armorcl
                        - b.hprec.level + g.acmod2 + vs.armorcl
                        + 2 * parry)
            hpcalcpc = max(1, min(hpcalcpc, 19))
            hpdamage = 0
            hitscnt = 0
            con.write(" ")
            hitprob(hpcalcpc)
            con.gotoxy(1, 13)
            for recsi in range(b.recsn):
                if (random() % 20) >= hpcalcpc:
                    hpdamage += calchp(b.recs[recsi])
                    hitscnt += 1
            if vs.status == Status.ASLEEP:
                hpdamage *= 2
            if hpdamage == 0:
                con.write("AND MISSES!")
            else:
                con.write("AND HITS ")
                con.write_num(hitscnt, 3)
                con.write(" TIMES FOR ")
                con.write_num(hpdamage, 3)
                con.write(" DAMAGE")
                # CASEDAMG
                c = g.charactr[myvictim]

                def result(attk0123: int, stonflag: int, poisston: int,
                           damstr: str) -> None:
                    if (random() % 20) > c.luckskil[stonflag]:
                        return
                    if attk0123 == 3:
                        chancbad = min(b.hprec.level * 2, 50)
                        if (random() % 100) > chancbad:
                            return
                    if poisston > 0 and c.wepvsty3[1][poisston]:
                        return
                    if c.status >= Status.DEAD:
                        return
                    con.clrrect(1, 14, 38, 1)
                    con.gotoxy(1, 14)
                    prname(0, myvictim)
                    con.write("IS ")
                    con.write(damstr)
                    if attk0123 == 0:
                        if vs.status < Status.STONED:
                            vs.status = Status.STONED
                    elif attk0123 == 1:
                        c.lostxyl[0] = 1
                    elif attk0123 == 2:
                        if vs.status < Status.PLYZE:
                            vs.status = Status.PLYZE
                    elif attk0123 == 3:
                        vs.status = Status.DEAD
                        vs.hpleft = 0
                    g.pause1()

                if b.sppc[SP_POISON]:
                    result(1, 0, EL_POISON, "POISONED")
                if b.sppc[SP_PLYZE]:
                    result(2, 0, 0, "PARALYZED")
                if b.sppc[SP_STONE]:
                    result(0, 1, EL_STONE, "STONED")
                if b.drainamt > 0:
                    # DRAINLEV (WC027: only once per combat)
                    if not (drained[myvictim]
                            or c.wepvsty3[1][EL_DRAIN]):
                        c.charlev -= b.drainamt
                        con.gotoxy(1, 14)
                        con.clrrect(1, 14, 38, 1)
                        con.write_num(b.drainamt, 2)
                        con.write(" LEVEL" if b.drainamt == 1
                                  else " LEVELS")
                        con.write(" ARE DRAINED!")
                        if c.charlev < 1:
                            c.charlev = 0
                            vs.hpleft = 0
                            vs.status = Status.LOST
                        else:
                            c.hpmax = (c.hpmax // max(c.maxlevac, 1)) \
                                * c.charlev
                            c.maxlevac = c.charlev
                            if c.hpleft > c.hpmax:
                                c.hpleft = c.hpmax
                            drained[myvictim] = True
                        g.pause1()
                if b.sppc[SP_CRIT]:
                    result(3, 0, 0, "CRITICALLY HIT")
            vs.hpleft -= hpdamage
            if vs.hpleft <= 0:
                con.clrrect(1, 14, 38, 1)
                con.gotoxy(1, 14)
                con.write(g.charactr[myvictim].name)
                con.write(" IS SLAIN!")
                vs.hpleft = 0
                if vs.status < Status.DEAD:
                    vs.status = Status.DEAD

        def dam2enmy(bati: int, victim: int) -> None:
            if victim < 1 or battlerc[victim].alivecnt == 0:
                return
            singlex = bati % battlerc[victim].alivecnt
            slot = battlerc[victim].temp04[singlex]
            if slot.status >= Status.DEAD:
                return
            c = g.charactr[bati]
            prname(0, bati)
            armattk()
            con.write(" AT A")
            con.gotoxy(1, 12)
            prname(victim, bati)
            hpcalcpc = (21 - battlerc[victim].b.ac - c.hpcalcmd
                        + slot.armorcl + ((3 * victim) - 6))   # WC015
            hpcalcpc = max(1, min(hpcalcpc, 19))
            hpdamage = 0
            hitscnt = 0
            hitprob(hpcalcpc)   # WC018
            con.gotoxy(1, 13)
            for _ in range(c.swingcnt):
                if (random() % 20) >= hpcalcpc:
                    hpdamage += calchp(c.hpdamrc)
                    hitscnt += 1
            if slot.status == Status.ASLEEP:
                hpdamage *= 2
            if c.wepvstyp[battlerc[victim].b.cclass]:
                hpdamage *= 2
            if hpdamage == 0:
                con.write("AND MISSES")
            else:
                con.write("AND HITS ")
                con.write_num(hitscnt, 3)
                con.write(" TIMES FOR ")
                con.write_num(hpdamage, 3)
                con.write(" DAMAGE!")
            slot.hpleft -= hpdamage
            if c.crithitm and hpdamage > 0:
                tempx = min(c.charlev * 2, 50)
                if (random() % 100) < tempx:
                    if (random() % 35) > \
                            battlerc[victim].b.hprec.level + 10:
                        con.gotoxy(1, 14)
                        con.write("A CRITICAL HIT!")   # WC008
                        slot.hpleft = 0
                        g.pause1()
                        con.clrrect(1, 14, 38, 1)
            if slot.hpleft <= 0:
                con.gotoxy(1, 14)
                prname(0, bati)
                con.write("KILLS ONE!")
                slot.hpleft = 0
                slot.status = Status.DEAD

        def yellhelp(batg: int, bati: int) -> None:
            con.write("CALLS FOR HELP!")
            con.gotoxy(1, 12)
            if battlerc[batg].alivecnt == 9:
                con.write("BUT NONE COMES!")
                return
            if (random() % 200) > 10 * battlerc[batg].b.hprec.level:
                con.write("BUT NONE COMES!")
                return
            con.write("AND IS HEARD!")
            yh = battlerc[batg].alivecnt
            battlerc[batg].alivecnt = yh + 1
            battlerc[batg].enmycnt += 1
            slot = battlerc[batg].temp04[yh]
            slot.agility = -1
            slot.spellhsh = 0
            slot.inaudcnt = battlerc[batg].temp04[bati].inaudcnt
            slot.armorcl = 0
            slot.hpleft = calchp(battlerc[batg].b.hprec)
            slot.status = Status.OK

        def dorun(batg: int, bati: int) -> None:
            con.write("FLEES!")
            battlerc[batg].enmycnt -= 1
            battlerc[batg].temp04[bati].status = Status.DEAD
            battlerc[batg].temp04[bati].hpleft = 0

        def dodispel(bati: int, victim: int) -> None:
            con.write("DISPELS!")   # WC002
            c = g.charactr[bati]
            dispcalc = 50 + 5 * c.charlev \
                - 10 * battlerc[victim].b.hprec.level
            if c.cclass == CClass.LORD:
                dispcalc -= 40
            elif c.cclass == CClass.BISHOP:
                dispcalc -= 20
            displcnt = 0
            for charx in range(battlerc[victim].alivecnt):
                slot = battlerc[victim].temp04[charx]
                if slot.status < Status.DEAD:      # WC011
                    if (random() % 100) < dispcalc:
                        if battlerc[victim].b.cclass == 10:
                            displcnt += 1
                            battlerc[victim].enmycnt -= 1
                            slot.status = Status.DEAD
                            slot.hpleft = 0
            con.gotoxy(1, 12)
            if displcnt == 0:
                con.write("TO NO AVAIL!")
            elif displcnt == 1:
                con.write("1 DISSOLVES!")
            else:
                con.write_num(displcnt, 1)
                con.write(" DISSOLVE!")

        def dobreath(batg: int, bati: int) -> None:
            con.write("BREATHES!")
            for charx in range(g.partycnt):
                if battlerc[0].temp04[charx].status < Status.DEAD:
                    con.clrrect(1, 12, 38, 3)
                    con.gotoxy(1, 12)
                    hitdam = battlerc[batg].temp04[bati].hpleft // 2
                    c = g.charactr[charx]
                    if (random() % 20) >= c.luckskil[3]:
                        hitdam = (hitdam + 1) // 2
                    if c.wepvsty3[1][battlerc[batg].b.breathe]:
                        hitdam = (hitdam + 1) // 2
                    unaffect(0, charx, hitdam)

        # ---- CASTASPE ---------------------------------------------------

        def castaspe(batg: int, bati: int) -> None:
            def dspnames(groupi: int, mychari: int) -> None:
                prname(groupi, mychari)

            def modac(groupi: int, acmod: int, charf: int,
                      charl: int) -> None:
                for x in range(charf, charl + 1):
                    battlerc[groupi].temp04[x].armorcl += acmod

            def doheal_sp(groupi: int, chari: int, hitcnt: int,
                          hitrange: int) -> None:
                points = calchp(HPRec(hitcnt, hitrange, 0))
                slot = battlerc[groupi].temp04[chari]
                slot.hpleft += points
                if g.charactr[chari].hpmax < slot.hpleft:
                    slot.hpleft = g.charactr[chari].hpmax
                dspnames(groupi, chari)
                if g.charactr[chari].hpmax == slot.hpleft:
                    con.write("IS FULLY HEALED")
                else:
                    con.write("IS PARTIALLY HEALED")

            def dohits(groupi: int, chari: int, hitcnt: int,
                       hitrange: int) -> None:
                points = calchp(HPRec(hitcnt, hitrange, 0))
                if groupi > 0 and battlerc[groupi].b.unaffct > 0:
                    if (random() % 100) < battlerc[groupi].b.unaffct:
                        points = 0
                unaffect(groupi, chari, points)

            def hitgroup(groupi: int, hitsx: int, hitsr: int,
                         temp99i: int) -> None:
                if battlerc[groupi].alivecnt > 0:
                    for chari in range(battlerc[groupi].alivecnt):
                        if groupi == 0:
                            resist = g.charactr[chari].wepvsty3[1]
                        else:
                            resist = battlerc[groupi].b.wepvsty3
                        if resist[temp99i]:
                            dohits(groupi, chari, hitsx // 2 + 1, hitsr)
                        else:
                            dohits(groupi, chari, hitsx, hitsr)

            dspnames(batg, bati)
            con.write("CASTS ")   # WC020
            if batg == 0:
                castgr = battlerc[0].temp04[bati].victim
                casti = 0
                if 0 < castgr < 5 and battlerc[castgr].alivecnt > 0:
                    casti = bati % battlerc[castgr].alivecnt
                spell = battlerc[0].temp04[bati].spellhsh
            else:
                castgr = 0
                casti = battlerc[batg].temp04[bati].victim
                spell = battlerc[batg].temp04[bati].spellhsh
            # SHOWMP (WC020)
            for sid in range(1, 51):
                if H(scn.spell_name[sid]) == spell:
                    con.write(scn.spell_name[sid])
                    break
            if battlerc[batg].temp04[bati].inaudcnt > 0:
                con.gotoxy(1, 12)
                con.write("WHICH FAILS TO BECOME AUDIBLE!")
                return
            if g.fizzles > 0:
                con.gotoxy(1, 12)
                con.write("WHICH FIZZLES OUT")
                return
            con.gotoxy(1, 12)

            def doslept() -> None:
                for cx in range(battlerc[castgr].alivecnt):
                    if battlerc[castgr].temp04[cx].status < Status.ASLEEP:
                        if castgr > 0:
                            if battlerc[castgr].b.sppc[SP_SLEEP]:
                                isisnot(castgr, cx,
                                        20 * battlerc[castgr].b.hprec.level,
                                        "SLEPT", 3)
                        else:
                            isisnot(castgr, cx,
                                    20 * g.charactr[cx].charlev,
                                    "SLEPT", 3)

            def dohold() -> None:
                for cx in range(battlerc[castgr].alivecnt):
                    if battlerc[castgr].temp04[cx].status <= Status.ASLEEP:
                        if castgr == 0:
                            isisnot(castgr, cx,
                                    50 + 10 * g.charactr[cx].charlev,
                                    "HELD", 0)
                        else:   # WC014: 5 * level
                            isisnot(castgr, cx,
                                    50 + 5 * battlerc[castgr].b.hprec.level,
                                    "HELD", 0)

            def dosilenc() -> None:
                for cx in range(battlerc[castgr].alivecnt):
                    if castgr == 0:
                        isisnot(castgr, cx,
                                100 - 5 * g.charactr[cx].luckskil[4],
                                "SILENCED", 1)
                    else:
                        isisnot(castgr, cx,
                                10 * battlerc[castgr].b.hprec.level,
                                "SILENCED", 1)

            def doslain(groupi: int, chari: int) -> None:
                if groupi == 0:
                    chnotsln = g.charactr[chari].charlev
                else:
                    chnotsln = battlerc[groupi].b.hprec.level
                isisnot(groupi, chari, 10 * chnotsln, "SLAIN", 2)

            def hammaham(mahamflg: int) -> None:
                if mahamflg == 8:    # WC006
                    con.write("MA")
                con.write("HAMAN IS INTONED AND...")
                g.pause2()
                con.gotoxy(1, 13)
                c = g.charactr[bati]
                if c.charlev < 13:
                    con.write("FAILS!")
                    return
                c.charlev -= 1
                drained[bati] = True
                roll = random() % (3 * mahamflg)    # WC006
                if roll in (0, 1, 2, 3, 4, 5):
                    con.write("DIALKO'S PARTY 3 TIMES")
                    for t1 in range(g.partycnt):
                        slot = battlerc[0].temp04[t1]
                        if slot.status < Status.DEAD:
                            slot.status = Status.OK
                            slot.inaudcnt = 0
                            slot.hpleft += calchp(HPRec(9, 8, 0))
                            if slot.hpleft > g.charactr[t1].hpmax:
                                slot.hpleft = g.charactr[t1].hpmax
                elif roll in (7, 8, 9, 10, 11):
                    con.write("SILENCES MONSTERS!")
                    for t1 in range(1, 4):
                        for t2 in range(battlerc[t1].alivecnt):
                            battlerc[t1].temp04[t2].inaudcnt = \
                                5 + (random() % 5)
                elif roll in (12, 13, 22, 23):
                    con.write("ZAPS MONSTER MAGIC RESISTANCE!")
                    for t1 in range(1, 4):
                        battlerc[t1].b.unaffct = 0
                elif roll in (14, 20, 21):
                    con.write("DESTROYS MONSTERS!")
                    for t1 in range(1, 5):
                        for t2 in range(battlerc[t1].alivecnt):
                            battlerc[t1].temp04[t2].status = Status.DEAD
                            battlerc[t1].temp04[t2].hpleft = 0
                        battlerc[t1].alivecnt = 0
                elif roll in (6, 15, 19):
                    con.write("HEALS PARTY!")
                    for t1 in range(g.partycnt):
                        slot = battlerc[0].temp04[t1]
                        if slot.status < Status.DEAD:
                            slot.status = Status.OK
                            slot.inaudcnt = 0
                            slot.hpleft = g.charactr[t1].hpmax
                elif roll == 17:
                    con.write("SHIELDS PARTY")
                    for t1 in range(g.partycnt):
                        if g.charactr[t1].armorcl > -10:
                            g.charactr[t1].armorcl = -10
                elif roll in (16, 18):
                    con.write("RESURRECTS AND ")   # WC035
                    for t1 in range(g.partycnt):
                        if battlerc[0].temp04[t1].status != Status.LOST:
                            battlerc[0].temp04[t1].status = Status.OK
                    con.write("HEALS PARTY!")
                    for t1 in range(g.partycnt):
                        slot = battlerc[0].temp04[t1]
                        if slot.status < Status.DEAD:
                            slot.status = Status.OK
                            slot.inaudcnt = 0
                            slot.hpleft = g.charactr[t1].hpmax
                if (random() % max(c.charlev, 1)) == 5:
                    con.gotoxy(1, 14)
                    con.write("BUT HIS SPELL BOOKS ARE MANGLED!")
                    for si in range(1, 51):
                        if (random() % 100) > 50:
                            c.spells_known[si] = False

            def sloktofe() -> None:
                if (random() % 100) > 2 * g.charactr[bati].charlev:
                    con.gotoxy(1, 13)
                    con.write("LOKTOFEIT FAILS!")
                    return
                for tx in range(g.partycnt):
                    g.charactr[tx].possessions = []
                    g.charactr[tx].gold %= 10000
                g.xgoto = XGoto.XCHK4WIN
                g.con.write(chr(12))
                g.con.textmode()
                raise _ExitCombat

            def smakanit() -> None:
                for gi in range(1, 5):
                    if battlerc[gi].alivecnt > 0:
                        con.gotoxy(1, 13)
                        con.write(battlerc[gi].b.name_pl
                                  if battlerc[gi].identifi
                                  else battlerc[gi].b.name_unknown_pl)
                        if battlerc[gi].b.cclass == 10:
                            con.write(" ARE UNAFFECTED!")
                        elif battlerc[gi].b.hprec.level > 7:
                            con.write(" SURVIVE!")
                        else:
                            con.write(" PERISH!")
                            for ex in range(min(
                                    battlerc[gi].alivecnt + 1, 10)):
                                battlerc[gi].temp04[ex].hpleft = 0
                                battlerc[gi].temp04[ex].status = \
                                    Status.DEAD
                        g.pause1()
                        con.clrrect(1, 13, 38, 1)

            def smalor() -> None:
                g.mazex = random() % 20
                g.mazey = random() % 20
                while (random() % 100) < 30:
                    g.mazelev -= 1
                while (random() % 100) < 10:
                    g.mazelev -= 1
                if g.mazelev < 0:
                    g.mazelev = 0    # can't go above the castle
                con.clrrect(13, 1, 26, 4)
                if g.mazelev == 0:
                    g.xgoto = XGoto.XCHK4WIN
                    g.con.write(chr(12))
                    g.con.textmode()
                else:
                    g.xgoto = XGoto.XNEWMAZE
                raise _ExitCombat

            # DOMAGE
            if spell == HALITO:
                dohits(castgr, casti, 1, 8)
            if spell == MOGREF:
                modac(0, 2, bati, bati)
            if spell == KATINO:
                doslept()
            if spell == DILTO:
                modac(castgr, -2, 0, battlerc[castgr].alivecnt - 1)
            if spell == SOPIC:
                modac(0, 4, bati, bati)
            if spell == MAHALITO:
                hitgroup(castgr, 4, 6, EL_FIRE)
            if spell == MOLITO:
                hitgroup(castgr, 3, 6, 0)
            if spell == MORLIS:
                modac(castgr, -3, 0, battlerc[castgr].alivecnt - 1)
            if spell == DALTO:
                hitgroup(castgr, 6, 6, EL_COLD)
            if spell == LAHALITO:
                hitgroup(castgr, 6, 6, EL_FIRE)
            if spell == MAMORLIS:
                for gi in range(1, 5):   # WC012
                    modac(gi, -3, 0, battlerc[gi].alivecnt - 1)
            if spell == MAKANITO:
                smakanit()
            if spell == MADALTO:
                hitgroup(castgr, 8, 8, EL_COLD)
            if spell == LAKANITO:
                for gi in range(battlerc[castgr].alivecnt):
                    if battlerc[castgr].temp04[gi].status < Status.DEAD:
                        isisnot(castgr, gi,
                                6 * battlerc[castgr].b.hprec.level,
                                "SMOTHERED", 2)
            if spell == ZILWAN:
                if battlerc[castgr].b.cclass == 10:
                    dohits(castgr, casti, 10, 200)
            if spell == MASOPIC:
                modac(0, 4, 0, g.partycnt - 1)
            if spell == HAMAN:
                hammaham(6)
            if spell == MALOR:
                smalor()
            if spell == MAHAMAN:
                hammaham(8)   # WC006
            if spell == TILTOWAI:
                if batg == 0:
                    for gi in range(1, 5):
                        hitgroup(gi, 10, 15, 0)
                else:
                    hitgroup(0, 10, 15, 0)

            # DOPRIEST
            if spell == KALKI:
                modac(0, 1, 0, g.partycnt - 1)
            if spell == DIOS:
                doheal_sp(0, castgr, 1, 8)
            if spell == BADIOS:
                dohits(castgr, casti, 1, 8)
            if spell == MILWA:
                g.light += 15 + (random() % 15)
            if spell == PORFIC:
                modac(0, 4, bati, bati)
            if spell == MATU:
                modac(0, 2, 0, g.partycnt - 1)
            if spell == MANIFO:
                dohold()
            if spell == MONTINO:
                dosilenc()
            if spell == LOMILWA:
                g.light = 32000
            if spell == DIALKO:
                dspnames(0, castgr)
                slot = battlerc[0].temp04[castgr]
                if slot.status in (Status.PLYZE, Status.ASLEEP):
                    slot.status = Status.OK
                    con.write("IS CURED!")
                else:
                    con.write("IS NOT HELPED!")
            if spell == LATUMAPI:
                for gi in range(1, 5):    # WC003
                    battlerc[gi].identifi = True
            if spell == BAMATU:
                modac(0, 4, 0, g.partycnt - 1)
            if spell == DIAL:
                doheal_sp(0, castgr, 2, 8)
            if spell == BADIAL:
                dohits(castgr, casti, 2, 8)
            if spell == LATUMOFI:
                dspnames(0, castgr)
                con.write("IS UNPOISONED!")
                g.charactr[castgr].lostxyl[0] = 0
            if spell == MAPORFIC:
                g.acmod2 = 2
            if spell == DIALMA:
                doheal_sp(0, castgr, 3, 8)
            if spell == BADIALMA:
                dohits(castgr, casti, 3, 8)
            if spell == LITOKAN:
                hitgroup(castgr, 3, 8, EL_FIRE)
            if spell in (KANDI, DI, KADORTO):
                con.gotoxy(1, 13)
                con.write("SPELL DISRUPTED")
            if spell == BADI:
                doslain(castgr, casti)
            if spell == LORTO:
                hitgroup(castgr, 6, 6, 0)
            if spell == MADI:
                slot = battlerc[0].temp04[castgr]
                slot.hpleft = g.charactr[castgr].hpmax
                if slot.status < Status.DEAD:
                    slot.status = Status.OK
                g.charactr[castgr].lostxyl[0] = 0
                doheal_sp(0, castgr, 1, 1)
            if spell == MABADI:
                slot = battlerc[castgr].temp04[casti]
                if slot.status < Status.DEAD:    # WC013
                    con.clrrect(1, 12, 38, 3)
                    con.gotoxy(1, 12)
                    dspnames(castgr, casti)
                    con.write("IS HIT BY MABADI!")
                    slot.hpleft = 1 + (random() % 8)
            if spell == LOKTOFEI:
                sloktofe()
            if spell == MALIKTO:
                for gi in range(1, 5):
                    hitgroup(gi, 12, 6, 0)

        # ---- MELEE mainline ------------------------------------------------

        for agilelev in range(1, 11):
            for batg in range(5):
                for bati in range(battlerc[batg].alivecnt):
                    slot = battlerc[batg].temp04[bati]
                    if slot.status == Status.OK and \
                            slot.agility == agilelev:
                        victim = slot.victim
                        attackty = slot.spellhsh
                        con.gotoxy(1, 11)
                        if -5 <= attackty < 0:
                            if attackty < -1:
                                prname(batg, bati)
                            if attackty == -5:
                                dodispel(bati, victim)
                            elif attackty == -4:
                                yellhelp(batg, bati)
                            elif attackty == -3:
                                dobreath(batg, bati)
                            elif attackty == -2:
                                dorun(batg, bati)
                            elif attackty == -1:
                                dofight(batg, bati, victim)
                        elif attackty > 0:
                            castaspe(batg, bati)
                        if attackty != 0:
                            g.pause1()
                            con.clrrect(1, 11, 38, 4)

    # ======================= COMBAT mainline ================================

    try:
        donefigh = False
        initattk()          # CINIT with CINITFL1 = 0
        g.xgoto = XGoto.XREWARD
        while True:
            # CUTIL
            try:
                healenmy()
                healprty()
                healhear()
                dspparty()
                dspenemy()
                if not donefigh:
                    enattack()
                    try:
                        caction()
                    except _ExitCaction:
                        pass
                    surprise = 0
            except _ExitCutil:
                pass
            if donefigh:
                break
            melee()
        svreward()          # CINIT with CINITFL1 = 2
    except _ExitCombat:
        svreward()
        raise ExitSegment
    raise ExitSegment
