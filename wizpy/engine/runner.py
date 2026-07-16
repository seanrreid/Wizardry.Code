"""SEGMENT PROCEDURE RUNNER — maze movement + 3D wireframe view.

From Wiz1C/RUNNER.TEXT + RUNNER2.TEXT.
Fixes carried: WC045/WC048 (poison status refresh), WC050 (chute pause),
WC051 (fizzle cancel off fizzle squares).
"""

from __future__ import annotations

from wizpy.engine.game import ExitSegment, Game
from wizpy.engine.rng import random
from wizpy.engine.types import Attrib, Square, Status, Wall, XGoto
from wizpy.ui.console import CR

NORTH, EAST, SOUTH, WEST = 0, 1, 2, 3


class _ExitRunner(ExitSegment):
    pass


def shftpos(g: Game, x: int, y: int, righshft: int,
            frwdshft: int) -> tuple[int, int]:
    """SHFTPOS — shift a maze position in party-relative coordinates."""
    d = g.directio
    if d == NORTH:
        x += righshft
        y += frwdshft
    elif d == EAST:
        x += frwdshft
        y -= righshft
    elif d == SOUTH:
        x -= righshft
        y -= frwdshft
    elif d == WEST:
        x -= frwdshft
        y += righshft
    return (x + 20) % 20, (y + 20) % 20


def prstats(g: Game) -> None:
    """PRSTATS — sort party by status and repaint the roster window."""
    con = g.con.gfx
    for charx in range(g.partycnt - 1):
        for tempx in range(charx + 1, g.partycnt):
            if g.charactr[charx].status > g.charactr[tempx].status:
                g.charactr[charx], g.charactr[tempx] = \
                    g.charactr[tempx], g.charactr[charx]
                g.chardisk[charx], g.chardisk[tempx] = \
                    g.chardisk[tempx], g.chardisk[charx]
    con.clrrect(1, 17, 38, 6)
    anyalive = False
    for charx in range(g.partycnt):
        c = g.charactr[charx]
        con.gotoxy(1, 17 + charx)
        con.write(str(charx + 1))
        con.write(" ")
        con.write(c.name)
        con.gotoxy(19, 17 + charx)
        con.write(g.scn.align_names[c.align][:1])
        con.write("-")
        con.write(g.scn.class_names[c.cclass][:3])
        ac = c.armorcl - g.acmod2
        if ac >= 0:
            con.write_num(ac, 3)
        elif ac > -10:
            con.write(" -")
            con.write_num(abs(ac), 1)
        else:
            con.write(" LO")
        if c.status >= Status.DEAD:
            c.hpleft = 0
        con.write_num(c.hpleft, 5)
        net = c.healpts - c.lostxyl[0]
        con.write(" " if net == 0 else ("-" if net < 0 else "+"))
        if c.status == Status.OK:
            anyalive = True
            if c.lostxyl[0] == 0:
                con.write_num(c.hpmax, 4)
            else:
                con.write("POISON")
        else:
            con.write(g.scn.status_names[c.status])
    if not anyalive:
        g.xgoto = XGoto.XCEMETRY
        raise _ExitRunner


