/**
 * SEGMENT PROCEDURE SHOPS — Temple of Cant, Boltac's, cemetery, edge of
 * town, win check.  Translated from wizpy/engine/shops.py
 * (Wiz1B/SHOPS.TEXT + Wiz1A/SHOPS2.TEXT).  Fixes: WC029, WC040.
 * Item index 94 is the Amulet of Werdna (CHK4WIN).
 */

import { CR } from "../ui/console.ts";
import { ExitSegment, Game } from "./game.ts";
import { random } from "./rng.ts";
import {
  Attrib, Status, XGoto, clampLong, possession,
} from "./types.ts";

export const AMULET_INDEX = 94;

class ExitCant extends Error {}
class ExitCantShop extends Error {}
class ExitDoPlayer extends Error {}
class ExitSellIdun extends Error {}
class ExitPurchase extends Error {}
class ExitTransact extends Error {}

// ---- Temple of Cant ---------------------------------------------------------

async function cant(g: Game): Promise<void> {
  const con = g.con;
  g.xgoto = XGoto.XCASTLE;

  const cantshop = async (): Promise<void> => {
    const dsp2str = async (s1: string, s2: string): Promise<never> => {
      await g.centstr(`** ${s1}${s2} **`);
      throw new ExitCantShop();
    };

    // WELCOME
    con.gotoxy(0, 13);
    con.write("\x0b");
    con.writeln(" WELCOME TO THE TEMPLE OF RADIANT CANT!");
    con.writeln();
    con.write("WHO ARE YOU HELPING ? >");
    const disabled = await g.getline();
    if (disabled === "") throw new ExitCant();
    let whohelpx = -1;
    let who = null as ReturnType<typeof g.getChar> | null;
    for (let i = 0; i < g.scn.rosterSize; i++) {
      const rec = g.getChar(i);
      if (rec.name === disabled) {
        whohelpx = i;
        who = rec;
        break;
      }
    }
    if (whohelpx < 0 || !who) await dsp2str("", "WHO?");
    who = who!;
    if (who.lostxyl[0] + who.lostxyl[1] + who.lostxyl[2] !== 0
        || who.inMaze) {
      await dsp2str(who.name, " IS NOT HERE");
    }
    if (who.status === Status.LOST) await dsp2str(who.name, " IS LOST");
    if (who.status === Status.OK) await dsp2str(who.name, " IS OK");
    const whohelp = whohelpx;

    // PAYCANT / GETPAYER
    let payamt = ({
      [Status.PLYZE]: 100, [Status.STONED]: 200,
      [Status.DEAD]: 250, [Status.ASHES]: 500,
    } as Record<number, number>)[who.status] ?? 0;
    payamt = clampLong(payamt * who.charlev);
    con.gotoxy(0, 17);
    con.write("\x0b");
    con.write("THE DONATION WILL BE ");
    con.writeNum(payamt);
    con.writeln();
    const whopay = await g.getcharx(false, "WHO WILL TITHE");
    if (whopay === -1) throw new ExitCantShop();
    if (payamt > g.charactr[whopay].gold) {
      await dsp2str("", "CHEAP APOSTATES! OUT!");
    }
    g.charactr[whopay].gold = clampLong(g.charactr[whopay].gold - payamt);

    // DOCANT
    const ashlost = async (): Promise<never> => {
      if (who!.status === Status.DEAD) who!.status = Status.ASHES;
      else who!.status = Status.LOST;
      who!.inMaze = false;
      g.putChar(who!, whohelp);
      con.writeln();
      if (who!.status === Status.LOST) {
        await dsp2str(who!.name, " WILL BE BURIED");
      }
      await dsp2str(who!.name, " NEEDS KADORTO NOW");
      throw new ExitCantShop();   // unreachable
    };

    con.gotoxy(0, 17);
    con.write("\x0b");
    con.write("MURMUR - ");
    await g.pause2();
    con.write("CHANT - ");
    await g.pause2();
    con.write("PRAY - ");
    await g.pause2();
    con.write("INVOKE!");
    con.writeln();
    if (who.status === Status.DEAD) {
      if ((random() % 100) > 50 + 3 * who.attrib[Attrib.VITALITY]) {
        await ashlost();
      } else {
        who.hpleft = 1;
      }
    } else if (who.status === Status.ASHES) {
      if ((random() % 100) > 40 + 3 * who.attrib[Attrib.VITALITY]) {
        await ashlost();
      } else {
        who.hpleft = who.hpmax;
      }
    }
    who.age += (random() % 52) + 1;
    who.status = Status.OK;
    g.putChar(who, whohelp);
    con.writeln();
    await dsp2str(who.name, " IS WELL");
  };

  try {
    for (;;) {
      try {
        await cantshop();
      } catch (e) {
        if (!(e instanceof ExitCantShop)) throw e;
      }
    }
  } catch (e) {
    if (e instanceof ExitCant) throw new ExitSegment();
    throw e;
  }
}

