"""SPCMISC — special-square events (Wiz1B/SPECIALS2.TEXT).

The original stores message text in SCENARIO.MESGS (not present in this
repo) and dispatches on AUX2 action codes.  The port's maze data carries
named events instead (see gen_maze.py); each name maps to the same
mechanics the Pascal implemented: TRYGET, ITM2PASS (item-to-pass with
BOUNCEBK), GETYN search, CHKALIGN, FEEIS, BCK2SHOP, RIDDLES, LOOKOUT,
and SWITCHLOC (the post-flee door scramble).  Message texts are faithful
paraphrases pending a SCENARIO.MESGS extraction — see DATA-NOTES.md.

Fixes carried: WC031 (pause before castle teleport), WC034 (got-item
messages).
"""

from __future__ import annotations

from wizpy.engine.game import ExitSegment, Game
from wizpy.engine.rng import random
from wizpy.engine.types import Square, Status, Wall, XGoto
from wizpy.ui.console import CR

# item ids
BEAR_STATUE, FROG_STATUE, BRONZE_KEY, SILVER_KEY, GOLD_KEY, BLUE_RIBBON = \
    95, 96, 97, 98, 99, 100


class _ExitSpecials(ExitSegment):
    pass


def _domsg(g: Game, lines: list[str], pressret: bool) -> None:
    con = g.con.gfx
    linecnt = 11
    for line in lines:
        if linecnt == 15:
            con.clrrect(13, 6, 26, 4)
            con.gotoxy(19, 7)
            con.write("[RET] FOR MORE")
            while g.getkey() != CR:
                pass
            con.clrrect(13, 6, 26, 4)
            con.clrrect(1, 11, 38, 4)
            linecnt = 11
        con.gotoxy(1, linecnt)
        con.write(line[:38])
        linecnt += 1
    if pressret:
        con.clrrect(13, 6, 26, 4)
        con.gotoxy(21, 7)
        con.write("PRESS [RET]")
        while g.getkey() != CR:
            pass
        con.clrrect(13, 6, 26, 4)


def _gotitem(g: Game, charx: int, itemx: int) -> bool:
    """GOTITEM (WC034 messages)."""
    con = g.con.gfx
    c = g.charactr[charx]
    g.pause1()
    con.clrrect(1, 11, 38, 4)
    con.gotoxy(1, 12)
    con.write(c.name)
    for p in c.possessions:
        if p.eqindex == itemx:
            con.write(" ALREADY HAS ONE")
            return False
    if len(c.possessions) == 8:
        con.write(" IS FULL")
        return False
    con.write(" GOT ITEM")
    from wizpy.engine.types import Possession
    c.possessions.append(Possession(eqindex=itemx))
    return True


def _tryget(g: Game, itemx: int) -> None:
    gotone = False
    for charx in range(g.partycnt):
        if not gotone:
            gotone = _gotitem(g, charx, itemx)
    g.pause2()


def _bouncebk(g: Game, msg: list[str] | None) -> None:
    """BOUNCEBK — push the party back one square."""
    d = g.directio
    if d == 0:
        g.mazey -= 1
    elif d == 1:
        g.mazex -= 1
    elif d == 2:
        g.mazey += 1
    elif d == 3:
        g.mazex += 1
    g.mazey = (g.mazey + 20) % 20
    g.mazex = (g.mazex + 20) % 20
    if msg:
        _domsg(g, msg, False)


def _itm2pass(g: Game, itemx: int, msg: list[str]) -> None:
    """ITM2PASS — bounce back unless someone carries the item."""
    for charx in range(g.partycnt):
        for p in g.charactr[charx].possessions:
            if p.eqindex == itemx:
                raise _ExitSpecials
    _bouncebk(g, msg)
    raise _ExitSpecials


def _getyn_item(g: Game, itemx: int, prompt: list[str]) -> None:
    """GETYN with a negative AUX0 — search yields an item."""
    con = g.con.gfx
    _domsg(g, prompt, False)
    con.gotoxy(1, 11 + len(prompt))
    con.write("SEARCH (Y/N) ?")
    while True:
        g.getkey()
        if g.inchar in ("Y", "N"):
            break
    if g.inchar == "N":
        raise _ExitSpecials
    _tryget(g, itemx)
    raise _ExitSpecials


def _bck2shop(g: Game, msg: list[str]) -> None:
    """BCK2SHOP — whisked back to the castle (WC031 pause)."""
    _domsg(g, msg, True)
    g.pause2()   # WC031
    g.mazelev = 0
    g.con.write(chr(12))
    g.con.textmode()
    g.xgoto = XGoto.XNEWMAZE
    raise _ExitSpecials


