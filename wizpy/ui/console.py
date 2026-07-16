"""Virtual Apple II screens + blocking keyboard input.

The original runs on TWO screens, and the port mirrors that:

- the TEXT page — WRITE/WRITELN/GOTOXY (town, camp, training grounds).
  Selected with TEXTMODE.  The cursor parks at column 40 after a full
  line (no auto-wrap), exactly like the 40-column driver.
- the GRAPHICS page — MVCURSOR/PRINTSTR/PRINTNUM/CLRRECT plus the maze
  frame and the 82x80 wireframe picture (maze, combat, rewards).
  Selected with GRAPHICS.

`Console` is the text page + input + mode flag; `console.gfx` is the
graphics page facade with the same write/gotoxy/... API so ported
segments read like their Pascal sources.

Control characters honored on the text page:
  CHR(7) bell   CHR(8) backspace   CHR(11) clear to end of screen
  CHR(12) clear screen + home      CHR(29) clear to end of line
"""

from __future__ import annotations

import queue
import threading

from wizpy.engine import rng

COLS = 40
ROWS = 24

CR = chr(13)
ESC = chr(27)


class _Grid:
    def __init__(self) -> None:
        self.cells = [[" "] * COLS for _ in range(ROWS)]
        self.x = 0
        self.y = 0

    def clear(self) -> None:
        for row in self.cells:
            for i in range(COLS):
                row[i] = " "
        self.x = 0
        self.y = 0


class GfxConsole:
    """The graphics page: MVCURSOR/PRINTSTR-style text + picture layer."""

    def __init__(self, parent: "Console") -> None:
        self._p = parent
        self.grid = _Grid()

    # MVCURSOR
    def gotoxy(self, x: int, y: int) -> None:
        with self._p.lock:
            self.grid.x = max(0, min(x, COLS))
            self.grid.y = max(0, min(y, ROWS - 1))

    # PRINTSTR
    def write(self, s: str, width: int = 0) -> None:
        if not isinstance(s, str):
            s = str(s)
        if width > len(s):
            s = " " * (width - len(s)) + s
        with self._p.lock:
            g = self.grid
            for ch in s:
                if ord(ch) >= 32 and g.x < COLS and g.y < ROWS:
                    g.cells[g.y][g.x] = ch
                    g.x += 1
            self._p.dirty = True

    def writeln(self, s: str = "", width: int = 0) -> None:
        self.write(s, width)
        with self._p.lock:
            self.grid.x = 0
            self.grid.y = min(self.grid.y + 1, ROWS - 1)

    # PRINTNUM
    def write_num(self, n: int, width: int = 0) -> None:
        self.write(str(n), width)

    # CLRRECT
    def clrrect(self, x: int, y: int, width: int, height: int) -> None:
        with self._p.lock:
            for yy in range(y, min(y + height, ROWS)):
                for xx in range(x, min(x + width, COLS)):
                    self.grid.cells[yy][xx] = " "
            self._p.dirty = True

    # picture layer passthroughs (CLEARPIC/CLRPICT/DRAWLINE)
    def clearpic(self) -> None:
        self._p.clearpic()

    def clrpict(self, xl: int, yl: int, xu: int, yu: int) -> None:
        self._p.clrpict(xl, yl, xu, yu)

    def drawline(self, x: int, y: int, deltah: int, deltav: int,
                 linelen: int) -> None:
        self._p.drawline(x, y, deltah, deltav, linelen)

    def getkey(self) -> str:
        return self._p.getkey()

    def keyavail(self) -> bool:
        return self._p.keyavail()

    # GETSTR — line input echoed on the graphics page
    def getline(self) -> str:
        buf: list[str] = []
        startx, starty = self.grid.x, self.grid.y
        while True:
            ch = self._p.getkey()
            if ch == CR:
                return "".join(buf)
            if ch == ESC:
                self.clrrect(startx, starty, len(buf) + 1, 1)
                self.gotoxy(startx, starty)
                buf = []
            elif ord(ch) == 8:
                if buf:
                    buf.pop()
                    self.gotoxy(startx + len(buf), starty)
                    self.write(" ")
                    self.gotoxy(startx + len(buf), starty)
            elif ch.isprintable() and len(buf) < 22:
                buf.append(ch)
                self.write(ch)


