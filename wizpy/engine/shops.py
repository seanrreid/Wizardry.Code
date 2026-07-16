"""SEGMENT PROCEDURE SHOPS — Temple of Cant, Boltac's, cemetery, edge of
town, win check.  From Wiz1B/SHOPS.TEXT + Wiz1A/SHOPS2.TEXT.

Fixes carried: WC029 (inventory-full/cursed/fee guards), WC040 (pool gold).
Item index 94 is the Amulet of Werdna (CHK4WIN).
"""

from __future__ import annotations

from wizpy.engine.game import ExitSegment, Game
from wizpy.engine.rng import random
from wizpy.engine.types import (
    Attrib, Possession, Status, XGoto, clamp_long,
)
from wizpy.ui.console import CR

AMULET_INDEX = 94


class _ExitCant(Exception):
    pass


class _ExitCantShop(Exception):
    pass


class _ExitDoPlayer(Exception):
    pass


class _ExitSellIdun(Exception):
    pass


class _ExitPurchase(Exception):
    pass


class _ExitTransact(Exception):
    pass


# ---- Temple of Cant ---------------------------------------------------------

def cant(g: Game) -> None:
    con = g.con
    g.xgoto = XGoto.XCASTLE

    def cantshop() -> None:
        whohelp = -1
        who = None

        def dsp2str(s1: str, s2: str) -> None:
            g.centstr(f"** {s1}{s2} **")
            raise _ExitCantShop

        # WELCOME
        con.gotoxy(0, 13)
        con.write(chr(11))
        con.writeln(" WELCOME TO THE TEMPLE OF RADIANT CANT!")
        con.writeln()
        con.write("WHO ARE YOU HELPING ? >")
        disabled = g.getline()
        if disabled == "":
            raise _ExitCant
        whohelpx = -1
        for i in range(g.scn.roster_size):
            rec = g.get_char(i)
            if rec.name == disabled:
                whohelpx = i
                who = rec
                break
        if whohelpx < 0:
            dsp2str("", "WHO?")
        if (who.lostxyl[0] + who.lostxyl[1] + who.lostxyl[2]) != 0 \
                or who.in_maze:
            dsp2str(who.name, " IS NOT HERE")
        if who.status == Status.LOST:
            dsp2str(who.name, " IS LOST")
        if who.status == Status.OK:
            dsp2str(who.name, " IS OK")
        whohelp = whohelpx

        # PAYCANT / GETPAYER
        payamt = {
            Status.PLYZE: 100, Status.STONED: 200,
            Status.DEAD: 250, Status.ASHES: 500,
        }.get(who.status, 0)
        payamt = clamp_long(payamt * who.charlev)
        con.gotoxy(0, 17)
        con.write(chr(11))
        con.write("THE DONATION WILL BE ")
        con.write_num(payamt)
        con.writeln()
        whopay = g.getcharx(False, "WHO WILL TITHE")
        if whopay == -1:
            raise _ExitCantShop
        if payamt > g.charactr[whopay].gold:
            dsp2str("", "CHEAP APOSTATES! OUT!")
        g.charactr[whopay].gold = clamp_long(
            g.charactr[whopay].gold - payamt)

        # DOCANT
        def ashlost() -> None:
            if who.status == Status.DEAD:
                who.status = Status.ASHES
            else:
                who.status = Status.LOST
            who.in_maze = False
            g.put_char(who, whohelp)
            con.writeln()
            if who.status == Status.LOST:
                dsp2str(who.name, " WILL BE BURIED")
            else:
                dsp2str(who.name, " NEEDS KADORTO NOW")

        con.gotoxy(0, 17)
        con.write(chr(11))
        con.write("MURMUR - ")
        g.pause2()
        con.write("CHANT - ")
        g.pause2()
        con.write("PRAY - ")
        g.pause2()
        con.write("INVOKE!")
        con.writeln()
        if who.status == Status.DEAD:
            if (random() % 100) > (50 + 3 * who.attrib[Attrib.VITALITY]):
                ashlost()
            else:
                who.hpleft = 1
        elif who.status == Status.ASHES:
            if (random() % 100) > (40 + 3 * who.attrib[Attrib.VITALITY]):
                ashlost()
            else:
                who.hpleft = who.hpmax
        who.age += (random() % 52) + 1
        who.status = Status.OK
        g.put_char(who, whohelp)
        con.writeln()
        dsp2str(who.name, " IS WELL")

    try:
        while True:
            try:
                cantshop()
            except _ExitCantShop:
                pass
    except _ExitCant:
        raise ExitSegment


