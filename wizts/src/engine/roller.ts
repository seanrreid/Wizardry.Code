/**
 * SEGMENT PROCEDURE ROLLER — the Training Grounds.
 * Translated from wizpy/engine/roller.py (Wiz1C/ROLLER.TEXT).
 * Fixes carried: WC019/WC030 (ninja requirements 15), WC032.
 */

import { CR, ESC } from "../ui/console.ts";
import { ExitSegment, Game } from "./game.ts";
import { random } from "./rng.ts";
import {
  Align, Attrib, CClass, Character, Race, Status, XGoto, newCharacter,
} from "./types.ts";

class ExitMakechar extends Error {}
class ExitCreate extends Error {}
class ExitTraining extends Error {}

// Base attributes per race (SETBASE) — S, I, P, V, A, L
const BASEATTR_BY_RACE: Record<number, number[]> = {
  [Race.HUMAN]: [8, 8, 5, 8, 8, 9],
  [Race.ELF]: [7, 10, 10, 6, 9, 6],
  [Race.DWARF]: [10, 7, 10, 10, 5, 6],
  [Race.GNOME]: [7, 7, 10, 8, 10, 7],
  [Race.HOBBIT]: [5, 7, 7, 6, 10, 15],
};

const ALL_CLASSES = [
  CClass.FIGHTER, CClass.MAGE, CClass.PRIEST, CClass.THIEF,
  CClass.BISHOP, CClass.SAMURAI, CClass.LORD, CClass.NINJA,
];

/** GTCHGLST — which classes the attribute set qualifies for. */
export function gtchglst(six: number[], align: Align): Map<CClass, boolean> {
  const [s, i, p, v, a, l] = six;
  return new Map<CClass, boolean>([
    [CClass.FIGHTER, s >= 11],
    [CClass.MAGE, i >= 11],
    [CClass.PRIEST, p >= 11 && align !== Align.NEUTRAL],
    [CClass.THIEF, a >= 11 && align !== Align.GOOD],
    [CClass.BISHOP, i >= 12 && p >= 12 && align !== Align.NEUTRAL],
    [CClass.SAMURAI, s >= 15 && i >= 11 && p >= 10 && v >= 14
      && a >= 10 && align !== Align.EVIL],
    [CClass.LORD, s >= 15 && i >= 12 && p >= 12 && v >= 15
      && a >= 14 && l >= 15 && align === Align.GOOD],
    // WC030: ninja requirements 15 in all attributes (was 17)
    [CClass.NINJA, s >= 15 && i >= 15 && p >= 15 && v >= 15
      && a >= 15 && l >= 15 && align === Align.EVIL],
  ]);
}

