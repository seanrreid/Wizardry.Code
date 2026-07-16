/**
 * SEGMENT PROCEDURE CASTLE — market, Gilgamesh's Tavern, Adventurer's Inn.
 * Translated from wizpy/engine/castle.py (Wiz1C/CASTLE.TEXT + CASTLE2.TEXT).
 * Fixes carried: WC004, WC040.  SETSPELS/CHNEWLEV live here as module
 * functions (shared with the inn's level-up flow).
 */

import { CR } from "../ui/console.ts";
import { ExitSegment, Game } from "./game.ts";
import { random } from "./rng.ts";
import {
  Align, Attrib, CClass, Character, Status, XGoto, clampLong,
} from "./types.ts";

class ExitGilgamsh extends Error {}
class ExitAddParty extends Error {}
class ExitAdvntInn extends Error {}

// ---- shared character-progression helpers ----------------------------------

/** SPLPERLV — spell points per level from character level. */
export function splperlv(spelgrps: number[], charlev: number,
                         levelmod: number, levmod2: number): void {
  let spellcnt = charlev - levelmod;
  if (spellcnt <= 0) return;
  let spgrpi = 0;                    // group 1 (0-based list)
  while (spgrpi >= 0 && spgrpi <= 6 && spellcnt > 0) {
    if (spellcnt > spelgrps[spgrpi]) spelgrps[spgrpi] = spellcnt;
    spgrpi += 1;
    spellcnt -= levmod2;
  }
  for (let i = 0; i < 7; i++) {
    if (spelgrps[i] > 9) spelgrps[i] = 9;
  }
}

// spell-id ranges per group (MINMAG/MINPRI)
export const MAGE_GROUPS: [number, number][] = [
  [1, 4], [5, 6], [7, 8], [9, 11], [12, 14], [15, 18], [19, 21]];
export const PRIEST_GROUPS: [number, number][] = [
  [22, 26], [27, 30], [31, 34], [35, 38], [39, 44], [45, 48], [49, 50]];

/** SETSPELS — recompute spell points from spells known + class levels. */
export function setspels(char: Character): void {
  MAGE_GROUPS.forEach(([lo, hi], gi) => {
    let n = 0;
    for (let s = lo; s <= hi; s++) if (char.spellsKnown[s]) n++;
    char.magesp[gi] = n;
  });
  PRIEST_GROUPS.forEach(([lo, hi], gi) => {
    let n = 0;
    for (let s = lo; s <= hi; s++) if (char.spellsKnown[s]) n++;
    char.priestsp[gi] = n;
  });
  if (char.cclass === CClass.PRIEST) {
    splperlv(char.priestsp, char.charlev, 0, 2);
  } else if (char.cclass === CClass.MAGE) {
    splperlv(char.magesp, char.charlev, 0, 2);
  } else if (char.cclass === CClass.BISHOP) {
    splperlv(char.priestsp, char.charlev, 3, 4);
    splperlv(char.magesp, char.charlev, 0, 4);
  } else if (char.cclass === CClass.LORD) {
    splperlv(char.priestsp, char.charlev, 3, 2);
  } else if (char.cclass === CClass.SAMURAI) {
    splperlv(char.magesp, char.charlev, 3, 3);
  }
}

/** MOREHP — one level's worth of hit dice. */
export function morehp(char: Character): number {
  let hitpts: number;
  if (char.cclass === CClass.FIGHTER || char.cclass === CClass.LORD) {
    hitpts = random() % 10;
  } else if (char.cclass === CClass.PRIEST
      || char.cclass === CClass.SAMURAI) {
    hitpts = random() % 8;
  } else if (char.cclass === CClass.THIEF || char.cclass === CClass.BISHOP
      || char.cclass === CClass.NINJA) {
    hitpts = random() % 6;
  } else {
    hitpts = random() % 4;           // MAGE
  }
  hitpts += 1;
  hitpts += ({ 3: -2, 4: -1, 5: -1, 16: 1, 17: 2, 18: 3 } as Record<number, number>)[char.attrib[Attrib.VITALITY]] ?? 0;
  return Math.max(hitpts, 1);
}

