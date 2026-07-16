/**
 * SEGMENT PROCEDURE COMBAT — the battle engine.
 * Translated from wizpy/engine/combat.py (Wiz1B/COMBAT1-5).
 *
 * COMBAT: mainline + CINIT (encounter setup, surprise, friendly check)
 * CUTIL:  per-round upkeep (HEAL), party/enemy windows, monster AI
 *         (ENATTACK), player orders (CACTION)
 * MELEE:  initiative-ordered resolution; SWINGASW + CASTASPE
 *
 * Fixes carried: WC002/003/005/006/008/009/011/012/013/014/015/018,
 * WC020/021/023/027/029/030/035/044/046.
 */

import { CR } from "../ui/console.ts";
import { ExitSegment, Game } from "./game.ts";
import { random } from "./rng.ts";
import { spellHash as H } from "./camp.ts";
import {
  Attrib, CClass, Enemy, HPRec, ObjType, Status, XGoto, hprec, newEnemy,
} from "./types.ts";

const HALITO = H("HALITO");
const MOGREF = H("MOGREF");
const KATINO = H("KATINO");
const DILTO = H("DILTO");
const SOPIC = H("SOPIC");
const MAHALITO = H("MAHALITO");
const MOLITO = H("MOLITO");
const MORLIS = H("MORLIS");
const DALTO = H("DALTO");
const LAHALITO = H("LAHALITO");
const MAMORLIS = H("MAMORLIS");
const MAKANITO = H("MAKANITO");
const MADALTO = H("MADALTO");
const LAKANITO = H("LAKANITO");
const ZILWAN = H("ZILWAN");
const MASOPIC = H("MASOPIC");
const HAMAN = H("HAMAN");
const MALOR = H("MALOR");
const MAHAMAN = H("MAHAMAN");
const TILTOWAI = H("TILTOWAIT");
const KALKI = H("KALKI");
const DIOS = H("DIOS");
const BADIOS = H("BADIOS");
const MILWA = H("MILWA");
const PORFIC = H("PORFIC");
const MATU = H("MATU");
const MANIFO = H("MANIFO");
const MONTINO = H("MONTINO");
const LOMILWA = H("LOMILWA");
const DIALKO = H("DIALKO");
const LATUMAPI = H("LATUMAPIC");
const BAMATU = H("BAMATU");
const DIAL = H("DIAL");
const BADIAL = H("BADIAL");
const LATUMOFI = H("LATUMOFIS");
const MAPORFIC = H("MAPORFIC");
const DIALMA = H("DIALMA");
const BADIALMA = H("BADIALMA");
const LITOKAN = H("LITOKAN");
const KANDI = H("KANDI");
const DI = H("DI");
const BADI = H("BADI");
const LORTO = H("LORTO");
const MADI = H("MADI");
const MABADI = H("MABADI");
const LOKTOFEI = H("LOKTOFEIT");
const MALIKTO = H("MALIKTO");
const KADORTO = H("KADORTO");

// SPPC bit meanings (gen_monsters ABIL_MAP order)
const SP_SLEEP = 0;
const SP_RUN = 1;
const SP_POISON = 2;
const SP_PLYZE = 3;
const SP_CRIT = 4;
const SP_STONE = 5;
const SP_CALL = 6;
// elemental resistance indexes (gen_monsters ELEM_MAP)
const EL_FIRE = 1;
const EL_COLD = 2;
const EL_POISON = 3;
const EL_DRAIN = 4;
const EL_STONE = 5;
const EL_MAGIC = 6;

/** TEMP04 entry — one combatant's per-round state. */
interface Slot {
  victim: number;
  spellhsh: number;
  agility: number;
  hpleft: number;
  armorcl: number;
  inaudcnt: number;
  status: Status;
}

function newSlot(): Slot {
  return { victim: 0, spellhsh: 0, agility: 0, hpleft: 0,
    armorcl: 0, inaudcnt: 0, status: Status.OK };
}

/** TENEMY2 — party (index 0) or an enemy group (1-4). */
interface Group {
  identifi: boolean;
  alivecnt: number;
  enmycnt: number;
  enemyid: number;
  temp04: Slot[];
  b: Enemy;
}

function newGroup(): Group {
  return { identifi: false, alivecnt: 0, enmycnt: 0, enemyid: -1,
    temp04: Array.from({ length: 10 }, newSlot), b: newEnemy() };
}

class ExitCombat extends ExitSegment {}
class ExitCutil extends Error {}
class ExitCaction extends Error {}
class ExitGetSpell extends Error {}

/** CALCHP/ENEMYCNT/CALCPTS — roll level d hpfac + hpminad. */
export function calchp(rec: HPRec): number {
  let pts = rec.hpminad;
  for (let i = 0; i < rec.level; i++) {
    pts += (random() % Math.max(rec.hpfac, 1)) + 1;
  }
  return pts;
}

