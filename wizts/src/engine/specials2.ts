/**
 * SPCMISC — special-square events.
 * Translated from wizpy/engine/specials2.py (Wiz1B/SPECIALS2.TEXT).
 * Event names come from the maze data (see gen_maze.py); mechanics follow
 * the Pascal: TRYGET, ITM2PASS (bounce-back), GETYN search, BCK2SHOP,
 * and SWITCHLOC (post-flee door scramble).  Fixes: WC031, WC034.
 */

import { CR } from "../ui/console.ts";
import { ExitSegment, Game } from "./game.ts";
import { random } from "./rng.ts";
import { Square, Wall, XGoto, possession } from "./types.ts";

// item ids
const BEAR_STATUE = 95;
const FROG_STATUE = 96;
const BRONZE_KEY = 97;
const SILVER_KEY = 98;
const GOLD_KEY = 99;
const BLUE_RIBBON = 100;

class ExitSpecials extends ExitSegment {}

async function domsg(g: Game, lines: string[],
                     pressret: boolean): Promise<void> {
  const con = g.con.gfx;
  let linecnt = 11;
  for (const line of lines) {
    if (linecnt === 15) {
      con.clrrect(13, 6, 26, 4);
      con.gotoxy(19, 7);
      con.write("[RET] FOR MORE");
      while (await g.getkey() !== CR) { /* wait */ }
      con.clrrect(13, 6, 26, 4);
      con.clrrect(1, 11, 38, 4);
      linecnt = 11;
    }
    con.gotoxy(1, linecnt);
    con.write(line.slice(0, 38));
    linecnt += 1;
  }
  if (pressret) {
    con.clrrect(13, 6, 26, 4);
    con.gotoxy(21, 7);
    con.write("PRESS [RET]");
    while (await g.getkey() !== CR) { /* wait */ }
    con.clrrect(13, 6, 26, 4);
  }
}

/** GOTITEM (WC034 messages). */
async function gotitem(g: Game, charx: number,
                       itemx: number): Promise<boolean> {
  const con = g.con.gfx;
  const c = g.charactr[charx];
  await g.pause1();
  con.clrrect(1, 11, 38, 4);
  con.gotoxy(1, 12);
  con.write(c.name);
  for (const p of c.possessions) {
    if (p.eqindex === itemx) {
      con.write(" ALREADY HAS ONE");
      return false;
    }
  }
  if (c.possessions.length === 8) {
    con.write(" IS FULL");
    return false;
  }
  con.write(" GOT ITEM");
  c.possessions.push(possession({ eqindex: itemx }));
  return true;
}

async function tryget(g: Game, itemx: number): Promise<void> {
  let gotone = false;
  for (let charx = 0; charx < g.partycnt; charx++) {
    if (!gotone) gotone = await gotitem(g, charx, itemx);
  }
  await g.pause2();
}

/** BOUNCEBK — push the party back one square. */
async function bouncebk(g: Game, msg: string[] | null): Promise<void> {
  const d = g.directio;
  if (d === 0) g.mazey -= 1;
  else if (d === 1) g.mazex -= 1;
  else if (d === 2) g.mazey += 1;
  else if (d === 3) g.mazex += 1;
  g.mazey = (g.mazey + 20) % 20;
  g.mazex = (g.mazex + 20) % 20;
  if (msg) await domsg(g, msg, false);
}

/** ITM2PASS — bounce back unless someone carries the item. */
async function itm2pass(g: Game, itemx: number,
                        msg: string[]): Promise<never> {
  for (let charx = 0; charx < g.partycnt; charx++) {
    for (const p of g.charactr[charx].possessions) {
      if (p.eqindex === itemx) throw new ExitSpecials();
    }
  }
  await bouncebk(g, msg);
  throw new ExitSpecials();
}

/** GETYN with a negative AUX0 — search yields an item. */
async function getynItem(g: Game, itemx: number,
                         prompt: string[]): Promise<never> {
  const con = g.con.gfx;
  await domsg(g, prompt, false);
  con.gotoxy(1, 11 + prompt.length);
  con.write("SEARCH (Y/N) ?");
  for (;;) {
    await g.getkey();
    if (g.inchar === "Y" || g.inchar === "N") break;
  }
  if (g.inchar === "N") throw new ExitSpecials();
  await tryget(g, itemx);
  throw new ExitSpecials();
}

/** BCK2SHOP — whisked back to the castle (WC031 pause). */
async function bck2shop(g: Game, msg: string[]): Promise<never> {
  await domsg(g, msg, true);
  await g.pause2();   // WC031
  g.mazelev = 0;
  g.con.write("\x0c");
  g.con.textmode();
  g.xgoto = XGoto.XNEWMAZE;
  throw new ExitSpecials();
}

