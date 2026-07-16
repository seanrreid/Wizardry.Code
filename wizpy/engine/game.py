"""Game globals and the WIZARDRY mainline dispatcher.

Ports the VAR block of WIZ.TEXT and the PROGRAM WIZARDRY body, plus the
shared helpers from WIZ2.TEXT that the segments call (GETCHARX, CENTSTR,
PAUSE1/2).  Long (TWIZLONG) arithmetic collapses to Python ints with the
original's 999,999,999,999 saturation (ADDLONGS/SUBLONGS clamps).

Each ported segment is a function taking the Game and using
`raise ExitSegment` where the Pascal used EXIT( SEGMENTNAME).
"""

from __future__ import annotations

import time

from wizpy.engine import rng
from wizpy.engine.scenario import Scenario
from wizpy.engine.types import Character, XGoto, clamp_long
from wizpy.ui.console import CR, Console


class ExitSegment(Exception):
    """EXIT( <segment>) — unwind to the dispatcher."""


class Game:
    def __init__(self, console: Console, scenario: Scenario | None = None) -> None:
        self.con = console
        self.scn = scenario or Scenario()

        # WIZ.TEXT VAR block (the ones that survive the port)
        self.partycnt: int = 0
        self.llbase04: int = -1   # multi-purpose global; -1 = cold boot
        self.timedlay: int = 1000
        self.inchar: str = chr(0)
        self.xgoto: XGoto = XGoto.XCASTLE
        self.xgoto2: XGoto = XGoto.XCASTLE
        self.attk012: int = 0
        self.fizzles: int = 0
        self.chstalrm: int = 0
        self.light: int = 0
        self.acmod2: int = 0
        self.enemyinx: int = 0
        # BASE12 variant record: MYSTRENG (combat) / GOTOX (camp dispatch)
        self.base12_mystreng: int = 0
        self.base12_gotox: XGoto = XGoto.XDONE
        self.savelev: int = 0
        self.savey: int = 0
        self.savex: int = 0
        self.directio: int = 0
        self.mazelev: int = 0
        self.mazey: int = 0
        self.mazex: int = 0
        self.encb4run: bool = False
        # TBATRSLT — battle results handed from COMBAT to REWARDS
        self.batreslt: dict = {"drained": [False] * 6,
                               "enmyid": [-1] * 4, "enmycnt": [0] * 4}
        self.fightmap = [[False] * 20 for _ in range(20)]
        self.chardisk: list[int] = [0] * 6      # roster index per party slot
        self.charactr: list[Character] = [Character() for _ in range(6)]

        # The character roster = the ZCHAR records on the scenario disk.
        self.roster: list[Character] = self.scn.load_roster()

    # -- roster I/O (GETCHARC/PUTCHARC equivalents) --------------------------

    def get_char(self, index: int) -> Character:
        import copy
        return copy.deepcopy(self.roster[index])

    def put_char(self, char: Character, index: int) -> None:
        import copy
        self.roster[index] = copy.deepcopy(char)
        self.scn.save_roster(self.roster)

    # -- WIZ2 helpers ---------------------------------------------------------

    def getkey(self) -> str:
        self.inchar = self.con.getkey()
        return self.inchar

    def getline(self) -> str:
        return self.con.getline()

    def getcharx(self, dspnames: bool, solicit: str) -> int:
        """GETCHARX — pick a party member; returns -1 on [RETURN]."""
        con = self.con
        con.gotoxy(0, 18)
        con.write(chr(11))
        if dspnames:
            for i in range(self.partycnt):
                con.gotoxy(20 * (i % 2), 20 + (i // 2))
                con.write(str(i + 1))
                con.write(") ")
                con.write(self.charactr[i].name)
        while True:
            con.gotoxy(0, 18)
            con.write(chr(29))
            con.write(solicit)
            con.write(" ([RETURN] EXITS) >")
            self.getkey()
            n = ord(self.inchar) - ord("0")
            if self.inchar == CR:
                return -1
            if 0 < n <= self.partycnt:
                return n - 1

    def pause1(self) -> None:
        """PAUSE1 — the user-set delay (TIMEDLAY empty loop)."""
        time.sleep(self.timedlay / 10000.0)

    def pause2(self) -> None:
        """PAUSE2 — the fixed 3000-iteration delay (~1s on an Apple II)."""
        time.sleep(1.0)

    def centstr(self, s: str) -> None:
        self.con.gotoxy(20 - len(s) // 2, 23)
        self.con.write(s)
        self.con.gotoxy(41, 0)
        self.pause2()

    def pool_all_gold(self, char4gld: int) -> None:
        """POOLALLG (WC040) — pool the party's gold onto one member."""
        for i in range(self.partycnt):
            if i != char4gld:
                self.charactr[char4gld].gold = clamp_long(
                    self.charactr[char4gld].gold + self.charactr[i].gold)
                self.charactr[i].gold = 0

    # -- experience table (ZEXP records) --------------------------------------

    def exp_for_next_level(self, char: Character) -> int:
        """XP needed to reach char.charlev + 1 (TEXP lookup)."""
        table = self.scn.exp_tables[char.cclass]
        lev = char.charlev
        if lev < 1:
            lev = 1
        if lev <= 12:
            return table[lev - 1]
        return clamp_long(table[11] + (lev - 12) * table[12])

    # -- SYSTEM.STARTUP: title page + options (Wiz1E) ---------------------------

    TITLE_ART = [
        "    * * *** ***  *  **  **  **  * *",
        "    * *  *    * * * * * * * * * * *",
        "    * *  *   *  *** **  * * **   * ",
        "    ***  *  *   * * * * * * * *  * ",
        "    * * *** *** * * * * **  * *  * ",
    ]

    def title_page(self) -> None:
        """TITLELOA — the hi-res title picture (text-art stand-in)."""
        gfx = self.con.gfx
        gfx.clrrect(0, 0, 40, 24)
        for i, line in enumerate(self.TITLE_ART):
            gfx.gotoxy(0, 2 + i)
            gfx.write(line[:40])
        gfx.gotoxy(2, 12)
        gfx.write("PROVING GROUNDS OF THE MAD OVERLORD")
        gfx.gotoxy(6, 15)
        gfx.write("COPYRIGHT (C) 1981  SIR-TECH")
        gfx.gotoxy(3, 17)
        gfx.write("BY ANDREW GREENBERG AND ROBERT")
        gfx.gotoxy(15, 18)
        gfx.write("WOODHEAD")
        gfx.gotoxy(5, 21)
        gfx.write("* PROVING GROUNDS v3.2 IN PYTHON *")
        self.con.graphics()

    def options_page(self) -> None:
        """OPTIONS — the boot menu."""
        con = self.con
        con.textmode()
        con.write(chr(12))
        con.writeln("COPYRIGHT (C)1981 ALL RIGHTS RESERVED BY")
        con.writeln("ANDREW GREENBERG, INC & ROBERT WOODHEAD,")
        con.writeln("INC.  THIS PROGRAM  IS  PROTECTED  UNDER")
        con.writeln("THE LAWS OF THE UNITED STATES  AND OTHER")
        con.writeln("COUNTRIES,  AND ILLEGAL DISTRIBUTION MAY")
        con.writeln("RESULT IN CIVIL  LIABILITY  AND CRIMINAL")
        con.writeln("PROSECUTION.")
        con.gotoxy(0, 12)
        con.write(" VERSION 3.2 OF 18-MAR-2026  SER:")
        con.writeln("WIZPY")
        con.writeln()
        con.writeln()
        con.write("  S)TART GAME  U)TILITIES  T)ITLE PAGE")
        while True:
            con.gotoxy(41, 0)
            self.getkey()
            if self.inchar in ("S", "U", "T"):
                return

    def startup(self) -> None:
        """SYSTEM.STARTUP mainline (copy protection removed)."""
        self.title_page()
        self.getkey()       # admire the title, any key for the boot menu
        while True:
            self.options_page()
            if self.inchar == "S":
                return
            if self.inchar == "T":
                self.title_page()
                self.getkey()
            elif self.inchar == "U":
                self.con.gotoxy(0, 20)
                self.con.write("  (UTILITIES ARE NOT PART OF THIS PORT)")
                self.pause2()

    # -- mainline (PROGRAM WIZARDRY body) --------------------------------------

    def run(self) -> None:
        from wizpy.engine import camp, castle, combat, rewards, roller, runner
        from wizpy.engine import shops, specials, utilitie

        X = XGoto
        dispatch = {
            X.XSCNMSG: specials.specials, X.XINSAREA: specials.specials,
            X.XCASTLE: castle.castle, X.XGILGAMS: castle.castle,
            X.XBOLTAC: shops.shops, X.XCANT: shops.shops,
            X.XCHK4WIN: shops.shops, X.XCEMETRY: shops.shops,
            X.XEDGTOWN: shops.shops,
            X.XNEWMAZE: utilitie.utilitie, X.XEQUIP6: utilitie.utilitie,
            X.XEQPDSP: utilitie.utilitie, X.XREORDER: utilitie.utilitie,
            X.XCMP2EQ6: utilitie.utilitie, X.XCAMPSTF: utilitie.utilitie,
            X.XTRAININ: roller.roller, X.XBCK2ROL: roller.roller,
            X.XRUNNER: runner.runner,
            X.XREWARD: rewards.rewards, X.XREWARD2: rewards.rewards,
            X.XCOMBAT: combat.combat, X.XUNUSED: combat.combat,
            X.XINSPECT: camp.camp, X.XINSPCT2: camp.camp,
            X.XINSPCT3: camp.camp, X.XBCK2CMP: camp.camp,
            X.XBK2CMP2: camp.camp,
        }

        con = self.con
        self.startup()               # SYSTEM.STARTUP: title + boot menu
        while True:
            self.llbase04 = -1
            specials.specials(self)   # boot path: INITGAME
            while self.xgoto != X.XDONE:
                seg = dispatch[self.xgoto]
                try:
                    seg(self)
                except ExitSegment:
                    pass

            # WC036 — quit / play again prompt
            con.write(chr(12))
            con.gotoxy(4, 10)
            con.write("PRESS [RETURN] FOR MORE WIZARDRY    ")
            con.gotoxy(12, 13)
            con.write("OR Q)UIT THE GAME           ")
            while True:
                self.getkey()
                if self.inchar in ("Q", CR):
                    break
            if self.inchar == "Q":
                con.gotoxy(4, 16)
                con.write("THANK YOU FOR PLAYING WIZARDRY!     ")
                self.pause2()
                return