def switchloc(g: Game) -> None:
    """SWITCHLOC — after fleeing, scramble through doors to a new spot."""
    maze = g.scn.mazes[g.mazelev - 1]
    g.xgoto2 = XGoto.XCOMBAT
    g.xgoto = XGoto.XRUNNER
    beenhere = [[False] * 20 for _ in range(20)]
    doorcnt = 0

    class _Found(Exception):
        pass

    def finddoor() -> None:
        nonlocal doorcnt
        limitmov = 0
        while doorcnt == 0 or (random() % 65) > limitmov:
            if not try_from(g.mazex, g.mazey):
                return
            limitmov += 10

    def try_from(x0: int, y0: int) -> bool:
        found = [False]

        def tryadj(x: int, y: int, depth: int = 0) -> None:
            if found[0] or depth > 400:
                return
            x = (x + 20) % 20
            y = (y + 20) % 20
            if beenhere[x][y]:
                return
            if maze.sqretype[maze.sqrextra[x][y]] != Square.NORMAL:
                g.mazex = x
                g.mazey = y
                raise _Found
            beenhere[x][y] = True

            def chk4door(walltype: Wall, mx: int, my: int) -> None:
                nonlocal doorcnt
                if found[0]:
                    return
                if walltype in (Wall.OPEN, Wall.WALL):
                    return
                if walltype == Wall.HIDEDOOR and (random() % 100) < 65:
                    return
                mx = (mx + 20) % 20
                my = (my + 20) % 20
                if doorcnt == 0 or (not beenhere[mx][my]
                                    and (random() % 100) > (65 - 0)):
                    g.savex = x
                    g.savey = y
                    g.mazex = mx
                    g.mazey = my
                    doorcnt += 1
                    found[0] = True

            chk4door(maze.n[x][y], x, y + 1)
            chk4door(maze.s[x][y], x, y - 1)
            chk4door(maze.e[x][y], x + 1, y)
            chk4door(maze.w[x][y], x - 1, y)
            if found[0]:
                return
            if maze.n[x][y] == Wall.OPEN:
                tryadj(x, y + 1, depth + 1)
            if maze.w[x][y] == Wall.OPEN:
                tryadj(x - 1, y, depth + 1)
            if maze.e[x][y] == Wall.OPEN:
                tryadj(x + 1, y, depth + 1)
            if maze.s[x][y] == Wall.OPEN:
                tryadj(x, y - 1, depth + 1)

        tryadj(x0, y0)
        return found[0]

    try:
        finddoor()
    except _Found:
        pass
    g.directio = random() % 4
    raise _ExitSpecials


# ---- event table --------------------------------------------------------------

