/**
 * SEGMENT PROCEDURE CAMP — camp/inspect, camp spellcasting, trade, disband.
 * Translated from wizpy/engine/camp.py (Wiz1C/CAMP.TEXT + CAMP2.TEXT).
 * Fixes carried: WC017, WC026, WC029, WC038, WC040.  CALFO is disabled in
 * camp (hash 0); KANDI uses the corrected hash (1185).
 */

import { CR } from "../ui/console.ts";
import { ExitSegment, Game } from "./game.ts";
import { random } from "./rng.ts";
import {
  Attrib, CClass, ObjType, Status, XGoto, clampLong,
} from "./types.ts";

/** The CASTSPEL hash: length + sum((ord(ch)-64)^2 * position). */
export function spellHash(name: string): number {
  let h = name.length;
  const up = name.toUpperCase();
  for (let i = 0; i < up.length; i++) {
    const v = up.charCodeAt(i) - 64;
    h += v * v * (i + 1);
  }
  return h;
}

const H_DIOS = spellHash("DIOS");
const H_MILWA = spellHash("MILWA");
const H_DUMAPIC = spellHash("DUMAPIC");
const H_KANDI = spellHash("KANDI");          // 1185 — v3.2 corrected value
const H_LOMILWA = spellHash("LOMILWA");
const H_LATUMOFIS = spellHash("LATUMOFIS");
const H_DIALKO = spellHash("DIALKO");
const H_DIAL = spellHash("DIAL");
const H_MAPORFIC = spellHash("MAPORFIC");
const H_DIALMA = spellHash("DIALMA");
const H_DI = spellHash("DI");
const H_MADI = spellHash("MADI");
const H_KADORTO = spellHash("KADORTO");
const H_MALOR = spellHash("MALOR");

class ExitCamp extends ExitSegment {}
class ExitCastspel extends Error {}
class ExitUseItem extends Error {}
class ExitDropItem extends Error {}
class ExitDoTrade extends Error {}
class ExitCampDo extends Error {}
class ExitDisband extends Error {}

