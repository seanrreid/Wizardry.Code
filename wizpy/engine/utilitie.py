"""SEGMENT PROCEDURE UTILITIE — equip, reorder, camp spells, maze entry.

From Wiz1C/UTILITIE.TEXT + Wiz1B/UTILITIE2.TEXT + UTILITIE3.TEXT.
Fixes carried: WC001 (IDITEM key range), WC002 (MORGUE spelling),
WC007 (special 23 party loop), WC010 (regen stacking), WC030 (ninja),
WC043 (KANDI locate detail).
"""

from __future__ import annotations

from wizpy.engine.game import ExitSegment, Game
from wizpy.engine.rng import random
from wizpy.engine.types import (
    Attrib, CClass, ObjType, Race, Square, Status, Wall, XGoto, clamp_long,
)
from wizpy.ui.console import CR, ESC


class _ExitUtilitie(ExitSegment):
    pass


# ---- EQUIPCHR and friends (UTILITIE2) ----------------------------------------

def _uplckskl(char, lssub: int, lsmodamt: int) -> None:
    v = char.luckskil[lssub] - lsmodamt
    char.luckskil[lssub] = max(v, 1)


def _armorpow(g: Game, char, poss, objid: int, state: dict) -> None:
    """ARMORPOW — apply one equipped item's combat stats."""
    obj = g.scn.objects[objid]
    state["unarmed"] = False
    poss.cursed = obj.cursed
    if obj.align == 0 or obj.align == char.align:
        if obj.xtraswng > char.swingcnt:
            char.swingcnt = obj.xtraswng
        char.armorcl -= obj.armormod
        char.hpcalcmd += obj.wephitmd
        if obj.objtype == ObjType.WEAPON:
            minad = char.hpdamrc.hpminad
            char.hpdamrc.level = obj.wephpdam.level
            char.hpdamrc.hpfac = obj.wephpdam.hpfac
            char.hpdamrc.hpminad = obj.wephpdam.hpminad + minad
            char.crithitm = char.crithitm or obj.crithitm
            char.wepvstyp = list(obj.wepvstyp[:14])
    else:
        char.hpcalcmd -= 1
        char.armorcl += 1
        char.crithitm = False
        poss.cursed = True


def _normpow(g: Game, char, canuse: dict) -> None:
    """NORMPOW — carried-item passives (regen stacks per WC010)."""
    for t in ObjType:
        canuse[t] = False
    for poss in char.possessions:
        obj = g.scn.objects[poss.eqindex]
        if obj.classuse[char.cclass]:
            canuse[obj.objtype] = True
        char.healpts += obj.healpts   # WC010
        for x in range(14):
            char.wepvsty2[0][x] = char.wepvsty2[0][x] or obj.wepvsty2[x]
        for y in range(7):
            char.wepvsty3[0][y] = char.wepvsty3[0][y] or obj.wepvsty3[y]


def _chspcpow(g: Game, char) -> None:
    """CHSPCPOW — offer to invoke items' special powers."""
    con = g.con
    for poss in list(char.possessions):
        if poss.eqindex <= 0:
            continue
        obj = g.scn.objects[poss.eqindex]
        if obj.special <= 0:
            continue
        con.write(chr(12))
        con.writeln("WILL YOU INVOKE THE SPECIAL POWER OF")
        con.write("YOUR ")
        con.write(obj.name if poss.identified else obj.name_unknown)
        con.write(" (Y/N) ? >")
        while True:
            g.getkey()
            if g.inchar in ("Y", "N"):
                break
        if g.inchar == "N":
            continue
        if (random() % 100) < obj.chgchanc:
            poss.eqindex = obj.changeto

        def spc1to12(attr2mod: int, modamt: int) -> None:
            attrx = attr2mod - 1        # 1..6 -> 0..5
            v = char.attrib[attrx] + modamt
            if 2 < v < 19:
                char.attrib[attrx] = v

        sp = obj.special
        if sp < 7:
            spc1to12(sp, 1)
        elif sp < 13:
            spc1to12(sp - 6, -1)
        elif sp == 13:
            if char.age > 1040:
                char.age -= 52
        elif sp == 14:
            char.age += 52
        elif sp == 15:
            char.cclass = CClass.SAMURAI
        elif sp == 16:
            char.cclass = CClass.LORD
        elif sp == 17:
            char.cclass = CClass.NINJA
        elif sp == 18:
            char.gold = clamp_long(char.gold + 50_000)
        elif sp == 19:
            char.exp = clamp_long(char.exp + 50_000)
        elif sp == 20:
            char.status = Status.LOST
        elif sp == 21:
            char.status = Status.OK
            char.hpleft = char.hpmax
            char.lostxyl[0] = 0
        elif sp == 22:
            char.hpmax += 1
        elif sp == 23:
            for x in range(g.partycnt):   # WC007: PARTYCNT - 1 bound
                g.charactr[x].hpleft = g.charactr[x].hpmax


