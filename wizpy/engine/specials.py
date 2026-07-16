"""SEGMENT PROCEDURE SPECIALS — boot/init + special maze squares.

From Wiz1B/SPECIALS.TEXT + SPECIALS2.TEXT.  The disk-swap prompts and
copy protection (already bypassed by WC036 in v3.2) do not survive the
port; INITGAME reduces to screen setup and state reset.

SPCMISC (special-square handling) is ported with the maze phase — see
specials2 TODO markers.
"""

from __future__ import annotations

from wizpy.engine.game import ExitSegment, Game
from wizpy.engine.types import Status, XGoto
from wizpy.ui.console import CR

# Box-drawing stand-ins for the Apple II graphic charset (chars 33..40, 91..94)
H, V = "-", "|"
TL, TR, BL, BR = "+", "+", "+", "+"
TEE_L, TEE_R, TEE_T, TEE_B = "+", "+", "+", "+"


def mazescrn(g: Game) -> None:
    """MAZESCRN — draw the maze screen frame on the GRAPHICS page.

    Layout: border around 40x24; 3D view box cols 0-12 rows 0-10;
    right panel split at row 5; message area rows 11-14; party roster
    rows 16-23 below the row-15 line.
    """
    con = g.con
    con.gfx.clrrect(0, 0, 40, 24)   # INITSCRN starts with a full clear
    grid = con.gfx.grid.cells
    with con.lock:
        for x in range(40):
            grid[0][x] = H
            grid[10][x] = H
            grid[15][x] = H
            grid[23][x] = H
        for y in range(24):
            grid[y][0] = V
            grid[y][39] = V
        for y in range(1, 10):
            grid[y][12] = V
        grid[0][0] = TL
        grid[0][39] = TR
        grid[23][0] = BL
        grid[23][39] = BR
        for y in (10, 15):
            grid[y][0] = TEE_L
            grid[y][39] = TEE_R
        grid[0][12] = TEE_T
        grid[10][12] = TEE_B
        # horizontal split of the right panel at row 5
        for x in range(13, 39):
            grid[5][x] = H
        grid[5][12] = TEE_L
        grid[5][39] = TEE_R
        con.dirty = True
    con.gfx.gotoxy(1, 16)
    con.gfx.write("# CHARACTER NAME  CLASS AC HITS STATUS")


def initgame(g: Game) -> None:
    """INITGAME — cold boot (disk checks removed)."""
    g.xgoto = XGoto.XCASTLE
    g.con.write(chr(12))
    g.con.textmode()
    mazescrn(g)
    g.mazex = 0
    g.mazey = 0
    g.mazelev = 0
    g.partycnt = 0
    g.directio = 0
    g.acmod2 = 0
    raise ExitSegment


def inspect_area(g: Game) -> None:
    """INSPECT — search the current room for lost bodies (XINSAREA)."""
    con = g.con
    con.write(chr(12))
    con.write("LOOKING")
    con.textmode()

    # EXPLROOM — flood-fill the connected open area from the party square
    maze = g.scn.mazes[g.mazelev - 1]
    inmyroom = [[False] * 20 for _ in range(20)]
    checked = [[False] * 20 for _ in range(20)]
    inmyroom[g.mazex][g.mazey] = True
    from wizpy.engine.types import Wall

    done = False
    while not done:
        con.write(".")
        done = True
        for hx in range(20):
            for vy in range(20):
                if inmyroom[hx][vy] and not checked[hx][vy]:
                    for dx, dy, wall in (
                        (1, 0, maze.e[hx][vy]), (-1, 0, maze.w[hx][vy]),
                        (0, -1, maze.s[hx][vy]), (0, 1, maze.n[hx][vy]),
                    ):
                        if wall == Wall.OPEN:
                            x, y = (hx + dx + 20) % 20, (vy + dy + 20) % 20
                            if not inmyroom[x][y]:
                                done = False
                                inmyroom[x][y] = True
                    checked[hx][vy] = True

    # LOOKLOST
    picklist: list[int] = []
    con.write(chr(12))
    con.writeln("FOUND:")
    con.writeln()
    con.writeln()
    con.writeln()
    for i in range(g.scn.roster_size):
        rec = g.get_char(i)
        if (not rec.in_maze and rec.status != Status.LOST
                and rec.lostxyl[2] == g.mazelev
                and inmyroom[rec.lostxyl[0]][rec.lostxyl[1]]):
            if len(picklist) == 5:
                break
            picklist.append(i)
            con.write(str(len(picklist)))
            con.write(") ")
            con.writeln(rec.name)
    if not picklist:
        con.writeln("** NO ONE **")

    def pickup() -> None:
        if g.partycnt == 6:
            con.gotoxy(0, 20)
            con.write(chr(11))
            con.writeln("YOU HAVE 6 - PRESS [RET]")
            con.gotoxy(41, 0)
            while g.getkey() != CR:
                pass
            return
        while True:
            con.gotoxy(0, 20)
            con.write(chr(11))
            con.write("GET WHO (0=EXIT) >")
            g.getkey()
            n = ord(g.inchar) - ord("0")
            if n == 0:
                return
            if 0 < n <= len(picklist):
                break
        if picklist[n - 1] == -1:
            return
        rec = g.get_char(picklist[n - 1])
        rec.lostxyl[0] = rec.lostxyl[1] = rec.lostxyl[2] = 0
        rec.in_maze = True
        g.charactr[g.partycnt] = rec
        g.chardisk[g.partycnt] = picklist[n - 1]
        g.put_char(rec, picklist[n - 1])
        picklist[n - 1] = -1
        g.partycnt += 1
        con.gotoxy(0, 3 + n)
        con.write(chr(29))

    while True:
        con.gotoxy(0, 20)
        con.write("OPTIONS: ")
        if picklist:
            con.write("P)ICK UP, ")
        con.write("L)EAVE")
        while True:
            con.gotoxy(41, 0)
            g.getkey()
            if g.inchar in ("P", "L"):
                break
        if g.inchar == "P" and picklist:
            pickup()
        if g.inchar == "L":
            break
    g.xgoto = XGoto.XRUNNER
    con.graphics()
    raise ExitSegment


def spcmisc(g: Game) -> None:
    """SPCMISC — special square dispatch (ported with the maze phase)."""
    from wizpy.engine import specials2
    specials2.spcmisc(g)


def specials(g: Game) -> None:
    try:
        if g.xgoto == XGoto.XINSAREA:
            inspect_area(g)
        g.xgoto = g.xgoto2
        spcindex = g.llbase04
        if spcindex < 0:
            initgame(g)
        else:
            spcmisc(g)
    except ExitSegment:
        pass
