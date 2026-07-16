/**
 * Game globals and the WIZARDRY mainline dispatcher.
 * Translated from wizpy/engine/game.py (WIZ.TEXT VAR block + WIZ2 helpers
 * + SYSTEM.STARTUP title/boot menu).
 */

import { CR } from "../ui/console.ts";
import type { Console } from "../ui/console.ts";
import { Scenario } from "./scenario.ts";
import {
  Character, XGoto, clampLong, newCharacter,
} from "./types.ts";

/** EXIT( <segment>) — unwind to the dispatcher. */
export class ExitSegment extends Error {}

export type SegmentFn = (g: Game) => Promise<void>;

export interface Segments {
  specials: SegmentFn;
  castle: SegmentFn;
  shops: SegmentFn;
  utilitie: SegmentFn;
  roller: SegmentFn;
  runner: SegmentFn;
  rewards: SegmentFn;
  combat: SegmentFn;
  camp: SegmentFn;
}

export class Game {
  con: Console;
  scn: Scenario;
  segments!: Segments;   // wired by main to avoid circular imports

  // WIZ.TEXT VAR block (the ones that survive the port)
  partycnt = 0;
  llbase04 = -1;          // multi-purpose global; -1 = cold boot
  timedlay = 1000;
  inchar = "\0";
  xgoto = XGoto.XCASTLE;
  xgoto2 = XGoto.XCASTLE;
  attk012 = 0;
  fizzles = 0;
  chstalrm = 0;
  light = 0;
  acmod2 = 0;
  enstreng = 0;
  enemyinx = 0;
  // BASE12 variant record: MYSTRENG (combat) / GOTOX (camp dispatch)
  base12Mystreng = 0;
  base12Gotox = XGoto.XDONE;
  savelev = 0;
  savey = 0;
  savex = 0;
  directio = 0;
  mazelev = 0;
  mazey = 0;
  mazex = 0;
  encb4run = false;
  fightmap: boolean[][] = Array.from({ length: 20 }, () =>
    new Array<boolean>(20).fill(false));
  chardisk: number[] = [0, 0, 0, 0, 0, 0];
  charactr: Character[] = Array.from({ length: 6 }, newCharacter);
  // TBATRSLT — battle results handed from COMBAT to REWARDS
  batreslt = {
    drained: [false, false, false, false, false, false],
    enmyid: [-1, -1, -1, -1],
    enmycnt: [0, 0, 0, 0],
  };

  roster: Character[];

  /** Injectable sleep so tests can run at full speed. */
  sleepFn: (ms: number) => Promise<void> =
    (ms) => new Promise((r) => setTimeout(r, ms));

  constructor(console: Console, scenario: Scenario) {
    this.con = console;
    this.scn = scenario;
    this.roster = scenario.loadRoster();
  }

  // -- roster I/O (GETCHARC/PUTCHARC equivalents) ---------------------------

  getChar(index: number): Character {
    return structuredClone(this.roster[index]);
  }

  putChar(char: Character, index: number): void {
    this.roster[index] = structuredClone(char);
    this.scn.saveRoster(this.roster);
  }

  // -- WIZ2 helpers -----------------------------------------------------------

  async getkey(): Promise<string> {
    this.inchar = await this.con.getkey();
    return this.inchar;
  }

  getline(): Promise<string> {
    return this.con.getline();
  }

  /** GETCHARX — pick a party member; returns -1 on [RETURN]. */
  async getcharx(dspnames: boolean, solicit: string): Promise<number> {
    const con = this.con;
    con.gotoxy(0, 18);
    con.write("\x0b");
    if (dspnames) {
      for (let i = 0; i < this.partycnt; i++) {
        con.gotoxy(20 * (i % 2), 20 + Math.floor(i / 2));
        con.write(String(i + 1));
        con.write(") ");
        con.write(this.charactr[i].name);
      }
    }
    for (;;) {
      con.gotoxy(0, 18);
      con.write("\x1d");
      con.write(solicit);
      con.write(" ([RETURN] EXITS) >");
      await this.getkey();
      if (this.inchar === CR) return -1;
      const n = this.inchar.charCodeAt(0) - 48;
      if (n > 0 && n <= this.partycnt) return n - 1;
    }
  }

  /** PAUSE1 — the user-set delay (TIMEDLAY empty loop). */
  pause1(): Promise<void> {
    return this.sleepFn(this.timedlay / 10);
  }

  /** PAUSE2 — the fixed 3000-iteration delay (~1s on an Apple II). */
  pause2(): Promise<void> {
    return this.sleepFn(1000);
  }

  async centstr(s: string): Promise<void> {
    this.con.gotoxy(20 - Math.floor(s.length / 2), 23);
    this.con.write(s);
    this.con.gotoxy(41, 0);
    await this.pause2();
  }

  /** POOLALLG (WC040) — pool the party's gold onto one member. */
  poolAllGold(char4gld: number): void {
    for (let i = 0; i < this.partycnt; i++) {
      if (i !== char4gld) {
        this.charactr[char4gld].gold = clampLong(
          this.charactr[char4gld].gold + this.charactr[i].gold);
        this.charactr[i].gold = 0;
      }
    }
  }

  /** XP needed to reach charlev + 1 (TEXP lookup). */
  expForNextLevel(char: Character): number {
    const table = this.scn.expTables[char.cclass];
    const lev = Math.max(char.charlev, 1);
    if (lev <= 12) return table[lev - 1];
    return clampLong(table[11] + (lev - 12) * table[12]);
  }

  // -- SYSTEM.STARTUP: title page + options (Wiz1E) ----------------------------