def drawmaze(g: Game, maze, quickplt: bool) -> None:
    """DRAWMAZE — render the wireframe 3D view into the picture layer."""
    con = g.con.gfx
    gotlight = g.light > 0
    if gotlight:
        lightdis = 3 if quickplt else 5
        g.light -= 1
    else:
        lightdis = 2

    ul, lr = 8, 72
    walwidth, doorwidt, doorfram, walheigh = 32, 16, 8, 64
    x4draw, y4draw = g.mazex, g.mazey
    con.clearpic()
    xlower, xupper = 0, 81

    def view_wall(deltar: int, side: str) -> Wall:
        x, y = shftpos(g, x4draw, y4draw, deltar, 0)
        d = g.directio
        if side == "F":
            return (maze.n, maze.e, maze.s, maze.w)[d][x][y]
        if side == "L":
            return (maze.w, maze.n, maze.e, maze.s)[d][x][y]
        return (maze.e, maze.s, maze.w, maze.n)[d][x][y]

    def hidden(w: Wall) -> bool:
        return (w == Wall.OPEN or w == Wall.WALL or
                (w == Wall.HIDEDOOR and not gotlight
                 and (random() % 6) != 3))

    def drawleft(walltype: Wall) -> None:
        nonlocal xlower
        xlower = ul
        con.drawline(ul, ul, -1, -1, walwidth)
        con.drawline(ul, ul, 0, 1, walheigh)
        con.drawline(ul, lr, -1, 1, walwidth)
        con.drawline(ul - walwidth, ul - walwidth, 0, 1,
                     walheigh + walheigh)
        if hidden(walltype):
            return
        con.drawline(ul - doorfram, ul, -1, -1, doorwidt)
        con.drawline(ul - doorfram, ul, 0, 1, walheigh + doorfram)
        con.drawline(ul - doorfram - doorwidt, ul - doorwidt, 0, 1,
                     walheigh + walwidth + doorfram)

    def drawrigh(walltype: Wall) -> None:
        nonlocal xupper
        xupper = lr
        con.drawline(lr, ul, 1, -1, walwidth)
        con.drawline(lr, ul, 0, 1, walheigh)
        con.drawline(lr, lr, 1, 1, walwidth)
        con.drawline(lr + walwidth, ul - walwidth, 0, 1,
                     walheigh + walheigh)
        if hidden(walltype):
            return
        con.drawline(lr + doorfram, ul, 1, -1, doorwidt)
        con.drawline(lr + doorfram, ul, 0, 1, walheigh + doorfram)
        con.drawline(lr + doorfram + doorwidt, ul - doorwidt, 0, 1,
                     walheigh + walwidth + doorfram)

    def drawfrnt(frntwall: Wall, lrcent: int) -> None:
        con.drawline(ul + lrcent, ul, 1, 0, walheigh)
        con.drawline(ul + lrcent, ul, 0, 1, walheigh)
        con.drawline(ul + lrcent + walheigh, ul, 0, 1, walheigh + 1)
        con.drawline(ul + lrcent, ul + walheigh, 1, 0, walheigh)
        if hidden(frntwall):
            return
        con.drawline(ul + lrcent + doorfram, lr, 0, -1,
                     walwidth + doorwidt + doorfram)
        con.drawline(ul + lrcent + walwidth + doorwidt + doorfram, lr,
                     0, -1, walwidth + doorwidt + doorfram)
        con.drawline(ul + lrcent + doorfram,
                     lr - walwidth - doorwidt - doorfram,
                     1, 0, walwidth + doorwidt + 1)

    while lightdis > 0:
        sqredesc = maze.sqrextra[x4draw][y4draw]
        if maze.sqretype[sqredesc] == Square.DARK:
            return
        if maze.sqretype[sqredesc] == Square.TRANSFER:
            if maze.aux0[sqredesc] == g.mazelev:
                x4draw = maze.aux2[sqredesc]
                y4draw = maze.aux1[sqredesc]
        con.clrpict(xlower, 0, xupper, 79)

        walltype = view_wall(0, "L")
        if walltype != Wall.OPEN:
            drawleft(walltype)
        else:
            walltype = view_wall(-1, "F")
            if walltype != Wall.OPEN:
                drawfrnt(walltype, -(2 * walwidth))
                xlower = ul

        walltype = view_wall(0, "R")
        if walltype != Wall.OPEN:
            drawrigh(walltype)
        else:
            walltype = view_wall(1, "F")
            if walltype != Wall.OPEN:
                drawfrnt(walltype, 2 * walwidth)
                xupper = lr

        walltype = view_wall(0, "F")
        if walltype != Wall.OPEN:
            drawfrnt(walltype, 0)
            return

        walwidth //= 2
        doorwidt = walwidth // 2
        walheigh = walwidth * 2
        doorfram = walwidth // 4
        ul += walwidth
        lr -= walwidth
        x4draw, y4draw = shftpos(g, x4draw, y4draw, 0, 1)
        lightdis -= 1


