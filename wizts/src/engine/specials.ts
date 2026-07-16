/**
 * SEGMENT PROCEDURE SPECIALS — boot/init + body search.
 * Translated from wizpy/engine/specials.py (Wiz1B/SPECIALS.TEXT).
 */

import { CR } from "../ui/console.ts";
import { ExitSegment, Game } from "./game.ts";
import { Status, Wall, XGoto } from "./types.ts";
import { spcmisc } from "./specials2.ts";

const H = "-";
const V = "|";
const T = "+";

/** MAZESCRN — draw the maze screen frame on the GRAPHICS page. */
export function mazescrn(g: Game): void {
  const gfx = g.con.gfx;
  gfx.clrrect(0, 0, 40, 24); // INITSCRN starts with a full clear
  const grid = gfx.grid.cells;
  for (let x = 0; x < 40; x++) {
    grid[0][x] = H;
    grid[10][x] = H;
    grid[15][x] = H;
    grid[23][x] = H;
  }
  for (let y = 0; y < 24; y++) {
    grid[y][0] = V;
    grid[y][39] = V;
  }
  for (let y = 1; y < 10; y++) grid[y][12] = V;
  grid[0][0] = T;
  grid[0][39] = T;
  grid[23][0] = T;
  grid[23][39] = T;
  for (const y of [10, 15]) {
    grid[y][0] = T;
    grid[y][39] = T;
  }
  grid[0][12] = T;
  grid[10][12] = T;
  // horizontal split of the right panel at row 5
  for (let x = 13; x < 39; x++) grid[5][x] = H;
  grid[5][12] = T;
  grid[5][39] = T;
  gfx.gotoxy(1, 16);
  gfx.write("# CHARACTER NAME  CLASS AC HITS STATUS");
}

/** INITGAME — cold boot (disk checks removed). */
function initgame(g: Game): never {
  g.xgoto = XGoto.XCASTLE;
  g.con.write("\x0c");
  g.con.textmode();
  mazescrn(g);
  g.mazex = 0;
  g.mazey = 0;
  g.mazelev = 0;
  g.partycnt = 0;
  g.directio = 0;
  g.acmod2 = 0;
  throw new ExitSegment();
}

/** INSPECT — search the current room for lost bodies (XINSAREA). */
async function inspectArea(g: Game): Promise<never> {
  const con = g.con;
  con.write("\x0c");
  con.write("LOOKING");
  con.textmode();

  // EXPLROOM — flood-fill the connected open area from the party square
  const maze = g.scn.mazes[g.mazelev - 1];
  const inmyroom = Array.from({ length: 20 }, () =>
    new Array<boolean>(20).fill(false));
  const checked = Array.from({ length: 20 }, () =>
    new Array<boolean>(20).fill(false));
  inmyroom[g.mazex][g.mazey] = true;

  let done = false;
  while (!done) {
    con.write(".");
    done = true;
    for (let hx = 0; hx < 20; hx++) {
      for (let vy = 0; vy < 20; vy++) {
        if (inmyroom[hx][vy] && !checked[hx][vy]) {
          const dirs: [number, number, Wall][] = [
            [1, 0, maze.e[hx][vy]], [-1, 0, maze.w[hx][vy]],
            [0, -1, maze.s[hx][vy]], [0, 1, maze.n[hx][vy]],
          ];
          for (const [dx, dy, wall] of dirs) {
            if (wall === Wall.OPEN) {
              const x = (hx + dx + 20) % 20;
              const y = (vy + dy + 20) % 20;
              if (!inmyroom[x][y]) {
                done = false;
                inmyroom[x][y] = true;
              }
            }
          }
          checked[hx][vy] = true;
        }
      }
    }
  }

  // LOOKLOST
  const picklist: number[] = [];
  con.write("\x0c");
  con.writeln("FOUND:");
  con.writeln();
  con.writeln();
  con.writeln();
  for (let i = 0; i < g.scn.rosterSize; i++) {
    const rec = g.getChar(i);
    if (!rec.inMaze && rec.status !== Status.LOST
        && rec.lostxyl[2] === g.mazelev
        && inmyroom[rec.lostxyl[0]][rec.lostxyl[1]]) {
      if (picklist.length === 5) break;
      picklist.push(i);
      con.write(String(picklist.length));
      con.write(") ");
      con.writeln(rec.name);
    }
  }
  if (!picklist.length) con.writeln("** NO ONE **");

  const pickup = async (): Promise<void> => {
    if (g.partycnt === 6) {
      con.gotoxy(0, 20);
      con.write("\x0b");
      con.writeln("YOU HAVE 6 - PRESS [RET]");
      con.gotoxy(41, 0);
      while (await g.getkey() !== CR) { /* wait */ }
      return;
    }
    let n: number;
    for (;;) {
      con.gotoxy(0, 20);
      con.write("\x0b");
      con.write("GET WHO (0=EXIT) >");
      await g.getkey();
      n = g.inchar.charCodeAt(0) - 48;
      if (n === 0) return;
      if (n > 0 && n <= picklist.length) break;
    }
    if (picklist[n - 1] === -1) return;
    const rec = g.getChar(picklist[n - 1]);
    rec.lostxyl[0] = rec.lostxyl[1] = rec.lostxyl[2] = 0;
    rec.inMaze = true;
    g.charactr[g.partycnt] = rec;
    g.chardisk[g.partycnt] = picklist[n - 1];
    g.putChar(rec, picklist[n - 1]);
    picklist[n - 1] = -1;
    g.partycnt += 1;
    con.gotoxy(0, 3 + n);
    con.write("\x1d");
  };

  for (;;) {
    con.gotoxy(0, 20);
    con.write("OPTIONS: ");
    if (picklist.length) con.write("P)ICK UP, ");
    con.write("L)EAVE");
    for (;;) {
      con.gotoxy(41, 0);
      await g.getkey();
      if (g.inchar === "P" || g.inchar === "L") break;
    }
    if (g.inchar === "P" && picklist.length) await pickup();
    if (g.inchar === "L") break;
  }
  g.xgoto = XGoto.XRUNNER;
  con.graphics();
  throw new ExitSegment();
}

export async function specials(g: Game): Promise<void> {
  try {
    if (g.xgoto === XGoto.XINSAREA) await inspectArea(g);
    g.xgoto = g.xgoto2;
    const spcindex = g.llbase04;
    if (spcindex < 0) initgame(g);
    else await spcmisc(g);
  } catch (e) {
    if (!(e instanceof ExitSegment)) throw e;
  }
}
