/**
 * SEGMENT PROCEDURE UTILITIE — equip, reorder, camp spells, maze entry.
 * Translated from wizpy/engine/utilitie.py (Wiz1C/UTILITIE.TEXT +
 * Wiz1B/UTILITIE2/3.TEXT).  Fixes: WC001, WC002, WC007, WC010, WC030,
 * WC043.
 */

import { CR, ESC } from "../ui/console.ts";
import { ExitSegment, Game } from "./game.ts";
import { random } from "./rng.ts";
import {
  Attrib, CClass, Character, MazeLevel, ObjType, Possession, Race, Square,
  Status, Wall, XGoto, clampLong,
} from "./types.ts";

class ExitUtilitie extends ExitSegment {}

// ---- EQUIPCHR and friends (UTILITIE2) ----------------------------------------

function uplckskl(char: Character, lssub: number, lsmodamt: number): void {
  const v = char.luckskil[lssub] - lsmodamt;
  char.luckskil[lssub] = Math.max(v, 1);
}

/** ARMORPOW — apply one equipped item's combat stats. */
function armorpow(g: Game, char: Character, poss: Possession,
                  objid: number, state: { unarmed: boolean }): void {
  const obj = g.scn.objects[objid];
  state.unarmed = false;
  poss.cursed = obj.cursed;
  if (obj.align === 0 || obj.align === char.align) {
    if (obj.xtraswng > char.swingcnt) char.swingcnt = obj.xtraswng;
    char.armorcl -= obj.armormod;
    char.hpcalcmd += obj.wephitmd;
    if (obj.objtype === ObjType.WEAPON) {
      const minad = char.hpdamrc.hpminad;
      char.hpdamrc.level = obj.wephpdam.level;
      char.hpdamrc.hpfac = obj.wephpdam.hpfac;
      char.hpdamrc.hpminad = obj.wephpdam.hpminad + minad;
      char.crithitm = char.crithitm || obj.crithitm;
      char.wepvstyp = obj.wepvstyp.slice(0, 14);
    }
  } else {
    char.hpcalcmd -= 1;
    char.armorcl += 1;
    char.crithitm = false;
    poss.cursed = true;
  }
}

/** NORMPOW — carried-item passives (regen stacks per WC010). */
function normpow(g: Game, char: Character,
                 canuse: Map<ObjType, boolean>): void {
  for (let t = 0; t <= ObjType.MISC; t++) canuse.set(t, false);
  for (const poss of char.possessions) {
    const obj = g.scn.objects[poss.eqindex];
    if (obj.classuse[char.cclass]) canuse.set(obj.objtype, true);
    char.healpts += obj.healpts;   // WC010
    for (let x = 0; x < 14; x++) {
      char.wepvsty2[0][x] = char.wepvsty2[0][x] || obj.wepvsty2[x];
    }
    for (let y = 0; y < 7; y++) {
      char.wepvsty3[0][y] = char.wepvsty3[0][y] || obj.wepvsty3[y];
    }
  }
}

/** CHSPCPOW — offer to invoke items' special powers. */
async function chspcpow(g: Game, char: Character): Promise<void> {
  const con = g.con;
  for (const poss of [...char.possessions]) {
    if (poss.eqindex <= 0) continue;
    const obj = g.scn.objects[poss.eqindex];
    if (obj.special <= 0) continue;
    con.write("\x0c");
    con.writeln("WILL YOU INVOKE THE SPECIAL POWER OF");
    con.write("YOUR ");
    con.write(poss.identified ? obj.name : obj.nameUnknown);
    con.write(" (Y/N) ? >");
    for (;;) {
      await g.getkey();
      if (g.inchar === "Y" || g.inchar === "N") break;
    }
    if (g.inchar === "N") continue;
    if ((random() % 100) < obj.chgchanc) poss.eqindex = obj.changeto;

    const spc1to12 = (attr2mod: number, modamt: number): void => {
      const attrx = attr2mod - 1;    // 1..6 -> 0..5
      const v = char.attrib[attrx] + modamt;
      if (v > 2 && v < 19) char.attrib[attrx] = v;
    };

    const sp = obj.special;
    if (sp < 7) spc1to12(sp, 1);
    else if (sp < 13) spc1to12(sp - 6, -1);
    else if (sp === 13) {
      if (char.age > 1040) char.age -= 52;
    } else if (sp === 14) char.age += 52;
    else if (sp === 15) char.cclass = CClass.SAMURAI;
    else if (sp === 16) char.cclass = CClass.LORD;
    else if (sp === 17) char.cclass = CClass.NINJA;
    else if (sp === 18) char.gold = clampLong(char.gold + 50_000);
    else if (sp === 19) char.exp = clampLong(char.exp + 50_000);
    else if (sp === 20) char.status = Status.LOST;
    else if (sp === 21) {
      char.status = Status.OK;
      char.hpleft = char.hpmax;
      char.lostxyl[0] = 0;
    } else if (sp === 22) char.hpmax += 1;
    else if (sp === 23) {
      for (let x = 0; x < g.partycnt; x++) {   // WC007
        g.charactr[x].hpleft = g.charactr[x].hpmax;
      }
    }
  }
}