export async function combat(g: Game): Promise<void> {
  const con = g.con.gfx;
  const scn = g.scn;

  let surprise = 0;
  let donefigh = false;
  const prebator = [0, 0, 0, 0, 0, 0];
  const drained = [false, false, false, false, false, false];
  const battlerc: Group[] = Array.from({ length: 5 }, newGroup);

  const prname = (groupi: number, charx: number): void => {
    if (groupi === 0) con.write(g.charactr[charx].name);
    else if (battlerc[groupi].identifi) con.write(battlerc[groupi].b.name);
    else con.write(battlerc[groupi].b.nameUnknown);
    con.write(" ");
  };

  // ======================= CINIT =========================================

  const engroups = (enmyi: number, enmygrup: number): void => {
    let hops = 0;
    for (;;) {
      battlerc[enmygrup].b = structuredClone(scn.enemies[enmyi]);
      if (battlerc[enmygrup].b.unique === 0 && hops < 20) {
        enmyi = battlerc[enmygrup].b.enmyteam;
        hops += 1;
      } else {
        break;
      }
    }
    battlerc[enmygrup].enemyid = enmyi;
    if (enmygrup < 4 && battlerc[enmygrup].b.enmyteam >= 0
        && enmygrup <= g.mazelev
        && (random() % 100) < battlerc[enmygrup].b.teamperc) {
      engroups(battlerc[enmygrup].b.enmyteam, enmygrup + 1);
    }
  };

  const initgrup = (): void => {
    for (let grp = 1; grp < 5; grp++) {
      battlerc[grp].enmycnt = 0;
      battlerc[grp].alivecnt = 0;
      battlerc[grp].enemyid = -1;
    }
    engroups(g.enemyinx, 1);
    g.enemyinx = battlerc[1].enemyid;
    con.clearpic();   // ENEMYPIC placeholder (monster art not ported)
    for (let grp = 1; grp < 5; grp++) {
      if (battlerc[grp].enemyid !== -1) {
        let cnt = calchp(battlerc[grp].b.calc1);
        cnt = Math.min(cnt, 4 + g.mazelev, 9);
        cnt = Math.max(cnt, 1);
        battlerc[grp].enmycnt = cnt;
        battlerc[grp].alivecnt = cnt;
        battlerc[grp].identifi = false;
        for (let cx = 0; cx < cnt; cx++) {
          const slot = battlerc[grp].temp04[cx];
          slot.armorcl = 0;
          slot.inaudcnt = 0;
          slot.hpleft = calchp(battlerc[grp].b.hprecRec);
          slot.status = Status.OK;
        }
      }
    }
  };

  const intparty = (): void => {
    battlerc[0].enmycnt = g.partycnt;
    battlerc[0].alivecnt = g.partycnt;
    for (let cx = 0; cx < g.partycnt; cx++) {
      const slot = battlerc[0].temp04[cx];
      slot.armorcl = 0;
      slot.inaudcnt = 0;
      slot.hpleft = g.charactr[cx].hpleft;
      slot.status = g.charactr[cx].status;
      g.charactr[cx].wepvsty3[1] = [...g.charactr[cx].wepvsty3[0]];
      g.charactr[cx].wepvsty2[1] = [...g.charactr[cx].wepvsty2[0]];
    }
  };

  const friendly = async (): Promise<void> => {
    // WC005 — first group can resist befriending
    if (battlerc[1].b.wepvsty3[0]) return;
    let anygood = false;
    for (let i = 0; i < g.partycnt; i++) {
      if (g.charactr[i].align === 1) anygood = true;
    }
    if (!anygood) return;
    const zero99 = random() % 100;
    const index = ({ 0: 60, 1: 55, 2: 65, 3: 53, 4: 80, 7: 75 } as Record<number, number>)[battlerc[1].b.cclass] ?? 50;
    if (zero99 > index || zero99 < 50) return;
    for (let i = 1; i < 5; i++) battlerc[i].identifi = true;
    con.clrrect(1, 11, 38, 4);
    con.gotoxy(1, 11);
    con.write("A FRIENDLY GROUP OF ");
    con.write(battlerc[1].b.namePl);
    con.write(".");
    con.gotoxy(1, 12);
    con.write("THEY HAIL YOU IN WELCOME!");
    con.gotoxy(1, 14);
    con.write("YOU MAY F)IGHT OR L)EAVE IN PEACE.");
    surprise = 0;
    for (;;) {
      await g.getkey();
      if (g.inchar === "F" || g.inchar === "L") break;
    }
    if (g.inchar === "L") {
      g.xgoto = XGoto.XRUNNER;
      throw new ExitCombat();
    }
    for (let i = 0; i < g.partycnt; i++) {
      if (g.charactr[i].align === 1 && (random() % 2000) === 565) {
        g.charactr[i].align = 3;   // good deed punished
      }
    }
  };

  const initattk = async (): Promise<void> => {
    con.clrrect(13, 1, 26, 4);
    con.clrrect(13, 6, 26, 4);
    con.clrrect(1, 11, 38, 4);
    initgrup();
    intparty();
    for (let i = 0; i < 6; i++) drained[i] = false;
    for (let i = 0; i < g.partycnt; i++) prebator[i] = g.chardisk[i];
    if ((random() % 100) > 80) surprise = 1;
    else if ((random() % 100) > 80) surprise = 2;
    else surprise = 0;
    await friendly();
  };

  const svreward = (): void => {
    for (let x = 0; x < g.partycnt; x++) {
      if (g.charactr[x].status === Status.ASLEEP
          || g.charactr[x].status === Status.AFRAID) {
        g.charactr[x].status = Status.OK;
      }
    }
    g.batreslt = {
      drained: [...drained],
      enmyid: [1, 2, 3, 4].map((x) => battlerc[x].enemyid),
      enmycnt: [1, 2, 3, 4].map((x) => battlerc[x].enmycnt),
    };
  };

  // ======================= CUTIL: HEAL ====================================

  const tryheal = (t2: number, t1: number, healchan: number): void => {
    if (healchan > 50) healchan = 50;
    if ((random() % 100) <= healchan) {
      battlerc[t2].temp04[t1].status = Status.OK;
    }
  };

  const healenmy = (): void => {
    for (let t2 = 1; t2 < 5; t2++) {
      if (battlerc[t2].alivecnt > 0) {
        let t1 = 0;
        for (let mvuplive = 0; mvuplive < battlerc[t2].alivecnt;
          mvuplive++) {
          battlerc[t2].temp04[t1] = battlerc[t2].temp04[mvuplive];
          if (battlerc[t2].temp04[t1].status < Status.DEAD) {
            const st = battlerc[t2].temp04[t1].status;
            const lev = battlerc[t2].b.hprecRec.level;
            if (st === Status.AFRAID) tryheal(t2, t1, 10 * lev);
            else if (st === Status.ASLEEP) tryheal(t2, t1, 20 * lev);
            else if (st === Status.PLYZE) tryheal(t2, t1, 7 * lev);
            battlerc[t2].temp04[t1].hpleft += battlerc[t2].b.healpts;
            t1 += 1;
          }
        }
        battlerc[t2].alivecnt = t1;
      }
    }
    for (let t1 = 1; t1 < 4; t1++) {
      for (let t2 = t1 + 1; t2 < 5; t2++) {
        if (battlerc[t1].alivecnt === 0 && battlerc[t2].alivecnt > 0) {
          [battlerc[t1], battlerc[t2]] = [battlerc[t2], battlerc[t1]];
        }
      }
    }
    donefigh = [1, 2, 3, 4].every((t) => battlerc[t].alivecnt === 0);
  };

  const healprty = async (): Promise<void> => {
    for (let t1 = 0; t1 < g.partycnt; t1++) {
      const slot = battlerc[0].temp04[t1];
      const c = g.charactr[t1];
      if (slot.status < Status.DEAD) {
        if ((random() % 4) === 2) {
          slot.hpleft += c.healpts - c.lostxyl[0];
        }
        if (slot.hpleft > c.hpmax) slot.hpleft = c.hpmax;
        if (slot.hpleft <= 0) {
          slot.status = Status.DEAD;
          slot.hpleft = 0;
          con.gotoxy(1, 12);
          con.write(c.name);
          con.write(" JUST DIED!");
          await g.pause2();
          con.clrrect(1, 12, 38, 1);
        }
        if (slot.status === Status.ASLEEP) tryheal(0, t1, 10 * c.charlev);
        else if (slot.status === Status.AFRAID) {
          tryheal(0, t1, 5 * c.charlev);
        }
      }
    }
    for (let t1 = 0; t1 < g.partycnt; t1++) {
      g.charactr[t1].hpleft = battlerc[0].temp04[t1].hpleft;
      g.charactr[t1].status = battlerc[0].temp04[t1].status;
    }
  };

  const healhear = (): void => {
    const decinaud = (groupi: number, alivecnt: number): void => {
      for (let x = 0; x < alivecnt; x++) {
        // WC009: index x, not alivecnt
        if (battlerc[groupi].temp04[x].inaudcnt > 0) {
          battlerc[groupi].temp04[x].inaudcnt -= 1;
        }
      }
    };
    decinaud(0, g.partycnt);
    for (let grp = 1; grp < 5; grp++) {   // WC009: group 4 was missing
      decinaud(grp, battlerc[grp].alivecnt);
    }
  };

  // ======================= CUTIL: windows =================================

  const dspenemy = (): void => {
    g.enstreng = 0;
    for (let gi = 1; gi < 5; gi++) {
      con.clrrect(13, gi, 26, 1);
      if (battlerc[gi].alivecnt > 0) {
        let grok = 0;
        for (let i = 0; i < battlerc[gi].alivecnt; i++) {
          if (battlerc[gi].temp04[i].status === Status.OK) grok += 1;
        }
        g.enstreng += grok * battlerc[gi].b.hprecRec.level;
        con.gotoxy(13, gi);
        con.write(String(gi));
        con.write(") ");
        con.write(String(battlerc[gi].alivecnt));
        con.write(" ");
        const b = battlerc[gi].b;
        if (battlerc[gi].identifi) {
          con.write(battlerc[gi].alivecnt > 1 ? b.namePl : b.name);
        } else {
          con.write(battlerc[gi].alivecnt > 1
            ? b.nameUnknownPl : b.nameUnknown);
        }
        con.write(" (");
        con.write(String(grok));
        con.write(")");
      }
    }
  };

  const swap2chr = (x: number, y: number): void => {
    [g.charactr[x], g.charactr[y]] = [g.charactr[y], g.charactr[x]];
    [g.chardisk[x], g.chardisk[y]] = [g.chardisk[y], g.chardisk[x]];
    [drained[x], drained[y]] = [drained[y], drained[x]];
    [battlerc[0].temp04[x], battlerc[0].temp04[y]] =
      [battlerc[0].temp04[y], battlerc[0].temp04[x]];
  };

  const dspparty = (): void => {
    for (let pi = 0; pi < g.partycnt - 1; pi++) {
      for (let tx = pi + 1; tx < g.partycnt; tx++) {
        if (prebator[pi] === g.chardisk[tx]) swap2chr(pi, tx);
      }
    }
    for (let pi = 0; pi < g.partycnt - 1; pi++) {
      for (let tx = pi + 1; tx < g.partycnt; tx++) {
        if (g.charactr[pi].status > g.charactr[tx].status) {
          swap2chr(pi, tx);
        }
      }
    }
    g.base12Mystreng = 0;
    battlerc[0].alivecnt = 0;
    for (let pi = 0; pi < g.partycnt; pi++) {
      if (g.charactr[pi].status === Status.OK) {
        g.base12Mystreng += g.charactr[pi].charlev;
      }
      if (g.charactr[pi].status < Status.DEAD) {
        battlerc[0].alivecnt += 1;
      }
    }
    con.clrrect(1, 17, 38, 6);
    let statusok = false;
    for (let pi = 0; pi < g.partycnt; pi++) {
      const c = g.charactr[pi];
      if ((random() % 99) < c.attrib[Attrib.IQ]
          + c.attrib[Attrib.PIETY] + c.charlev) {
        battlerc[(random() % 4) + 1].identifi = true;
      }
      con.gotoxy(1, 17 + pi);
      con.write(String(pi + 1));
      con.write(" ");
      con.write(c.name);
      con.gotoxy(19, 17 + pi);
      con.write(scn.alignNames[c.align].slice(0, 1));
      con.write("-");
      con.write(scn.classNames[c.cclass].slice(0, 3));
      const ac = c.armorcl - g.acmod2 - battlerc[0].temp04[pi].armorcl;
      if (ac >= 0) con.writeNum(ac, 3);
      else if (ac > -10) {
        con.write(" -");
        con.writeNum(Math.abs(ac), 1);
      } else con.write(" LO");
      con.writeNum(c.hpleft, 5);
      const net = c.healpts - c.lostxyl[0];
      con.write(net === 0 ? " " : net < 0 ? "-" : "+");
      // PRSTATUS (WC044 silenced display)
      statusok = statusok || c.status < Status.DEAD;
      if (c.status === Status.OK) {
        if (battlerc[0].temp04[pi].inaudcnt > 0) con.write("SILENC");
        else if (c.lostxyl[0] > 0) con.write("POISON");
        else con.writeNum(c.hpmax, 4);
      } else {
        con.write(scn.statusNames[c.status]);
      }
    }
    if (!statusok) throw new ExitCombat();
  };

  // ======================= ENATTACK (monster AI) ==========================

  const enattack = async (): Promise<void> => {
    // ADVANCE
    const advstren = [0, 0, 0, 0, 0];
    for (let gi = 1; gi < 5; gi++) {
      for (let ex = 0; ex < battlerc[gi].alivecnt; ex++) {
        if (battlerc[gi].temp04[ex].status === Status.OK) {
          advstren[gi] += battlerc[gi].temp04[ex].hpleft
            - 3 * (battlerc[gi].b.magspels + battlerc[gi].b.prispels);
        }
      }
      advstren[gi] = Math.max(1, Math.min(advstren[gi], 1000));
    }
    for (let gi = 4; gi > 1; gi--) {
      if (battlerc[gi].alivecnt > 0) {
        if ((random() % 100) <= 30
            + Math.floor((20 * advstren[gi]) / advstren[gi - 1])) {
          con.gotoxy(1, 15 - gi);
          con.write("THE ");
          con.write(battlerc[gi].identifi
            ? battlerc[gi].b.namePl : battlerc[gi].b.nameUnknownPl);
          con.write(" ADVANCE!");
          await g.pause1();
          [advstren[gi], advstren[gi - 1]] =
            [advstren[gi - 1], advstren[gi]];
          [battlerc[gi], battlerc[gi - 1]] =
            [battlerc[gi - 1], battlerc[gi]];
        }
      }
    }
    con.clrrect(1, 11, 38, 4);

    const canattck = (charx: number, groupi: number): boolean =>
      !g.charactr[charx].wepvsty2[1][battlerc[groupi].b.cclass]
      || (random() % 100) < 50;

    for (let groupi = 1; groupi < 5; groupi++) {
      if (battlerc[groupi].alivecnt <= 0) continue;
      for (let enemyx = 0; enemyx < battlerc[groupi].alivecnt; enemyx++) {
        const a = battlerc[groupi].temp04[enemyx];
        if (a.status === Status.OK && surprise !== 1) {
          a.agility = (random() % 8) + 2;
          let charx: number;
          if (g.partycnt === 1) {
            charx = 0;
          } else {
            charx = g.partycnt - 1;
            while (battlerc[0].temp04[charx].status >= Status.DEAD) {
              charx -= 1;
            }
            charx = random() % (charx + 1);
          }
          a.victim = charx;
          a.spellhsh = 0;
          let attcktyp = 0;
          if (canattck(charx, groupi)) {
            const b = battlerc[groupi].b;
            // ENEMYSPL (WC023: not in surprise round)
            if (surprise === 0 && b.magspels > 0
                && (random() % 100) < 75) {
              let spelllev = b.magspels;
              while (spelllev > 1 && (random() % 100) > 70) spelllev -= 1;
              const twothird = (random() % 100) > 33;
              if (random() % (battlerc[groupi].alivecnt + 2) === 0) {
                b.magspels -= 1;
              }
              attcktyp = ({
                1: twothird ? KATINO : HALITO,
                2: twothird ? DILTO : HALITO,
                3: twothird ? MOLITO : MAHALITO,
                4: twothird ? DALTO : LAHALITO,
                5: twothird ? LAHALITO : MADALTO,
                6: MADALTO,           // WC021 (was ZILWAN)
                7: TILTOWAI,
              } as Record<number, number>)[
                Math.max(1, Math.min(spelllev, 7))];
            }
            if (surprise === 0 && attcktyp === 0 && b.prispels > 0
                && (random() % 100) < 75) {
              const twothird = (random() % 100) > 33;
              if (random() % (battlerc[groupi].alivecnt + 2) === 0) {
                b.prispels -= 1;
              }
              attcktyp = ({
                1: BADIOS,
                2: MONTINO,
                3: twothird ? BADIOS : BADIAL,
                4: BADIAL,
                5: twothird ? BADIALMA : BADI,
                6: twothird ? LORTO : MABADI,
                7: MABADI,
              } as Record<number, number>)[
                Math.max(1, Math.min(b.prispels, 7))];
            }
            if (surprise === 0 && attcktyp === 0
                && b.breathe > 0 && (random() % 100) < 60) {
              attcktyp = -3;          // BREATHES
            }
            if (surprise === 0 && attcktyp === 0 && b.sppc[SP_CALL]
                && battlerc[groupi].alivecnt < 5
                && (random() % 100) < 75) {
              attcktyp = -4;          // YELLHELP (WC046)
            }
            if (attcktyp === 0 && b.sppc[SP_RUN]
                && g.base12Mystreng > g.enstreng
                && (random() % 100) < 65) {
              attcktyp = -2;          // RUNENMY
            }
            if (attcktyp > 0
                && g.charactr[charx].wepvsty3[1][EL_MAGIC]) {
              a.agility = -1;
            }
            if (attcktyp === 0) {
              if (enemyx <= 4 - groupi
                  || (60 - 10 * groupi) <= (random() % 100)) {
                charx = charx % 3;
                if (canattck(charx, groupi)) {
                  attcktyp = -1;
                  a.victim = charx;
                } else {
                  a.agility = -1;
                }
              }
            }
          }
          a.spellhsh = attcktyp;
        } else {
          a.agility = -1;
        }
      }
    }
  };

  // ======================= CACTION (player orders) ========================

  const caction = async (): Promise<void> => {
    // DOSUPRIS
    con.clrrect(13, 6, 26, 4);
    con.clrrect(1, 11, 38, 4);
    con.gotoxy(1, 12);
    if (surprise === 1) con.write("YOU SURPRISED THE MONSTERS!");
    else if (surprise === 2) con.write("THE MONSTERS SURPRISED YOU!");
    if (surprise !== 0) {
      await g.pause2();
      await g.pause2();
    }

    const splgrcnt = [0, 0, 0, 0, 0, 0];

    const whichgrp = async (mycharx: number, solicit: string,
                            spellhsh: number): Promise<void> => {
      if (battlerc[2].alivecnt === 0) {
        battlerc[0].temp04[mycharx].victim = 1;
        battlerc[0].temp04[mycharx].spellhsh = spellhsh;
        return;
      }
      con.gotoxy(26 - Math.floor(solicit.length / 2), 8);
      con.write(solicit);
      for (;;) {
        await g.getkey();
        if ((g.inchar >= "1" && g.inchar < "5") || g.inchar === CR) break;
      }
      if (g.inchar === CR) {
        battlerc[0].temp04[mycharx].spellhsh = -999;
        return;
      }
      const grp = g.inchar.charCodeAt(0) - 48;
      if (battlerc[grp].alivecnt === 0) {
        battlerc[0].temp04[mycharx].spellhsh = -999;
        return;
      }
      battlerc[0].temp04[mycharx].victim = grp;
      battlerc[0].temp04[mycharx].spellhsh = spellhsh;
      con.clrrect(13, 8, 26, 2);
    };

    const useitem = async (mycharx: number): Promise<void> => {
      const c = g.charactr[mycharx];
      if (!c.possessions.length) return;
      // DSPITEMS
      con.clrrect(1, 11, 38, 4);
      const buseable = new Array<boolean>(9).fill(false);
      let itemcnt = 0;
      c.possessions.forEach((poss, i) => {
        const px = i + 1;
        const obj = scn.objects[poss.eqindex];
        con.gotoxy(1 + 19 * ((px - 1) % 2), 11 + Math.floor((px - 1) / 2));
        if (obj.spellpwr > 0
            && (obj.objtype === ObjType.SPECIAL || poss.equipped)) {
          itemcnt += 1;
          buseable[px] = true;
          con.write(String(px));
          con.write(") ");
          con.write(poss.identified ? obj.name : obj.nameUnknown);
        }
      });
      if (itemcnt === 0) return;
      con.gotoxy(13, 8);
      con.write("WHICH ITEM (RETURN EXITS)?");
      let px: number;
      for (;;) {
        await g.getkey();
        if (g.inchar === CR) return;
        px = g.inchar.charCodeAt(0) - 48;
        if (px > 0 && px <= c.possessions.length && buseable[px]) break;
      }
      const poss = c.possessions[px - 1];
      const obj = scn.objects[poss.eqindex];
      con.clrrect(13, 6, 26, 4);
      const spellhsh = H(scn.spellName[obj.spellpwr]);
      const target = scn.spellTarget[obj.spellpwr];

      const chgitem = (): void => {
        if ((random() % 100) >= obj.chgchanc) return;
        poss.eqindex = obj.changeto;
        poss.identified = false;
      };

      if (target === 0) {      // GENERIC
        battlerc[0].temp04[mycharx].spellhsh = spellhsh;
        battlerc[0].temp04[mycharx].victim = -1;
        chgitem();
      } else if (target === 1) {    // PERSON
        con.gotoxy(15, 8);
        con.write("USE ITEM ON PERSON # ?");
        for (;;) {
          await g.getkey();
          if (g.inchar >= "1"
              && g.inchar <= String.fromCharCode(48 + g.partycnt)) break;
        }
        battlerc[0].temp04[mycharx].victim =
          g.inchar.charCodeAt(0) - 49;
        battlerc[0].temp04[mycharx].spellhsh = spellhsh;
        chgitem();
      } else {                 // GROUP
        await whichgrp(mycharx, "USE ITEM ON WHAT GROUP # ?", spellhsh);
        chgitem();
      }
    };

    const getspell = async (mycharx: number): Promise<void> => {
      con.gotoxy(13, 8);
      con.write("SPELL NAME ? >");
      const spellnam = await con.getline();
      if (!spellnam) return;
      const spellcst = H(spellnam);
      con.clrrect(13, 8, 26, 1);

      const castchk = (spelli: number, spellgr: number): void => {
        const c = g.charactr[mycharx];
        if (c.spellsKnown[spelli]) {
          if (spelli < 22 && c.magesp[spellgr - 1] > 0) {
            splgrcnt[mycharx] = spellgr;
          } else if (c.priestsp[spellgr - 1] > 0) {
            splgrcnt[mycharx] = spellgr + 10;
          }
        }
        con.gotoxy(13, 9);
        if (splgrcnt[mycharx] > 0) return;
        if (c.spellsKnown[spelli]) con.write("SPELL POINTS EXHAUSTED");
        else con.write("YOU DO NOT KNOW THAT SPELL");   // WC029
        throw new ExitGetSpell();
      };

      try {
        for (let spellx = 1; spellx <= 50; spellx++) {
          if (spellcst === H(scn.spellName[spellx])) {
            const grp = scn.spellGroup[spellx];
            const tgt = scn.spellTarget[spellx];
            if (tgt === 0) {
              castchk(spellx, grp);
              battlerc[0].temp04[mycharx].spellhsh = spellcst;
              battlerc[0].temp04[mycharx].victim = -1;
            } else if (tgt === 1) {
              castchk(spellx, grp);
              con.gotoxy(13, 8);
              con.write(" CAST SPELL ON PERSON # ?");
              for (;;) {
                await g.getkey();
                if (g.inchar >= "1" && g.inchar
                    <= String.fromCharCode(48 + g.partycnt)) break;
              }
              battlerc[0].temp04[mycharx].victim =
                g.inchar.charCodeAt(0) - 49;
              battlerc[0].temp04[mycharx].spellhsh = spellcst;
              con.clrrect(13, 8, 26, 1);
            } else {
              castchk(spellx, grp);
              await whichgrp(mycharx, "CAST SPELL ON GROUP # ?", spellcst);
            }
            return;
          }
        }
      } catch (e) {
        if (e instanceof ExitGetSpell) {
          await g.pause1();
          return;
        }
        throw e;
      }
    };

    const runaway = async (): Promise<void> => {
      con.clrrect(13, 6, 26, 4);
      let temp = 38 - 3 * g.mazelev;
      if (g.partycnt < 4) temp += 20 - 5 * g.partycnt;
      if (g.base12Mystreng > g.enstreng) temp += 20;
      if (g.mazelev === 10) temp = -1;
      if ((random() % 100) > temp) {
        for (let t = 0; t < g.partycnt; t++) {
          battlerc[0].temp04[t].agility = -1;
        }
        throw new ExitCaction();    // RUNFAILD
      }
      for (let t = 1; t < 5; t++) {
        battlerc[t].alivecnt = 0;
        battlerc[t].enmycnt = 0;
      }
      g.xgoto = XGoto.XREWARD2;
      donefigh = true;
      throw new ExitCutil();
    };

    let mycharx = 0;
    while (mycharx < g.partycnt) {
      for (;;) {
        if (battlerc[0].temp04[mycharx].status === Status.OK
            && surprise !== 2) {
          battlerc[0].temp04[mycharx].spellhsh = -999;
          while (battlerc[0].temp04[mycharx].spellhsh === -999) {
            const c = g.charactr[mycharx];
            let agil1ten = random() % 10;
            agil1ten += ({ 3: 3, 4: 2, 5: 2, 6: 1, 7: 1, 15: -1,
              16: -2, 17: -3, 18: -4 } as Record<number, number>)[
              c.attrib[Attrib.AGILITY]] ?? 0;
            // WC030: unarmed ninja initiative bonus
            if (c.cclass === CClass.NINJA) {
              if (!c.possessions.some((p) => p.equipped)) {
                agil1ten -= Math.floor(c.charlev / 3);
              }
            }
            agil1ten = Math.max(1, Math.min(agil1ten, 10));
            battlerc[0].temp04[mycharx].agility = agil1ten;
            con.gotoxy(13, 6);
            con.write(c.name);
            con.write("'S OPTIONS");
            con.gotoxy(13, 8);
            if (mycharx < 3) con.write("F)IGHT  ");
            if (surprise === 0) con.write("S)PELL  P)ARRY");
            else con.write("P)ARRY");       // WC023
            con.gotoxy(13, 9);
            con.write("R)UN    U)SE    ");
            const bdispell =
              c.cclass === CClass.PRIEST
              || (c.cclass === CClass.LORD && c.charlev > 8)
              || (c.cclass === CClass.BISHOP && c.charlev > 3);
            if (bdispell) con.write("D)ISPEL  ");   // WC002
            for (;;) {
              await g.getkey();
              if (["F", "S", "P", "U", "D", "R", "B"]
                .includes(g.inchar)) break;
            }
            con.clrrect(13, 8, 26, 2);
            splgrcnt[mycharx] = 0;
            if (g.inchar === "D") {
              if (bdispell) {
                await whichgrp(mycharx, "DISPEL WHICH GROUP # ?", -5);
              }
            } else if (g.inchar === "R") {
              await runaway();
            } else if (g.inchar === "F") {
              if (mycharx < 3) {
                await whichgrp(mycharx, "FIGHT AGAINST GROUP # ?", -1);
              }
            } else if (g.inchar === "P") {
              battlerc[0].temp04[mycharx].spellhsh = 0;
              battlerc[0].temp04[mycharx].agility = -1;
            } else if (g.inchar === "S") {
              if (surprise === 0) await getspell(mycharx);   // WC023
            } else if (g.inchar === "U") {
              await useitem(mycharx);
              con.clrrect(1, 11, 38, 4);
            } else if (g.inchar === "B") {
              if (mycharx > 0) {
                battlerc[0].temp04[mycharx].spellhsh = -100;
              }
            }
            con.clrrect(13, 6, 26, 4);
          }
          if (battlerc[0].temp04[mycharx].spellhsh === -100) {
            mycharx = -1;
          }
        } else {
          battlerc[0].temp04[mycharx].agility = -1;
        }
        mycharx += 1;
        if (mycharx === g.partycnt) break;
      }
      if (surprise !== 2) {
        con.gotoxy(14, 6);
        con.write("PRESS [RETURN] TO FIGHT,");
        con.gotoxy(25, 7);
        con.write("OR");
        con.gotoxy(14, 8);
        con.write("GO B)ACK TO REDO OPTIONS");
        for (;;) {
          await g.getkey();
          if (g.inchar === CR || g.inchar === "B") break;
        }
        if (g.inchar === "B") mycharx = 0;
      }
      con.clrrect(13, 6, 26, 4);
      con.clrrect(1, 11, 38, 4);
    }

    for (let mx = 0; mx < g.partycnt; mx++) {
      if (splgrcnt[mx] > 0) {
        if (splgrcnt[mx] > 10) {
          g.charactr[mx].priestsp[splgrcnt[mx] - 11] -= 1;
        } else {
          g.charactr[mx].magesp[splgrcnt[mx] - 1] -= 1;
        }
      }
    }
  };

  // ======================= MELEE / SWINGASW / CASTASPE ====================

  const melee = async (): Promise<void> => {
    const armattk = (): void => {
      con.write(["SWINGS", "THRUSTS", "STABS", "SLASHES", "CHOPS"]
        [random() % 5]);
    };

    const ripbitcl = (): void => {
      con.write(["TEARS", "RIPS", "GNAWS", "BITES", "CLAWS"]
        [random() % 5]);
    };

    const unaffect = async (groupi: number, chari: number,
                            hitdam: number): Promise<void> => {
      con.clrrect(1, 12, 38, 3);
      const slot = battlerc[groupi].temp04[chari];
      if (slot.status >= Status.DEAD) return;
      con.gotoxy(1, 12);
      prname(groupi, chari);
      if (groupi !== 0) {
        if (battlerc[groupi].b.unaffct > (random() % 100)) hitdam = 0;
      }
      if (hitdam === 0) {
        con.write("IS UNAFFECTED!");
      } else {
        con.write("TAKES ");
        con.writeNum(hitdam, 4);
        con.write(" DAMAGE");
        slot.hpleft -= hitdam;
        if (slot.hpleft <= 0) {
          slot.hpleft = 0;
          slot.status = Status.DEAD;
          con.gotoxy(1, 14);
          prname(groupi, chari);
          con.write(groupi ? "DIES!" : "IS SLAIN!");
        }
      }
      await g.pause1();
    };

    const isisnot = async (groupi: number, chari: number, isnotchn: number,
                           sdamtype: string, damtype: number): Promise<void> => {
      con.gotoxy(1, 13);
      prname(groupi, chari);
      const slot = battlerc[groupi].temp04[chari];
      if ((random() % 100) < isnotchn) {
        con.write("IS NOT ");
      } else {
        con.write("IS ");
        if (damtype === 0) slot.status = Status.PLYZE;   // WC014
        else if (damtype === 1) slot.inaudcnt = (random() % 4) + 2;
        else if (damtype === 2) {
          slot.status = Status.DEAD;
          slot.hpleft = 0;
        } else if (damtype === 3) slot.status = Status.ASLEEP;
      }
      con.write(sdamtype);
      await g.pause1();
      con.clrrect(1, 13, 38, 1);
    };

    const hitprob = (hitp: number): void => {   // WC018
      con.write("WITH A HIT PROB OF ");
      con.writeNum((20 - hitp) * 5, 2);
      con.write("%");
    };

    const dam2me = async (batg: number, bati: number,
                          victim: number): Promise<void> => {
      if (battlerc[0].temp04[victim].status >= Status.DEAD) return;
      const b = battlerc[batg].b;
      prname(batg, bati);
      // ATTKSTRG
      if ([0, 1, 2, 3, 4, 5, 10, 11].includes(b.cclass)) armattk();
      else if ([6, 8, 12, 13].includes(b.cclass)) ripbitcl();
      else if ((random() % 2) === 1) ripbitcl();
      else armattk();
      con.write(" AT");
      con.gotoxy(1, 12);
      con.write(g.charactr[victim].name);
      const myvictim = victim;
      const vs = battlerc[0].temp04[myvictim];
      if (vs.status >= Status.DEAD) return;
      const parry = battlerc[batg].temp04[
        Math.min(myvictim, 9)].spellhsh === 0 ? 1 : 0;
      let hpcalcpc = 20 - g.charactr[myvictim].armorcl
        - b.hprecRec.level + g.acmod2 + vs.armorcl + 2 * parry;
      hpcalcpc = Math.max(1, Math.min(hpcalcpc, 19));
      let hpdamage = 0;
      let hitscnt = 0;
      con.write(" ");
      hitprob(hpcalcpc);
      con.gotoxy(1, 13);
      for (let recsi = 0; recsi < b.recsn; recsi++) {
        if ((random() % 20) >= hpcalcpc) {
          hpdamage += calchp(b.recs[recsi]);
          hitscnt += 1;
        }
      }
      if (vs.status === Status.ASLEEP) hpdamage *= 2;
      if (hpdamage === 0) {
        con.write("AND MISSES!");
      } else {
        con.write("AND HITS ");
        con.writeNum(hitscnt, 3);
        con.write(" TIMES FOR ");
        con.writeNum(hpdamage, 3);
        con.write(" DAMAGE");
        // CASEDAMG
        const c = g.charactr[myvictim];

        const result = async (attk0123: number, stonflag: number,
                              poisston: number,
                              damstr: string): Promise<void> => {
          if ((random() % 20) > c.luckskil[stonflag]) return;
          if (attk0123 === 3) {
            const chancbad = Math.min(b.hprecRec.level * 2, 50);
            if ((random() % 100) > chancbad) return;
          }
          if (poisston > 0 && c.wepvsty3[1][poisston]) return;
          if (c.status >= Status.DEAD) return;
          con.clrrect(1, 14, 38, 1);
          con.gotoxy(1, 14);
          prname(0, myvictim);
          con.write("IS ");
          con.write(damstr);
          if (attk0123 === 0) {
            if (vs.status < Status.STONED) vs.status = Status.STONED;
          } else if (attk0123 === 1) {
            c.lostxyl[0] = 1;
          } else if (attk0123 === 2) {
            if (vs.status < Status.PLYZE) vs.status = Status.PLYZE;
          } else if (attk0123 === 3) {
            vs.status = Status.DEAD;
            vs.hpleft = 0;
          }
          await g.pause1();
        };

        if (b.sppc[SP_POISON]) await result(1, 0, EL_POISON, "POISONED");
        if (b.sppc[SP_PLYZE]) await result(2, 0, 0, "PARALYZED");
        if (b.sppc[SP_STONE]) await result(0, 1, EL_STONE, "STONED");
        if (b.drainamt > 0) {
          // DRAINLEV (WC027: only once per combat)
          if (!(drained[myvictim] || c.wepvsty3[1][EL_DRAIN])) {
            c.charlev -= b.drainamt;
            con.gotoxy(1, 14);
            con.clrrect(1, 14, 38, 1);
            con.writeNum(b.drainamt, 2);
            con.write(b.drainamt === 1 ? " LEVEL" : " LEVELS");
            con.write(" ARE DRAINED!");
            if (c.charlev < 1) {
              c.charlev = 0;
              vs.hpleft = 0;
              vs.status = Status.LOST;
            } else {
              c.hpmax = Math.floor(c.hpmax / Math.max(c.maxlevac, 1))
                * c.charlev;
              c.maxlevac = c.charlev;
              if (c.hpleft > c.hpmax) c.hpleft = c.hpmax;
              drained[myvictim] = true;
            }
            await g.pause1();
          }
        }
        if (b.sppc[SP_CRIT]) await result(3, 0, 0, "CRITICALLY HIT");
      }
      vs.hpleft -= hpdamage;
      if (vs.hpleft <= 0) {
        con.clrrect(1, 14, 38, 1);
        con.gotoxy(1, 14);
        con.write(g.charactr[myvictim].name);
        con.write(" IS SLAIN!");
        vs.hpleft = 0;
        if (vs.status < Status.DEAD) vs.status = Status.DEAD;
      }
    };

    const dam2enmy = async (bati: number, victim: number): Promise<void> => {
      if (victim < 1 || battlerc[victim].alivecnt === 0) return;
      const singlex = bati % battlerc[victim].alivecnt;
      const slot = battlerc[victim].temp04[singlex];
      if (slot.status >= Status.DEAD) return;
      const c = g.charactr[bati];
      prname(0, bati);
      armattk();
      con.write(" AT A");
      con.gotoxy(1, 12);
      prname(victim, bati);
      let hpcalcpc = 21 - battlerc[victim].b.ac - c.hpcalcmd
        + slot.armorcl + (3 * victim - 6);   // WC015
      hpcalcpc = Math.max(1, Math.min(hpcalcpc, 19));
      let hpdamage = 0;
      let hitscnt = 0;
      hitprob(hpcalcpc);   // WC018
      con.gotoxy(1, 13);
      for (let i = 0; i < c.swingcnt; i++) {
        if ((random() % 20) >= hpcalcpc) {
          hpdamage += calchp(c.hpdamrc);
          hitscnt += 1;
        }
      }
      if (slot.status === Status.ASLEEP) hpdamage *= 2;
      if (c.wepvstyp[battlerc[victim].b.cclass]) hpdamage *= 2;
      if (hpdamage === 0) {
        con.write("AND MISSES");
      } else {
        con.write("AND HITS ");
        con.writeNum(hitscnt, 3);
        con.write(" TIMES FOR ");
        con.writeNum(hpdamage, 3);
        con.write(" DAMAGE!");
      }
      slot.hpleft -= hpdamage;
      if (c.crithitm && hpdamage > 0) {
        const tempx = Math.min(c.charlev * 2, 50);
        if ((random() % 100) < tempx) {
          if ((random() % 35) > battlerc[victim].b.hprecRec.level + 10) {
            con.gotoxy(1, 14);
            con.write("A CRITICAL HIT!");   // WC008
            slot.hpleft = 0;
            await g.pause1();
            con.clrrect(1, 14, 38, 1);
          }
        }
      }
      if (slot.hpleft <= 0) {
        con.gotoxy(1, 14);
        prname(0, bati);
        con.write("KILLS ONE!");
        slot.hpleft = 0;
        slot.status = Status.DEAD;
      }
    };

    const dofight = async (batg: number, bati: number,
                           victim: number): Promise<void> => {
      if (batg === 0) await dam2enmy(bati, victim);
      else await dam2me(batg, bati, victim);
    };

    const yellhelp = (batg: number, bati: number): void => {
      con.write("CALLS FOR HELP!");
      con.gotoxy(1, 12);
      if (battlerc[batg].alivecnt === 9) {
        con.write("BUT NONE COMES!");
        return;
      }
      if ((random() % 200) > 10 * battlerc[batg].b.hprecRec.level) {
        con.write("BUT NONE COMES!");
        return;
      }
      con.write("AND IS HEARD!");
      const yh = battlerc[batg].alivecnt;
      battlerc[batg].alivecnt = yh + 1;
      battlerc[batg].enmycnt += 1;
      const slot = battlerc[batg].temp04[yh];
      slot.agility = -1;
      slot.spellhsh = 0;
      slot.inaudcnt = battlerc[batg].temp04[bati].inaudcnt;
      slot.armorcl = 0;
      slot.hpleft = calchp(battlerc[batg].b.hprecRec);
      slot.status = Status.OK;
    };

    const dorun = (batg: number, bati: number): void => {
      con.write("FLEES!");
      battlerc[batg].enmycnt -= 1;
      battlerc[batg].temp04[bati].status = Status.DEAD;
      battlerc[batg].temp04[bati].hpleft = 0;
    };

    const dodispel = (bati: number, victim: number): void => {
      con.write("DISPELS!");   // WC002
      const c = g.charactr[bati];
      let dispcalc = 50 + 5 * c.charlev
        - 10 * battlerc[victim].b.hprecRec.level;
      if (c.cclass === CClass.LORD) dispcalc -= 40;
      else if (c.cclass === CClass.BISHOP) dispcalc -= 20;
      let displcnt = 0;
      for (let charx = 0; charx < battlerc[victim].alivecnt; charx++) {
        const slot = battlerc[victim].temp04[charx];
        if (slot.status < Status.DEAD) {      // WC011
          if ((random() % 100) < dispcalc) {
            if (battlerc[victim].b.cclass === 10) {
              displcnt += 1;
              battlerc[victim].enmycnt -= 1;
              slot.status = Status.DEAD;
              slot.hpleft = 0;
            }
          }
        }
      }
      con.gotoxy(1, 12);
      if (displcnt === 0) con.write("TO NO AVAIL!");
      else if (displcnt === 1) con.write("1 DISSOLVES!");
      else {
        con.writeNum(displcnt, 1);
        con.write(" DISSOLVE!");
      }
    };

    const dobreath = async (batg: number, bati: number): Promise<void> => {
      con.write("BREATHES!");
      for (let charx = 0; charx < g.partycnt; charx++) {
        if (battlerc[0].temp04[charx].status < Status.DEAD) {
          con.clrrect(1, 12, 38, 3);
          con.gotoxy(1, 12);
          let hitdam = Math.floor(
            battlerc[batg].temp04[bati].hpleft / 2);
          const c = g.charactr[charx];
          if ((random() % 20) >= c.luckskil[3]) {
            hitdam = Math.floor((hitdam + 1) / 2);
          }
          if (c.wepvsty3[1][battlerc[batg].b.breathe]) {
            hitdam = Math.floor((hitdam + 1) / 2);
          }
          await unaffect(0, charx, hitdam);
        }
      }
    };

    // ---- CASTASPE ---------------------------------------------------

    const castaspe = async (batg: number, bati: number): Promise<void> => {
      const modac = (groupi: number, acmod: number, charf: number,
                     charl: number): void => {
        for (let x = charf; x <= charl; x++) {
          battlerc[groupi].temp04[x].armorcl += acmod;
        }
      };

      const dohealSp = (groupi: number, chari: number, hitcnt: number,
                        hitrange: number): void => {
        const points = calchp(hprec(hitcnt, hitrange, 0));
        const slot = battlerc[groupi].temp04[chari];
        slot.hpleft += points;
        if (g.charactr[chari].hpmax < slot.hpleft) {
          slot.hpleft = g.charactr[chari].hpmax;
        }
        prname(groupi, chari);
        if (g.charactr[chari].hpmax === slot.hpleft) {
          con.write("IS FULLY HEALED");
        } else {
          con.write("IS PARTIALLY HEALED");
        }
      };

      const dohits = async (groupi: number, chari: number, hitcnt: number,
                            hitrange: number): Promise<void> => {
        let points = calchp(hprec(hitcnt, hitrange, 0));
        if (groupi > 0 && battlerc[groupi].b.unaffct > 0) {
          if ((random() % 100) < battlerc[groupi].b.unaffct) points = 0;
        }
        await unaffect(groupi, chari, points);
      };

      const hitgroup = async (groupi: number, hitsx: number, hitsr: number,
                              temp99i: number): Promise<void> => {
        if (battlerc[groupi].alivecnt > 0) {
          for (let chari = 0; chari < battlerc[groupi].alivecnt; chari++) {
            const resist = groupi === 0
              ? g.charactr[chari].wepvsty3[1]
              : battlerc[groupi].b.wepvsty3;
            if (resist[temp99i]) {
              await dohits(groupi, chari, Math.floor(hitsx / 2) + 1, hitsr);
            } else {
              await dohits(groupi, chari, hitsx, hitsr);
            }
          }
        }
      };

      prname(batg, bati);
      con.write("CASTS ");   // WC020
      let castgr: number;
      let casti: number;
      let spell: number;
      if (batg === 0) {
        castgr = battlerc[0].temp04[bati].victim;
        casti = 0;
        if (castgr > 0 && castgr < 5 && battlerc[castgr].alivecnt > 0) {
          casti = bati % battlerc[castgr].alivecnt;
        }
        spell = battlerc[0].temp04[bati].spellhsh;
      } else {
        castgr = 0;
        casti = battlerc[batg].temp04[bati].victim;
        spell = battlerc[batg].temp04[bati].spellhsh;
      }
      // SHOWMP (WC020)
      for (let sid = 1; sid <= 50; sid++) {
        if (H(scn.spellName[sid]) === spell) {
          con.write(scn.spellName[sid]);
          break;
        }
      }
      if (battlerc[batg].temp04[bati].inaudcnt > 0) {
        con.gotoxy(1, 12);
        con.write("WHICH FAILS TO BECOME AUDIBLE!");
        return;
      }
      if (g.fizzles > 0) {
        con.gotoxy(1, 12);
        con.write("WHICH FIZZLES OUT");
        return;
      }
      con.gotoxy(1, 12);

      const doslept = async (): Promise<void> => {
        for (let cx = 0; cx < battlerc[castgr].alivecnt; cx++) {
          if (battlerc[castgr].temp04[cx].status < Status.ASLEEP) {
            if (castgr > 0) {
              if (battlerc[castgr].b.sppc[SP_SLEEP]) {
                await isisnot(castgr, cx,
                  20 * battlerc[castgr].b.hprecRec.level, "SLEPT", 3);
              }
            } else {
              await isisnot(castgr, cx,
                20 * g.charactr[cx].charlev, "SLEPT", 3);
            }
          }
        }
      };

      const dohold = async (): Promise<void> => {
        for (let cx = 0; cx < battlerc[castgr].alivecnt; cx++) {
          if (battlerc[castgr].temp04[cx].status <= Status.ASLEEP) {
            if (castgr === 0) {
              await isisnot(castgr, cx,
                50 + 10 * g.charactr[cx].charlev, "HELD", 0);
            } else {   // WC014: 5 * level
              await isisnot(castgr, cx,
                50 + 5 * battlerc[castgr].b.hprecRec.level, "HELD", 0);
            }
          }
        }
      };

      const dosilenc = async (): Promise<void> => {
        for (let cx = 0; cx < battlerc[castgr].alivecnt; cx++) {
          if (castgr === 0) {
            await isisnot(castgr, cx,
              100 - 5 * g.charactr[cx].luckskil[4], "SILENCED", 1);
          } else {
            await isisnot(castgr, cx,
              10 * battlerc[castgr].b.hprecRec.level, "SILENCED", 1);
          }
        }
      };

      const doslain = async (groupi: number, chari: number): Promise<void> => {
        const chnotsln = groupi === 0
          ? g.charactr[chari].charlev
          : battlerc[groupi].b.hprecRec.level;
        await isisnot(groupi, chari, 10 * chnotsln, "SLAIN", 2);
      };

      const hammaham = async (mahamflg: number): Promise<void> => {
        if (mahamflg === 8) con.write("MA");   // WC006
        con.write("HAMAN IS INTONED AND...");
        await g.pause2();
        con.gotoxy(1, 13);
        const c = g.charactr[bati];
        if (c.charlev < 13) {
          con.write("FAILS!");
          return;
        }
        c.charlev -= 1;
        drained[bati] = true;
        const roll = random() % (3 * mahamflg);    // WC006
        if ([0, 1, 2, 3, 4, 5].includes(roll)) {
          con.write("DIALKO'S PARTY 3 TIMES");
          for (let t1 = 0; t1 < g.partycnt; t1++) {
            const slot = battlerc[0].temp04[t1];
            if (slot.status < Status.DEAD) {
              slot.status = Status.OK;
              slot.inaudcnt = 0;
              slot.hpleft += calchp(hprec(9, 8, 0));
              if (slot.hpleft > g.charactr[t1].hpmax) {
                slot.hpleft = g.charactr[t1].hpmax;
              }
            }
          }
        } else if ([7, 8, 9, 10, 11].includes(roll)) {
          con.write("SILENCES MONSTERS!");
          for (let t1 = 1; t1 < 4; t1++) {
            for (let t2 = 0; t2 < battlerc[t1].alivecnt; t2++) {
              battlerc[t1].temp04[t2].inaudcnt = 5 + (random() % 5);
            }
          }
        } else if ([12, 13, 22, 23].includes(roll)) {
          con.write("ZAPS MONSTER MAGIC RESISTANCE!");
          for (let t1 = 1; t1 < 4; t1++) battlerc[t1].b.unaffct = 0;
        } else if ([14, 20, 21].includes(roll)) {
          con.write("DESTROYS MONSTERS!");
          for (let t1 = 1; t1 < 5; t1++) {
            for (let t2 = 0; t2 < battlerc[t1].alivecnt; t2++) {
              battlerc[t1].temp04[t2].status = Status.DEAD;
              battlerc[t1].temp04[t2].hpleft = 0;
            }
            battlerc[t1].alivecnt = 0;
          }
        } else if ([6, 15, 19].includes(roll)) {
          con.write("HEALS PARTY!");
          for (let t1 = 0; t1 < g.partycnt; t1++) {
            const slot = battlerc[0].temp04[t1];
            if (slot.status < Status.DEAD) {
              slot.status = Status.OK;
              slot.inaudcnt = 0;
              slot.hpleft = g.charactr[t1].hpmax;
            }
          }
        } else if (roll === 17) {
          con.write("SHIELDS PARTY");
          for (let t1 = 0; t1 < g.partycnt; t1++) {
            if (g.charactr[t1].armorcl > -10) {
              g.charactr[t1].armorcl = -10;
            }
          }
        } else if ([16, 18].includes(roll)) {
          con.write("RESURRECTS AND ");   // WC035
          for (let t1 = 0; t1 < g.partycnt; t1++) {
            if (battlerc[0].temp04[t1].status !== Status.LOST) {
              battlerc[0].temp04[t1].status = Status.OK;
            }
          }
          con.write("HEALS PARTY!");
          for (let t1 = 0; t1 < g.partycnt; t1++) {
            const slot = battlerc[0].temp04[t1];
            if (slot.status < Status.DEAD) {
              slot.status = Status.OK;
              slot.inaudcnt = 0;
              slot.hpleft = g.charactr[t1].hpmax;
            }
          }
        }
        if ((random() % Math.max(c.charlev, 1)) === 5) {
          con.gotoxy(1, 14);
          con.write("BUT HIS SPELL BOOKS ARE MANGLED!");
          for (let si = 1; si <= 50; si++) {
            if ((random() % 100) > 50) c.spellsKnown[si] = false;
          }
        }
      };

      const sloktofe = (): void => {
        if ((random() % 100) > 2 * g.charactr[bati].charlev) {
          con.gotoxy(1, 13);
          con.write("LOKTOFEIT FAILS!");
          return;
        }
        for (let tx = 0; tx < g.partycnt; tx++) {
          g.charactr[tx].possessions = [];
          g.charactr[tx].gold %= 10000;
        }
        g.xgoto = XGoto.XCHK4WIN;
        g.con.write("\x0c");
        g.con.textmode();
        throw new ExitCombat();
      };

      const smakanit = async (): Promise<void> => {
        for (let gi = 1; gi < 5; gi++) {
          if (battlerc[gi].alivecnt > 0) {
            con.gotoxy(1, 13);
            con.write(battlerc[gi].identifi
              ? battlerc[gi].b.namePl : battlerc[gi].b.nameUnknownPl);
            if (battlerc[gi].b.cclass === 10) {
              con.write(" ARE UNAFFECTED!");
            } else if (battlerc[gi].b.hprecRec.level > 7) {
              con.write(" SURVIVE!");
            } else {
              con.write(" PERISH!");
              const upper = Math.min(battlerc[gi].alivecnt + 1, 10);
              for (let ex = 0; ex < upper; ex++) {
                battlerc[gi].temp04[ex].hpleft = 0;
                battlerc[gi].temp04[ex].status = Status.DEAD;
              }
            }
            await g.pause1();
            con.clrrect(1, 13, 38, 1);
          }
        }
      };

      const smalor = (): void => {
        g.mazex = random() % 20;
        g.mazey = random() % 20;
        while ((random() % 100) < 30) g.mazelev -= 1;
        while ((random() % 100) < 10) g.mazelev -= 1;
        if (g.mazelev < 0) g.mazelev = 0;   // can't go above the castle
        con.clrrect(13, 1, 26, 4);
        if (g.mazelev === 0) {
          g.xgoto = XGoto.XCHK4WIN;
          g.con.write("\x0c");
          g.con.textmode();
        } else {
          g.xgoto = XGoto.XNEWMAZE;
        }
        throw new ExitCombat();
      };

      // DOMAGE
      if (spell === HALITO) await dohits(castgr, casti, 1, 8);
      if (spell === MOGREF) modac(0, 2, bati, bati);
      if (spell === KATINO) await doslept();
      if (spell === DILTO) {
        modac(castgr, -2, 0, battlerc[castgr].alivecnt - 1);
      }
      if (spell === SOPIC) modac(0, 4, bati, bati);
      if (spell === MAHALITO) await hitgroup(castgr, 4, 6, EL_FIRE);
      if (spell === MOLITO) await hitgroup(castgr, 3, 6, 0);
      if (spell === MORLIS) {
        modac(castgr, -3, 0, battlerc[castgr].alivecnt - 1);
      }
      if (spell === DALTO) await hitgroup(castgr, 6, 6, EL_COLD);
      if (spell === LAHALITO) await hitgroup(castgr, 6, 6, EL_FIRE);
      if (spell === MAMORLIS) {
        for (let gi = 1; gi < 5; gi++) {   // WC012
          modac(gi, -3, 0, battlerc[gi].alivecnt - 1);
        }
      }
      if (spell === MAKANITO) await smakanit();
      if (spell === MADALTO) await hitgroup(castgr, 8, 8, EL_COLD);
      if (spell === LAKANITO) {
        for (let gi = 0; gi < battlerc[castgr].alivecnt; gi++) {
          if (battlerc[castgr].temp04[gi].status < Status.DEAD) {
            await isisnot(castgr, gi,
              6 * battlerc[castgr].b.hprecRec.level, "SMOTHERED", 2);
          }
        }
      }
      if (spell === ZILWAN) {
        if (battlerc[castgr].b.cclass === 10) {
          await dohits(castgr, casti, 10, 200);
        }
      }
      if (spell === MASOPIC) modac(0, 4, 0, g.partycnt - 1);
      if (spell === HAMAN) await hammaham(6);
      if (spell === MALOR) smalor();
      if (spell === MAHAMAN) await hammaham(8);   // WC006
      if (spell === TILTOWAI) {
        if (batg === 0) {
          for (let gi = 1; gi < 5; gi++) await hitgroup(gi, 10, 15, 0);
        } else {
          await hitgroup(0, 10, 15, 0);
        }
      }

      // DOPRIEST
      if (spell === KALKI) modac(0, 1, 0, g.partycnt - 1);
      if (spell === DIOS) dohealSp(0, castgr, 1, 8);
      if (spell === BADIOS) await dohits(castgr, casti, 1, 8);
      if (spell === MILWA) g.light += 15 + (random() % 15);
      if (spell === PORFIC) modac(0, 4, bati, bati);
      if (spell === MATU) modac(0, 2, 0, g.partycnt - 1);
      if (spell === MANIFO) await dohold();
      if (spell === MONTINO) await dosilenc();
      if (spell === LOMILWA) g.light = 32000;
      if (spell === DIALKO) {
        prname(0, castgr);
        const slot = battlerc[0].temp04[castgr];
        if (slot.status === Status.PLYZE
            || slot.status === Status.ASLEEP) {
          slot.status = Status.OK;
          con.write("IS CURED!");
        } else {
          con.write("IS NOT HELPED!");
        }
      }
      if (spell === LATUMAPI) {
        for (let gi = 1; gi < 5; gi++) {   // WC003
          battlerc[gi].identifi = true;
        }
      }
      if (spell === BAMATU) modac(0, 4, 0, g.partycnt - 1);
      if (spell === DIAL) dohealSp(0, castgr, 2, 8);
      if (spell === BADIAL) await dohits(castgr, casti, 2, 8);
      if (spell === LATUMOFI) {
        prname(0, castgr);
        con.write("IS UNPOISONED!");
        g.charactr[castgr].lostxyl[0] = 0;
      }
      if (spell === MAPORFIC) g.acmod2 = 2;
      if (spell === DIALMA) dohealSp(0, castgr, 3, 8);
      if (spell === BADIALMA) await dohits(castgr, casti, 3, 8);
      if (spell === LITOKAN) await hitgroup(castgr, 3, 8, EL_FIRE);
      if (spell === KANDI || spell === DI || spell === KADORTO) {
        con.gotoxy(1, 13);
        con.write("SPELL DISRUPTED");
      }
      if (spell === BADI) await doslain(castgr, casti);
      if (spell === LORTO) await hitgroup(castgr, 6, 6, 0);
      if (spell === MADI) {
        const slot = battlerc[0].temp04[castgr];
        slot.hpleft = g.charactr[castgr].hpmax;
        if (slot.status < Status.DEAD) slot.status = Status.OK;
        g.charactr[castgr].lostxyl[0] = 0;
        dohealSp(0, castgr, 1, 1);
      }
      if (spell === MABADI) {
        const slot = battlerc[castgr].temp04[casti];
        if (slot.status < Status.DEAD) {    // WC013
          con.clrrect(1, 12, 38, 3);
          con.gotoxy(1, 12);
          prname(castgr, casti);
          con.write("IS HIT BY MABADI!");
          slot.hpleft = 1 + (random() % 8);
        }
      }
      if (spell === LOKTOFEI) sloktofe();
      if (spell === MALIKTO) {
        for (let gi = 1; gi < 5; gi++) await hitgroup(gi, 12, 6, 0);
      }
    };

    // ---- MELEE mainline ------------------------------------------------

    for (let agilelev = 1; agilelev <= 10; agilelev++) {
      for (let batg = 0; batg < 5; batg++) {
        for (let bati = 0; bati < battlerc[batg].alivecnt; bati++) {
          const slot = battlerc[batg].temp04[bati];
          if (slot.status === Status.OK && slot.agility === agilelev) {
            const victim = slot.victim;
            const attackty = slot.spellhsh;
            con.gotoxy(1, 11);
            if (attackty >= -5 && attackty < 0) {
              if (attackty < -1) prname(batg, bati);
              if (attackty === -5) dodispel(bati, victim);
              else if (attackty === -4) yellhelp(batg, bati);
              else if (attackty === -3) await dobreath(batg, bati);
              else if (attackty === -2) dorun(batg, bati);
              else if (attackty === -1) await dofight(batg, bati, victim);
            } else if (attackty > 0) {
              await castaspe(batg, bati);
            }
            if (attackty !== 0) {
              await g.pause1();
              con.clrrect(1, 11, 38, 4);
            }
          }
        }
      }
    }
  };

  // ======================= COMBAT mainline ================================

  try {
    donefigh = false;
    await initattk();          // CINIT with CINITFL1 = 0
    g.xgoto = XGoto.XREWARD;
    for (;;) {
      // CUTIL
      try {
        healenmy();
        await healprty();
        healhear();
        dspparty();
        dspenemy();
        if (!donefigh) {
          await enattack();
          try {
            await caction();
          } catch (e) {
            if (!(e instanceof ExitCaction)) throw e;
          }
          surprise = 0;
        }
      } catch (e) {
        if (!(e instanceof ExitCutil)) throw e;
      }
      if (donefigh) break;
      await melee();
    }
    svreward();                // CINIT with CINITFL1 = 2
  } catch (e) {
    if (e instanceof ExitCombat) {
      svreward();
      throw new ExitSegment();
    }
    throw e;
  }
  throw new ExitSegment();
}