/** SWITCHLOC — after fleeing, scramble through doors to a new spot. */
function switchloc(g: Game): never {
  const maze = g.scn.mazes[g.mazelev - 1];
  g.xgoto2 = XGoto.XCOMBAT;
  g.xgoto = XGoto.XRUNNER;
  const beenhere = Array.from({ length: 20 }, () =>
    new Array<boolean>(20).fill(false));
  let doorcnt = 0;

  class Found extends Error {}

  const tryFrom = (x0: number, y0: number): boolean => {
    const found = { hit: false };

    const tryadj = (x: number, y: number, depth: number): void => {
      if (found.hit || depth > 400) return;
      x = (x + 20) % 20;
      y = (y + 20) % 20;
      if (beenhere[x][y]) return;
      if (maze.sqretype[maze.sqrextra[x][y]] !== Square.NORMAL) {
        g.mazex = x;
        g.mazey = y;
        throw new Found();
      }
      beenhere[x][y] = true;

      const chk4door = (walltype: Wall, mx: number, my: number): void => {
        if (found.hit) return;
        if (walltype === Wall.OPEN || walltype === Wall.WALL) return;
        if (walltype === Wall.HIDEDOOR && (random() % 100) < 65) return;
        mx = (mx + 20) % 20;
        my = (my + 20) % 20;
        if (doorcnt === 0
            || (!beenhere[mx][my] && (random() % 100) > 65)) {
          g.savex = x;
          g.savey = y;
          g.mazex = mx;
          g.mazey = my;
          doorcnt += 1;
          found.hit = true;
        }
      };

      chk4door(maze.n[x][y], x, y + 1);
      chk4door(maze.s[x][y], x, y - 1);
      chk4door(maze.e[x][y], x + 1, y);
      chk4door(maze.w[x][y], x - 1, y);
      if (found.hit) return;
      if (maze.n[x][y] === Wall.OPEN) tryadj(x, y + 1, depth + 1);
      if (maze.w[x][y] === Wall.OPEN) tryadj(x - 1, y, depth + 1);
      if (maze.e[x][y] === Wall.OPEN) tryadj(x + 1, y, depth + 1);
      if (maze.s[x][y] === Wall.OPEN) tryadj(x, y - 1, depth + 1);
    };

    tryadj(x0, y0, 0);
    return found.hit;
  };

  try {
    let limitmov = 0;
    while (doorcnt === 0 || (random() % 65) > limitmov) {
      if (!tryFrom(g.mazex, g.mazey)) break;
      limitmov += 10;
    }
  } catch (e) {
    if (!(e instanceof Found)) throw e;
  }
  g.directio = random() % 4;
  throw new ExitSpecials();
}

// ---- event table --------------------------------------------------------------