/** EQUIPCHR — full recompute of a character's combat stats + equip. */
export async function equipchr(g: Game, chari: number,
                               equipall: boolean): Promise<void> {
  const con = g.con;
  const char = g.charactr[chari];
  const canuse = new Map<ObjType, boolean>();
  const state = { unarmed: true };

  let tempx = (20 - Math.floor(char.charlev / 5))
    - Math.floor(char.attrib[Attrib.LUCK] / 6);
  tempx = Math.max(tempx, 1);
  char.luckskil = [tempx, tempx, tempx, tempx, tempx];

  const cls = char.cclass;
  if (cls === CClass.FIGHTER) uplckskl(char, 0, 3);
  else if (cls === CClass.MAGE) uplckskl(char, 4, 3);
  else if (cls === CClass.PRIEST) uplckskl(char, 1, 3);
  else if (cls === CClass.THIEF) uplckskl(char, 3, 3);
  else if (cls === CClass.BISHOP) {
    uplckskl(char, 2, 2);
    uplckskl(char, 4, 2);
    uplckskl(char, 1, 2);
  } else if (cls === CClass.SAMURAI) {
    uplckskl(char, 0, 2);
    uplckskl(char, 4, 2);
  } else if (cls === CClass.LORD) {
    uplckskl(char, 0, 2);
    uplckskl(char, 1, 2);
  } else if (cls === CClass.NINJA) {
    uplckskl(char, 0, 3);
    uplckskl(char, 1, 2);
    uplckskl(char, 2, 4);
    uplckskl(char, 3, 3);
    uplckskl(char, 4, 2);
  }

  const race = char.race;
  if (race === Race.HUMAN) uplckskl(char, 0, 1);
  else if (race === Race.ELF) uplckskl(char, 2, 2);
  else if (race === Race.DWARF) uplckskl(char, 3, 4);
  else if (race === Race.GNOME) uplckskl(char, 1, 2);
  else if (race === Race.HOBBIT) uplckskl(char, 4, 3);

  if (!equipall) {
    for (const p of char.possessions) p.equipped = false;
  }

  if ([CClass.PRIEST, CClass.FIGHTER, CClass.SAMURAI, CClass.LORD,
    CClass.NINJA].includes(cls)) {
    char.hpcalcmd = 2 + Math.floor(char.charlev / 3);
  } else {
    char.hpcalcmd = Math.floor(char.charlev / 5);
  }

  char.hpdamrc.level = 2;
  char.hpdamrc.hpfac = 2;
  char.hpdamrc.hpminad = 0;

  if (char.attrib[Attrib.STRENGTH] > 15) {
    char.hpcalcmd += char.attrib[Attrib.STRENGTH] - 15;
    char.hpdamrc.hpminad = char.attrib[Attrib.STRENGTH] - 15;
  } else if (char.attrib[Attrib.STRENGTH] < 6) {
    char.hpcalcmd += char.attrib[Attrib.STRENGTH] - 6;
  }

  char.healpts = 0;
  char.crithitm = cls === CClass.NINJA;
  char.swingcnt = 1;
  if (cls === CClass.NINJA) char.hpdamrc.hpfac = 8;   // WC030
  char.armorcl = 10;
  if ([CClass.FIGHTER, CClass.SAMURAI, CClass.LORD, CClass.NINJA]
    .includes(cls)) {
    char.swingcnt += Math.floor(char.charlev / 5)
      + (cls === CClass.NINJA ? 1 : 0);
  }
  if (char.swingcnt > 10) char.swingcnt = 10;

  // INITSTUF
  char.wepvsty2 = [new Array(14).fill(false), new Array(14).fill(false)];
  char.wepvsty3 = [new Array(7).fill(false), new Array(7).fill(false)];
  char.wepvstyp = new Array(14).fill(false);

  normpow(g, char, canuse);
  state.unarmed = true;

  const doequip = async (obji: ObjType): Promise<void> => {
    if (!canuse.get(obji)) return;
    con.write("\x0c");
    con.write("SELECT ");
    con.write(({
      [ObjType.WEAPON]: "WEAPON", [ObjType.ARMOR]: "ARMOR",
      [ObjType.SHIELD]: "SHIELD", [ObjType.HELMET]: "HELMET",
      [ObjType.GAUNTLET]: "GAUNTLETS", [ObjType.MISC]: "MISC. ITEM",
    } as Record<number, string>)[obji] ?? "ITEM");
    con.write(" FOR ");
    con.writeln(char.name);
    con.writeln();
    con.writeln();
    const objlist: number[] = [];    // possession indexes of this type
    char.possessions.forEach((poss, possi) => {
      if (poss.eqindex > 0) {
        const obj = g.scn.objects[poss.eqindex];
        if (obj.objtype === obji && obj.classuse[char.cclass]) {
          objlist.push(possi);
          con.write(" ", 10);
          con.write(String(objlist.length));
          con.write(")");
          if (poss.cursed) con.write("-");
          else if (poss.identified) con.write(" ");
          else con.write("?");
          con.writeln(poss.identified ? obj.name : obj.nameUnknown);
        }
      }
    });

    let cursedSlot = 0;
    objlist.forEach((possi, i) => {
      if (char.possessions[possi].cursed) cursedSlot = i + 1;
    });
    if (cursedSlot === 0) {
      // EQUIPONE
      for (;;) {
        con.gotoxy(0, 15);
        con.write("\x0b");
        con.write("WHICH ONE ([RET] FOR NONE) ? >");
        await g.getkey();
        if (g.inchar === CR) break;
        const n = g.inchar.charCodeAt(0) - 48;
        if (n > 0 && n <= objlist.length) {
          const possi = objlist[n - 1];
          char.possessions[possi].equipped = true;
          armorpow(g, char, char.possessions[possi],
            char.possessions[possi].eqindex, state);
          break;
        }
      }
    }
    // re-check for a cursed item (an equip above may have cursed one)
    cursedSlot = 0;
    objlist.forEach((possi, i) => {
      if (char.possessions[possi].cursed) cursedSlot = i + 1;
    });
    if (cursedSlot > 0) {
      con.gotoxy(7, 23);
      con.write("** CURSED **");
      const possi = objlist[cursedSlot - 1];
      char.possessions[possi].equipped = true;
      armorpow(g, char, char.possessions[possi],
        char.possessions[possi].eqindex, state);
    }
  };

  if (!equipall) {
    for (const obji of [ObjType.WEAPON, ObjType.ARMOR, ObjType.SHIELD,
      ObjType.HELMET, ObjType.GAUNTLET, ObjType.MISC]) {
      await doequip(obji);
    }
    await chspcpow(g, char);
  } else {
    // ARM4CHAR — re-apply already-equipped items
    for (const poss of char.possessions) {
      if (poss.equipped) armorpow(g, char, poss, poss.eqindex, state);
    }
  }

  if (char.cclass === CClass.NINJA && state.unarmed) {
    char.armorcl -= char.charlev;    // WC030 (1 AC per level unarmed)
  }
}