def encountr(g: Game, maze) -> None:
    """ENCOUNTR — roll a wandering/lair encounter and hand off to COMBAT."""
    con = g.con.gfx
    g.encb4run = True
    con.clrrect(1, 11, 38, 4)
    con.gotoxy(14, 12)
    con.write("AN ENCOUNTER")
    enctype = 1
    while (random() % 4) == 2 and enctype < 3:
        enctype += 1
    calc = maze.enmycalc[enctype - 1]
    enccalc = 0
    while (random() % 100) < calc.percwors and enccalc < calc.worse01:
        enccalc += 1
    enemyi = calc.minenemy + (random() % calc.range0n) + \
        (calc.multwors * enccalc)
    if g.chstalrm == 1:
        g.attk012 = 2
    elif maze.fights[g.mazex][g.mazey] == 1:
        g.attk012 = 2 if g.fightmap[g.mazex][g.mazey] else 1
    else:
        g.attk012 = 0
    g.enemyinx = enemyi
    g.xgoto = XGoto.XCOMBAT
    raise _ExitRunner


def runner(g: Game) -> None:  # noqa: C901 — mirrors the Pascal structure
    con = g.con.gfx
    quickplt = False
    inittturn = True
    needdrmz = True
    maze = g.scn.mazes[g.mazelev - 1]     # READMAZE

    def save_maze() -> None:
        """MOVELEFT back to disk — our maze objects are live, no-op."""

    def clroomfg(x: int, y: int) -> None:
        stack = [(x, y)]
        while stack:
            x, y = stack.pop()
            x = (x + 20) % 20
            y = (y + 20) % 20
            if not g.fightmap[x][y]:
                continue
            g.fightmap[x][y] = False
            if maze.n[x][y] == Wall.OPEN:
                stack.append((x, y + 1))
            if maze.e[x][y] == Wall.OPEN:
                stack.append((x + 1, y))
            if maze.s[x][y] == Wall.OPEN:
                stack.append((x, y - 1))
            if maze.w[x][y] == Wall.OPEN:
                stack.append((x - 1, y))

    def exitrun(mazelvl: int) -> None:
        g.mazelev = mazelvl
        con.clearpic()
        g.xgoto = XGoto.XNEWMAZE
        raise _ExitRunner

    # ---- special squares --------------------------------------------------

    def specsqar() -> None:
        nonlocal needdrmz
        con.clrrect(1, 11, 38, 4)
        con.gotoxy(1, 11)
        sqtype = maze.sqrextra[g.mazex][g.mazey]
        g.fizzles = 0
        needdrmz = True
        st = maze.sqretype[sqtype]

        def quietxfr() -> None:
            g.mazex = maze.aux2[sqtype]
            g.mazey = maze.aux1[sqtype]
            if g.mazelev != maze.aux0[sqtype]:
                exitrun(maze.aux0[sqtype])

        def rockwatr() -> None:
            g.pause2()
            for partyi in range(g.partycnt):
                c = g.charactr[partyi]
                if c.status < Status.DEAD:
                    if ((random() % 25) + g.mazelev) > \
                            c.attrib[Attrib.AGILITY]:
                        hpdam = maze.aux0[sqtype]
                        for _ in range(maze.aux2[sqtype]):
                            hpdam += (random() % maze.aux1[sqtype]) + 1
                        c.hpleft -= hpdam
                        if c.hpleft < 0:
                            c.hpleft = 0
                            c.status = Status.DEAD
                            con.clrrect(1, 11, 38, 1)
                            con.gotoxy(1, 11)
                            con.write(c.name)
                            con.write(" DIED")
                            g.pause2()
            prstats(g)

        if st == Square.FIZZLE:
            g.fizzles = 1
        elif st == Square.ROCKWATE:
            g.mazelev = -99
            g.xgoto = XGoto.XNEWMAZE
            raise _ExitRunner
        elif st == Square.BUTTONZ:
            minbut = maze.aux2[sqtype]
            maxbut = maze.aux1[sqtype]
            con.write("THERE ARE BUTTONS ON THE WALL")
            con.gotoxy(1, 12)
            con.write("MARKED A THROUGH ")
            con.write(chr(ord("A") + maxbut - minbut))
            con.write(".")
            con.gotoxy(1, 14)
            con.write("PRESS ONE (OR RETURN TO LEAVE THEM)")
            while True:
                g.getkey()
                if g.inchar == CR or (
                        "A" <= g.inchar <= chr(ord("A") + maxbut - minbut)):
                    break
            con.clrrect(1, 11, 38, 4)
            if g.inchar == CR:
                return
            if maze.aux0[sqtype] > 0:
                g.mazex = random() % 20
                g.mazey = random() % 20
            exitrun(minbut + ord(g.inchar) - ord("A"))
        elif st == Square.STAIRS:
            if inittturn:
                con.write("STAIRS GOING ")
                con.write("UP." if g.mazelev > maze.aux0[sqtype]
                          else "DOWN.")
                con.gotoxy(1, 12)
                con.write("TAKE THEM (Y/N) ?")
                while True:
                    g.getkey()
                    if g.inchar in ("Y", "N"):
                        break
                if g.inchar == "Y":
                    quietxfr()
        elif st == Square.PIT:
            if inittturn:
                con.write("A PIT!")
                rockwatr()
        elif st == Square.OUCHY:
            con.write("OUCH!")
            rockwatr()
        elif st == Square.CHUTE:
            con.write("A CHUTE!")
            con.gotoxy(1, 13)        # WC050 pause with quip
            con.write("PRESS A KEY TO SCRAMBLE")
            con.gotoxy(1, 14)
            con.write("BACK TO YOUR FEET!")
            g.getkey()
            quietxfr()
        elif st == Square.SPINNER:
            if inittturn:
                g.directio = random() % 4
                drawmaze(g, maze, quickplt)
        elif st == Square.TRANSFER:
            quietxfr()
        elif st == Square.DARK:
            con.gotoxy(2, 5)
            con.write("IT'S VERY")
            con.gotoxy(2, 6)
            con.write("DARK HERE")
            g.light = 0
        elif st == Square.SCNMSG:
            g.llbase04 = sqtype
            g.xgoto = XGoto.XSCNMSG
            g.xgoto2 = XGoto.XRUNNER
            raise _ExitRunner
        elif st == Square.ENCOUNTE:
            # CHENCOUN
            if maze.aux0[sqtype] == 0:
                return
            if not g.fightmap[g.mazex][g.mazey]:
                return
            con.gotoxy(14, 12)
            con.write("AN ENCOUNTER")
            g.encb4run = False
            g.attk012 = 2
            g.xgoto = XGoto.XCOMBAT
            g.enemyinx = maze.aux2[sqtype]
            if maze.aux1[sqtype] > 1:
                g.enemyinx += random() % maze.aux1[sqtype]
            if maze.aux0[sqtype] > 0:
                maze.aux0[sqtype] -= 1
                if maze.aux0[sqtype] == 0:
                    maze.sqretype[sqtype] = Square.NORMAL
                save_maze()
            raise _ExitRunner

    # ---- HP tick / movement -------------------------------------------------

    def updatehp() -> None:
        showpois = 0
        for charx in range(g.partycnt):
            c = g.charactr[charx]
            if (random() % 4) == 2:
                c.hpleft = c.hpleft - c.lostxyl[0] + c.healpts
            if c.hpleft <= 0:
                c.lostxyl[0] = 0
                if c.status < Status.DEAD:
                    con.gotoxy(1, 11)
                    con.write(c.name)
                    con.write(" DIED")
                    g.pause2()
                    con.clrrect(1, 11, 38, 1)
                    c.hpleft = 0
                    c.status = Status.DEAD
                    prstats(g)
            elif c.hpleft > c.hpmax:
                c.hpleft = c.hpmax
            if c.lostxyl[0] > 0:        # WC045
                showpois = 1
        if showpois == 1 and not quickplt:   # WC048
            prstats(g)

    def movefrwd() -> None:
        nonlocal needdrmz, inittturn
        needdrmz = True
        inittturn = True
        g.savex = g.mazex
        g.savey = g.mazey
        g.savelev = g.mazelev
        if g.directio == NORTH:
            g.mazey += 1
        elif g.directio == EAST:
            g.mazex += 1
        elif g.directio == SOUTH:
            g.mazey -= 1
        elif g.directio == WEST:
            g.mazex -= 1
        g.mazey = (g.mazey + 20) % 20
        g.mazex = (g.mazex + 20) % 20

    def bumpwall() -> None:
        con.clrrect(4, 3, 5, 1)
        con.gotoxy(4, 3)
        con.write("OUCH!")

    def wall_ahead() -> Wall:
        return (maze.n, maze.e, maze.s, maze.w)[g.directio][g.mazex][g.mazey]

    def forwrd() -> None:
        nonlocal inittturn
        inittturn = False
        if wall_ahead() == Wall.OPEN:
            movefrwd()
        if not inittturn:
            bumpwall()

    def kick() -> None:
        nonlocal inittturn
        inittturn = False
        if wall_ahead() != Wall.WALL:
            movefrwd()
        if not inittturn:
            bumpwall()

    def doturn(leftrigh: int) -> None:
        nonlocal needdrmz
        needdrmz = True
        g.directio = (g.directio + leftrigh) % 4

    def settime() -> None:
        con.gotoxy(1, 13)
        con.write("NEW DELAY (1-5000) >")
        timestr = g.getline()
        con.clrrect(1, 13, 38, 1)
        if len(timestr) > 4 or not timestr.isdigit():
            return
        timeval = int(timestr)
        if 0 < timeval <= 5000:
            g.timedlay = timeval

    def quikplot() -> None:
        nonlocal quickplt
        con.gotoxy(1, 13)
        con.write("QUICK PLOT ")
        quickplt = not quickplt
        con.write("ON" if quickplt else "OFF")
        drawmaze(g, maze, quickplt)
        con.clrrect(1, 13, 38, 1)

    def runinit() -> None:
        nonlocal needdrmz, inittturn
        g.con.graphics()
        con.clrrect(13, 1, 26, 4)
        con.clrrect(13, 6, 26, 4)
        con.gotoxy(13, 1)
        con.write("F)ORWARD  C)AMP    S)TATUS")
        con.gotoxy(13, 2)
        con.write("L)EFT     Q)UICK   A<-W->D")
        con.gotoxy(13, 3)
        con.write("R)IGHT    T)IME    CLUSTER")
        con.gotoxy(13, 4)
        con.write("K)ICK     I)NSPECT")
        con.gotoxy(13, 7)
        con.write("SPELLS :")
        prstats(g)
        needdrmz = True
        inittturn = True

    # ---- RUNMAIN -----------------------------------------------------------

    try:
        clroomfg(g.mazex, g.mazey)
        while True:
            runinit()
            while True:
                con.gotoxy(22, 7)
                con.write("LIGHT" if g.light > 0 else "     ")
                con.gotoxy(22, 8)
                con.write("PROTECT" if g.acmod2 > 0 else "       ")
                if needdrmz:
                    drawmaze(g, maze, quickplt)
                cur_sq = maze.sqretype[maze.sqrextra[g.mazex][g.mazey]]
                if cur_sq == Square.NORMAL:
                    g.fizzles = 0                     # WC051
                if cur_sq != Square.NORMAL:
                    if g.xgoto2 != XGoto.XSCNMSG and inittturn:
                        specsqar()
                if g.xgoto2 != XGoto.XSCNMSG and inittturn:
                    con.clrrect(1, 11, 38, 4)
                g.xgoto2 = XGoto.XRUNNER
                needdrmz = False

                if (((random() % 99) == 35
                     or g.chstalrm == 1
                     or g.fightmap[g.mazex][g.mazey])
                    or (inittturn and g.inchar == "K"
                        and maze.fights[g.mazex][g.mazey] == 1
                        and (random() % 8) == 3)):
                    encountr(g, maze)

                if inittturn:
                    updatehp()
                inittturn = False

                g.getkey()
                if g.inchar in ("F", "W"):
                    forwrd()
                elif g.inchar in ("A", "L"):
                    doturn(3)
                elif g.inchar in ("D", "R"):
                    doturn(1)
                elif g.inchar == "K":
                    kick()
                elif g.inchar == "S":
                    prstats(g)
                elif g.inchar == "T":
                    settime()
                elif g.inchar == "Q":
                    quikplot()
                elif g.inchar == "C":
                    g.xgoto = XGoto.XINSPCT2
                    g.con.write(chr(12))
                    raise _ExitRunner
                elif g.inchar == "I":
                    g.xgoto = XGoto.XINSAREA
                    g.con.write(chr(12))
                    raise _ExitRunner
    except _ExitRunner:
        pass