# ---- Boltac's Trading Post ----------------------------------------------------

def boltac(g: Game) -> None:  # noqa: C901 — mirrors the Pascal structure
    con = g.con
    halfpric = 2
    g.xgoto = XGoto.XCASTLE
    chari = -1

    SELL, UNCURSE, IDENTIFY = 0, 1, 2

    def stocked_count() -> int:
        return sum(1 for o in g.scn.objects if o.boltacxx != 0 and not o.cursed)

    def doplayer() -> None:
        objlist = [0] * 7   # 1-based like the Pascal

        def show_shop_item(slot: int, inventx: int) -> None:
            obj = g.scn.objects[inventx]
            con.gotoxy(0, 12 + slot)
            con.write(chr(29))
            objlist[slot] = inventx
            con.write(str(slot))
            con.write(")")
            con.write(obj.name, 15)
            con.write(" ")
            con.write_num(obj.price)
            if not obj.classuse[g.charactr[chari].cclass]:
                con.write(" UNUSABLE")

        def scrolpos() -> None:
            inventx = objlist[6] - 1
            for x in range(1, 7):
                while True:
                    inventx += 1
                    if inventx >= len(g.scn.objects):
                        inventx = 1
                    obj = g.scn.objects[inventx]
                    if obj.boltacxx != 0 and not obj.cursed:
                        break
                show_shop_item(x, inventx)

        def scrolneg() -> None:
            inventx = objlist[1] + 1
            for x in range(6, 0, -1):
                while True:
                    inventx -= 1
                    if inventx < 1:
                        inventx = len(g.scn.objects) - 1
                    obj = g.scn.objects[inventx]
                    if obj.boltacxx != 0 and not obj.cursed:
                        break
                show_shop_item(x, inventx)

        def purchase() -> None:
            c = g.charactr[chari]

            def aastraa(s: str) -> None:
                g.centstr(f"** {s} **")
                raise _ExitPurchase

            while True:
                con.gotoxy(0, 21)
                con.writeln(chr(11))
                con.write("PURCHASE WHICH ITEM ([RETURN] EXITS) ? >")
                g.getkey()
                if g.inchar == CR:
                    raise _ExitPurchase
                buyx = ord(g.inchar) - ord("0")
                if 0 < buyx <= 6:
                    break
            obj = g.scn.objects[objlist[buyx]]
            if obj.boltacxx == 0:
                aastraa("YOU BOUGHT THE LAST ONE")
            elif len(c.possessions) == 8:
                aastraa("YOU CANNOT CARRY ANYTHING MORE")   # WC029
            elif c.gold < obj.price:
                aastraa("YOU CANNOT AFFORD IT")
            if not obj.classuse[c.cclass]:
                con.gotoxy(0, 22)
                con.write(chr(11))
                con.write("UNUSABLE ITEM - CONFIRM BUY (Y/N) ? >")
                while True:
                    g.getkey()
                    if g.inchar in ("Y", "N"):
                        break
                if g.inchar == "N":
                    aastraa("WE ALL MAKE MISTAKES")
            else:
                g.inchar = " "
            c.gold = clamp_long(c.gold - obj.price)
            c.possessions.append(Possession(
                equipped=False, identified=True, cursed=False,
                eqindex=objlist[buyx]))
            if obj.boltacxx > 0:
                obj.boltacxx -= 1
            if g.inchar == "Y":
                aastraa("ITS YOUR MONEY")
            else:
                aastraa("JUST WHAT YOU NEEDED")

        def dobuy() -> None:
            if stocked_count() == 0:
                g.centstr("** OUT OF STOCK **")
                return
            objlist[1] = 1
            objlist[6] = 1
            scroldir = 1
            notpurch = True
            con.gotoxy(0, 13)
            con.write(chr(11))
            while True:
                if notpurch:
                    if scroldir == 1:
                        scrolpos()
                    else:
                        scrolneg()
                notpurch = True
                scroldir = 1
                con.gotoxy(0, 20)
                con.write(chr(11))
                con.write("YOU HAVE ")
                con.write_num(g.charactr[chari].gold)
                con.writeln(" GOLD")
                con.writeln("YOU MAY P)URCHASE, SCROLL")
                con.write(" ", 8)
                con.writeln("F)ORWARD OR B)ACK, GO TO THE")
                con.write(" ", 8)
                con.write("S)TART, OR L)EAVE")
                con.gotoxy(41, 0)
                while True:
                    g.getkey()
                    if g.inchar in ("P", "F", "B", "S", "L"):
                        break
                if g.inchar == "P":
                    try:
                        purchase()
                    except _ExitPurchase:
                        pass
                elif g.inchar == "S":
                    objlist[6] = 1
                elif g.inchar == "B":
                    scroldir = -1
                if g.inchar == "L":
                    return

        def sellidun(action: int) -> None:
            c = g.charactr[chari]
            posslist: list[int] = []

            def sale_price(possx: int) -> int:
                obj = g.scn.objects[c.possessions[possx].eqindex]
                price = obj.price // halfpric
                if action == SELL and not c.possessions[possx].identified:
                    price = 1
                return price

            def listposs() -> None:
                nonlocal posslist
                con.gotoxy(0, 13)
                con.write(chr(11))
                posslist = list(range(len(c.possessions)))
                for i, possx in enumerate(posslist):
                    p = c.possessions[possx]
                    obj = g.scn.objects[p.eqindex]
                    con.write(str(i + 1))
                    con.write(")")
                    con.write(obj.name if p.identified else obj.name_unknown,
                              15)
                    con.write(" ")
                    con.write_num(sale_price(possx))
                    con.writeln()

            def transact(tranobjx: int) -> None:
                p = c.possessions[tranobjx]
                obj = g.scn.objects[p.eqindex]
                price = sale_price(tranobjx)

                def aastraa(s: str) -> None:
                    g.centstr(s)
                    raise _ExitTransact

                if action == SELL:
                    if p.cursed:
                        aastraa("** WE DO NOT BUY CURSED ITEMS **")  # WC029
                else:
                    if not p.cursed and action == UNCURSE:
                        aastraa("** THAT IS NOT A CURSED ITEM **")
                    if p.identified and action == IDENTIFY:
                        aastraa("** THAT HAS BEEN IDENTIFIED **")
                    if c.gold < price:
                        aastraa("** YOU CANNOT AFFORD THE FEE **")   # WC029
                if action == SELL:
                    c.gold = clamp_long(c.gold + price)
                else:
                    c.gold = clamp_long(c.gold - price)
                if action == IDENTIFY:
                    p.identified = True
                else:
                    c.possessions.pop(tranobjx)
                    if action == SELL and obj.boltacxx > -1:
                        obj.boltacxx += 1
                g.centstr("** ANYTHING ELSE, SIRE? **")
                listposs()

            try:
                listposs()
                while True:
                    if len(c.possessions) == 0:
                        raise _ExitSellIdun
                    con.gotoxy(0, 22)
                    con.write(chr(11))
                    if action == SELL:
                        con.write("WHICH DO YOU WISH TO SELL ? >")
                    elif action == UNCURSE:
                        con.write("WHICH DO YOU WISH UNCURSED ? >")
                    else:
                        con.write("WHICH DO YOU WISH IDENTIFIED ? >")
                    g.getkey()
                    if g.inchar == CR:
                        raise _ExitSellIdun
                    tranobjx = ord(g.inchar) - ord("0")
                    if 0 < tranobjx <= len(c.possessions):
                        try:
                            transact(tranobjx - 1)
                        except _ExitTransact:
                            pass
            except _ExitSellIdun:
                pass

        try:
            while True:
                c = g.charactr[chari]
                con.gotoxy(0, 13)
                con.write(chr(11))
                con.write("      WELCOME ")
                con.write(c.name)
                con.writeln()
                con.write("     YOU HAVE ")
                con.write_num(c.gold)
                con.writeln(" GOLD")
                con.writeln()
                con.writeln("YOU MAY POOL G)OLD, B)UY  AN ITEM,")  # WC040
                con.writeln("        S)ELL AN ITEM, HAVE AN ITEM")
                con.writeln("        U)NCURSED,  OR HAVE AN ITEM")
                con.writeln("        I)DENTIFIED, OR L)EAVE")
                con.gotoxy(41, 0)
                g.getkey()
                if g.inchar == "G":
                    g.pool_all_gold(chari)   # WC040
                elif g.inchar == "U":
                    sellidun(UNCURSE)
                elif g.inchar == "I":
                    sellidun(IDENTIFY)
                elif g.inchar == "S":
                    sellidun(SELL)
                elif g.inchar == "B":
                    dobuy()
                elif g.inchar == "L":
                    raise _ExitDoPlayer
        except _ExitDoPlayer:
            pass

    while True:
        con.gotoxy(0, 13)
        con.write(chr(11))
        con.write("       WELCOME TO THE TRADING POST")
        con.writeln()
        chari = g.getcharx(False, "WHO WILL ENTER")
        if chari == -1:
            raise ExitSegment
        if chari < g.partycnt:
            doplayer()