async function equip6(g: Game): Promise<never> {
  for (let partyx = 0; partyx < g.partycnt; partyx++) {
    await equipchr(g, partyx, true);
  }
  if (g.xgoto === XGoto.XEQUIP6) {
    g.xgoto = XGoto.XINSPCT2;
  } else {
    g.xgoto = XGoto.XRUNNER;
    g.con.graphics();
  }
  throw new ExitUtilitie();
}

async function equip1(g: Game, charx: number): Promise<void> {
  await equipchr(g, charx, false);
  g.xgoto = XGoto.XBCK2CMP;
  g.llbase04 = charx;
}

async function reorder(g: Game): Promise<never> {
  const con = g.con;
  g.xgoto = XGoto.XINSPCT2;
  if (g.partycnt < 2) throw new ExitUtilitie();
  con.gotoxy(0, 11);
  con.write("\x0b");
  con.write("REORDERING", 25);
  const order = [99, 99, 99, 99, 99, 99];
  for (let partyx = 0; partyx < g.partycnt; partyx++) {
    con.gotoxy(0, 13 + partyx);
    con.write(String(partyx + 1));
    con.write(")");
  }
  let partynum = 0;
  for (let partyx = 0; partyx < g.partycnt - 1; partyx++) {
    for (;;) {
      con.gotoxy(1, 13 + partyx);
      con.write("   ");
      con.gotoxy(1, 13 + partyx);
      con.write(">>");
      await g.getkey();
      partynum = g.inchar.charCodeAt(0) - 49;
      if (partynum >= 0 && partynum < g.partycnt
          && order[partynum] === 99) {
        order[partynum] = partyx;
        break;
      }
    }
    con.gotoxy(1, 13 + partyx);
    con.write(") ");
    con.write(g.charactr[partynum].name);
  }
  // bubble into place
  for (let partyx = 0; partyx < g.partycnt - 1; partyx++) {
    for (let pn = partyx + 1; pn < g.partycnt; pn++) {
      if (order[pn] < order[partyx]) {
        [g.charactr[partyx], g.charactr[pn]] =
          [g.charactr[pn], g.charactr[partyx]];
        [g.chardisk[partyx], g.chardisk[pn]] =
          [g.chardisk[pn], g.chardisk[partyx]];
        [order[partyx], order[pn]] = [order[pn], order[partyx]];
      }
    }
  }
  con.gotoxy(1, 13 + g.partycnt - 1);
  con.write(") ");
  con.write(g.charactr[g.partycnt - 1].name);
  throw new ExitUtilitie();
}