export async function camp(g: Game): Promise<void> {
  const con = g.con;
  con.textmode();

  let dispstat = true;
  let campchar = 0;

  const aastraa = (s: string): Promise<void> => g.centstr(`** ${s} **`);

  // ---- INSPECT ------------------------------------------------------------

  const dspspels = (): void => {
    const c = g.charactr[campchar];
    // WC038 — live gold/HP/status
    con.gotoxy(24, 2);
    con.writeNum(c.gold);
    con.gotoxy(24, 6);
    con.writeNum(c.hpleft, 3);
    con.gotoxy(24, 7);
    con.write(g.scn.statusNames[c.status]);
    con.write(c.lostxyl[0] > 0 ? " & POISONED" : "           ");
    con.gotoxy(0, 9);
    con.write(" ", 7);
    con.write(" MAGE ");
    con.write(c.magesp.join("/"));
    con.writeln();
    con.write(" ", 6);
    con.write("PRIEST ");
    con.write(c.priestsp.join("/"));
  };

  const dspitems = (): void => {
    const c = g.charactr[campchar];
    con.gotoxy(0, 12);
    con.write("*=EQUIP, -=CURSED, ?=UNKNOWN, #=UNUSABLE");
    for (let itemy = 14; itemy < 18; itemy++) {
      con.gotoxy(0, itemy);
      con.write("\x1d");
    }
    if (!c.possessions.length) return;
    c.possessions.forEach((poss, i) => {
      const itemx = i + 1;
      con.gotoxy(20 - 20 * (itemx % 2), 14 + Math.floor((itemx - 1) / 2));
      const obj = g.scn.objects[poss.eqindex];
      con.write(String(itemx));
      con.write(")");
      if (poss.equipped) con.write(obj.cursed ? "-" : "*");
      else if (poss.identified) {
        con.write(obj.classuse[c.cclass] ? " " : "#");
      } else con.write("?");
      con.write(poss.identified ? obj.name : obj.nameUnknown);
    });
  };

  const dspstats = (): void => {
    const c = g.charactr[campchar];
    con.write("\x0c");
    con.write(c.name);
    con.write(" ");
    if (c.lostxyl[3] > 0) {
      // CHEVRONS
      con.write('"');
      for (let indx = 0; indx < 16; indx++) {
        if ((c.lostxyl[3] >> indx) & 1) {
          con.write(">!$#&*<?BCPKODG@"[indx]);
        }
      }
      con.write('" ');
    }
    con.write(g.scn.raceNames[c.race]);
    con.write(" ");
    con.write(g.scn.alignNames[c.align].slice(0, 1));
    con.write("-");
    con.write(g.scn.classNames[c.cclass]);
    con.writeln();
    con.writeln();
    con.write("STRENGTH", 12);
    con.writeNum(c.attrib[Attrib.STRENGTH], 3);
    con.write("GOLD ", 9);
    con.writeNum(c.gold);
    con.writeln();
    con.write("I.Q.", 12);
    con.writeNum(c.attrib[Attrib.IQ], 3);
    con.write("EXP ", 9);
    con.writeNum(c.exp);
    con.writeln();
    con.write("PIETY", 12);
    con.writeNum(c.attrib[Attrib.PIETY], 3);
    con.writeln();
    con.write("VITALITY", 12);
    con.writeNum(c.attrib[Attrib.VITALITY], 3);
    con.write("LEVEL ", 9);
    con.writeNum(c.charlev, 3);
    con.write("AGE ", 9);
    con.writeNum(Math.floor(c.age / 52), 3);
    con.writeln();
    con.write("AGILITY", 12);
    con.writeNum(c.attrib[Attrib.AGILITY], 3);
    con.write("HITS ", 9);
    con.writeNum(c.hpleft, 3);
    con.write("/");
    con.writeNum(c.hpmax, 3);
    con.write("AC", 4);
    con.writeNum(c.armorcl - g.acmod2, 4);
    con.writeln();
    con.write("LUCK", 12);
    con.writeNum(c.attrib[Attrib.LUCK], 3);
    con.write("STATUS ", 9);
    con.write(g.scn.statusNames[c.status]);
    if (c.lostxyl[0] > 0) con.write(" & POISONED");
    con.writeln();
    dspspels();
    dspitems();
  };

  // ---- CASTSPEL -------------------------------------------------------------

  const castspel = async (spelhash: number): Promise<void> => {
    dispstat = false;
    const useItem = spelhash > 0;
    let healme = -1;
    const c = g.charactr[campchar];

    const exitcast = async (s: string): Promise<never> => {
      await aastraa(s);
      dspspels();
      throw new ExitCastspel();
    };

    const healwho = async (): Promise<void> => {
      healme = await g.getcharx(true, "CAST ON WHO");
      if (healme === -1) await exitcast("NOT IN THE PARTY");
    };

    const chkspcnt = async (priestgr: number,
                            spellidx: number): Promise<void> => {
      if (useItem) return;
      if (c.priestsp[priestgr - 1] <= 0 || !c.spellsKnown[spellidx]) {
        await exitcast("YOU CANNOT CAST IT");   // WC029
      }
    };

    const decpriest = async (priestgr: number): Promise<void> => {
      if (!useItem) c.priestsp[priestgr - 1] -= 1;
      if (g.fizzles > 0) await exitcast("SPELL HAS NO EFFECT");
    };

    const doheal = async (hptries: number, maxhptry: number,
                          priestgr: number, spellidx: number): Promise<never> => {
      await chkspcnt(priestgr, spellidx);
      await healwho();
      await decpriest(priestgr);
      const target = g.charactr[healme];
      let hphealed = 0;
      if (hptries === -1) {           // MADI
        hphealed = target.hpmax;
        target.lostxyl[0] = 0;
        if (target.status < Status.DEAD) target.status = Status.OK;
      } else {
        for (let i = 0; i < hptries; i++) {
          hphealed += (random() % maxhptry) + 1;
        }
      }
      target.hpleft = Math.min(target.hpleft + hphealed, target.hpmax);
      con.gotoxy(0, 23);
      con.write("CURED ");
      con.writeNum(hphealed);
      con.write(" HP - NOW ");
      con.writeNum(target.hpleft);
      con.write("/");
      con.writeNum(target.hpmax);
      con.gotoxy(41, 0);
      await g.pause2();
      dspspels();
      throw new ExitCastspel();
    };

    const dodikado = async (dikadoxx: number): Promise<never> => {
      await chkspcnt(dikadoxx, dikadoxx === 5 ? 43 : 50);
      await healwho();
      await decpriest(dikadoxx);
      const target = g.charactr[healme];

      const dikadort = async (): Promise<never> => {
        if ((random() % 100) <= 4 * target.attrib[Attrib.VITALITY]) {
          target.status = Status.OK;
          target.hpleft = dikadoxx === 5 ? 1 : target.hpmax;
          if (target.attrib[Attrib.VITALITY] === 3) {
            target.status = Status.LOST;
          } else {
            target.attrib[Attrib.VITALITY] -= 1;
          }
        }
        if (target.status === Status.OK) await exitcast("EXCELSIOR");
        target.status = (target.status + 1) as Status;
        await exitcast("OOPPS!");
        throw new ExitCastspel();     // unreachable
      };

      if (dikadoxx === 5) {           // DI
        if (target.status === Status.DEAD) await dikadort();
        else if (target.status === Status.ASHES) {
          await exitcast('"KADORTO" NEEDED');
        }
      } else {                        // KADORTO
        if (target.status === Status.DEAD
            || target.status === Status.ASHES) await dikadort();
        else if (target.status === Status.LOST) await exitcast("LOST");
      }
      await exitcast("NOT DEAD");
      throw new ExitCastspel();       // unreachable
    };

    const dodumapi = async (): Promise<never> => {
      if (!useItem) {
        if (c.magesp[0] === 0 || !c.spellsKnown[4]) {
          await exitcast("YOU CANNOT CAST IT");   // WC029
        }
      }
      if (g.fizzles > 0) await exitcast("SPELL FAILS");
      if (!useItem) c.magesp[0] -= 1;
      g.llbase04 = campchar;
      g.base12Gotox = XGoto.XGILGAMS;
      g.xgoto = XGoto.XCAMPSTF;
      throw new ExitCamp();
    };

    const domalor = async (): Promise<never> => {
      if (!useItem) {
        if (c.magesp[6] === 0 || !c.spellsKnown[19]) {
          await exitcast("YOU CANNOT CAST IT");   // WC029
        }
      }
      if (g.fizzles > 0) await exitcast("SPELL FAILS");
      if (!useItem) c.magesp[6] -= 1;
      g.llbase04 = campchar;
      g.base12Gotox = XGoto.XINSPECT;
      g.xgoto = XGoto.XCAMPSTF;
      throw new ExitCamp();
    };

    const dokandi = async (): Promise<never> => {
      await chkspcnt(5, 42);
      await decpriest(5);
      dispstat = true;
      g.llbase04 = campchar;
      g.base12Gotox = XGoto.XCASTLE;
      g.xgoto = XGoto.XCAMPSTF;
      throw new ExitCamp();
    };

    try {
      if (spelhash === -1) {
        con.gotoxy(0, 18);
        con.write("\x0b");
        con.write("WHAT SPELL ? >", 24);
        const spelname = await g.getline();
        spelhash = spellHash(spelname);
      }
      con.gotoxy(41, 0);

      if (spelhash === H_DIOS) await doheal(1, 8, 1, 23);
      else if (spelhash === H_MILWA) {
        await chkspcnt(1, 25);
        await decpriest(1);
        g.light = 15 + (random() % 15);
      } else if (spelhash === H_DUMAPIC) await dodumapi();
      else if (spelhash === H_KANDI) await dokandi();
      else if (spelhash === H_LOMILWA) {
        await chkspcnt(3, 31);
        await decpriest(3);
        g.light = 32000;
      } else if (spelhash === H_LATUMOFIS) {
        await chkspcnt(4, 37);
        await healwho();
        await decpriest(4);
        g.charactr[healme].lostxyl[0] = 0;
      } else if (spelhash === H_DIALKO) {
        await chkspcnt(3, 32);
        await healwho();
        await decpriest(3);
        const t = g.charactr[healme];
        if (t.status === Status.PLYZE || t.status === Status.ASLEEP) {
          t.status = Status.OK;
        }
      } else if (spelhash === H_DIAL) await doheal(2, 8, 4, 35);
      else if (spelhash === H_MAPORFIC) {
        await chkspcnt(4, 38);
        await decpriest(4);
        g.acmod2 = 2;
      } else if (spelhash === H_DIALMA) await doheal(3, 8, 5, 39);
      else if (spelhash === H_DI) await dodikado(5);
      else if (spelhash === H_MADI) await doheal(-1, -1, 6, 46);
      else if (spelhash === H_KADORTO) await dodikado(7);
      else if (spelhash === H_MALOR) await domalor();
      else await exitcast("WHAT?");
      await exitcast("DONE!");
    } catch (e) {
      if (!(e instanceof ExitCastspel)) throw e;
    }
  };

  // ---- USEITEM / DROPITEM / IDENTIFY / DOTRADE --------------------------------

  const useitem = async (): Promise<void> => {
    dispstat = false;
    const c = g.charactr[campchar];
    try {
      let itemx: number;
      for (;;) {
        con.gotoxy(0, 18);
        con.write("\x0b");
        con.write("USE ITEM (0=EXIT) ? >");
        await g.getkey();
        con.writeln();
        itemx = g.inchar.charCodeAt(0) - 48;
        if (itemx === 0) return;
        if (itemx > 0 && itemx <= c.possessions.length) break;
      }
      const poss = c.possessions[itemx - 1];
      const theitem = g.scn.objects[poss.eqindex];
      if (theitem.spellpwr === 0) {
        await aastraa("POWERLESS");
        throw new ExitUseItem();
      }
      if (theitem.objtype !== ObjType.SPECIAL && !poss.equipped) {
        await aastraa("NOT EQUIPPED");
        throw new ExitUseItem();
      }
      if ((random() % 100) < theitem.chgchanc) {
        poss.eqindex = theitem.changeto;
      }
      await castspel(spellHash(g.scn.spellName[theitem.spellpwr]));
      dspitems();   // WC017
    } catch (e) {
      if (!(e instanceof ExitUseItem)) throw e;
    }
  };

  const dropitem = async (): Promise<void> => {
    dispstat = false;
    const c = g.charactr[campchar];
    try {
      let possi: number;
      for (;;) {
        con.gotoxy(0, 18);
        con.write("\x0b");
        con.write("DROP ITEM (0=EXIT) ? >");
        await g.getkey();
        possi = g.inchar.charCodeAt(0) - 48;
        if (possi === 0) return;
        if (possi > 0 && possi <= c.possessions.length) break;
      }
      const poss = c.possessions[possi - 1];
      if (poss.cursed) {
        await aastraa("CURSED");
        throw new ExitDropItem();
      }
      if (poss.equipped) {
        await aastraa("EQUIPPED");
        throw new ExitDropItem();
      }
      c.possessions.splice(possi - 1, 1);
      dspitems();
      await aastraa("DROPPED");
    } catch (e) {
      if (!(e instanceof ExitDropItem)) throw e;
    }
  };

  const identify = async (): Promise<void> => {
    dispstat = false;
    if (g.charactr[campchar].cclass !== CClass.BISHOP) {
      await aastraa("NOT BISHOP");
      return;
    }
    g.llbase04 = campchar;
    g.base12Gotox = XGoto.XTRAININ;
    g.xgoto = XGoto.XCAMPSTF;
    throw new ExitCamp();
  };

  const dotrade = async (): Promise<void> => {
    dispstat = false;
    const c = g.charactr[campchar];
    try {
      let tradeto: number;
      for (;;) {
        tradeto = await g.getcharx(true, "TRADE WITH");
        if (tradeto === -1) return;
        if (tradeto !== campchar) break;
      }
      // TRADGOLD
      con.gotoxy(0, 18);
      con.write("\x0b");
      con.write("AMT OF GOLD ? >");
      const goldstr = await g.getline();
      if (goldstr && (!/^\d+$/.test(goldstr) || goldstr.length > 12)) {
        await aastraa("BAD AMOUNT");       // WC026
        throw new ExitDoTrade();
      }
      const gold2tra = goldstr ? parseInt(goldstr, 10) : 0;
      if (gold2tra > c.gold) {
        await aastraa("NOT ENOUGH $");
        throw new ExitDoTrade();
      }
      g.charactr[tradeto].gold = clampLong(
        g.charactr[tradeto].gold + gold2tra);
      c.gold = clampLong(c.gold - gold2tra);
      dspspels();   // WC038
      // TRADITEM
      for (;;) {
        let itemx: number;
        for (;;) {
          con.gotoxy(0, 18);
          con.write("\x0b");
          con.write("WHAT ITEM ([RET] EXITS) ? >");
          await g.getkey();
          if (g.inchar === CR) return;
          itemx = g.inchar.charCodeAt(0) - 48;
          if (itemx > 0 && itemx <= c.possessions.length) break;
        }
        if (g.charactr[tradeto].possessions.length === 8) {
          await aastraa("FULL");
          throw new ExitDoTrade();
        }
        const poss = c.possessions[itemx - 1];
        if (poss.cursed) {
          await aastraa("CURSED");
          throw new ExitDoTrade();
        }
        if (poss.equipped) {
          await aastraa("EQUIPPED");
          throw new ExitDoTrade();
        }
        g.charactr[tradeto].possessions.push(poss);
        c.possessions.splice(itemx - 1, 1);
        dspitems();
      }
    } catch (e) {
      if (!(e instanceof ExitDoTrade)) throw e;
    }
  };

  /** DIVALLG (WC040) — pool then split evenly. */
  const divallg = (char4gld: number): void => {
    g.poolAllGold(char4gld);
    const gold2div = Math.floor(g.charactr[char4gld].gold / g.partycnt);
    g.charactr[char4gld].gold -= gold2div * g.partycnt;
    for (let i = 0; i < g.partycnt; i++) {
      g.charactr[i].gold = clampLong(g.charactr[i].gold + gold2div);
    }
  };

  // ---- CAMPDO / CAMPMENU ----------------------------------------------------

  const campdo = async (): Promise<void> => {
    const c = g.charactr[campchar];
    // CAMPMENU
    if (dispstat) dspstats();
    con.gotoxy(0, 18);
    let menutype: number;
    if (g.xgoto === XGoto.XINSPCT3) menutype = 0;
    else if (g.xgoto === XGoto.XINSPECT) menutype = 1;
    else if (c.status === Status.OK) menutype = 2;
    else menutype = 1;

    const menulst4 = (): void => {
      con.write("\x0b");
      con.writeln("YOU MAY E)QUIP, D)ROP AN ITEM, T)RADE,");
      con.write(" ", 8);
      con.writeln("POOL G)OLD, DIV)IDE GOLD,");
      con.write(" ", 8);
    };

    const menulst5 = (): void => {
      con.writeln("R)EAD SPELL BOOKS, OR L)EAVE.");
    };

    if (menutype === 2) {
      menulst4();
      con.writeln("U)SE AN ITEM, I)DENTIFY AN ITEM,");
      con.write(" ", 8);
      con.writeln("CAST S)PELLS,");
      con.write(" ", 8);
      menulst5();
    } else if (menutype === 1) {
      menulst4();
      menulst5();
    } else {
      con.write("\x0b");
      con.write("YOU MAY ");
      menulst5();
    }

    dispstat = true;
    for (;;) {
      con.gotoxy(41, 0);
      await g.getkey();
      if (g.inchar === "R" || g.inchar === "L") break;
      if (menutype > 0 && ["T", "D", "E", "G", "V"].includes(g.inchar)) break;
      if (menutype > 1 && ["I", "S", "U"].includes(g.inchar)) break;
    }
    if (g.inchar === "L") throw new ExitCampDo();
    if (g.inchar === "E") {
      if (menutype > 0) {
        g.xgoto = XGoto.XEQPDSP;
        g.llbase04 = campchar;
        throw new ExitCamp();
      }
    } else if (g.inchar === "R") {
      g.xgoto = XGoto.XCAMPSTF;
      g.base12Gotox = XGoto.XDONE;
      g.llbase04 = campchar;
      throw new ExitCamp();
    } else if (g.inchar === "D") {
      if (menutype > 0) await dropitem();
    } else if (g.inchar === "G") {
      if (menutype > 0) g.poolAllGold(campchar);   // WC040
    } else if (g.inchar === "V") {
      if (menutype > 0) divallg(campchar);         // WC040
    } else if (g.inchar === "I") {
      if (menutype === 2) await identify();
    } else if (g.inchar === "S") {
      if (menutype === 2) await castspel(-1);
    } else if (g.inchar === "U") {
      if (menutype === 2) await useitem();
    } else if (g.inchar === "T") {
      await dotrade();
    }
  };

  const inspect = async (): Promise<void> => {
    campchar = g.llbase04;
    g.xgoto2 = g.xgoto;
    con.write("\x0c");
    try {
      for (;;) await campdo();
    } catch (e) {
      if (!(e instanceof ExitCampDo)) throw e;
    }
    con.write("\x0c");
  };

  // ---- CAMPMEN2 / DISBAND ------------------------------------------------------

  const dsp1line = (charx: number): void => {
    const c = g.charactr[charx];
    con.gotoxy(0, 3 + charx);
    con.write("\x1d");
    con.writeNum(charx + 1, 2);
    con.write(" ");
    con.write(c.name);
    con.gotoxy(19, 3 + charx);
    con.write(g.scn.alignNames[c.align].slice(0, 1));
    con.write("-");
    con.write(g.scn.classNames[c.cclass].slice(0, 3));
    con.write(" ");
    const ac = c.armorcl - g.acmod2;
    if (ac > -10) con.writeNum(ac, 2);
    else con.write("LO");
    con.writeNum(c.hpleft, 5);
    const net = c.healpts - c.lostxyl[0];
    con.write(net > 0 ? "+" : net < 0 ? "-" : " ");
    if (c.status === Status.OK) {
      if (c.lostxyl[0] !== 0) con.writeln("POISON");
      else {
        con.writeNum(c.hpmax, 4);
        con.writeln();
      }
    } else {
      con.writeln(g.scn.statusNames[c.status]);
    }
  };

  const campmen2 = (): void => {
    con.write("\x0c");
    con.writeln("CAMP", 22);
    con.writeln();
    con.writeln(" # CHARACTER NAME  CLASS AC HITS STATUS");
    for (let charx = 0; charx < g.partycnt; charx++) dsp1line(charx);
    con.gotoxy(0, 12);
    con.writeln("YOU MAY R)EORDER, E)QUIP, D)ISBAND,");
    con.write(" ", 8);
    con.writeln("#) TO INSPECT, OR");
    con.write(" ", 8);
    con.writeln("L)EAVE THE CAMP.");
  };

  const disband = async (): Promise<void> => {
    const confirm = async (nullre: string): Promise<void> => {
      con.write("\x0c");
      con.write(nullre);
      con.write("CONFIRM (Y/N) ?");
      for (;;) {
        con.gotoxy(41, 0);
        await g.getkey();
        if (g.inchar === "Y" || g.inchar === "N") break;
      }
      if (g.inchar === "N") throw new ExitDisband();
    };

    try {
      await confirm("");
      await confirm("RE-");
    } catch (e) {
      if (e instanceof ExitDisband) return;
      throw e;
    }
    for (let i = 0; i < g.partycnt; i++) {
      const c = g.charactr[i];
      c.inMaze = false;
      c.lostxyl[0] = g.mazex;
      c.lostxyl[1] = g.mazey;
      c.lostxyl[2] = g.mazelev;
      c.age += 25;
      g.putChar(c, g.chardisk[i]);
    }
    g.llbase04 = -2;
    g.xgoto = XGoto.XSCNMSG;
    throw new ExitCamp();
  };

  // ---- CAMP mainline --------------------------------------------------------------

  dispstat = true;
  if (g.xgoto === XGoto.XBCK2CMP || g.xgoto === XGoto.XBK2CMP2) {
    g.xgoto = g.xgoto2;
    if (g.xgoto === XGoto.XINSPCT2) await inspect();
  }
  if (g.xgoto === XGoto.XINSPECT) {
    await inspect();
    g.xgoto = XGoto.XGILGAMS;
    throw new ExitSegment();
  }
  if (g.xgoto === XGoto.XINSPCT3) {
    g.llbase04 = 0;
    await inspect();
    g.xgoto = XGoto.XBCK2ROL;
    throw new ExitSegment();
  }

  for (;;) {
    campmen2();
    con.gotoxy(41, 0);
    await g.getkey();
    if (g.inchar > "0"
        && g.inchar <= String.fromCharCode(48 + g.partycnt)) {
      g.llbase04 = g.inchar.charCodeAt(0) - 49;
      await inspect();
    } else if (g.inchar === "R") {
      g.xgoto = XGoto.XREORDER;
      throw new ExitSegment();
    } else if (g.inchar === "L") {
      g.xgoto = XGoto.XCMP2EQ6;
      throw new ExitSegment();
    } else if (g.inchar === "E") {
      g.xgoto = XGoto.XEQPDSP;
      g.llbase04 = -1;
      throw new ExitSegment();
    } else if (g.inchar === "D") {
      await disband();
    }
  }
}