/** TRYLEARN — chance to learn unknown spells in reachable groups. */
export function trylearn(g: Game, char: Character): void {
  let learned = false;

  const try2lrn = (lo: number, hi: number, iqpiety: number): void => {
    let splknown = false;
    for (let s = lo; s <= hi; s++) if (char.spellsKnown[s]) splknown = true;
    for (let s = lo; s <= hi; s++) {
      if (!char.spellsKnown[s]) {
        if ((random() % 30) < iqpiety || !splknown) {
          learned = true;
          splknown = true;
          char.spellsKnown[s] = true;
        }
      }
    }
  };

  MAGE_GROUPS.forEach(([lo, hi], gi) => {
    if (char.magesp[gi] > 0) try2lrn(lo, hi, char.attrib[Attrib.IQ]);
  });
  PRIEST_GROUPS.forEach(([lo, hi], gi) => {
    if (char.priestsp[gi] > 0) try2lrn(lo, hi, char.attrib[Attrib.PIETY]);
  });
  if (learned) g.con.writeln("YOU LEARNED NEW SPELLS!!!!");
  setspels(char);
}

/** GAINLOST — attribute drift with age at level-up. */
export function gainlost(g: Game, char: Character): void {
  const con = g.con;
  const names = ["STRENGTH", "I.Q.", "PIETY", "VITALITY", "AGILITY", "LUCK"];
  for (let ax = 0; ax < 6; ax++) {
    if ((random() % 4) !== 0) {
      let attrval = char.attrib[ax];
      if ((random() % 130) < Math.floor(char.age / 52)) {
        if (attrval === 18 && (random() % 6) !== 4) {
          // nothing
        } else {
          attrval -= 1;
          con.write("YOU LOST ");
          con.writeln(names[ax]);
          if (ax === Attrib.VITALITY && attrval === 2) {
            con.writeln("** YOU HAVE DIED OF OLD AGE **");
            char.status = Status.LOST;
            char.hpleft = 0;
            return;
          }
        }
      } else if (attrval !== 18) {
        attrval += 1;
        con.write("YOU GAINED ");
        con.writeln(names[ax]);
      }
      char.attrib[ax] = attrval;
    }
  }
}

/** MADELEV — apply a level-up. */
export function madelev(g: Game, char: Character): void {
  g.con.writeln("YOU MADE A LEVEL!");
  char.charlev += 1;
  if (char.charlev > char.maxlevac) char.maxlevac = char.charlev;
  setspels(char);
  trylearn(g, char);
  gainlost(g, char);
  let newhpmax = 0;
  for (let i = 0; i < char.charlev; i++) newhpmax += morehp(char);
  if (char.cclass === CClass.SAMURAI) newhpmax += morehp(char);
  if (newhpmax <= char.hpmax) newhpmax = char.hpmax + 1;
  char.hpmax = newhpmax;
}

/** CHNEWLEV — check for (and apply) a pending level-up. */
export function chnewlev(g: Game, char: Character): void {
  const con = g.con;
  const expnxtlv = g.expForNextLevel(char);
  if (expnxtlv <= char.exp) {
    madelev(g, char);
  } else {
    con.write("YOU NEED ");
    con.write(String(expnxtlv - char.exp));
    con.writeln(" MORE");
    con.writeln("EXPERIENCE POINTS TO MAKE LEVEL");
  }
}

// ---- the CASTLE segment -------------------------------------------------------