// ---- Boltac's Trading Post ----------------------------------------------------

async function boltac(g: Game): Promise<void> {
  const con = g.con;
  const halfpric = 2;
  g.xgoto = XGoto.XCASTLE;
  let chari = -1;

  const SELL = 0;
  const UNCURSE = 1;
  const IDENTIFY = 2;

  const stockedCount = (): number =>
    g.scn.objects.filter((o) => o.boltacxx !== 0 && !o.cursed).length;

  const doplayer = async (): Promise<void> => {
    const objlist = [0, 0, 0, 0, 0, 0, 0]; // 1-based like the Pascal

    const showShopItem = (slot: number, inventx: number): void => {
      const obj = g.scn.objects[inventx];
      con.gotoxy(0, 12 + slot);
      con.write("\x1d");
      objlist[slot] = inventx;
      con.write(String(slot));
      con.write(")");
      con.write(obj.name, 15);
      con.write(" ");
      con.writeNum(obj.price);
      if (!obj.classuse[g.charactr[chari].cclass]) con.write(" UNUSABLE");
    };

    const scrolpos = (): void => {
      let inventx = objlist[6] - 1;
      for (let x = 1; x <= 6; x++) {
        for (;;) {
          inventx += 1;
          if (inventx >= g.scn.objects.length) inventx = 1;
          const obj = g.scn.objects[inventx];
          if (obj.boltacxx !== 0 && !obj.cursed) break;
        }
        showShopItem(x, inventx);
      }
    };

    const scrolneg = (): void => {
      let inventx = objlist[1] + 1;
      for (let x = 6; x >= 1; x--) {
        for (;;) {
          inventx -= 1;
          if (inventx < 1) inventx = g.scn.objects.length - 1;
          const obj = g.scn.objects[inventx];
          if (obj.boltacxx !== 0 && !obj.cursed) break;
        }
        showShopItem(x, inventx);
      }
    };

    const purchase = async (): Promise<void> => {
      const c = g.charactr[chari];

      const aastraa = async (s: string): Promise<never> => {
        await g.centstr(`** ${s} **`);
        throw new ExitPurchase();
      };

      let buyx: number;
      for (;;) {
        con.gotoxy(0, 21);
        con.writeln("\x0b");
        con.write("PURCHASE WHICH ITEM ([RETURN] EXITS) ? >");
        await g.getkey();
        if (g.inchar === CR) throw new ExitPurchase();
        buyx = g.inchar.charCodeAt(0) - 48;
        if (buyx > 0 && buyx <= 6) break;
      }
      const obj = g.scn.objects[objlist[buyx]];
      if (obj.boltacxx === 0) await aastraa("YOU BOUGHT THE LAST ONE");
      else if (c.possessions.length === 8) {
        await aastraa("YOU CANNOT CARRY ANYTHING MORE");    // WC029
      } else if (c.gold < obj.price) {
        await aastraa("YOU CANNOT AFFORD IT");
      }
      if (!obj.classuse[c.cclass]) {
        con.gotoxy(0, 22);
        con.write("\x0b");
        con.write("UNUSABLE ITEM - CONFIRM BUY (Y/N) ? >");
        for (;;) {
          await g.getkey();
          if (g.inchar === "Y" || g.inchar === "N") break;
        }
        if (g.inchar === "N") await aastraa("WE ALL MAKE MISTAKES");
      } else {
        g.inchar = " ";
      }
      c.gold = clampLong(c.gold - obj.price);
      c.possessions.push(possession({
        identified: true, eqindex: objlist[buyx],
      }));
      if (obj.boltacxx > 0) obj.boltacxx -= 1;
      if (g.inchar === "Y") await aastraa("ITS YOUR MONEY");
      await aastraa("JUST WHAT YOU NEEDED");
    };

    const dobuy = async (): Promise<void> => {
      if (stockedCount() === 0) {
        await g.centstr("** OUT OF STOCK **");
        return;
      }
      objlist[1] = 1;
      objlist[6] = 1;
      let scroldir = 1;
      let notpurch = true;
      con.gotoxy(0, 13);
      con.write("\x0b");
      for (;;) {
        if (notpurch) {
          if (scroldir === 1) scrolpos();
          else scrolneg();
        }
        notpurch = true;
        scroldir = 1;
        con.gotoxy(0, 20);
        con.write("\x0b");
        con.write("YOU HAVE ");
        con.writeNum(g.charactr[chari].gold);
        con.writeln(" GOLD");
        con.writeln("YOU MAY P)URCHASE, SCROLL");
        con.write(" ", 8);
        con.writeln("F)ORWARD OR B)ACK, GO TO THE");
        con.write(" ", 8);
        con.write("S)TART, OR L)EAVE");
        con.gotoxy(41, 0);
        for (;;) {
          await g.getkey();
          if (["P", "F", "B", "S", "L"].includes(g.inchar)) break;
        }
        if (g.inchar === "P") {
          try {
            await purchase();
          } catch (e) {
            if (!(e instanceof ExitPurchase)) throw e;
          }
        } else if (g.inchar === "S") {
          objlist[6] = 1;
        } else if (g.inchar === "B") {
          scroldir = -1;
        }
        if (g.inchar === "L") return;
      }
    };

    const sellidun = async (action: number): Promise<void> => {
      const c = g.charactr[chari];

      const salePrice = (possx: number): number => {
        const obj = g.scn.objects[c.possessions[possx].eqindex];
        let price = Math.floor(obj.price / halfpric);
        if (action === SELL && !c.possessions[possx].identified) price = 1;
        return price;
      };

      const listposs = (): void => {
        con.gotoxy(0, 13);
        con.write("\x0b");
        c.possessions.forEach((p, i) => {
          const obj = g.scn.objects[p.eqindex];
          con.write(String(i + 1));
          con.write(")");
          con.write(p.identified ? obj.name : obj.nameUnknown, 15);
          con.write(" ");
          con.writeNum(salePrice(i));
          con.writeln();
        });
      };

      const transact = async (tranobjx: number): Promise<void> => {
        const p = c.possessions[tranobjx];
        const obj = g.scn.objects[p.eqindex];
        const price = salePrice(tranobjx);

        const aastraa = async (s: string): Promise<never> => {
          await g.centstr(s);
          throw new ExitTransact();
        };

        if (action === SELL) {
          if (p.cursed) {
            await aastraa("** WE DO NOT BUY CURSED ITEMS **");   // WC029
          }
        } else {
          if (!p.cursed && action === UNCURSE) {
            await aastraa("** THAT IS NOT A CURSED ITEM **");
          }
          if (p.identified && action === IDENTIFY) {
            await aastraa("** THAT HAS BEEN IDENTIFIED **");
          }
          if (c.gold < price) {
            await aastraa("** YOU CANNOT AFFORD THE FEE **");    // WC029
          }
        }
        if (action === SELL) c.gold = clampLong(c.gold + price);
        else c.gold = clampLong(c.gold - price);
        if (action === IDENTIFY) {
          p.identified = true;
        } else {
          c.possessions.splice(tranobjx, 1);
          if (action === SELL && obj.boltacxx > -1) obj.boltacxx += 1;
        }
        await g.centstr("** ANYTHING ELSE, SIRE? **");
        listposs();
      };

      try {
        listposs();
        for (;;) {
          if (c.possessions.length === 0) throw new ExitSellIdun();
          con.gotoxy(0, 22);
          con.write("\x0b");
          if (action === SELL) con.write("WHICH DO YOU WISH TO SELL ? >");
          else if (action === UNCURSE) {
            con.write("WHICH DO YOU WISH UNCURSED ? >");
          } else con.write("WHICH DO YOU WISH IDENTIFIED ? >");
          await g.getkey();
          if (g.inchar === CR) throw new ExitSellIdun();
          const tranobjx = g.inchar.charCodeAt(0) - 48;
          if (tranobjx > 0 && tranobjx <= c.possessions.length) {
            try {
              await transact(tranobjx - 1);
            } catch (e) {
              if (!(e instanceof ExitTransact)) throw e;
            }
          }
        }
      } catch (e) {
        if (!(e instanceof ExitSellIdun)) throw e;
      }
    };

    try {
      for (;;) {
        const c = g.charactr[chari];
        con.gotoxy(0, 13);
        con.write("\x0b");
        con.write("      WELCOME ");
        con.write(c.name);
        con.writeln();
        con.write("     YOU HAVE ");
        con.writeNum(c.gold);
        con.writeln(" GOLD");
        con.writeln();
        con.writeln("YOU MAY POOL G)OLD, B)UY  AN ITEM,");   // WC040
        con.writeln("        S)ELL AN ITEM, HAVE AN ITEM");
        con.writeln("        U)NCURSED,  OR HAVE AN ITEM");
        con.writeln("        I)DENTIFIED, OR L)EAVE");
        con.gotoxy(41, 0);
        await g.getkey();
        if (g.inchar === "G") g.poolAllGold(chari);          // WC040
        else if (g.inchar === "U") await sellidun(UNCURSE);
        else if (g.inchar === "I") await sellidun(IDENTIFY);
        else if (g.inchar === "S") await sellidun(SELL);
        else if (g.inchar === "B") await dobuy();
        else if (g.inchar === "L") throw new ExitDoPlayer();
      }
    } catch (e) {
      if (!(e instanceof ExitDoPlayer)) throw e;
    }
  };

  for (;;) {
    con.gotoxy(0, 13);
    con.write("\x0b");
    con.write("       WELCOME TO THE TRADING POST");
    con.writeln();
    chari = await g.getcharx(false, "WHO WILL ENTER");
    if (chari === -1) throw new ExitSegment();
    if (chari < g.partycnt) await doplayer();
  }
}

