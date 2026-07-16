/**
 * SEGMENT PROCEDURE REWARDS — XP, chests, traps, loot.
 * Translated from wizpy/engine/rewards.py (Wiz1C/REWARDS+REWARDS2.TEXT).
 * Fixes: WC016, WC022, WC033, WC037.
 */

import { ExitSegment, Game } from "./game.ts";
import { random } from "./rng.ts";
import {
  Attrib, CClass, Status, XGoto, clampLong, possession,
} from "./types.ts";

class ExitRewards extends ExitSegment {}
class ExitAchest extends Error {}
class ExitInspchst extends Error {}
class ExitDisarmtr extends Error {}

export async function rewards(g: Game): Promise<void> {
  const con = g.con.gfx;
  const scn = g.scn;

  let alivecnt = 0;
  let oneortwo = 1;
  let rewardi = 0;
  let trap3typ = 0;

  // ---- GIVEEXP ------------------------------------------------------------

  const giveexp = async (): Promise<void> => {
    const batreslt = g.batreslt;

    // CNTALIVE
    alivecnt = 0;
    for (let i = 0; i < g.partycnt; i++) {
      if (g.charactr[i].status === Status.OK) alivecnt += 1;
    }
    if (alivecnt === 0) {
      g.xgoto = XGoto.XCEMETRY;
      throw new ExitRewards();
    }

    const killexpDrain = 1;

    // CHKDRAIN
    for (let cx = 0; cx < g.partycnt; cx++) {
      if (batreslt.drained[cx]) {
        const c = g.charactr[cx];
        con.clrrect(1, 11, 38, 4);
        con.gotoxy(1, 11);
        con.write(c.name);
        con.write(" WAS DRAINED!");
        // DROPLEVL
        con.gotoxy(1, 13);
        con.write("HE HAD ");
        con.writeNum(c.exp);
        con.write(" EP");
        const currlevl = c.charlev - 1;
        if (currlevl === 0) {
          c.exp = 0;
        } else if (currlevl < 13) {
          c.exp = scn.expTables[c.cclass][currlevl - 1];
        } else {
          c.exp = scn.expTables[c.cclass][11];
          for (let lv = 13; lv <= currlevl; lv++) {
            c.exp = clampLong(c.exp + scn.expTables[c.cclass][12]);
          }
        }
        c.exp = clampLong(c.exp + killexpDrain);
        con.gotoxy(1, 14);
        con.write("HE HAS ");
        con.writeNum(c.exp);
        con.write(" EP NOW");
        await g.pause2();
      }
    }
    con.clrrect(1, 11, 38, 4);
    if (g.xgoto === XGoto.XSCNMSG) return;   // entered via XREWARD2
    let anyok = false;
    for (let i = 0; i < g.partycnt; i++) {
      if (g.charactr[i].status === Status.OK) anyok = true;
    }
    if (!anyok) {
      g.xgoto = XGoto.XCEMETRY;
      throw new ExitRewards();
    }

    // CALC1EXP
    let expperch = 0;
    for (let gi = 0; gi < 4; gi++) {
      if (batreslt.enmyid[gi] >= 0) {
        const e = scn.enemies[batreslt.enmyid[gi]];
        // CALCKILL — XP synthesized from the monster's stats
        let kill = e.hprecRec.level * e.hprecRec.hpfac
          * (e.breathe ? 40 : 20);

        const mltaddkx = (multiply: number, amount: number): number => {
          if (multiply <= 0) return 0;
          return amount * 2 ** (multiply - 1);
        };

        kill += mltaddkx(e.magspels, 35);
        kill += mltaddkx(e.prispels, 35);
        kill += mltaddkx(e.drainamt, 200);
        kill += mltaddkx(Math.max(e.healpts, 0), 90);
        kill += 40 * (11 - e.ac);
        if (e.recsn > 1) kill += mltaddkx(e.recsn, 30);
        if (e.unaffct > 0) {
          kill += mltaddkx(Math.floor(e.unaffct / 10) + 1, 40);
        }
        let n = 0;
        for (let i = 1; i < 7; i++) if (e.wepvsty3[i]) n += 1;
        kill += mltaddkx(n, 35);
        n = 0;
        for (let i = 0; i < 7; i++) if (e.sppc[i]) n += 1;
        kill += mltaddkx(n, 40);
        expperch = clampLong(expperch + kill * batreslt.enmycnt[gi]);
      }
    }
    expperch = Math.floor(expperch / Math.max(alivecnt, 1));

    con.clrrect(13, 1, 26, 4);
    con.gotoxy(13, 1);
    con.write("FOR KILLING THE MONSTERS");
    con.gotoxy(13, 2);
    con.write("EACH SURVIVOR GETS ");
    con.writeNum(expperch);
    con.gotoxy(13, 3);
    con.write("EXPERIENCE POINTS");
    await g.pause2();
    for (let i = 0; i < g.partycnt; i++) {
      if (g.charactr[i].status === Status.OK) {
        g.charactr[i].exp = clampLong(g.charactr[i].exp + expperch);
      }
    }
  };

  // ---- CHSTGOLD -------------------------------------------------------------

  const enmyrewd = (): void => {
    const enemy = scn.enemies[g.enemyinx];
    if (enemy.unique > 0) enemy.unique -= 1;
    oneortwo = 1;
    if (g.attk012 === 0) {
      rewardi = enemy.reward1;
    } else if (g.attk012 === 1) {
      rewardi = enemy.reward1;
      oneortwo = 2;
    } else {
      rewardi = enemy.reward2;
    }
  };

  const founditm = (fndcharx: number, itemindx: number): void => {
    const obj = scn.objects[itemindx];
    con.clrrect(1, 11, 38, 4);
    con.gotoxy(1, 12);
    con.write(g.charactr[fndcharx].name);
    con.write(" FOUND - ");
    con.write(obj.nameUnknown);
    g.charactr[fndcharx].possessions.push(possession({
      eqindex: itemindx,
    }));
  };

  const chstgold = async (): Promise<void> => {
    let gold2one = 0;
    enmyrewd();
    const rewardz = scn.rewards[rewardi];
    let chrxchst = 0;

    const prtrapty = async (traptype: number,
                            trap3ty: number): Promise<void> => {
      const names = ["TRAPLESS CHEST", "POISON NEEDLE", "GAS BOMB", "",
        "TELEPORTER", "ANTI-MAGE", "ANTI-PRIEST", "ALARM"];
      if (traptype === 3) {
        con.write(["CROSSBOW BOLT", "EXPLODING BOX", "SPLINTERS",
          "BLADES", "STUNNER"][trap3ty]);
      } else {
        con.write(names[traptype]);
      }
      await g.pause2();
    };

    const achest = async (): Promise<void> => {
      const whotried = [false, false, false, false, false, false];

      // GTTRAPTY
      const btrapped = (rewardz.traps as boolean[]).some(Boolean);
      trap3typ = random() % 5;
      let traptype = 0;
      if (btrapped && (random() % 15) <= 4 + g.mazelev) {
        let zero99 = random() % 100;
        traptype = 0;
        while (zero99 > 0) {
          for (;;) {
            if (traptype < 7) {
              zero99 -= traptype === 3 ? 5 : 1;
              traptype += 1;
            } else {
              traptype = 1;
            }
            if (rewardz.traps[traptype]) break;
          }
        }
      }

      const hpdamage = async (charxhit: number, hitcnt: number,
                              hitdam: number): Promise<void> => {
        let totdam = 0;
        for (let i = 0; i < hitcnt; i++) {
          totdam += (random() % hitdam) + 1;
        }
        const c = g.charactr[charxhit];
        c.hpleft -= totdam;
        if (c.hpleft < 1) {
          c.hpleft = 0;
          c.status = Status.DEAD;
          con.clrrect(1, 11, 38, 4);
          con.gotoxy(1, 12);
          con.write(c.name);
          con.write(" DIES!");
          alivecnt -= 1;
          if (alivecnt === 0) {
            g.xgoto = XGoto.XCEMETRY;
            throw new ExitRewards();
          }
        }
      };

      const antipm = (bmagedam: boolean): void => {
        for (let cp = 0; cp < g.partycnt; cp++) {
          const c = g.charactr[cp];
          const plyzston = (random() % 20) < c.luckskil[4];

          const isstoned = (): void => {
            if (c.status < Status.STONED) c.status = Status.STONED;
          };
          const isplyze = (): void => {
            if (c.status < Status.PLYZE) c.status = Status.PLYZE;
          };

          if (c.cclass === CClass.MAGE && bmagedam) {
            if (plyzston) isplyze();
            else isstoned();
          } else if (c.cclass === CClass.SAMURAI && bmagedam) {
            if (!plyzston) isplyze();
          } else if (c.cclass === CClass.PRIEST && !bmagedam) {
            if (plyzston) isplyze();
            else isstoned();
          } else if (c.cclass === CClass.BISHOP && !bmagedam) {
            if (!plyzston) isplyze();
          }
        }
      };

      const dotrapdm = async (): Promise<never> => {
        con.clrrect(13, 8, 26, 2);
        con.gotoxy(13, 8);
        if (traptype !== 0) {
          con.write("OOPPS! A ");
          await prtrapty(traptype, trap3typ);
        } else {
          con.write("THE CHEST WAS NOT TRAPPED");
        }
        await g.pause2();
        if (traptype === 1) {      // poison
          g.charactr[chrxchst].lostxyl[0] += 1;
        } else if (traptype === 2) {    // gas
          for (let cx = 0; cx < g.partycnt; cx++) {
            // WC016: luck skill index 2
            if ((random() % 20) < g.charactr[cx].luckskil[2]) {
              g.charactr[cx].lostxyl[0] = 1;
            }
          }
        } else if (traptype === 3) {    // TYPE3DAM
          const hpdamall = async (chanchit: number, hitcnt: number,
                                  hitdam: number): Promise<void> => {
            for (let cx = 0; cx < g.partycnt; cx++) {
              if ((random() % 100) < chanchit) {
                await hpdamage(cx, hitcnt, hitdam);
              } else if ((random() % 100) < chanchit) {
                await hpdamage(cx, hitcnt, Math.floor(hitdam / 2) + 1);
              }
            }
          };
          if (trap3typ === 0) await hpdamage(chrxchst, g.mazelev, 8);
          else if (trap3typ === 1) await hpdamall(50, g.mazelev, 8);
          else if (trap3typ === 2) await hpdamall(70, g.mazelev, 6);
          else if (trap3typ === 3) await hpdamall(30, g.mazelev, 12);
          else if (trap3typ === 4) {
            g.charactr[chrxchst].status = Status.PLYZE;
          }
        } else if (traptype === 4) {    // teleporter
          g.mazex = random() % 20;
          g.mazey = random() % 20;
          g.directio = random() % 4;
        } else if (traptype === 5) {
          antipm(true);
        } else if (traptype === 6) {
          antipm(false);
        } else if (traptype === 7) {    // alarm
          g.chstalrm = 1;
          throw new ExitRewards();
        }
        throw new ExitAchest();
      };

      const prtrap = async (): Promise<void> => {
        con.clrrect(13, 8, 26, 2);
        con.gotoxy(13, 8);
        await prtrapty(traptype, trap3typ);
        await g.pause2();
      };

      const prrndtrp = async (): Promise<void> => {
        let trap = 0;
        const rndx = random() % 50;
        for (let i = 0; i < rndx; i++) trap = trap === 7 ? 0 : trap + 1;
        con.clrrect(13, 8, 26, 2);
        con.gotoxy(13, 8);
        await prtrapty(trap, random() % 5);
        await g.pause2();
      };

      const inspchst = async (): Promise<void> => {
        try {
          con.clrrect(13, 8, 26, 2);
          con.gotoxy(15, 8);
          con.write("WHO (#) WILL INSPECT?");
          await g.getkey();
          const charinsp = g.inchar.charCodeAt(0) - 49;
          if (charinsp < 0 || charinsp >= g.partycnt) {
            throw new ExitInspchst();
          }
          const c = g.charactr[charinsp];
          if (c.status !== Status.OK) throw new ExitInspchst();
          if (whotried[charinsp]) {
            con.clrrect(13, 8, 26, 1);
            con.gotoxy(16, 8);
            con.write("YOU ALREADY LOOKED!");
            await g.pause2();
            throw new ExitInspchst();
          }
          whotried[charinsp] = true;
          let chncgood = c.attrib[Attrib.AGILITY];
          if (c.cclass === CClass.THIEF) chncgood *= 6;
          else if (c.cclass === CClass.NINJA) chncgood *= 4;
          chncgood = Math.min(chncgood, 95);
          chrxchst = charinsp;
          if ((random() % 100) < chncgood) await prtrap();
          else if ((random() % 20) > c.attrib[Attrib.AGILITY]) {
            await dotrapdm();
          } else await prrndtrp();
        } catch (e) {
          if (!(e instanceof ExitInspchst)) throw e;
        }
      };

      const calfoch = async (): Promise<void> => {
        con.clrrect(13, 8, 26, 2);
        con.gotoxy(14, 8);
        con.write("WHO (#) WILL CAST CALFO?");
        await g.getkey();
        chrxchst = g.inchar.charCodeAt(0) - 49;
        if (chrxchst < 0 || chrxchst >= g.partycnt) return;
        const c = g.charactr[chrxchst];
        if (!c.spellsKnown[28] || c.priestsp[1] === 0
            || c.status !== Status.OK) return;
        c.priestsp[1] -= 1;
        if ((random() % 100) < 95) await prtrap();
        else await prrndtrp();
      };

      const disarmtr = async (): Promise<void> => {
        try {
          con.clrrect(13, 8, 26, 2);
          con.gotoxy(16, 8);
          con.write("WHO (#) WILL DISARM?");
          await g.getkey();
          chrxchst = g.inchar.charCodeAt(0) - 49;
          if (chrxchst < 0 || chrxchst >= g.partycnt) {
            throw new ExitDisarmtr();
          }
          const c = g.charactr[chrxchst];
          if (c.status !== Status.OK) throw new ExitDisarmtr();
          con.clrrect(13, 8, 26, 2);
          con.gotoxy(13, 8);
          con.write("WHAT TRAP >");
          const trapstr = await con.getline();

          const disarm = async (): Promise<void> => {
            con.clrrect(13, 8, 26, 2);
            con.gotoxy(18, 8);
            const bonus = (c.cclass === CClass.THIEF
              || c.cclass === CClass.NINJA) ? 50 : 0;
            if ((random() % 70) < c.charlev - g.mazelev + bonus) {
              con.write("YOU DISARMED IT!");
              await g.pause2();
              throw new ExitAchest();
            } else if ((random() % 20) < c.attrib[Attrib.AGILITY]) {
              con.write("DISARM FAILED!!");
              await g.pause2();
              throw new ExitDisarmtr();
            } else {
              con.write("YOU SET IT OFF!");
              await g.pause2();
              await dotrapdm();
            }
          };

          if (trapstr === "POISON NEEDLE" && traptype === 1) {
            await disarm();
          } else if (trapstr === "GAS BOMB" && traptype === 2) {
            await disarm();
          } else if (traptype === 3) {
            const expected = ["CROSSBOW BOLT", "EXPLODING BOX",
              "SPLINTERS", "BLADES", "STUNNER"];
            if (trapstr === expected[trap3typ]) await disarm();
            await dotrapdm();   // WC037
          } else if (trapstr === "TELEPORTER" && traptype === 4) {
            await disarm();
          } else if (trapstr === "ANTI-MAGE" && traptype === 5) {
            await disarm();
          } else if (trapstr === "ANTI-PRIEST" && traptype === 6) {
            await disarm();
          } else if (trapstr === "ALARM" && traptype === 7) {
            await disarm();
          } else {
            await dotrapdm();
          }
        } catch (e) {
          if (!(e instanceof ExitDisarmtr)) throw e;
        }
      };

      const openchst = async (): Promise<void> => {
        con.clrrect(13, 8, 26, 2);
        con.gotoxy(17, 8);
        con.write("WHO (#) WILL OPEN?");
        await g.getkey();
        chrxchst = g.inchar.charCodeAt(0) - 49;
        if (chrxchst < 0 || chrxchst >= g.partycnt) return;
        if (g.charactr[chrxchst].status !== Status.OK) return;
        if (traptype === 0) throw new ExitAchest();
        if ((random() % 1000) < g.charactr[chrxchst].charlev) {
          throw new ExitAchest();
        }
        await dotrapdm();
      };

      con.clrrect(13, 6, 26, 4);
      con.gotoxy(13, 6);
      con.write("A CHEST! YOU MAY:");
      for (;;) {
        con.clrrect(13, 8, 26, 2);
        con.gotoxy(13, 8);
        con.write("O)PEN     C)ALFO   L)EAVE");
        con.gotoxy(13, 9);
        con.write("I)NSPECT  D)ISARM");
        await g.getkey();
        if (g.inchar === "O") await openchst();
        else if (g.inchar === "L") throw new ExitRewards();
        else if (g.inchar === "I") await inspchst();
        else if (g.inchar === "C") await calfoch();
        else if (g.inchar === "D") await disarmtr();
      }
    };

    // -- reward draws ------------------------------------------------------

    const calculat = (tries: number, aveamt: number,
                      minadd: number): number => {
      let total = minadd;
      for (let i = 0; i < tries; i++) {
        total += (random() % Math.max(aveamt, 1)) + 1;
      }
      return total;
    };

    const getrewrd = async (rm: any): Promise<void> => {
      if (rm.percent < (random() % 100)) return;
      if (rm.kind === "gold") {
        let amt = calculat(rm.tries, rm.aveamt, rm.minadd);
        amt *= rm.multx;
        amt *= calculat(rm.tries2, rm.aveamt2, rm.minadd2);
        amt *= oneortwo;
        gold2one = clampLong(gold2one + amt);
      } else {
        // ITEMREWD (WC033: find a party member with room)
        let carrier = -1;
        for (let cy = 0; cy < g.partycnt; cy++) {
          if (g.charactr[cy].possessions.length < 8) carrier = cy;
        }
        if (carrier === -1) {
          con.gotoxy(1, 12);
          con.write("PARTY INVENTORY FULL !");
          con.gotoxy(1, 13);
          con.write("TREASURE LOST !");
          await g.pause2();
          return;
        }
        let chariiii = 0;
        while (calculat(1, 100, 1) < rm.percbigr
            && chariiii < rm.maxtimes) {
          chariiii += 1;
        }
        let itemindx = rm.minindx + (random() % (rm.range + 1))
          + rm.mfactor * chariiii;   // WC022
        itemindx = Math.min(itemindx, scn.objects.length - 1);
        founditm(carrier, itemindx);
        await g.pause2();
      }
    };

    try {
      if (rewardz.bchest && g.chstalrm !== 1) await achest();
    } catch (e) {
      if (!(e instanceof ExitAchest)) throw e;
    }
    if (!rewardz.bchest) g.chstalrm = 0;
    else if (g.chstalrm === 1) g.chstalrm = 0;
    con.clrrect(1, 11, 38, 4);
    for (const rm of rewardz.rewards) await getrewrd(rm);

    // GIVEGOLD
    gold2one = Math.floor(gold2one / Math.max(alivecnt, 1));
    con.clrrect(1, 11, 38, 4);
    con.gotoxy(1, 12);
    con.write("EACH SHARE IS WORTH ");
    con.writeNum(gold2one);
    con.write(" GP!");
    for (let i = 0; i < g.partycnt; i++) {
      if (g.charactr[i].status === Status.OK) {
        g.charactr[i].gold = clampLong(g.charactr[i].gold + gold2one);
      }
    }
    await g.pause2();
  };

  // ---- REWARDS mainline --------------------------------------------------------

  try {
    if (g.xgoto === XGoto.XREWARD) {
      g.xgoto = XGoto.XRUNNER;
      await giveexp();
      await chstgold();
    } else if (g.xgoto === XGoto.XREWARD2) {
      g.xgoto = XGoto.XSCNMSG;   // set before giveexp's XREWARD2 check
      await giveexp();
      g.llbase04 = 0;
    }
  } catch (e) {
    if (!(e instanceof ExitRewards)) throw e;
  }
  throw new ExitSegment();
}