async function event(g: Game, name: string): Promise<void> {
  const con = g.con.gfx;
  if (name === "MAN_TELEPORT_CASTLE") {
    await bck2shop(g, ["AN OLD MAN APPEARS, MUMBLES A FEW",
      "WORDS, AND GESTURES...",
      "YOU ARE BACK AT THE CASTLE!"]);
  } else if (name === "SILVER_KEY") {
    await getynItem(g, SILVER_KEY, ["THERE IS SOMETHING SHINY HERE."]);
  } else if (name === "BRONZE_KEY") {
    await getynItem(g, BRONZE_KEY, ["SOMETHING GLINTS IN THE RUBBLE."]);
  } else if (name === "GOLD_KEY") {
    await getynItem(g, GOLD_KEY, ["A GOLDEN GLEAM CATCHES YOUR EYE."]);
  } else if (name === "BEAR_STATUE") {
    await getynItem(g, BEAR_STATUE, ["A SMALL STATUE OF A BEAR",
      "STANDS ON A PEDESTAL."]);
  } else if (name === "FROG_STATUE") {
    await getynItem(g, FROG_STATUE, ["A JEWELLED STATUETTE OF A FROG",
      "SITS HERE CROAKING."]);
  } else if (name === "NEED_SILVER_KEY") {
    await itm2pass(g, SILVER_KEY, ["THE DOOR IS LOCKED.",
      "ONLY A SILVER KEY WILL OPEN IT."]);
  } else if (name === "NEED_BRONZE_KEY") {
    await itm2pass(g, BRONZE_KEY, ["THE GATE IS LOCKED.",
      "A BRONZE KEY IS NEEDED."]);
  } else if (name === "NEED_BEAR_STATUE" || name === "NEED_BEAR_STATUE_2") {
    await itm2pass(g, BEAR_STATUE, ["A VOICE BOOMS:",
      '"NONE SHALL PASS WITHOUT',
      'THE STATUE OF THE BEAR!"']);
  } else if (name === "NEED_FROG_STATUE") {
    await itm2pass(g, FROG_STATUE, ["A VOICE CROAKS:",
      '"NONE SHALL PASS WITHOUT',
      'THE STATUE OF THE FROG!"']);
  } else if (name === "NEED_BLUE_RIBBON") {
    await itm2pass(g, BLUE_RIBBON, ["THE MONITORS DEMAND TO SEE",
      "YOUR BLUE RIBBON."]);
  } else if (name.startsWith("PLACARD_PIT")) {
    await domsg(g, ["A PLACARD READS:", '"CAUTION! PIT AHEAD!"'], true);
  } else if (name === "TURN_AROUND") {
    await domsg(g, ["A VOICE INTONES: TURN AROUND!"], false);
    g.directio = (g.directio + 2) % 4;
  } else if (name === "TURN_LEFT") {
    await domsg(g, ["A VOICE INTONES: TURN LEFT!"], false);
    g.directio = (g.directio + 3) % 4;
  } else if (name === "TURN_RIGHT") {
    await domsg(g, ["A VOICE INTONES: TURN RIGHT!"], false);
    g.directio = (g.directio + 1) % 4;
  } else if (name === "TURN_BACK") {
    await domsg(g, ["A SIGN READS:",
      '"TURN BACK WHILE YOU STILL CAN!"'], true);
  } else if (name === "AREA_OUT_OF_BOUNDS") {
    await domsg(g, ["A VOICE BOOMS OUT:",
      '"THIS AREA IS OUT OF BOUNDS TO',
      'ALL ADVENTURERS!"'], true);
  } else if (name === "TESTING_GROUNDS") {
    await domsg(g, ["A SIGN READS:",
      '"TESTING GROUNDS OF THE MAD',
      'OVERLORD - AUTHORIZED PERSONNEL ONLY"'], true);
  } else if (name === "ALARM_BELLS") {
    await domsg(g, ["ALARM BELLS RING OUT!",
      "THE GUARDS HAVE BEEN ALERTED!"], true);
    g.chstalrm = 1;
  } else if (name === "TREASURE_REPOSITORY") {
    await domsg(g, ["A SIGN READS:",
      '"TREASURE REPOSITORY -',
      'NO WITHDRAWALS WITHOUT AUTHORITY"'], true);
  } else if (name === "MONSTER_ALLOCATION_CENTRE") {
    await domsg(g, ["A SIGN READS:",
      '"MONSTER ALLOCATION CENTER -',
      'KEEP OUT!"'], true);
  } else if (name === "LARGE_DESK") {
    await domsg(g, ["A LARGE DESK BLOCKS THE HALLWAY.",
      "IT SEEMS TO BE A CONTROL STATION."], true);
  } else if (name === "TREBOR_VOICE") {
    await domsg(g, ["THE VOICE OF TREBOR ECHOES:",
      '"BRING ME THE AMULET, AND YE',
      'SHALL BE RICHLY REWARDED!"'], true);
  } else if (name === "SERVICE_ELEVATOR") {
    await domsg(g, ["A SIGN READS:",
      '"SERVICE ELEVATOR - LEVELS 4 TO 9"'], true);
  } else if (name === "GETTING_WARM_1") {
    await domsg(g, ['A VOICE WHISPERS: "GETTING WARM..."'], true);
  } else if (name === "GETTING_WARM_2") {
    await domsg(g, ['A VOICE WHISPERS: "WARMER..."'], true);
  } else if (name === "GETTING_WARM_3") {
    await domsg(g, ['A VOICE WHISPERS: "RED HOT!!!"'], true);
  } else if (name === "WERDNA_SIGN") {
    await domsg(g, ["A SIGN READS:",
      '"WERDNA\'S LAIR - GO AWAY!"'], true);
  } else if (name === "WERDNA_BOAST") {
    await domsg(g, ["WERDNA'S VOICE THUNDERS:",
      '"FOOLS! YOU DARE TO ENTER MY',
      'DOMAIN? PREPARE TO DIE!"'], true);
  } else {
    await domsg(g, ["A STRANGE FEELING WASHES OVER YOU."], true);
  }
  con.gotoxy(41, 0);
}

/** SPCMISC — dispatch a special square by descriptor index. */
export async function spcmisc(g: Game): Promise<void> {
  try {
    const spcindex = g.llbase04;
    if (spcindex === 0) switchloc(g);   // post-flee scramble
    g.xgoto2 = XGoto.XSCNMSG;
    g.con.gfx.clrrect(1, 11, 38, 4);
    const maze = g.scn.mazes[g.mazelev - 1];
    const aux1 = maze.aux1[spcindex];
    g.xgoto = XGoto.XRUNNER;
    if (maze.sqretype[spcindex] === Square.SCNMSG) {
      if (aux1 >= 0 && aux1 < maze.events.length) {
        await event(g, maze.events[aux1]);
      }
    }
  } catch (e) {
    if (!(e instanceof ExitSpecials)) throw e;
  }
}