// ---- Cemetery ------------------------------------------------------------------

async function cemetary(g: Game): Promise<void> {
  const con = g.con;

  // BADSTUFF
  for (let i = 0; i < g.partycnt; i++) {
    const c = g.charactr[i];
    if (c.status !== Status.LOST) {
      if (c.status < Status.DEAD) c.status = Status.DEAD;
      c.inMaze = false;
      c.gold = Math.floor(c.gold / 2);
      // BREAKPOS — luck check per non-cursed item
      c.possessions = c.possessions.filter(
        (p) => p.cursed || (random() % 21) <= c.attrib[Attrib.LUCK]);
      if ((random() % 50) < g.mazelev) {
        c.lostxyl[0] = c.lostxyl[1] = c.lostxyl[2] = -1;
      } else {
        c.lostxyl[0] = g.mazex;
        c.lostxyl[1] = g.mazey;
        c.lostxyl[2] = g.mazelev;
      }
      g.putChar(c, g.chardisk[i]);
    }
  }

  const gfx = con.gfx;
  gfx.clrrect(0, 0, 40, 24);
  con.graphics();
  for (let i = 0; i < g.partycnt; i++) {
    // TOMBSTON — text stand-in for the hi-res tombstones
    const tx = 20 * (i % 2);
    const ty = 3 * Math.floor(i / 2);
    const name = g.charactr[i].name.slice(0, 11);
    const pad = 11 - name.length;
    const centered = " ".repeat(Math.floor(pad / 2)) + name
      + " ".repeat(Math.ceil(pad / 2));
    gfx.gotoxy(tx, ty);
    gfx.write("   _______   ");
    gfx.gotoxy(tx, ty + 1);
    gfx.write(" /  R.I.P.  \\");
    gfx.gotoxy(tx, ty + 2);
    gfx.write(`| ${centered} |`);
  }
  gfx.gotoxy(0, 19);
  gfx.write("+" + "-".repeat(38) + "+");
  gfx.gotoxy(1, 20);
  gfx.write("YOUR ENTIRE PARTY HAS BEEN SLAUGHTERED");
  gfx.gotoxy(1, 22);
  gfx.write("  PRESS RETURN TO LEAVE THE CEMETERY  ");
  gfx.gotoxy(0, 23);
  gfx.write("+" + "-".repeat(38) + "+");
  g.partycnt = 0;
  while (await g.getkey() !== CR) { /* wait */ }
  con.write("\x0c");
  con.gotoxy(41, 0);
  g.llbase04 = -2;
  g.xgoto = XGoto.XSCNMSG;
  throw new ExitSegment();
}

