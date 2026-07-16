"""SEGMENT PROCEDURE REWARDS — XP, chests, traps, loot (Wiz1C/REWARDS+2).

Fixes carried: WC016 (gas-bomb luck skill index), WC022 (treasure table
pointers), WC033 (no loot loss when inventory full — finds a carrier),
WC037 (wrong trap name springs the trap, as in Wizardry III).
"""

from __future__ import annotations

from wizpy.engine.game import ExitSegment, Game
from wizpy.engine.rng import random
from wizpy.engine.types import (
    Attrib, CClass, Possession, Status, XGoto, clamp_long,
)


class _ExitRewards(ExitSegment):
    pass


class _ExitAchest(Exception):
    pass


class _ExitInspchst(Exception):
    pass


class _ExitDisarmtr(Exception):
    pass


def rewards(g: Game) -> None:  # noqa: C901 — mirrors the Pascal structure
    con = g.con.gfx
    scn = g.scn

    alivecnt = 0
    oneortwo = 1
    rewardi = 0
    trap3typ = 0

    # ---- GIVEEXP ------------------------------------------------------------

    def giveexp() -> None:
        nonlocal alivecnt
        batreslt = g.batreslt

        # CNTALIVE
        alivecnt = sum(1 for i in range(g.partycnt)
                       if g.charactr[i].status == Status.OK)
        if alivecnt == 0:
            g.xgoto = XGoto.XCEMETRY
            raise _ExitRewards

        killexp = 1

        # CHKDRAIN
        for cx in range(g.partycnt):
            if batreslt["drained"][cx]:
                c = g.charactr[cx]
                con.clrrect(1, 11, 38, 4)
                con.gotoxy(1, 11)
                con.write(c.name)
                con.write(" WAS DRAINED!")
                # DROPLEVL
                con.gotoxy(1, 13)
                con.write("HE HAD ")
                con.write_num(c.exp)
                con.write(" EP")
                currlevl = c.charlev - 1
                if currlevl == 0:
                    c.exp = 0
                elif currlevl < 13:
                    c.exp = scn.exp_tables[c.cclass][currlevl - 1]
                else:
                    c.exp = scn.exp_tables[c.cclass][11]
                    for _ in range(13, currlevl + 1):
                        c.exp = clamp_long(
                            c.exp + scn.exp_tables[c.cclass][12])
                c.exp = clamp_long(c.exp + killexp)
                con.gotoxy(1, 14)
                con.write("HE HAS ")
                con.write_num(c.exp)
                con.write(" EP NOW")
                g.pause2()
        con.clrrect(1, 11, 38, 4)
        if g.xgoto == XGoto.XSCNMSG:   # entered via XREWARD2 (see mainline)
            return
        if not any(g.charactr[i].status == Status.OK
                   for i in range(g.partycnt)):
            g.xgoto = XGoto.XCEMETRY
            raise _ExitRewards

        # CALC1EXP
        expperch = 0
        for gi in range(4):
            if batreslt["enmyid"][gi] >= 0:
                e = scn.enemies[batreslt["enmyid"][gi]]
                # CALCKILL — XP synthesized from the monster's stats
                kill = e.hprec.level * e.hprec.hpfac * \
                    (40 if e.breathe else 20)

                def mltaddkx(multiply: int, amount: int) -> int:
                    if multiply <= 0:
                        return 0
                    return amount * (2 ** (multiply - 1))

                kill += mltaddkx(e.magspels, 35)
                kill += mltaddkx(e.prispels, 35)
                kill += mltaddkx(e.drainamt, 200)
                kill += mltaddkx(max(e.healpts, 0), 90)
                kill += 40 * (11 - e.ac)
                if e.recsn > 1:
                    kill += mltaddkx(e.recsn, 30)
                if e.unaffct > 0:
                    kill += mltaddkx((e.unaffct // 10) + 1, 40)
                n = sum(1 for i in range(1, 7) if e.wepvsty3[i])
                kill += mltaddkx(n, 35)
                n = sum(1 for i in range(7) if e.sppc[i])
                kill += mltaddkx(n, 40)
                expperch = clamp_long(
                    expperch + kill * batreslt["enmycnt"][gi])
        expperch //= max(alivecnt, 1)

        con.clrrect(13, 1, 26, 4)
        con.gotoxy(13, 1)
        con.write("FOR KILLING THE MONSTERS")
        con.gotoxy(13, 2)
        con.write("EACH SURVIVOR GETS ")
        con.write_num(expperch)
        con.gotoxy(13, 3)
        con.write("EXPERIENCE POINTS")
        g.pause2()
        for i in range(g.partycnt):
            if g.charactr[i].status == Status.OK:
                g.charactr[i].exp = clamp_long(g.charactr[i].exp + expperch)

    # ---- CHSTGOLD -------------------------------------------------------------

    def enmyrewd() -> None:
        nonlocal oneortwo, rewardi
        enemy = scn.enemies[g.enemyinx]
        if enemy.unique > 0:
            enemy.unique -= 1
        oneortwo = 1
        if g.attk012 == 0:
            rewardi = enemy.reward1
        elif g.attk012 == 1:
            rewardi = enemy.reward1
            oneortwo = 2
        else:
            rewardi = enemy.reward2

    def founditm(fndcharx: int, itemindx: int) -> None:
        obj = scn.objects[itemindx]
        con.clrrect(1, 11, 38, 4)
        con.gotoxy(1, 12)
        con.write(g.charactr[fndcharx].name)
        con.write(" FOUND - ")
        con.write(obj.name_unknown)
        g.charactr[fndcharx].possessions.append(Possession(
            equipped=False, identified=False, cursed=False,
            eqindex=itemindx))

    def chstgold() -> None:
        nonlocal trap3typ
        gold2one = 0
        enmyrewd()
        rewardz = scn.rewards[rewardi]
        chrxchst = 0

        def prtrapty(traptype: int, trap3ty: int) -> None:
            names = ["TRAPLESS CHEST", "POISON NEEDLE", "GAS BOMB", "",
                     "TELEPORTER", "ANTI-MAGE", "ANTI-PRIEST", "ALARM"]
            if traptype == 3:
                con.write(("CROSSBOW BOLT", "EXPLODING BOX", "SPLINTERS",
                           "BLADES", "STUNNER")[trap3ty])
            else:
                con.write(names[traptype])
            g.pause2()

        def achest() -> None:
            nonlocal trap3typ, chrxchst
            whotried = [False] * 6

            # GTTRAPTY
            btrapped = any(rewardz["traps"])
            trap3typ = random() % 5
            traptype = 0
            if btrapped and (random() % 15) <= (4 + g.mazelev):
                zero99 = random() % 100
                traptype = 0
                while zero99 > 0:
                    while True:
                        if traptype < 7:
                            zero99 -= 5 if traptype == 3 else 1
                            traptype += 1
                        else:
                            traptype = 1
                        if rewardz["traps"][traptype]:
                            break

            def hpdamage(charxhit: int, hitcnt: int, hitdam: int) -> None:
                nonlocal alivecnt
                totdam = sum((random() % hitdam) + 1
                             for _ in range(hitcnt))
                c = g.charactr[charxhit]
                c.hpleft -= totdam
                if c.hpleft < 1:
                    c.hpleft = 0
                    c.status = Status.DEAD
                    con.clrrect(1, 11, 38, 4)
                    con.gotoxy(1, 12)
                    con.write(c.name)
                    con.write(" DIES!")
                    alivecnt -= 1
                    if alivecnt == 0:
                        g.xgoto = XGoto.XCEMETRY
                        raise _ExitRewards

            def antipm(bmagedam: bool) -> None:
                for cp in range(g.partycnt):
                    c = g.charactr[cp]
                    plyzston = (random() % 20) < c.luckskil[4]

                    def isstoned() -> None:
                        if c.status < Status.STONED:
                            c.status = Status.STONED

                    def isplyze() -> None:
                        if c.status < Status.PLYZE:
                            c.status = Status.PLYZE

                    if c.cclass == CClass.MAGE and bmagedam:
                        isplyze() if plyzston else isstoned()
                    elif c.cclass == CClass.SAMURAI and bmagedam:
                        if not plyzston:
                            isplyze()
                    elif c.cclass == CClass.PRIEST and not bmagedam:
                        isplyze() if plyzston else isstoned()
                    elif c.cclass == CClass.BISHOP and not bmagedam:
                        if not plyzston:
                            isplyze()

            def dotrapdm() -> None:
                con.clrrect(13, 8, 26, 2)
                con.gotoxy(13, 8)
                if traptype != 0:
                    con.write("OOPPS! A ")
                    prtrapty(traptype, trap3typ)
                else:
                    con.write("THE CHEST WAS NOT TRAPPED")
                g.pause2()
                if traptype == 1:      # poison
                    g.charactr[chrxchst].lostxyl[0] += 1
                elif traptype == 2:    # gas
                    for cx in range(g.partycnt):
                        # WC016: luck skill index 2
                        if (random() % 20) < g.charactr[cx].luckskil[2]:
                            g.charactr[cx].lostxyl[0] = 1
                elif traptype == 3:    # TYPE3DAM
                    def hpdamall(chanchit: int, hitcnt: int,
                                 hitdam: int) -> None:
                        for cx in range(g.partycnt):
                            if (random() % 100) < chanchit:
                                hpdamage(cx, hitcnt, hitdam)
                            elif (random() % 100) < chanchit:
                                hpdamage(cx, hitcnt, (hitdam // 2) + 1)

                    if trap3typ == 0:
                        hpdamage(chrxchst, g.mazelev, 8)
                    elif trap3typ == 1:
                        hpdamall(50, g.mazelev, 8)
                    elif trap3typ == 2:
                        hpdamall(70, g.mazelev, 6)
                    elif trap3typ == 3:
                        hpdamall(30, g.mazelev, 12)
                    elif trap3typ == 4:
                        g.charactr[chrxchst].status = Status.PLYZE
                elif traptype == 4:    # teleporter
                    g.mazex = random() % 20
                    g.mazey = random() % 20
                    g.directio = random() % 4
                elif traptype == 5:
                    antipm(True)
                elif traptype == 6:
                    antipm(False)
                elif traptype == 7:    # alarm
                    g.chstalrm = 1
                    raise _ExitRewards
                raise _ExitAchest

            def prtrap() -> None:
                con.clrrect(13, 8, 26, 2)
                con.gotoxy(13, 8)
                prtrapty(traptype, trap3typ)
                g.pause2()

            def prrndtrp() -> None:
                trap = 0
                for _ in range(random() % 50):
                    trap = 0 if trap == 7 else trap + 1
                con.clrrect(13, 8, 26, 2)
                con.gotoxy(13, 8)
                prtrapty(trap, random() % 5)
                g.pause2()

            def inspchst() -> None:
                nonlocal chrxchst
                try:
                    con.clrrect(13, 8, 26, 2)
                    con.gotoxy(15, 8)
                    con.write("WHO (#) WILL INSPECT?")
                    g.getkey()
                    charinsp = ord(g.inchar) - ord("0") - 1
                    if not (0 <= charinsp < g.partycnt):
                        raise _ExitInspchst
                    c = g.charactr[charinsp]
                    if c.status != Status.OK:
                        raise _ExitInspchst
                    if whotried[charinsp]:
                        con.clrrect(13, 8, 26, 1)
                        con.gotoxy(16, 8)
                        con.write("YOU ALREADY LOOKED!")
                        g.pause2()
                        raise _ExitInspchst
                    whotried[charinsp] = True
                    chncgood = c.attrib[Attrib.AGILITY]
                    if c.cclass == CClass.THIEF:
                        chncgood *= 6
                    elif c.cclass == CClass.NINJA:
                        chncgood *= 4
                    chncgood = min(chncgood, 95)
                    chrxchst = charinsp
                    if (random() % 100) < chncgood:
                        prtrap()
                    elif (random() % 20) > c.attrib[Attrib.AGILITY]:
                        dotrapdm()
                    else:
                        prrndtrp()
                except _ExitInspchst:
                    pass

            def calfoch() -> None:
                nonlocal chrxchst
                con.clrrect(13, 8, 26, 2)
                con.gotoxy(14, 8)
                con.write("WHO (#) WILL CAST CALFO?")
                g.getkey()
                chrxchst = ord(g.inchar) - ord("0") - 1
                if not (0 <= chrxchst < g.partycnt):
                    return
                c = g.charactr[chrxchst]
                if not c.spells_known[28] or c.priestsp[1] == 0 \
                        or c.status != Status.OK:
                    return
                c.priestsp[1] -= 1
                if (random() % 100) < 95:
                    prtrap()
                else:
                    prrndtrp()

            def disarmtr() -> None:
                nonlocal chrxchst
                try:
                    con.clrrect(13, 8, 26, 2)
                    con.gotoxy(16, 8)
                    con.write("WHO (#) WILL DISARM?")
                    g.getkey()
                    chrxchst = ord(g.inchar) - ord("0") - 1
                    if not (0 <= chrxchst < g.partycnt):
                        raise _ExitDisarmtr
                    c = g.charactr[chrxchst]
                    if c.status != Status.OK:
                        raise _ExitDisarmtr
                    con.clrrect(13, 8, 26, 2)
                    con.gotoxy(13, 8)
                    con.write("WHAT TRAP >")
                    trapstr = g.getline()

                    def disarm() -> None:
                        con.clrrect(13, 8, 26, 2)
                        con.gotoxy(18, 8)
                        bonus = 50 if c.cclass in (CClass.THIEF,
                                                   CClass.NINJA) else 0
                        if (random() % 70) < (c.charlev - g.mazelev
                                              + bonus):
                            con.write("YOU DISARMED IT!")
                            g.pause2()
                            raise _ExitAchest
                        elif (random() % 20) < c.attrib[Attrib.AGILITY]:
                            con.write("DISARM FAILED!!")
                            g.pause2()
                            raise _ExitDisarmtr
                        else:
                            con.write("YOU SET IT OFF!")
                            g.pause2()
                            dotrapdm()

                    if trapstr == "POISON NEEDLE" and traptype == 1:
                        disarm()
                    elif trapstr == "GAS BOMB" and traptype == 2:
                        disarm()
                    elif traptype == 3:
                        expected = ("CROSSBOW BOLT", "EXPLODING BOX",
                                    "SPLINTERS", "BLADES", "STUNNER")
                        if trapstr == expected[trap3typ]:
                            disarm()
                        dotrapdm()   # WC037
                    elif trapstr == "TELEPORTER" and traptype == 4:
                        disarm()
                    elif trapstr == "ANTI-MAGE" and traptype == 5:
                        disarm()
                    elif trapstr == "ANTI-PRIEST" and traptype == 6:
                        disarm()
                    elif trapstr == "ALARM" and traptype == 7:
                        disarm()
                    else:
                        dotrapdm()
                except _ExitDisarmtr:
                    pass

            def openchst() -> None:
                nonlocal chrxchst
                con.clrrect(13, 8, 26, 2)
                con.gotoxy(17, 8)
                con.write("WHO (#) WILL OPEN?")
                g.getkey()
                chrxchst = ord(g.inchar) - ord("0") - 1
                if not (0 <= chrxchst < g.partycnt):
                    return
                if g.charactr[chrxchst].status != Status.OK:
                    return
                if traptype == 0:
                    raise _ExitAchest
                if (random() % 1000) < g.charactr[chrxchst].charlev:
                    raise _ExitAchest
                dotrapdm()

            con.clrrect(13, 6, 26, 4)
            con.gotoxy(13, 6)
            con.write("A CHEST! YOU MAY:")
            while True:
                con.clrrect(13, 8, 26, 2)
                con.gotoxy(13, 8)
                con.write("O)PEN     C)ALFO   L)EAVE")
                con.gotoxy(13, 9)
                con.write("I)NSPECT  D)ISARM")
                g.getkey()
                if g.inchar == "O":
                    openchst()
                elif g.inchar == "L":
                    raise _ExitRewards
                elif g.inchar == "I":
                    inspchst()
                elif g.inchar == "C":
                    calfoch()
                elif g.inchar == "D":
                    disarmtr()

        # -- reward draws ------------------------------------------------------

        def calculat(tries: int, aveamt: int, minadd: int) -> int:
            total = minadd
            for _ in range(tries):
                total += (random() % max(aveamt, 1)) + 1
            return total

        def getrewrd(rm: dict) -> None:
            nonlocal gold2one
            if rm["percent"] < (random() % 100):
                return
            if rm["kind"] == "gold":
                amt = calculat(rm["tries"], rm["aveamt"], rm["minadd"])
                amt *= rm["multx"]
                amt *= calculat(rm["tries2"], rm["aveamt2"], rm["minadd2"])
                amt *= oneortwo
                gold2one = clamp_long(gold2one + amt)
            else:
                # ITEMREWD (WC033: find a party member with room)
                carrier = -1
                for cy in range(g.partycnt):
                    if len(g.charactr[cy].possessions) < 8:
                        carrier = cy
                if carrier == -1:
                    con.gotoxy(1, 12)
                    con.write("PARTY INVENTORY FULL !")
                    con.gotoxy(1, 13)
                    con.write("TREASURE LOST !")
                    g.pause2()
                    return
                chariiii = 0
                while (calculat(1, 100, 1) < rm["percbigr"]
                       and chariiii < rm["maxtimes"]):
                    chariiii += 1
                itemindx = rm["minindx"] + (random() % (rm["range"] + 1)) \
                    + rm["mfactor"] * chariiii    # WC022
                itemindx = min(itemindx, len(scn.objects) - 1)
                founditm(carrier, itemindx)
                g.pause2()

        try:
            if rewardz["bchest"] and g.chstalrm != 1:
                achest()
        except _ExitAchest:
            pass
        if not rewardz["bchest"]:
            g.chstalrm = 0
        elif g.chstalrm == 1:
            g.chstalrm = 0
        con.clrrect(1, 11, 38, 4)
        for rm in rewardz["rewards"]:
            getrewrd(rm)

        # GIVEGOLD
        gold2one //= max(alivecnt, 1)
        con.clrrect(1, 11, 38, 4)
        con.gotoxy(1, 12)
        con.write("EACH SHARE IS WORTH ")
        con.write_num(gold2one)
        con.write(" GP!")
        for i in range(g.partycnt):
            if g.charactr[i].status == Status.OK:
                g.charactr[i].gold = clamp_long(
                    g.charactr[i].gold + gold2one)
        g.pause2()

    # ---- REWARDS mainline --------------------------------------------------------

    try:
        if g.xgoto == XGoto.XREWARD:
            g.xgoto = XGoto.XRUNNER
            giveexp()
            chstgold()
        elif g.xgoto == XGoto.XREWARD2:
            g.xgoto = XGoto.XSCNMSG   # set before giveexp's XREWARD2 check
            giveexp()
            g.llbase04 = 0
    except _ExitRewards:
        pass
    raise ExitSegment