// ---- camp spell utilities (UTILITIE.TEXT) --------------------------------------

/** RDSPELLS — read spell books. */
async function rdspells(g: Game): Promise<never> {
  const con = g.con;
  const charx = g.llbase04;
  const c = g.charactr[charx];

  const listspls = async (book: string, title: string): Promise<void> => {
    con.write("\x0c");
    con.write(title);
    let splistx = 0;
    for (let sid = 1; sid <= 50; sid++) {
      if (g.scn.spellBook[sid] !== book) continue;
      const name = g.scn.spellName[sid];
      con.gotoxy(10 * Math.floor(splistx / 20), 2 + (splistx % 20));
      if (c.spellsKnown[sid]) {
        con.write(name);
        splistx += 1;
      }
    }
    con.gotoxy(0, 23);
    con.write("L)EAVE WHEN READY");
    for (;;) {
      con.gotoxy(41, 0);
      await g.getkey();
      if (g.inchar === "L") break;
    }
    g.inchar = "\0";
  };

  for (;;) {
    con.write("\x0c");
    con.write("MAGE   SPELLS LEFT = ");
    con.write(c.magesp.join("/"));
    con.writeln();
    con.write("PRIEST SPELLS LEFT = ");
    con.write(c.priestsp.join("/"));
    con.writeln();
    con.writeln();
    con.writeln("YOU MAY SEE M)AGE OR P)RIEST SPELL BOOKS");
    con.writeln("OR L)EAVE.", 22);
    con.gotoxy(41, 15);
    await g.getkey();
    if (g.inchar === "M") await listspls("mage", "KNOWN MAGE SPELLS");
    else if (g.inchar === "P") {
      await listspls("priest", "KNOWN PRIEST SPELLS");
    }
    if (g.inchar === "L") break;
  }
  g.inchar = "\0";
  g.xgoto = XGoto.XBK2CMP2;
  g.llbase04 = charx;
  throw new ExitUtilitie();
}