// ---- Edge of Town ----------------------------------------------------------------

async function edgetown(g: Game): Promise<void> {
  const con = g.con;

  const entmaze = (): never => {
    con.gotoxy(0, 13);
    con.writeln("\x0b");
    con.writeln("ENTERING", 24);
    con.writeln(g.scn.gamename,
      20 + Math.floor(g.scn.gamename.length / 2));
    con.gotoxy(41, 0);
    g.xgoto = XGoto.XNEWMAZE;
    g.mazex = 0;
    g.mazey = 0;
    g.mazelev = -1;
    g.directio = 0;
    throw new ExitSegment();
  };

  const updchars = (): never => {
    for (let x = 0; x < g.partycnt; x++) {
      g.charactr[x].inMaze = false;
      g.putChar(g.charactr[x], g.chardisk[x]);
    }
    g.partycnt = 0;
    throw new ExitSegment();
  };

  con.gotoxy(0, 13);
  if (g.partycnt === 0) {
    con.write("\x0b");
    con.writeln("YOU MAY GO TO THE T)RAINING GROUNDS,");
    con.writeln("RETURN TO THE C)ASTLE, OR L)EAVE THE");
    con.writeln("GAME.");
  } else {
    con.write("\x0b");
    con.writeln("YOU MAY ENTER THE M)AZE, THE T)RAINING");
    con.writeln("GROUNDS, C)ASTLE,  OR L)EAVE THE GAME.");
  }
  for (;;) {
    con.gotoxy(41, 0);
    await g.getkey();
    if (["T", "C", "L"].includes(g.inchar)
        || (g.inchar === "M" && g.partycnt > 0)) break;
  }
  if (g.inchar === "M") entmaze();
  else if (g.inchar === "T") {
    g.xgoto = XGoto.XTRAININ;
    updchars();
  } else if (g.inchar === "L") {
    g.xgoto = XGoto.XDONE;
    updchars();
  } else {
    g.xgoto = XGoto.XCASTLE;
    throw new ExitSegment();
  }
}