def equipchr(g: Game, chari: int, equipall: bool) -> None:
    """EQUIPCHR — full recompute of a character's combat stats + equip."""
    con = g.con
    char = g.charactr[chari]
    canuse: dict = {}
    state = {"unarmed": True}

    tempx = (20 - char.charlev // 5) - (char.attrib[Attrib.LUCK] // 6)
    tempx = max(tempx, 1)
    char.luckskil = [tempx] * 5

    cls = char.cclass
    if cls == CClass.FIGHTER:
        _uplckskl(char, 0, 3)
    elif cls == CClass.MAGE:
        _uplckskl(char, 4, 3)
    elif cls == CClass.PRIEST:
        _uplckskl(char, 1, 3)
    elif cls == CClass.THIEF:
        _uplckskl(char, 3, 3)
    elif cls == CClass.BISHOP:
        _uplckskl(char, 2, 2)
        _uplckskl(char, 4, 2)
        _uplckskl(char, 1, 2)
    elif cls == CClass.SAMURAI:
        _uplckskl(char, 0, 2)
        _uplckskl(char, 4, 2)
    elif cls == CClass.LORD:
        _uplckskl(char, 0, 2)
        _uplckskl(char, 1, 2)
    elif cls == CClass.NINJA:
        _uplckskl(char, 0, 3)
        _uplckskl(char, 1, 2)
        _uplckskl(char, 2, 4)
        _uplckskl(char, 3, 3)
        _uplckskl(char, 4, 2)

    race = char.race
    if race == Race.HUMAN:
        _uplckskl(char, 0, 1)
    elif race == Race.ELF:
        _uplckskl(char, 2, 2)
    elif race == Race.DWARF:
        _uplckskl(char, 3, 4)
    elif race == Race.GNOME:
        _uplckskl(char, 1, 2)
    elif race == Race.HOBBIT:
        _uplckskl(char, 4, 3)

    if not equipall:
        for p in char.possessions:
            p.equipped = False

    if cls in (CClass.PRIEST, CClass.FIGHTER, CClass.SAMURAI, CClass.LORD,
               CClass.NINJA):
        char.hpcalcmd = 2 + char.charlev // 3
    else:
        char.hpcalcmd = char.charlev // 5

    char.hpdamrc.level = 2
    char.hpdamrc.hpfac = 2
    char.hpdamrc.hpminad = 0

    if char.attrib[Attrib.STRENGTH] > 15:
        char.hpcalcmd += char.attrib[Attrib.STRENGTH] - 15
        char.hpdamrc.hpminad = char.attrib[Attrib.STRENGTH] - 15
    elif char.attrib[Attrib.STRENGTH] < 6:
        char.hpcalcmd += char.attrib[Attrib.STRENGTH] - 6

    char.healpts = 0
    char.crithitm = cls == CClass.NINJA
    char.swingcnt = 1
    if cls == CClass.NINJA:
        char.hpdamrc.hpfac = 8          # WC030 (bare hands 2d8)
    char.armorcl = 10
    if cls in (CClass.FIGHTER, CClass.SAMURAI, CClass.LORD, CClass.NINJA):
        char.swingcnt += char.charlev // 5 + (1 if cls == CClass.NINJA else 0)
    if char.swingcnt > 10:
        char.swingcnt = 10

    # INITSTUF
    char.wepvsty2 = [[False] * 14, [False] * 14]
    char.wepvsty3 = [[False] * 7, [False] * 7]
    char.wepvstyp = [False] * 14

    _normpow(g, char, canuse)
    state["unarmed"] = True

    def doequip(obji: ObjType) -> None:
        if not canuse.get(obji, False):
            return
        con.write(chr(12))
        con.write("SELECT ")
        con.write({
            ObjType.WEAPON: "WEAPON", ObjType.ARMOR: "ARMOR",
            ObjType.SHIELD: "SHIELD", ObjType.HELMET: "HELMET",
            ObjType.GAUNTLET: "GAUNTLETS", ObjType.MISC: "MISC. ITEM",
        }.get(obji, "ITEM"))
        con.write(" FOR ")
        con.writeln(char.name)
        con.writeln()
        con.writeln()
        objlist: list[int] = []      # possession indexes of this type
        for possi, poss in enumerate(char.possessions):
            if poss.eqindex > 0:
                obj = g.scn.objects[poss.eqindex]
                if obj.objtype == obji and obj.classuse[char.cclass]:
                    objlist.append(possi)
                    con.write(" ", 10)
                    con.write(str(len(objlist)))
                    con.write(")")
                    if poss.cursed:
                        con.write("-")
                    elif poss.identified:
                        con.write(" ")
                    else:
                        con.write("?")
                    con.writeln(
                        obj.name if poss.identified else obj.name_unknown)

        cursed_slot = 0
        for i, possi in enumerate(objlist, start=1):
            if char.possessions[possi].cursed:
                cursed_slot = i
        if cursed_slot == 0:
            # EQUIPONE
            while True:
                con.gotoxy(0, 15)
                con.write(chr(11))
                con.write("WHICH ONE ([RET] FOR NONE) ? >")
                g.getkey()
                if g.inchar == CR:
                    break
                n = ord(g.inchar) - ord("0")
                if 0 < n <= len(objlist):
                    possi = objlist[n - 1]
                    char.possessions[possi].equipped = True
                    _armorpow(g, char, char.possessions[possi],
                              char.possessions[possi].eqindex, state)
                    break
        # re-check for a cursed item (an equip above may have cursed one)
        cursed_slot = 0
        for i, possi in enumerate(objlist, start=1):
            if char.possessions[possi].cursed:
                cursed_slot = i
        if cursed_slot > 0:
            con.gotoxy(7, 23)
            con.write("** CURSED **")
            possi = objlist[cursed_slot - 1]
            char.possessions[possi].equipped = True
            _armorpow(g, char, char.possessions[possi],
                      char.possessions[possi].eqindex, state)

    if not equipall:
        for obji in (ObjType.WEAPON, ObjType.ARMOR, ObjType.SHIELD,
                     ObjType.HELMET, ObjType.GAUNTLET, ObjType.MISC):
            doequip(obji)
        _chspcpow(g, char)
    else:
        # ARM4CHAR — re-apply already-equipped items
        for poss in char.possessions:
            if poss.equipped:
                _armorpow(g, char, poss, poss.eqindex, state)

    if char.cclass == CClass.NINJA and state["unarmed"]:
        char.armorcl -= char.charlev    # WC030 (1 AC per level unarmed)


def equip6(g: Game) -> None:
    for partyx in range(g.partycnt):
        equipchr(g, partyx, equipall=True)
    if g.xgoto == XGoto.XEQUIP6:
        g.xgoto = XGoto.XINSPCT2
    else:
        g.xgoto = XGoto.XRUNNER
        g.con.graphics()
    raise _ExitUtilitie


def equip1(g: Game, charx: int) -> None:
    equipchr(g, charx, equipall=False)
    g.xgoto = XGoto.XBCK2CMP
    g.llbase04 = charx


def reorder(g: Game) -> None:
    con = g.con
    g.xgoto = XGoto.XINSPCT2
    if g.partycnt < 2:
        raise _ExitUtilitie
    con.gotoxy(0, 11)
    con.write(chr(11))
    con.write("REORDERING", 25)
    order = [99] * 6
    for partyx in range(g.partycnt):
        con.gotoxy(0, 13 + partyx)
        con.write(str(partyx + 1))
        con.write(")")
    for partyx in range(g.partycnt - 1):
        while True:
            con.gotoxy(1, 13 + partyx)
            con.write("   ")
            con.gotoxy(1, 13 + partyx)
            con.write(">>")
            g.getkey()
            partynum = ord(g.inchar) - ord("1")
            if 0 <= partynum < g.partycnt and order[partynum] == 99:
                order[partynum] = partyx
                break
        con.gotoxy(1, 13 + partyx)
        con.write(") ")
        con.write(g.charactr[partynum].name)
    # bubble into place
    for partyx in range(g.partycnt - 1):
        for partynum in range(partyx + 1, g.partycnt):
            if order[partynum] < order[partyx]:
                g.charactr[partyx], g.charactr[partynum] = \
                    g.charactr[partynum], g.charactr[partyx]
                g.chardisk[partyx], g.chardisk[partynum] = \
                    g.chardisk[partynum], g.chardisk[partyx]
                order[partyx], order[partynum] = \
                    order[partynum], order[partyx]
    con.gotoxy(1, 13 + g.partycnt - 1)
    con.write(") ")
    con.write(g.charactr[g.partycnt - 1].name)
    raise _ExitUtilitie


# ---- camp spell utilities (UTILITIE.TEXT) --------------------------------------

def rdspells(g: Game) -> None:
    """RDSPELLS — read spell books."""
    con = g.con
    charx = g.llbase04
    c = g.charactr[charx]

    def listspls(book: str, start_x: int, title: str) -> None:
        con.write(chr(12))
        con.write(title)
        splistx = 0
        for sid in range(1, 51):
            if g.scn.spell_book[sid] != book:
                continue
            name = g.scn.spell_name[sid]
            # '*'-prefixed names in the disk data started a new column slot
            con.gotoxy(10 * (splistx // 20), 2 + splistx % 20)
            if c.spells_known[sid]:
                con.write(name)
                splistx += 1
        con.gotoxy(0, 23)
        con.write("L)EAVE WHEN READY")
        while True:
            con.gotoxy(41, 0)
            g.getkey()
            if g.inchar == "L":
                break
        g.inchar = chr(0)

    while True:
        con.write(chr(12))
        con.write("MAGE   SPELLS LEFT = ")
        con.write(str(c.magesp[0]))
        for i in range(1, 7):
            con.write("/")
            con.write(str(c.magesp[i]))
        con.writeln()
        con.write("PRIEST SPELLS LEFT = ")
        con.write(str(c.priestsp[0]))
        for i in range(1, 7):
            con.write("/")
            con.write(str(c.priestsp[i]))
        con.writeln()
        con.writeln()
        con.writeln("YOU MAY SEE M)AGE OR P)RIEST SPELL BOOKS")
        con.writeln("OR L)EAVE.", 22)
        con.gotoxy(41, 15)
        g.getkey()
        if g.inchar == "M":
            listspls("mage", 1, "KNOWN MAGE SPELLS")
        elif g.inchar == "P":
            listspls("priest", 22, "KNOWN PRIEST SPELLS")
        if g.inchar == "L":
            break
    g.inchar = chr(0)
    g.xgoto = XGoto.XBK2CMP2
    g.llbase04 = charx
    raise _ExitUtilitie


def iditem(g: Game) -> None:
    """IDITEM — bishop item identification."""
    con = g.con
    charx = g.llbase04
    c = g.charactr[charx]
    g.xgoto = XGoto.XBK2CMP2

    def exit_id() -> None:
        g.llbase04 = charx
        raise _ExitUtilitie

    while True:
        con.gotoxy(0, 18)
        con.write(chr(11))
        con.write("IDENTIFY WHAT ITEM (0=EXIT) ? >")
        g.getkey()
        itemx = ord(g.inchar) - ord("0")
        if itemx == 0:
            exit_id()
        # WC001: AND (not OR) so only keys 1..POSSCNT work
        if 0 < itemx <= len(c.possessions):
            break
    poss = c.possessions[itemx - 1]
    if poss.identified:
        exit_id()
    poss.identified = (random() % 100) < (10 + 5 * c.charlev)
    if poss.identified:
        g.centstr("SUCCESS!")
    else:
        g.centstr("FAILURE")
    if (random() % 100) < (35 - 3 * c.charlev):
        obj = g.scn.objects[poss.eqindex]
        poss.cursed = obj.cursed
        g.xgoto = XGoto.XEQPDSP
    exit_id()


def kandifnd(g: Game) -> None:
    """KANDIFND — the KANDI spell: locate a body."""
    con = g.con
    charx = g.llbase04

    def exitkand() -> None:
        con.writeln()
        con.writeln("L)EAVE WHEN READY")
        con.gotoxy(41, 0)
        while True:
            g.getkey()
            if g.inchar == "L":
                break
        g.inchar = "A"
        g.llbase04 = charx
        g.xgoto = XGoto.XBK2CMP2
        raise _ExitUtilitie

    con.write(chr(12))
    con.writeln("LOCATE BODIES")
    con.writeln()
    con.write("FIND WHO ? >")
    locstring = g.getline()
    con.write(chr(12))
    con.write("THE SOUL OF ")
    con.write(locstring)
    con.writeln(" IS..")
    con.writeln()
    for i in range(g.scn.roster_size):
        lost = g.get_char(i)
        if lost.name == locstring:
            # KANDILOC (WC043)
            if lost.status == Status.LOST:
                continue
            if lost.status >= Status.DEAD and lost.lostxyl[2] == 0:
                con.writeln("IN THE MORGUE")   # WC002
                exitkand()
            if lost.lostxyl[2] == 0:
                con.writeln("STILL WITH US!")
            elif lost.lostxyl[2] > 0:
                con.write("AT EAST ")
                con.write_num(lost.lostxyl[0])
                con.write(", NORTH ")
                con.write_num(lost.lostxyl[1])
                con.write(" OF LEVEL ")
                con.write_num(lost.lostxyl[2])
                con.writeln()
            exitkand()
    con.writeln("LOST FOREVER!")
    exitkand()


def dumapic(g: Game) -> None:
    """DUMAPIC — party location."""
    con = g.con
    g.xgoto = XGoto.XBK2CMP2
    if g.mazelev == 10:
        con.write(chr(12))
        con.writeln("ENCHANTMENTS PREVENT SPELL FROM WORKING")
        raise _ExitUtilitie
    charx = g.llbase04
    con.write(chr(12))
    con.writeln("PARTY LOCATION:")
    con.writeln()
    con.write("THE PARTY IS FACING ")
    con.writeln(["NORTH.", "EAST.", "SOUTH.", "WEST."][g.directio])
    con.writeln()
    con.write("YOU ARE ")
    con.write_num(g.mazex)
    con.writeln(" SQUARES EAST AND")
    con.write_num(g.mazey)
    con.writeln(" SQUARES NORTH OF THE STAIRS")
    con.write("TO THE CASTLE, AND ")
    con.write_num(g.mazelev)
    con.writeln(" LEVELS")
    con.writeln("BELOW IT.")
    con.writeln()
    con.writeln("L)EAVE WHEN READY")
    while True:
        con.gotoxy(41, 0)
        g.getkey()
        if g.inchar == "L":
            break
    g.inchar = "A"
    g.llbase04 = charx
    raise _ExitUtilitie


def malor(g: Game) -> None:
    """MALOR — party teleport (camp version, exact displacement)."""
    con = g.con
    charx = g.llbase04
    con.write(chr(12))
    con.writeln("PARTY TELEPORT:")
    con.writeln()
    con.writeln("ENTER NSEWU OR D TO  SET DISPLACEMENT,")
    con.writeln("THEN [RETURN] TO TELEPORT, OR [ESC] TO")
    con.writeln("CHICKEN OUT!")
    con.writeln()
    con.writeln("# SQUARES EAST  =")
    con.writeln("# SQUARES NORTH =")
    con.writeln("# SQUARES DOWN  =")
    deltaew = deltans = deltaud = 0

    def teleport() -> None:
        con.write(chr(12))
        g.xgoto = XGoto.XNEWMAZE
        if g.mazelev + deltaud == len(g.scn.mazes):
            con.writeln("YOU BOUNCED BACK TO WHERE YOU WERE!")
            raise _ExitUtilitie
        g.mazex += deltaew
        g.mazey += deltans
        g.mazelev += deltaud
        if ((g.mazex < 0 or g.mazex > 19 or g.mazey < 0 or g.mazey > 19
             or g.mazelev > len(g.scn.mazes)) and g.mazelev > 0):
            # ROCK
            con.writeln("YOU LANDED IN SOLID ROCK OUTSIDE THE")
            con.writeln("DUNGEON - YOU ARE LOST FOREVER!")
            for x in range(g.partycnt):
                g.charactr[x].in_maze = False
                g.charactr[x].status = Status.LOST
            g.xgoto = XGoto.XCEMETRY
            raise _ExitUtilitie
        if g.mazelev < 0:
            # VOLCANO
            con.writeln("YOU MATERIALIZED IN MID-AIR AND FELL")
            con.writeln("TO A PAINFUL DEATH!")
            for x in range(g.partycnt):
                if g.charactr[x].status < Status.DEAD:
                    g.charactr[x].status = Status.DEAD
            g.mazelev = 0
            g.xgoto = XGoto.XCHK4WIN
            raise _ExitUtilitie
        if g.mazelev == 0:
            if g.mazex == 0 and g.mazey == 0:
                g.xgoto = XGoto.XCHK4WIN        # TOSHOPS
                raise _ExitUtilitie
            # MOAT
            con.writeln("YOU APPEARED IN THE CASTLE MOAT AND")
            con.writeln("PROBABLY DROWNED!")
            for x in range(g.partycnt):
                if g.charactr[x].status < Status.DEAD:
                    if (random() % 25) > g.charactr[x].attrib[Attrib.AGILITY]:
                        g.charactr[x].status = Status.DEAD
            g.mazelev = 0
            g.xgoto = XGoto.XCHK4WIN
            raise _ExitUtilitie
        raise _ExitUtilitie

    while True:
        con.gotoxy(18, 6)
        con.write_num(deltaew, 4)
        con.gotoxy(18, 7)
        con.write_num(deltans, 4)
        con.gotoxy(18, 8)
        con.write_num(deltaud, 4)
        con.gotoxy(41, 0)
        g.getkey()
        if g.inchar == CR:
            teleport()
        elif g.inchar == "N":
            deltans += 1
        elif g.inchar == "S":
            deltans -= 1
        elif g.inchar == "E":
            deltaew += 1
        elif g.inchar == "W":
            deltaew -= 1
        elif g.inchar == "D":
            deltaud += 1
        elif g.inchar == "U":
            deltaud -= 1
        if g.inchar == ESC:
            break
    g.xgoto = XGoto.XBK2CMP2
    g.llbase04 = charx
    raise _ExitUtilitie


# ---- NEWMAZE (UTILITIE.TEXT) ------------------------------------------------------

def fights(g: Game, mazemap) -> None:
    """FIGHTS — seed the level's encounter zones into FIGHTMAP."""
    g.fightmap = [[False] * 20 for _ in range(20)]

    def fillroom(x: int, y: int) -> None:
        stack = [(x, y)]
        while stack:
            x, y = stack.pop()
            x = (x + 20) % 20
            y = (y + 20) % 20
            if mazemap.fights[x][y] == 0 or g.fightmap[x][y]:
                continue
            g.fightmap[x][y] = True
            if mazemap.n[x][y] == Wall.OPEN:
                stack.append((x, y + 1))
            if mazemap.e[x][y] == Wall.OPEN:
                stack.append((x + 1, y))
            if mazemap.s[x][y] == Wall.OPEN:
                stack.append((x, y - 1))
            if mazemap.w[x][y] == Wall.OPEN:
                stack.append((x - 1, y))

    def findspot() -> tuple[int, int] | None:
        x1 = random() % 20
        y1 = random() % 20
        fx, fy = x1, y1
        while True:
            if mazemap.fights[fx][fy] == 1 and not g.fightmap[fx][fy]:
                return (fx, fy)
            fx += 1
            if fx > 19:
                fx = 0
                fy += 1
                if fy > 19:
                    fy = 0
            if fx == x1 and fy == y1:
                return None

    for _ in range(9):
        spot = findspot()
        if spot is None:
            break
        fillroom(*spot)
    for x in range(20):
        for y in range(20):
            if mazemap.sqretype[mazemap.sqrextra[x][y]] == Square.ENCOUNTE:
                fillroom(x, y)


def newmaze(g: Game) -> None:
    if g.mazelev == 0:
        g.con.write(chr(12))
        g.xgoto = XGoto.XCHK4WIN
        raise _ExitUtilitie
    if g.mazelev < 0:
        g.mazelev = 1
        g.xgoto = XGoto.XEQUIP6
    else:
        g.xgoto = XGoto.XRUNNER
    mazemap = g.scn.mazes[g.mazelev - 1]
    fights(g, mazemap)
    raise _ExitUtilitie


# ---- segment dispatcher (UTILITIE3) --------------------------------------------------

def utilitie(g: Game) -> None:
    if g.xgoto != XGoto.XNEWMAZE:
        g.con.textmode()
    try:
        if g.xgoto == XGoto.XCAMPSTF:
            gx = g.base12_gotox
            if gx == XGoto.XDONE:
                rdspells(g)
            elif gx == XGoto.XTRAININ:
                iditem(g)
            elif gx == XGoto.XCASTLE:
                kandifnd(g)
            elif gx == XGoto.XGILGAMS:
                dumapic(g)
            elif gx == XGoto.XINSPECT:
                malor(g)
        elif g.xgoto == XGoto.XNEWMAZE:
            newmaze(g)
        elif g.xgoto in (XGoto.XEQUIP6, XGoto.XCMP2EQ6):
            equip6(g)
        elif g.xgoto == XGoto.XREORDER:
            reorder(g)
        elif g.xgoto == XGoto.XEQPDSP:
            if g.llbase04 >= 0:
                equip1(g, g.llbase04)
            else:
                for chari in range(g.partycnt):
                    equip1(g, chari)
                g.xgoto = XGoto.XINSPCT2
    except _ExitUtilitie:
        pass