  private static TITLE_ART = [
    "    * * *** ***  *  **  **  **  * *",
    "    * *  *    * * * * * * * * * * *",
    "    * *  *   *  *** **  * * **   * ",
    "    ***  *  *   * * * * * * * *  * ",
    "    * * *** *** * * * * **  * *  * ",
  ];

  /** TITLELOA — the hi-res title picture (text-art stand-in). */
  titlePage(): void {
    const gfx = this.con.gfx;
    gfx.clrrect(0, 0, 40, 24);
    Game.TITLE_ART.forEach((line, i) => {
      gfx.gotoxy(0, 2 + i);
      gfx.write(line.slice(0, 40));
    });
    gfx.gotoxy(2, 12);
    gfx.write("PROVING GROUNDS OF THE MAD OVERLORD");
    gfx.gotoxy(6, 15);
    gfx.write("COPYRIGHT (C) 1981  SIR-TECH");
    gfx.gotoxy(3, 17);
    gfx.write("BY ANDREW GREENBERG AND ROBERT");
    gfx.gotoxy(15, 18);
    gfx.write("WOODHEAD");
    gfx.gotoxy(3, 21);
    gfx.write("* PROVING GROUNDS v3.2 IN TS/HTML *");
    this.con.graphics();
  }

  /** OPTIONS — the boot menu. */
  async optionsPage(): Promise<void> {
    const con = this.con;
    con.textmode();
    con.write("\x0c");
    con.writeln("COPYRIGHT (C)1981 ALL RIGHTS RESERVED BY");
    con.writeln("ANDREW GREENBERG, INC & ROBERT WOODHEAD,");
    con.writeln("INC.  THIS PROGRAM  IS  PROTECTED  UNDER");
    con.writeln("THE LAWS OF THE UNITED STATES  AND OTHER");
    con.writeln("COUNTRIES,  AND ILLEGAL DISTRIBUTION MAY");
    con.writeln("RESULT IN CIVIL  LIABILITY  AND CRIMINAL");
    con.writeln("PROSECUTION.");
    con.gotoxy(0, 12);
    con.write(" VERSION 3.2 OF 18-MAR-2026  SER:");
    con.writeln("WIZTS");
    con.writeln();
    con.writeln();
    con.write("  S)TART GAME  U)TILITIES  T)ITLE PAGE");
    for (;;) {
      con.gotoxy(41, 0);
      await this.getkey();
      if (["S", "U", "T"].includes(this.inchar)) return;
    }
  }

  /** SYSTEM.STARTUP mainline (copy protection removed). */
  async startup(): Promise<void> {
    this.titlePage();
    await this.getkey();   // admire the title, any key for the boot menu
    for (;;) {
      await this.optionsPage();
      if (this.inchar === "S") return;
      if (this.inchar === "T") {
        this.titlePage();
        await this.getkey();
      } else if (this.inchar === "U") {
        this.con.gotoxy(0, 20);
        this.con.write("  (UTILITIES ARE NOT PART OF THIS PORT)");
        await this.pause2();
      }
    }
  }

  // -- mainline (PROGRAM WIZARDRY body) -----------------------------------------

  async run(): Promise<void> {
    const con = this.con;
    const seg = this.segments;
    const X = XGoto;
    const dispatch = new Map<XGoto, SegmentFn>([
      [X.XSCNMSG, seg.specials], [X.XINSAREA, seg.specials],
      [X.XCASTLE, seg.castle], [X.XGILGAMS, seg.castle],
      [X.XBOLTAC, seg.shops], [X.XCANT, seg.shops],
      [X.XCHK4WIN, seg.shops], [X.XCEMETRY, seg.shops],
      [X.XEDGTOWN, seg.shops],
      [X.XNEWMAZE, seg.utilitie], [X.XEQUIP6, seg.utilitie],
      [X.XEQPDSP, seg.utilitie], [X.XREORDER, seg.utilitie],
      [X.XCMP2EQ6, seg.utilitie], [X.XCAMPSTF, seg.utilitie],
      [X.XTRAININ, seg.roller], [X.XBCK2ROL, seg.roller],
      [X.XRUNNER, seg.runner],
      [X.XREWARD, seg.rewards], [X.XREWARD2, seg.rewards],
      [X.XCOMBAT, seg.combat], [X.XUNUSED, seg.combat],
      [X.XINSPECT, seg.camp], [X.XINSPCT2, seg.camp],
      [X.XINSPCT3, seg.camp], [X.XBCK2CMP, seg.camp],
      [X.XBK2CMP2, seg.camp],
    ]);

    await this.startup();               // SYSTEM.STARTUP: title + boot menu
    for (;;) {
      this.llbase04 = -1;
      await seg.specials(this);         // boot path: INITGAME
      while (this.xgoto !== X.XDONE) {
        const fn = dispatch.get(this.xgoto)!;
        try {
          await fn(this);
        } catch (e) {
          if (!(e instanceof ExitSegment)) throw e;
        }
      }

      // WC036 — quit / play again prompt
      con.write("\x0c");
      con.gotoxy(4, 10);
      con.write("PRESS [RETURN] FOR MORE WIZARDRY    ");
      con.gotoxy(12, 13);
      con.write("OR Q)UIT THE GAME           ");
      for (;;) {
        await this.getkey();
        if (this.inchar === "Q" || this.inchar === CR) break;
      }
      if (this.inchar === "Q") {
        con.gotoxy(4, 16);
        con.write("THANK YOU FOR PLAYING WIZARDRY!     ");
        await this.pause2();
        return;
      }
    }
  }
}