/** IDITEM — bishop item identification. */
async function iditem(g: Game): Promise<never> {
  const con = g.con;
  const charx = g.llbase04;
  const c = g.charactr[charx];
  g.xgoto = XGoto.XBK2CMP2;

  const exitId = (): never => {
    g.llbase04 = charx;
    throw new ExitUtilitie();
  };

  let itemx: number;
  for (;;) {
    con.gotoxy(0, 18);
    con.write("\x0b");
    con.write("IDENTIFY WHAT ITEM (0=EXIT) ? >");
    await g.getkey();
    itemx = g.inchar.charCodeAt(0) - 48;
    if (itemx === 0) exitId();
    // WC001: AND (not OR) so only keys 1..POSSCNT work
    if (itemx > 0 && itemx <= c.possessions.length) break;
  }
  const poss = c.possessions[itemx - 1];
  if (poss.identified) exitId();
  poss.identified = (random() % 100) < 10 + 5 * c.charlev;
  if (poss.identified) await g.centstr("SUCCESS!");
  else await g.centstr("FAILURE");
  if ((random() % 100) < 35 - 3 * c.charlev) {
    const obj = g.scn.objects[poss.eqindex];
    poss.cursed = obj.cursed;
    g.xgoto = XGoto.XEQPDSP;
  }
  exitId();
  throw new ExitUtilitie();   // unreachable
}

/** KANDIFND — the KANDI spell: locate a body. */
async function kandifnd(g: Game): Promise<never> {
  const con = g.con;
  const charx = g.llbase04;

  const exitkand = async (): Promise<never> => {
    con.writeln();
    con.writeln("L)EAVE WHEN READY");
    con.gotoxy(41, 0);
    for (;;) {
      await g.getkey();
      if (g.inchar === "L") break;
    }
    g.inchar = "A";
    g.llbase04 = charx;
    g.xgoto = XGoto.XBK2CMP2;
    throw new ExitUtilitie();
  };

  con.write("\x0c");
  con.writeln("LOCATE BODIES");
  con.writeln();
  con.write("FIND WHO ? >");
  const locstring = await g.getline();
  con.write("\x0c");
  con.write("THE SOUL OF ");
  con.write(locstring);
  con.writeln(" IS..");
  con.writeln();
  for (let i = 0; i < g.scn.rosterSize; i++) {
    const lost = g.getChar(i);
    if (lost.name === locstring) {
      // KANDILOC (WC043)
      if (lost.status === Status.LOST) continue;
      if (lost.status >= Status.DEAD && lost.lostxyl[2] === 0) {
        con.writeln("IN THE MORGUE");   // WC002
        await exitkand();
      }
      if (lost.lostxyl[2] === 0) {
        con.writeln("STILL WITH US!");
      } else if (lost.lostxyl[2] > 0) {
        con.write("AT EAST ");
        con.writeNum(lost.lostxyl[0]);
        con.write(", NORTH ");
        con.writeNum(lost.lostxyl[1]);
        con.write(" OF LEVEL ");
        con.writeNum(lost.lostxyl[2]);
        con.writeln();
      }
      await exitkand();
    }
  }
  con.writeln("LOST FOREVER!");
  await exitkand();
  throw new ExitUtilitie();   // unreachable
}

/** DUMAPIC — party location. */
async function dumapic(g: Game): Promise<never> {
  const con = g.con;
  g.xgoto = XGoto.XBK2CMP2;
  if (g.mazelev === 10) {
    con.write("\x0c");
    con.writeln("ENCHANTMENTS PREVENT SPELL FROM WORKING");
    throw new ExitUtilitie();
  }
  const charx = g.llbase04;
  con.write("\x0c");
  con.writeln("PARTY LOCATION:");
  con.writeln();
  con.write("THE PARTY IS FACING ");
  con.writeln(["NORTH.", "EAST.", "SOUTH.", "WEST."][g.directio]);
  con.writeln();
  con.write("YOU ARE ");
  con.writeNum(g.mazex);
  con.writeln(" SQUARES EAST AND");
  con.writeNum(g.mazey);
  con.writeln(" SQUARES NORTH OF THE STAIRS");
  con.write("TO THE CASTLE, AND ");
  con.writeNum(g.mazelev);
  con.writeln(" LEVELS");
  con.writeln("BELOW IT.");
  con.writeln();
  con.writeln("L)EAVE WHEN READY");
  for (;;) {
    con.gotoxy(41, 0);
    await g.getkey();
    if (g.inchar === "L") break;
  }
  g.inchar = "A";
  g.llbase04 = charx;
  throw new ExitUtilitie();
}