# ---- Cemetery ------------------------------------------------------------------

def cemetary(g: Game) -> None:
    con = g.con

    def badstuff() -> None:
        for i in range(g.partycnt):
            c = g.charactr[i]
            if c.status != Status.LOST:
                if c.status < Status.DEAD:
                    c.status = Status.DEAD
                c.in_maze = False
                c.gold //= 2
                # BREAKPOS — luck check per non-cursed item
                keep = []
                for p in c.possessions:
                    if p.cursed or (random() % 21) <= c.attrib[Attrib.LUCK]:
                        keep.append(p)
                c.possessions = keep
                if (random() % 50) < g.mazelev:
                    c.lostxyl[0] = c.lostxyl[1] = c.lostxyl[2] = -1
                else:
                    c.lostxyl[0] = g.mazex
                    c.lostxyl[1] = g.mazey
                    c.lostxyl[2] = g.mazelev
                g.put_char(c, g.chardisk[i])

    badstuff()
    gfx = con.gfx
    gfx.clrrect(0, 0, 40, 24)
    con.graphics()
    for i in range(g.partycnt):
        # TOMBSTON — text-mode stand-in for the hi-res tombstones
        tx = 20 * (i % 2)
        ty = 3 * (i // 2)
        gfx.gotoxy(tx, ty)
        gfx.write("   _______   ")
        gfx.gotoxy(tx, ty + 1)
        gfx.write(" /  R.I.P.  \\")
        gfx.gotoxy(tx, ty + 2)
        gfx.write(f"| {g.charactr[i].name[:11]:^11} |")
    gfx.gotoxy(0, 19)
    gfx.write("+" + "-" * 38 + "+")
    gfx.gotoxy(1, 20)
    gfx.write("YOUR ENTIRE PARTY HAS BEEN SLAUGHTERED")
    gfx.gotoxy(1, 22)
    gfx.write("  PRESS RETURN TO LEAVE THE CEMETERY  ")
    gfx.gotoxy(0, 23)
    gfx.write("+" + "-" * 38 + "+")
    g.partycnt = 0
    while g.getkey() != CR:
        pass
    con.write(chr(12))
    con.gotoxy(41, 0)
    g.llbase04 = -2
    g.xgoto = XGoto.XSCNMSG
    raise ExitSegment


# ---- Edge of Town ----------------------------------------------------------------

def edgetown(g: Game) -> None:
    con = g.con

    def entmaze() -> None:
        con.gotoxy(0, 13)
        con.writeln(chr(11))
        con.writeln("ENTERING", 24)
        con.writeln(g.scn.gamename, 20 + len(g.scn.gamename) // 2)
        con.gotoxy(41, 0)
        g.xgoto = XGoto.XNEWMAZE
        g.mazex = 0
        g.mazey = 0
        g.mazelev = -1
        g.directio = 0
        raise ExitSegment

    def updchars() -> None:
        for x in range(g.partycnt):
            g.charactr[x].in_maze = False
            g.put_char(g.charactr[x], g.chardisk[x])
        g.partycnt = 0
        raise ExitSegment

    con.gotoxy(0, 13)
    if g.partycnt == 0:
        con.write(chr(11))
        con.writeln("YOU MAY GO TO THE T)RAINING GROUNDS,")
        con.writeln("RETURN TO THE C)ASTLE, OR L)EAVE THE")
        con.writeln("GAME.")
    else:
        con.write(chr(11))
        con.writeln("YOU MAY ENTER THE M)AZE, THE T)RAINING")
        con.writeln("GROUNDS, C)ASTLE,  OR L)EAVE THE GAME.")
    while True:
        con.gotoxy(41, 0)
        g.getkey()
        if g.inchar in ("T", "C", "L") or (
                g.inchar == "M" and g.partycnt > 0):
            break
    if g.inchar == "M":
        entmaze()
    elif g.inchar == "T":
        g.xgoto = XGoto.XTRAININ
        updchars()
    elif g.inchar == "L":
        g.xgoto = XGoto.XDONE
        updchars()
    else:
        g.xgoto = XGoto.XCASTLE
        raise ExitSegment


# ---- CHK4WIN ------------------------------------------------------------------------

def chk4win(g: Game) -> None:
    con = g.con
    wongame = False
    for charx in range(g.partycnt):
        c = g.charactr[charx]
        for p in c.possessions:
            if p.eqindex == AMULET_INDEX:
                wongame = True
        c.lostxyl[0] = c.lostxyl[1] = c.lostxyl[2] = 0

    if wongame:
        for charx in range(g.partycnt):
            c = g.charactr[charx]
            c.possessions = []
            c.gold = c.gold % 10000          # GOLD.HIGH/MID zeroed
            c.exp = clamp_long(c.exp + 250_000)
            c.lostxyl[3] |= 1                # honor-guard chevron award bit
        con.write(chr(12))
        con.textmode()
        con.writeln("*** CONGRATULATIONS ***", 32)
        con.writeln()
        con.writeln("YOU HAVE COMPLETED YOUR QUEST AND THE")
        con.writeln("AMULET IS NOW BACK IN THE HANDS OF")
        con.writeln("YOUR BENIFICENT RULER, TREBOR.")
        con.writeln()
        con.writeln("IN RETURN FOR THIS, HE GRANTS YOU A")
        con.writeln("BOON OF 250,000 EXPERIENCE POINTS")
        con.writeln("EACH!")
        con.writeln()
        con.writeln("ADDITIONALLY, YOU WILL BE INITIATED")
        con.writeln("INTO THE OVERLORD'S HONOR GUARD AND")
        con.writeln("THUS WILL BE ENTITLED TO WEAR THE")
        con.writeln("CHEVRON (>) OF THIS RANK EVERMORE.")
        con.writeln()
        con.writeln("PRESS [RETURN], HONORED ONES")
        con.gotoxy(41, 0)
        while g.getkey() != CR:
            pass
        con.write(chr(12))

    for charx in range(g.partycnt):
        c = g.charactr[charx]
        c.in_maze = c.status == Status.OK
        g.put_char(c, g.chardisk[charx])

    # compact the party down to the OK members
    possi = 0
    for charx in range(g.partycnt):
        g.charactr[possi] = g.charactr[charx]
        g.chardisk[possi] = g.chardisk[charx]
        if g.charactr[possi].status == Status.OK:
            possi += 1
    g.partycnt = possi
    g.xgoto = XGoto.XCASTLE
    raise ExitSegment


def shops(g: Game) -> None:
    try:
        if g.xgoto == XGoto.XCEMETRY:
            cemetary(g)
        elif g.xgoto == XGoto.XCANT:
            cant(g)
        elif g.xgoto == XGoto.XBOLTAC:
            boltac(g)
        elif g.xgoto == XGoto.XCHK4WIN:
            chk4win(g)
        elif g.xgoto == XGoto.XEDGTOWN:
            edgetown(g)
    except ExitSegment:
        pass