class Console:
    """Text page + input + display-mode flag. Thread-safe."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.text = _Grid()
        self.gfx = GfxConsole(self)
        self.mode = "text"           # TEXTMODE / GRAPHICS
        self.keys: queue.Queue[str] = queue.Queue()
        self.dirty = True
        self.quit_requested = False
        # picture layer — the 82x80 wireframe viewport (graphics page)
        self.pic_lines: list[tuple[int, int, int, int]] = []
        self.pic_clip = (0, 0, 81, 79)

    # -- mode ----------------------------------------------------------------

    def textmode(self) -> None:
        with self.lock:
            self.mode = "text"
            self.dirty = True

    def graphics(self) -> None:
        with self.lock:
            self.mode = "graphics"
            self.dirty = True

    # -- text page output (WRITE/GOTOXY) ---------------------------------------

    def gotoxy(self, x: int, y: int) -> None:
        with self.lock:
            # GOTOXY(41, 0) parks the cursor off-screen
            self.text.x = max(0, min(x, COLS + 1))
            self.text.y = max(0, min(y, ROWS - 1))

    def write(self, s: str, width: int = 0) -> None:
        if not isinstance(s, str):
            s = str(s)
        if width > len(s):
            s = " " * (width - len(s)) + s
        with self.lock:
            for ch in s:
                self._putch(ch)
            self.dirty = True

    def writeln(self, s: str = "", width: int = 0) -> None:
        self.write(s, width)
        with self.lock:
            self.text.x = 0
            self.text.y = min(self.text.y + 1, ROWS - 1)
            self.dirty = True

    def write_num(self, n: int, width: int = 0) -> None:
        self.write(str(n), width)

    def _putch(self, ch: str) -> None:
        t = self.text
        code = ord(ch)
        if code == 12:          # clear screen + home
            t.clear()
        elif code == 11:        # clear to end of screen
            for i in range(min(t.x, COLS), COLS):
                t.cells[t.y][i] = " "
            for yy in range(t.y + 1, ROWS):
                for i in range(COLS):
                    t.cells[yy][i] = " "
        elif code == 29:        # clear to end of line
            for i in range(min(t.x, COLS), COLS):
                t.cells[t.y][i] = " "
        elif code == 8:         # backspace
            if t.x > 0:
                t.x -= 1
        elif code == 7:         # bell — ignore (WC008 removed it anyway)
            pass
        elif code == 13:
            t.x = 0
            t.y = min(t.y + 1, ROWS - 1)
        else:
            # no auto-wrap: past column 39 the cursor parks at 40
            if t.x < COLS and t.y < ROWS:
                t.cells[t.y][t.x] = ch
                t.x += 1

    def clear(self) -> None:
        self.write(chr(12))

    # -- picture layer (hi-res maze viewport, graphics page) --------------------

    def clearpic(self) -> None:
        """CLEARPIC — wipe the wireframe picture."""
        with self.lock:
            self.pic_lines = []
            self.pic_clip = (0, 0, 81, 79)
            self.dirty = True

    def clrpict(self, xl: int, yl: int, xu: int, yu: int) -> None:
        """CLRPICT with a4 not in (100, 101) — set the clip window only."""
        with self.lock:
            self.pic_clip = (xl, yl, xu, yu)

    def drawline(self, x: int, y: int, deltah: int, deltav: int,
                 linelen: int) -> None:
        """DRAWLINE — a run of linelen pixels from (x,y) stepping (dh,dv),
        clipped to the current CLRPICT window."""
        xl, yl, xu, yu = self.pic_clip
        lo, hi = 0, linelen - 1
        for pos, d, lo_b, hi_b in ((x, deltah, xl, xu), (y, deltav, yl, yu)):
            if d == 0:
                if not (lo_b <= pos <= hi_b):
                    return
            else:
                t1 = (lo_b - pos) / d
                t2 = (hi_b - pos) / d
                if t1 > t2:
                    t1, t2 = t2, t1
                lo = max(lo, int(t1 + 0.9999) if t1 > 0 else 0)
                hi = min(hi, int(t2))
        if lo > hi:
            return
        with self.lock:
            self.pic_lines.append((x + deltah * lo, y + deltav * lo,
                                   x + deltah * hi, y + deltav * hi))
            self.dirty = True

    def pic_snapshot(self) -> list[tuple[int, int, int, int]]:
        with self.lock:
            return list(self.pic_lines)

    # legacy alias: text-page rect clear (used nowhere on the text page in
    # the Pascal, but harmless)
    def clrrect(self, x: int, y: int, width: int, height: int) -> None:
        self.gfx.clrrect(x, y, width, height)

    # -- input -------------------------------------------------------------------

    def getkey(self) -> str:
        """GETKEY — block for a key, return it uppercased.

        The original stirs the RNG while polling the keyboard
        (MVCURSOR(80,..)); we churn once per wait to keep timing entropy.
        """
        while True:
            try:
                ch = self.keys.get(timeout=0.02)
                return ch.upper()
            except queue.Empty:
                rng.churn()
                if self.quit_requested:
                    raise SystemExit

    def getline(self, echo_x: int | None = None) -> str:
        """GETLINE — read a line echoed on the text page."""
        buf: list[str] = []
        while True:
            ch = self.getkey()
            if ch == CR:
                return "".join(buf)
            if ord(ch) == 8:
                if buf:
                    buf.pop()
                    self.write(chr(8) + " " + chr(8))
            elif ch.isprintable() and len(buf) < 38:
                buf.append(ch)
                self.write(ch)

    def keyavail(self) -> bool:
        """KEYAVAIL — is a keypress pending?"""
        return not self.keys.empty()

    def feed_key(self, ch: str) -> None:
        """Called by the renderer/input layer (or tests)."""
        self.keys.put(ch)

    # -- display -------------------------------------------------------------------

    def snapshot(self) -> list[str]:
        """Rows of the currently displayed page."""
        with self.lock:
            self.dirty = False
            grid = self.text if self.mode == "text" else self.gfx.grid
            return ["".join(row) for row in grid.cells]

    @property
    def x(self) -> int:
        return self.text.x if self.mode == "text" else self.gfx.grid.x

    @property
    def y(self) -> int:
        return self.text.y if self.mode == "text" else self.gfx.grid.y

    @property
    def in_graphics(self) -> bool:
        return self.mode == "graphics"