/** MALOR — party teleport (camp version, exact displacement). */
async function malor(g: Game): Promise<never> {
  const con = g.con;
  const charx = g.llbase04;
  con.write("\x0c");
  con.writeln("PARTY TELEPORT:");
  con.writeln();
  con.writeln("ENTER NSEWU OR D TO  SET DISPLACEMENT,");
  con.writeln("THEN [RETURN] TO TELEPORT, OR [ESC] TO");
  con.writeln("CHICKEN OUT!");
  con.writeln();
  con.writeln("# SQUARES EAST  =");
  con.writeln("# SQUARES NORTH =");
  con.writeln("# SQUARES DOWN  =");
  let deltaew = 0;
  let deltans = 0;
  let deltaud = 0;

  const teleport = (): never => {
    con.write("\x0c");
    g.xgoto = XGoto.XNEWMAZE;
    if (g.mazelev + deltaud === g.scn.mazes.length) {
      con.writeln("YOU BOUNCED BACK TO WHERE YOU WERE!");
      throw new ExitUtilitie();
    }
    g.mazex += deltaew;
    g.mazey += deltans;
    g.mazelev += deltaud;
    if ((g.mazex < 0 || g.mazex > 19 || g.mazey < 0 || g.mazey > 19
        || g.mazelev > g.scn.mazes.length) && g.mazelev > 0) {
      // ROCK
      con.writeln("YOU LANDED IN SOLID ROCK OUTSIDE THE");
      con.writeln("DUNGEON - YOU ARE LOST FOREVER!");
      for (let x = 0; x < g.partycnt; x++) {
        g.charactr[x].inMaze = false;
        g.charactr[x].status = Status.LOST;
      }
      g.xgoto = XGoto.XCEMETRY;
      throw new ExitUtilitie();
    }
    if (g.mazelev < 0) {
      // VOLCANO
      con.writeln("YOU MATERIALIZED IN MID-AIR AND FELL");
      con.writeln("TO A PAINFUL DEATH!");
      for (let x = 0; x < g.partycnt; x++) {
        if (g.charactr[x].status < Status.DEAD) {
          g.charactr[x].status = Status.DEAD;
        }
      }
      g.mazelev = 0;
      g.xgoto = XGoto.XCHK4WIN;
      throw new ExitUtilitie();
    }
    if (g.mazelev === 0) {
      if (g.mazex === 0 && g.mazey === 0) {
        g.xgoto = XGoto.XCHK4WIN;       // TOSHOPS
        throw new ExitUtilitie();
      }
      // MOAT
      con.writeln("YOU APPEARED IN THE CASTLE MOAT AND");
      con.writeln("PROBABLY DROWNED!");
      for (let x = 0; x < g.partycnt; x++) {
        if (g.charactr[x].status < Status.DEAD) {
          if ((random() % 25) > g.charactr[x].attrib[Attrib.AGILITY]) {
            g.charactr[x].status = Status.DEAD;
          }
        }
      }
      g.mazelev = 0;
      g.xgoto = XGoto.XCHK4WIN;
      throw new ExitUtilitie();
    }
    throw new ExitUtilitie();
  };

  for (;;) {
    con.gotoxy(18, 6);
    con.writeNum(deltaew, 4);
    con.gotoxy(18, 7);
    con.writeNum(deltans, 4);
    con.gotoxy(18, 8);
    con.writeNum(deltaud, 4);
    con.gotoxy(41, 0);
    await g.getkey();
    if (g.inchar === CR) teleport();
    else if (g.inchar === "N") deltans += 1;
    else if (g.inchar === "S") deltans -= 1;
    else if (g.inchar === "E") deltaew += 1;
    else if (g.inchar === "W") deltaew -= 1;
    else if (g.inchar === "D") deltaud += 1;
    else if (g.inchar === "U") deltaud -= 1;
    if (g.inchar === ESC) break;
  }
  g.xgoto = XGoto.XBK2CMP2;
  g.llbase04 = charx;
  throw new ExitUtilitie();
}