/** CHARINFO — one party-roster status line. */
export function charinfo(g: Game, charx: number): void {
  const con = g.con;
  const c = g.charactr[charx];
  con.gotoxy(0, 5 + charx);
  con.write("\x1d");
  con.writeNum(charx + 1, 2);
  con.write(" ");
  con.write(c.name);
  con.gotoxy(19, 5 + charx);
  con.write(g.scn.alignNames[c.align].slice(0, 1));
  con.write("-");
  con.write(g.scn.classNames[c.cclass].slice(0, 3));
  con.write(" ");
  if (c.armorcl > -10) con.writeNum(c.armorcl, 2);
  else con.write("LO");
  con.writeNum(c.hpleft, 5);
  con.write(" ");
  if (c.status === Status.OK) {
    if (c.lostxyl[0] !== 0) {        // POISNAMT[1]
      con.writeln("POISON");
    } else {
      con.writeNum(c.hpmax, 4);
      con.writeln();
    }
  } else {
    con.writeln(g.scn.statusNames[c.status]);
  }
}

export function dsptitle(g: Game, titlestr: string): void {
  g.con.gotoxy(0, 1);
  g.con.write("! CASTLE");
  g.con.write(titlestr, 30);
  g.con.write(" !");
}

export function dspparty(g: Game, title: string): void {
  const con = g.con;
  con.gotoxy(0, 0);
  con.writeln("+--------------------------------------+");
  dsptitle(g, title);
  con.writeln();
  con.writeln("+----------- CURRENT PARTY: -----------+");
  con.writeln();
  con.writeln(" # CHARACTER NAME  CLASS AC HITS STATUS");
  for (let charx = 0; charx < 6; charx++) {
    if (charx < g.partycnt) charinfo(g, charx);
    else con.writeln("\x1d");
  }
  con.writeln("+--------------------------------------+");
  con.write("\x0b");
}