// ---- CHK4WIN ------------------------------------------------------------------------

async function chk4win(g: Game): Promise<void> {
  const con = g.con;
  let wongame = false;
  for (let charx = 0; charx < g.partycnt; charx++) {
    const c = g.charactr[charx];
    for (const p of c.possessions) {
      if (p.eqindex === AMULET_INDEX) wongame = true;
    }
    c.lostxyl[0] = c.lostxyl[1] = c.lostxyl[2] = 0;
  }

  if (wongame) {
    for (let charx = 0; charx < g.partycnt; charx++) {
      const c = g.charactr[charx];
      c.possessions = [];
      c.gold = c.gold % 10000;         // GOLD.HIGH/MID zeroed
      c.exp = clampLong(c.exp + 250_000);
      c.lostxyl[3] |= 1;               // honor-guard chevron award bit
    }
    con.write("\x0c");
    con.textmode();
    con.writeln("*** CONGRATULATIONS ***", 32);
    con.writeln();
    con.writeln("YOU HAVE COMPLETED YOUR QUEST AND THE");
    con.writeln("AMULET IS NOW BACK IN THE HANDS OF");
    con.writeln("YOUR BENIFICENT RULER, TREBOR.");
    con.writeln();
    con.writeln("IN RETURN FOR THIS, HE GRANTS YOU A");
    con.writeln("BOON OF 250,000 EXPERIENCE POINTS");
    con.writeln("EACH!");
    con.writeln();
    con.writeln("ADDITIONALLY, YOU WILL BE INITIATED");
    con.writeln("INTO THE OVERLORD'S HONOR GUARD AND");
    con.writeln("THUS WILL BE ENTITLED TO WEAR THE");
    con.writeln("CHEVRON (>) OF THIS RANK EVERMORE.");
    con.writeln();
    con.writeln("PRESS [RETURN], HONORED ONES");
    con.gotoxy(41, 0);
    while (await g.getkey() !== CR) { /* wait */ }
    con.write("\x0c");
  }

  for (let charx = 0; charx < g.partycnt; charx++) {
    const c = g.charactr[charx];
    c.inMaze = c.status === Status.OK;
    g.putChar(c, g.chardisk[charx]);
  }

  // compact the party down to the OK members
  let possi = 0;
  for (let charx = 0; charx < g.partycnt; charx++) {
    g.charactr[possi] = g.charactr[charx];
    g.chardisk[possi] = g.chardisk[charx];
    if (g.charactr[possi].status === Status.OK) possi += 1;
  }
  g.partycnt = possi;
  g.xgoto = XGoto.XCASTLE;
  throw new ExitSegment();
}

export async function shops(g: Game): Promise<void> {
  try {
    if (g.xgoto === XGoto.XCEMETRY) await cemetary(g);
    else if (g.xgoto === XGoto.XCANT) await cant(g);
    else if (g.xgoto === XGoto.XBOLTAC) await boltac(g);
    else if (g.xgoto === XGoto.XCHK4WIN) await chk4win(g);
    else if (g.xgoto === XGoto.XEDGTOWN) await edgetown(g);
  } catch (e) {
    if (!(e instanceof ExitSegment)) throw e;
  }
}