// ---- NEWMAZE (UTILITIE.TEXT) ------------------------------------------------------

/** FIGHTS — seed the level's encounter zones into FIGHTMAP. */
export function fights(g: Game, mazemap: MazeLevel): void {
  g.fightmap = Array.from({ length: 20 }, () =>
    new Array<boolean>(20).fill(false));

  const fillroom = (x0: number, y0: number): void => {
    const stack: [number, number][] = [[x0, y0]];
    while (stack.length) {
      let [x, y] = stack.pop()!;
      x = (x + 20) % 20;
      y = (y + 20) % 20;
      if (mazemap.fights[x][y] === 0 || g.fightmap[x][y]) continue;
      g.fightmap[x][y] = true;
      if (mazemap.n[x][y] === Wall.OPEN) stack.push([x, y + 1]);
      if (mazemap.e[x][y] === Wall.OPEN) stack.push([x + 1, y]);
      if (mazemap.s[x][y] === Wall.OPEN) stack.push([x, y - 1]);
      if (mazemap.w[x][y] === Wall.OPEN) stack.push([x - 1, y]);
    }
  };

  const findspot = (): [number, number] | null => {
    const x1 = random() % 20;
    const y1 = random() % 20;
    let fx = x1;
    let fy = y1;
    for (;;) {
      if (mazemap.fights[fx][fy] === 1 && !g.fightmap[fx][fy]) {
        return [fx, fy];
      }
      fx += 1;
      if (fx > 19) {
        fx = 0;
        fy += 1;
        if (fy > 19) fy = 0;
      }
      if (fx === x1 && fy === y1) return null;
    }
  };

  for (let i = 0; i < 9; i++) {
    const spot = findspot();
    if (!spot) break;
    fillroom(...spot);
  }
  for (let x = 0; x < 20; x++) {
    for (let y = 0; y < 20; y++) {
      if (mazemap.sqretype[mazemap.sqrextra[x][y]] === Square.ENCOUNTE) {
        fillroom(x, y);
      }
    }
  }
}

function newmaze(g: Game): never {
  if (g.mazelev === 0) {
    g.con.write("\x0c");
    g.xgoto = XGoto.XCHK4WIN;
    throw new ExitUtilitie();
  }
  if (g.mazelev < 0) {
    g.mazelev = 1;
    g.xgoto = XGoto.XEQUIP6;
  } else {
    g.xgoto = XGoto.XRUNNER;
  }
  const mazemap = g.scn.mazes[g.mazelev - 1];
  fights(g, mazemap);
  throw new ExitUtilitie();
}

// ---- segment dispatcher (UTILITIE3) --------------------------------------------------

export async function utilitie(g: Game): Promise<void> {
  if (g.xgoto !== XGoto.XNEWMAZE) g.con.textmode();
  try {
    if (g.xgoto === XGoto.XCAMPSTF) {
      const gx = g.base12Gotox;
      if (gx === XGoto.XDONE) await rdspells(g);
      else if (gx === XGoto.XTRAININ) await iditem(g);
      else if (gx === XGoto.XCASTLE) await kandifnd(g);
      else if (gx === XGoto.XGILGAMS) await dumapic(g);
      else if (gx === XGoto.XINSPECT) await malor(g);
    } else if (g.xgoto === XGoto.XNEWMAZE) {
      newmaze(g);
    } else if (g.xgoto === XGoto.XEQUIP6 || g.xgoto === XGoto.XCMP2EQ6) {
      await equip6(g);
    } else if (g.xgoto === XGoto.XREORDER) {
      await reorder(g);
    } else if (g.xgoto === XGoto.XEQPDSP) {
      if (g.llbase04 >= 0) {
        await equip1(g, g.llbase04);
      } else {
        for (let chari = 0; chari < g.partycnt; chari++) {
          await equip1(g, chari);
        }
        g.xgoto = XGoto.XINSPCT2;
      }
    }
  } catch (e) {
    if (!(e instanceof ExitUtilitie)) throw e;
  }
}