export async function castle(g: Game): Promise<void> {
  const con = g.con;
  let prtyalgn = Align.NEUTRAL;

  const getalign = (): void => {
    prtyalgn = Align.NEUTRAL;
    for (let i = 0; i < g.partycnt; i++) {
      if (g.charactr[i].align !== Align.NEUTRAL) {
        prtyalgn = g.charactr[i].align;
      }
    }
  };

  const gilgmenu = (): void => {
    con.gotoxy(0, 13);
    con.write("\x0b");
    con.write("YOU MAY ");
    if (g.partycnt < 6) {
      con.write("A)DD A MEMBER");
      con.writeln(g.partycnt === 0 ? "" : ",");
      con.write(" ", 8);
    }
    if (g.partycnt > 0) {
      con.writeln("R)EMOVE A MEMBER,");
      con.write(" ", 8);
      con.writeln("#) SEE A MEMBER,");
    } else {
      con.writeln("\x1d");
      con.writeln("\x1d");
    }
    con.writeln();
    con.writeln("OR PRESS [RETURN] TO LEAVE");
    con.write("\x0b");
  };

  const addparty = async (): Promise<void> => {
    try {
      con.gotoxy(0, 19);
      con.write("WHO WILL JOIN ? >");
      const charname = await g.getline();
      if (charname === "" || charname.length > 15) return;
      let chari = -1;
      for (let i = 0; i < g.scn.rosterSize; i++) {
        const r = g.getChar(i);
        if (r.name === charname && r.status !== Status.LOST) {
          chari = i;
          break;
        }
      }
      if (chari < 0) {
        await g.centstr("** WHO? **");
        throw new ExitAddParty();
      }
      const rec = g.getChar(chari);
      if (rec.inMaze || rec.lostxyl[2] !== 0) {
        await g.centstr("** OUT **");
        throw new ExitAddParty();
      }
      if (prtyalgn !== Align.NEUTRAL && rec.align !== Align.NEUTRAL
          && prtyalgn !== rec.align) {
        await g.centstr("** BAD ALIGNMENT **");
        throw new ExitAddParty();
      }
      g.charactr[g.partycnt] = rec;
      g.chardisk[g.partycnt] = chari;
      g.charactr[g.partycnt].inMaze = true;
      g.putChar(g.charactr[g.partycnt], chari);
      g.partycnt += 1;
      getalign();
      charinfo(g, g.partycnt - 1);
    } catch (e) {
      if (!(e instanceof ExitAddParty)) throw e;
    }
  };

  const remove = async (): Promise<void> => {
    const chari = await g.getcharx(false, "WHO WILL LEAVE");
    if (chari < 0 || chari === g.partycnt) return;
    g.charactr[chari].inMaze = false;
    g.putChar(g.charactr[chari], g.chardisk[chari]);
    for (let x = chari + 1; x < g.partycnt; x++) {
      g.charactr[x - 1] = g.charactr[x];
      g.chardisk[x - 1] = g.chardisk[x];
    }
    g.partycnt -= 1;
    getalign();
    dspparty(g, "TAVERN");
  };

  const exitcasl = (): void => {
    const n = g.inchar.charCodeAt(0) - 49;
    if (n < 0 || n >= g.partycnt) return;
    g.llbase04 = n;
    g.mazelev = -1;
    g.xgoto = XGoto.XINSPECT;
    throw new ExitSegment();
  };

  const gilgamsh = async (): Promise<void> => {
    getalign();
    dsptitle(g, "TAVERN");
    try {
      for (;;) {
        gilgmenu();
        con.gotoxy(41, 0);
        await g.getkey();
        if (g.inchar === CR) throw new ExitGilgamsh();
        if (g.inchar === "A" && g.partycnt < 6) await addparty();
        else if (g.inchar === "R" && g.partycnt > 0) await remove();
        else if ("123456".includes(g.inchar) && g.partycnt > 0) exitcasl();
      }
    } catch (e) {
      if (!(e instanceof ExitGilgamsh)) throw e;
    }
  };

  // -- Adventurer's Inn -----------------------------------------------------

  const advntinn = async (): Promise<void> => {
    let partyx = -1;

    const getwho = async (): Promise<void> => {
      dsptitle(g, "INN");
      con.gotoxy(0, 13);
      con.write("\x0b");
      partyx = await g.getcharx(false, "WHO WILL STAY");
      if (partyx < 0) throw new ExitAdvntInn();
    };

    const innmenu = (): void => {
      const c = g.charactr[partyx];
      con.gotoxy(0, 13);
      con.write("\x0b");
      con.write("   WELCOME ");
      con.write(c.name);
      con.writeln(". WE HAVE:");
      con.writeln();
      con.writeln("[A] THE STABLES (FREE!)");
      con.writeln("[B] COTS. 10 GP/WEEK.");
      con.writeln("[C] ECONOMY ROOMS. 50 GP/WEEK.");
      con.writeln("[D] MERCHANT SUITES. 200 GP/WEEK.");
      con.writeln("[E] ROYAL SUITES. 500 GP/WEEK.");
      con.writeln();
      con.writeln("[G] POOL PARTY GOLD.");     // WC040
      con.writeln();
      con.write("    OR [RETURN] TO LEAVE");
    };

    const takenap = async (hpadd: number, goldamt: number): Promise<void> => {
      const c = g.charactr[partyx];
      con.gotoxy(0, 13);
      con.write("\x0b");
      if (goldamt > 0) {
        while (c.gold >= goldamt && c.hpleft < c.hpmax && !con.keyavail()) {
          // HEALHP
          con.gotoxy(0, 13);
          c.hpleft = Math.min(c.hpleft + hpadd, c.hpmax);
          c.gold = clampLong(c.gold - goldamt);
          c.age += 1;                 // a week passes per heal tick
          con.write(c.name);
          con.writeln(" IS HEALING UP");
          con.writeln();
          con.writeln();
          con.write("         HIT POINTS (");
          con.writeNum(c.hpleft);
          con.write("/");
          con.writeNum(c.hpmax);
          con.write(")");
          con.writeln();
          con.writeln();
          con.write("               GOLD  ");
          con.writeNum(c.gold, 12);
          con.gotoxy(41, 10);
          await g.sleepFn(20);
        }
      } else {
        con.write(c.name);
        con.writeln(" IS NAPPING");
      }
      if (con.keyavail()) {
        con.gotoxy(41, 0);
        await g.getkey();
      }
      con.gotoxy(0, 13);
      con.write("\x0b");
      chnewlev(g, c);
      setspels(c);
      con.gotoxy(0, 23);
      con.write("PRESS [RETURN] TO LEAVE");
      con.gotoxy(41, 0);
      while (await g.getkey() !== CR) { /* wait */ }
      g.inchar = "\0";
    };

    try {
      for (;;) {
        await getwho();
        if (g.charactr[partyx].status === Status.OK) {
          for (;;) {
            innmenu();
            con.gotoxy(41, 0);
            await g.getkey();
            if (g.inchar === "A") await takenap(0, 0);
            else if (g.inchar === "B") await takenap(1, 10);
            else if (g.inchar === "C") await takenap(3, 50);
            else if (g.inchar === "D") await takenap(7, 200);
            else if (g.inchar === "E") await takenap(10, 500);
            else if (g.inchar === "G") g.poolAllGold(partyx);   // WC040
            charinfo(g, partyx);
            if (g.inchar === CR
                || g.charactr[partyx].status !== Status.OK) break;
          }
        }
      }
    } catch (e) {
      if (!(e instanceof ExitAdvntInn)) throw e;
    }
  };

  // -- destinations -----------------------------------------------------------

  const goboltac = (): never => {
    dsptitle(g, "SHOP");
    g.xgoto = XGoto.XBOLTAC;
    g.xgoto2 = XGoto.XBOLTAC;
    throw new ExitSegment();
  };

  const gotemple = (): never => {
    dsptitle(g, "TEMPLE");
    g.xgoto = XGoto.XCANT;
    g.xgoto2 = XGoto.XBOLTAC;
    throw new ExitSegment();
  };

  const extcastl = (): never => {
    dsptitle(g, "EXIT");
    g.xgoto = XGoto.XEDGTOWN;
    throw new ExitSegment();
  };

  const marketMenu = (): void => {   // P010A26
    con.gotoxy(0, 13);
    con.write("\x0b");
    con.write(" ", 13);
    con.writeln("YOU MAY GO TO:");
    con.writeln();
    // WC004: G)ILGAMESH'S
    con.writeln("THE A)DVENTURER'S INN, G)ILGAMESH'S");
    con.writeln("TAVERN, B)OLTAC'S TRADING POST, THE");
    con.writeln("TEMPLE OF C)ANT, OR THE E)DGE OF TOWN.");
  };

  // -- CASTLE mainline ----------------------------------------------------------

  g.acmod2 = 0;
  g.light = 0;
  g.chstalrm = 0;
  g.attk012 = 0;
  g.fizzles = 0;
  con.textmode();
  if (g.xgoto2 !== XGoto.XBOLTAC) dspparty(g, "");
  g.xgoto2 = XGoto.XGILGAMS;
  if (g.xgoto === XGoto.XGILGAMS) await gilgamsh();
  for (;;) {
    dsptitle(g, "MARKET");
    marketMenu();
    for (;;) {
      for (;;) {
        con.gotoxy(41, 0);
        await g.getkey();
        if (["A", "G", "B", "C", "E"].includes(g.inchar)) break;
      }
      if (g.partycnt > 0 || g.inchar === "E" || g.inchar === "G") break;
    }
    if (g.inchar === "G") await gilgamsh();
    else if (g.inchar === "A") await advntinn();
    else if (g.inchar === "C") gotemple();
    else if (g.inchar === "B") goboltac();
    else if (g.inchar === "E") extcastl();
  }
}