export async function roller(g: Game): Promise<void> {
  const con = g.con;
  const scn = g.scn;

  let charrec: Character = newCharacter();
  let characx = -1;
  let charname = "";
  let baseattr = [0, 0, 0, 0, 0, 0];
  let sixattr2 = [0, 0, 0, 0, 0, 0];
  let chg2lst = new Map<CClass, boolean>(
    ALL_CLASSES.map((c) => [c, false]));

  const setbase = (): void => {
    baseattr = [...BASEATTR_BY_RACE[charrec.race]];
  };

  // ---- MAKECHAR -----------------------------------------------------------

  const initchar = (): void => {
    charrec = newCharacter();
    charrec.name = charname;
    charrec.age = 18 * 52 + (random() % 300);
    charrec.gold = 90 + (random() % 100);
    charrec.status = Status.OK;
    charrec.luckskil = [16, 16, 16, 16, 16];
    charrec.maxlevac = 1;
    charrec.charlev = 1;
    charrec.armorcl = 10;
  };

  const clrFrom15 = (): void => {     // P010B0B
    con.gotoxy(0, 15);
    con.write("\x0b");
  };

  const clrLine15 = (): void => {     // P010B0C
    con.gotoxy(0, 15);
    con.write("\x1d");
  };

  const makemenu = (): void => {
    con.write("\x0c");
    con.write("NAME ", 10);
    con.writeln(charrec.name);
    con.writeln("", 9);
    con.writeln("RACE", 9);
    con.writeln("POINTS", 9);
    con.writeln();
    con.writeln("STRENGTH", 9);
    con.writeln("I.Q.", 9);
    con.writeln("PIETY", 9);
    con.writeln("VITALITY", 9);
    con.writeln("AGILITY", 9);
    con.writeln("LUCK", 9);
    con.writeln();
    con.writeln("ALIGNMENT");
    con.writeln("CLASS", 9);
    con.writeln();
  };

  const chosrace = async (): Promise<void> => {
    clrFrom15();
    con.gotoxy(0, 17);
    for (let racei = Race.HUMAN; racei <= Race.HOBBIT; racei++) {
      con.write(String.fromCharCode(64 + racei));
      con.write(") ");
      con.writeln(scn.raceNames[racei]);
    }
    for (;;) {
      clrLine15();
      con.write("CHOOSE A RACE >");
      await g.getkey();
      if (g.inchar >= "A" && g.inchar <= "E") break;
    }
    con.gotoxy(10, 2);
    charrec.race = (Race.HUMAN + (g.inchar.charCodeAt(0) - 65)) as Race;
    con.write(scn.raceNames[charrec.race]);
    setbase();
  };

  const givepts = async (): Promise<void> => {
    let ptsleft = 0;
    let canchg = false;
    let attribx = 0;

    const ptsmenu = (): void => {
      con.gotoxy(0, 15);
      con.write("\x0b");
      con.writeln("ENTER [+,-] TO ALTER A SCORE,");
      con.writeln("      [RET] TO GO TO NEXT SCORE,");
      con.writeln("      [ESC] TO GO ON WHEN POINTS USED UP");
      ptsleft = 7 + (random() % 4);
      while (ptsleft < 20 && (random() % 11) === 10) ptsleft += 10;
      sixattr2 = [...baseattr];
      for (let ax = 0; ax < 6; ax++) {
        con.gotoxy(10, 5 + ax);
        con.writeNum(sixattr2[ax], 2);
      }
      attribx = 0;
      canchg = false;
    };

    ptsmenu();
    for (;;) {
      con.gotoxy(13, 5 + attribx);
      con.write("<--");
      for (;;) {
        con.gotoxy(10, 3);
        con.writeNum(ptsleft, 2);
        con.gotoxy(41, 0);
        await g.getkey();
        if ((g.inchar === "+" || g.inchar === ";")
            && sixattr2[attribx] < 18 && ptsleft > 0) {
          sixattr2[attribx] += 1;
          ptsleft -= 1;
        } else if ((g.inchar === "-" || g.inchar === "=")
            && sixattr2[attribx] > baseattr[attribx]) {
          sixattr2[attribx] -= 1;
          ptsleft += 1;
        }
        if (["+", "-", ";", "="].includes(g.inchar)) {
          con.gotoxy(10, 5 + attribx);
          con.writeNum(sixattr2[attribx], 2);
          chg2lst = gtchglst(sixattr2, charrec.align);
          canchg = [...chg2lst.values()].some(Boolean);
          for (const classx of ALL_CLASSES) {
            con.gotoxy(20, 5 + classx);
            if (chg2lst.get(classx)) {
              con.write(String.fromCharCode(65 + classx));
              con.write(") ");
              con.write(scn.classNames[classx]);
            } else {
              con.write("\x1d");
            }
          }
        }
        if (g.inchar === ESC || g.inchar === CR) break;
      }
      if (g.inchar === CR) {
        con.gotoxy(13, 5 + attribx);
        con.write("   ");
        attribx = attribx < 5 ? attribx + 1 : 0;
      }
      if (g.inchar === ESC && canchg && ptsleft === 0) break;
    }

    let classx: CClass;
    for (;;) {
      for (;;) {
        clrFrom15();
        con.write("CHOOSE A CLASS >");
        await g.getkey();
        if (g.inchar >= "A" && g.inchar <= "H") break;
      }
      classx = (g.inchar.charCodeAt(0) - 65) as CClass;
      if (chg2lst.get(classx)) break;
    }
    con.gotoxy(10, 13);
    con.write(scn.classNames[classx]);
    charrec.cclass = classx;
    charrec.attrib = [...sixattr2];
  };

  const chosalig = async (): Promise<void> => {
    clrFrom15();
    con.gotoxy(0, 17);
    for (let alignx = Align.GOOD; alignx <= Align.EVIL; alignx++) {
      con.write(String.fromCharCode(64 + alignx));
      con.write(") ");
      con.writeln(scn.alignNames[alignx]);
    }
    for (;;) {
      clrLine15();
      con.write("CHOOSE AN ALIGNMENT >");
      await g.getkey();
      if (g.inchar >= "A" && g.inchar <= "C") break;
    }
    charrec.align = ({ A: Align.GOOD, B: Align.NEUTRAL, C: Align.EVIL } as Record<string, Align>)[g.inchar];
    con.gotoxy(10, 12);
    con.write(scn.alignNames[charrec.align]);
  };

  const keepchyn = async (): Promise<void> => {
    for (;;) {
      clrFrom15();
      con.write("KEEP THIS CHARACTER (Y/N)? >");
      await g.getkey();
      if (g.inchar === "Y" || g.inchar === "N") break;
    }
    if (g.inchar === "N") throw new ExitMakechar();
    if (charrec.cclass === CClass.MAGE || charrec.cclass === CClass.BISHOP) {
      charrec.spellsKnown[3] = true;   // KATINO
      charrec.spellsKnown[1] = true;   // HALITO
      charrec.magesp[0] = 2;           // MAGESP[1] in Pascal (1-based)
    }
    if (charrec.cclass === CClass.PRIEST) {
      charrec.spellsKnown[23] = true;  // DIOS
      charrec.spellsKnown[24] = true;  // BADIOS
      charrec.priestsp[0] = 2;
    }
    let clshpmod = ({
      [CClass.FIGHTER]: 10, [CClass.LORD]: 10,
      [CClass.PRIEST]: 8,
      [CClass.THIEF]: 6, [CClass.BISHOP]: 6, [CClass.NINJA]: 6,
      [CClass.MAGE]: 4,
      [CClass.SAMURAI]: 16,
    } as Record<number, number>)[charrec.cclass];
    const vithpmod = ({ 3: -2, 4: -1, 5: -1, 16: 1, 17: 2, 18: 3 } as Record<number, number>)[charrec.attrib[Attrib.VITALITY]] ?? 0;
    clshpmod += vithpmod;
    for (let i = 0; i < 2; i++) {
      if ((random() % 2) === 1) clshpmod = Math.floor((9 * clshpmod) / 10);
    }
    if (clshpmod < 2) clshpmod = 2;
    charrec.hpmax = clshpmod;
    charrec.hpleft = clshpmod;
  };

  const makechar = async (): Promise<void> => {
    try {
      initchar();
      makemenu();
      await chosrace();
      await chosalig();
      await givepts();
      await keepchyn();
      g.putChar(charrec, characx);
    } catch (e) {
      if (!(e instanceof ExitMakechar)) throw e;
    }
  };

  // ---- CREATE -------------------------------------------------------------

  const create = async (): Promise<void> => {
    try {
      characx = -1;
      for (let i = 0; i < scn.rosterSize; i++) {
        if (characx < 0) {
          charrec = g.getChar(i);
          if (charrec.status === Status.LOST) characx = i;
        }
      }
      if (characx === -1) {
        con.writeln();
        con.writeln();
        con.writeln("THERE IS NO ROOM LEFT - TRY DELETING");
        con.writeln();
        con.writeln("PRESS ANY KEY TO CONTINUE");
        con.gotoxy(41, 0);
        await g.getkey();
        throw new ExitCreate();
      }
      con.writeln();
      con.writeln();
      con.writeln("THAT CHARACTER DOES NOT EXIST. DO YOU");
      con.write("WANT TO CREATE IT (Y/N) ?> ");
      for (;;) {
        con.write("\b");
        await g.getkey();
        if (g.inchar === "Y" || g.inchar === "N") break;
      }
      if (g.inchar === "N") throw new ExitCreate();
      await makechar();
    } catch (e) {
      if (!(e instanceof ExitCreate)) throw e;
    }
  };

  // ---- DSP20NM (roster) -----------------------------------------------------

  const dsp20nm = async (): Promise<void> => {
    con.write("\x0c");
    con.writeln("NAMES IN USE:");
    con.writeln("-".repeat(40));
    let linecnt = 0;
    for (let i = 0; i < scn.rosterSize; i++) {
      charrec = g.getChar(i);
      if (charrec.status !== Status.LOST) {
        linecnt += 1;
        con.gotoxy(0, linecnt + 1);
        con.write(charrec.name);
        con.write(" LEVEL ");
        con.writeNum(charrec.charlev);
        con.write(" ");
        con.write(scn.raceNames[charrec.race]);
        con.write(" ");
        con.write(scn.classNames[charrec.cclass]);
        con.write(" (");
        con.write(scn.statusNames[charrec.status]);
        con.write(")");
        // WC032: LOCATION[3] (the level), not LOCATION[1]
        if (charrec.inMaze || charrec.lostxyl[2] !== 0) con.write(" OUT");
      }
    }
    con.gotoxy(0, 22);
    con.writeln("-".repeat(40));
    con.write("YOU MAY L)EAVE WHEN READY");
    for (;;) {
      con.gotoxy(41, 0);
      await g.getkey();
      if (g.inchar === "L") break;
    }
    g.inchar = "\0";
  };

  // ---- TRAINING -------------------------------------------------------------

  const losechar = (): void => {
    charrec.status = Status.LOST;
    charrec.inMaze = false;
    g.putChar(charrec, characx);
  };

  const inspect = (): never => {
    g.partycnt = 1;
    g.charactr[0] = charrec;
    g.chardisk[0] = characx;
    g.xgoto = XGoto.XINSPCT3;
    throw new ExitSegment();
  };

  const rusureyn = async (delstr: string): Promise<void> => {
    for (;;) {
      con.write("\x0c");
      con.write("ARE YOU SURE YOU WANT TO ");
      con.write(delstr);
      con.write(" (Y/N) ?");
      await g.getkey();
      if (g.inchar === "Y" || g.inchar === "N") return;
    }
  };

  const delchar = async (): Promise<void> => {
    await rusureyn("DELETE");
    if (g.inchar === "N") return;
    losechar();
    throw new ExitTraining();
  };

  const chgclass = async (): Promise<void> => {
    con.gotoxy(0, 2);
    con.writeln("\x0b");
    sixattr2 = [...charrec.attrib];
    chg2lst = gtchglst(sixattr2, charrec.align);
    for (const classx of ALL_CLASSES) {
      if (chg2lst.get(classx) && classx !== charrec.cclass) {
        con.write(String.fromCharCode(65 + classx));
        con.write(") ");
        con.writeln(scn.classNames[classx]);
      }
    }
    con.writeln();
    con.writeln("PRESS [LETTER] TO CHANGE CLASS");
    con.writeln("[RET] TO NOT CHANGE CLASS", 34);
    let classx: CClass;
    for (;;) {
      for (;;) {
        con.gotoxy(41, 0);
        await g.getkey();
        if (g.inchar === CR || (g.inchar >= "A" && g.inchar <= "H")) break;
      }
      if (g.inchar === CR) return;
      classx = (g.inchar.charCodeAt(0) - 65) as CClass;
      if (chg2lst.get(classx) && classx !== charrec.cclass) break;
    }
    setbase();
    charrec.attrib = [...baseattr];
    charrec.cclass = classx;
    charrec.charlev = 1;
    charrec.exp = 0;
    charrec.age = charrec.age + 52 * (random() % 3) + 252;
    if (classx === CClass.MAGE) charrec.spellsKnown[3] = true;   // KATINO
    else if (classx === CClass.PRIEST) charrec.spellsKnown[23] = true; // DIOS
    charrec.magesp = [0, 0, 0, 0, 0, 0, 0];
    charrec.priestsp = [0, 0, 0, 0, 0, 0, 0];
    for (const p of charrec.possessions) {
      if (!p.cursed) p.equipped = false;
    }
    g.putChar(charrec, characx);
  };

  const rerollChar = async (): Promise<void> => {
    charname = charrec.name;
    losechar();
    await makechar();
  };

  const training = async (): Promise<void> => {
    g.partycnt = 0;
    if (g.xgoto === XGoto.XBCK2ROL) {
      g.xgoto = XGoto.XTRAININ;
      charrec = g.charactr[0];
      characx = g.chardisk[0];
    }
    try {
      for (;;) {
        con.write("\x0c");
        con.write(charrec.name);
        con.write(" LEVEL ");
        con.writeNum(charrec.charlev);
        con.write(" ");
        con.write(scn.raceNames[charrec.race]);
        con.write(" ");
        con.write(scn.classNames[charrec.cclass]);
        con.write(" (");
        con.write(scn.statusNames[charrec.status]);
        con.writeln(")");
        con.writeln();
        con.writeln("YOU MAY I)NSPECT THIS CHARACTER,");
        con.writeln("D)ELETE  THIS CHARACTER,", 32);
        con.writeln("R)EROLL  THIS CHARACTER,", 32);
        con.writeln("C)HANGE  CLASS, OR", 26);
        con.writeln("  PRESS [RET] TO LEAVE");
        con.gotoxy(41, 0);
        await g.getkey();
        if (g.inchar === CR) return;
        if (g.inchar === "I") inspect();
        else if (g.inchar === "D") await delchar();
        else if (g.inchar === "C") await chgclass();
        else if (g.inchar === "R") {
          await rusureyn("REROLL");
          if ((g.inchar as string) === "Y") await rerollChar();
        }
      }
    } catch (e) {
      if (!(e instanceof ExitTraining)) throw e;
    }
  };

  // ---- ROLLER mainline --------------------------------------------------------

  if (g.xgoto === XGoto.XBCK2ROL) await training();
  for (;;) {
    con.write("\x0c");
    con.write(" ", 12);
    con.writeln("TRAINING GROUNDS");
    con.writeln();
    con.writeln("YOU MAY ENTER A CHARACTER NAME TO ADD,");
    con.write(" ", 8);
    con.writeln("INSPECT OR EDIT,");
    con.writeln();
    con.write(" ", 8);
    con.writeln('"*ROSTER" TO SEE ROSTER,');
    con.writeln();
    con.writeln("OR PRESS [RET] FOR CASTLE.", 33);
    for (;;) {
      con.gotoxy(13, 9);
      con.write("\x0b");
      con.write("NAME >");
      charname = await g.getline();
      if (charname === "") {
        con.write("\x0c");
        g.xgoto = XGoto.XCASTLE;
        throw new ExitSegment();
      }
      if (charname.length <= 15) break;
    }
    if (charname === "*ROSTER") {
      await dsp20nm();
    } else {
      characx = -1;
      for (let i = 0; i < scn.rosterSize; i++) {
        if (characx < 0) {
          charrec = g.getChar(i);
          if (charrec.status !== Status.LOST && charrec.name === charname) {
            characx = i;
          }
        }
      }
      if (characx < 0) await create();
      else await training();
    }
  }
}