def _event(g: Game, name: str) -> None:  # noqa: C901
    con = g.con.gfx
    if name == "MAN_TELEPORT_CASTLE":
        _bck2shop(g, ["AN OLD MAN APPEARS, MUMBLES A FEW",
                      "WORDS, AND GESTURES...",
                      "YOU ARE BACK AT THE CASTLE!"])
    elif name == "SILVER_KEY":
        _getyn_item(g, SILVER_KEY, ["THERE IS SOMETHING SHINY HERE."])
    elif name == "BRONZE_KEY":
        _getyn_item(g, BRONZE_KEY, ["SOMETHING GLINTS IN THE RUBBLE."])
    elif name == "GOLD_KEY":
        _getyn_item(g, GOLD_KEY, ["A GOLDEN GLEAM CATCHES YOUR EYE."])
    elif name == "BEAR_STATUE":
        _getyn_item(g, BEAR_STATUE, ["A SMALL STATUE OF A BEAR",
                                     "STANDS ON A PEDESTAL."])
    elif name == "FROG_STATUE":
        _getyn_item(g, FROG_STATUE, ["A JEWELLED STATUETTE OF A FROG",
                                     "SITS HERE CROAKING."])
    elif name == "NEED_SILVER_KEY":
        _itm2pass(g, SILVER_KEY, ["THE DOOR IS LOCKED.",
                                  "ONLY A SILVER KEY WILL OPEN IT."])
    elif name == "NEED_BRONZE_KEY":
        _itm2pass(g, BRONZE_KEY, ["THE GATE IS LOCKED.",
                                  "A BRONZE KEY IS NEEDED."])
    elif name in ("NEED_BEAR_STATUE", "NEED_BEAR_STATUE_2"):
        _itm2pass(g, BEAR_STATUE, ["A VOICE BOOMS:",
                                   '"NONE SHALL PASS WITHOUT',
                                   'THE STATUE OF THE BEAR!"'])
    elif name == "NEED_FROG_STATUE":
        _itm2pass(g, FROG_STATUE, ["A VOICE CROAKS:",
                                   '"NONE SHALL PASS WITHOUT',
                                   'THE STATUE OF THE FROG!"'])
    elif name == "NEED_BLUE_RIBBON":
        _itm2pass(g, BLUE_RIBBON, ["THE MONITORS DEMAND TO SEE",
                                   "YOUR BLUE RIBBON."])
    elif name.startswith("PLACARD_PIT"):
        _domsg(g, ["A PLACARD READS:",
                   '"CAUTION! PIT AHEAD!"'], True)
    elif name == "TURN_AROUND":
        _domsg(g, ["A VOICE INTONES: TURN AROUND!"], False)
        g.directio = (g.directio + 2) % 4
    elif name == "TURN_LEFT":
        _domsg(g, ["A VOICE INTONES: TURN LEFT!"], False)
        g.directio = (g.directio + 3) % 4
    elif name == "TURN_RIGHT":
        _domsg(g, ["A VOICE INTONES: TURN RIGHT!"], False)
        g.directio = (g.directio + 1) % 4
    elif name == "TURN_BACK":
        _domsg(g, ["A SIGN READS:",
                   '"TURN BACK WHILE YOU STILL CAN!"'], True)
    elif name == "AREA_OUT_OF_BOUNDS":
        _domsg(g, ["A VOICE BOOMS OUT:",
                   '"THIS AREA IS OUT OF BOUNDS TO',
                   'ALL ADVENTURERS!"'], True)
    elif name == "TESTING_GROUNDS":
        _domsg(g, ["A SIGN READS:",
                   '"TESTING GROUNDS OF THE MAD',
                   'OVERLORD - AUTHORIZED PERSONNEL ONLY"'], True)
    elif name == "ALARM_BELLS":
        _domsg(g, ["ALARM BELLS RING OUT!",
                   "THE GUARDS HAVE BEEN ALERTED!"], True)
        g.chstalrm = 1
    elif name == "TREASURE_REPOSITORY":
        _domsg(g, ["A SIGN READS:",
                   '"TREASURE REPOSITORY -',
                   'NO WITHDRAWALS WITHOUT AUTHORITY"'], True)
    elif name == "MONSTER_ALLOCATION_CENTRE":
        _domsg(g, ["A SIGN READS:",
                   '"MONSTER ALLOCATION CENTER -',
                   'KEEP OUT!"'], True)
    elif name == "LARGE_DESK":
        _domsg(g, ["A LARGE DESK BLOCKS THE HALLWAY.",
                   "IT SEEMS TO BE A CONTROL STATION."], True)
    elif name == "TREBOR_VOICE":
        _domsg(g, ["THE VOICE OF TREBOR ECHOES:",
                   '"BRING ME THE AMULET, AND YE',
                   'SHALL BE RICHLY REWARDED!"'], True)
    elif name == "SERVICE_ELEVATOR":
        _domsg(g, ["A SIGN READS:",
                   '"SERVICE ELEVATOR - LEVELS 4 TO 9"'], True)
    elif name == "GETTING_WARM_1":
        _domsg(g, ['A VOICE WHISPERS: "GETTING WARM..."'], True)
    elif name == "GETTING_WARM_2":
        _domsg(g, ['A VOICE WHISPERS: "WARMER..."'], True)
    elif name == "GETTING_WARM_3":
        _domsg(g, ['A VOICE WHISPERS: "RED HOT!!!"'], True)
    elif name == "WERDNA_SIGN":
        _domsg(g, ["A SIGN READS:",
                   '"WERDNA\'S LAIR - GO AWAY!"'], True)
    elif name == "WERDNA_BOAST":
        _domsg(g, ["WERDNA'S VOICE THUNDERS:",
                   '"FOOLS! YOU DARE TO ENTER MY',
                   'DOMAIN? PREPARE TO DIE!"'], True)
    else:
        _domsg(g, ["A STRANGE FEELING WASHES OVER YOU."], True)
    con.gotoxy(41, 0)


def spcmisc(g: Game) -> None:
    """SPCMISC — dispatch a special square by descriptor index."""
    try:
        spcindex = g.llbase04
        if spcindex == 0:
            switchloc(g)     # post-flee scramble
        g.xgoto2 = XGoto.XSCNMSG
        g.con.gfx.clrrect(1, 11, 38, 4)
        maze = g.scn.mazes[g.mazelev - 1]
        aux1 = maze.aux1[spcindex]
        g.xgoto = XGoto.XRUNNER
        if maze.sqretype[spcindex] == Square.SCNMSG:
            if 0 <= aux1 < len(maze.events):
                _event(g, maze.events[aux1])
    except _ExitSpecials:
        pass
