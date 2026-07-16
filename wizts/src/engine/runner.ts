/**
 * SEGMENT PROCEDURE RUNNER — maze movement + 3D wireframe view.
 * Translated from wizpy/engine/runner.py (Wiz1C/RUNNER.TEXT + RUNNER2.TEXT).
 * Fixes: WC045/WC048 (poison refresh), WC050 (chute pause), WC051 (fizzle).
 */

import { CR } from "../ui/console.ts";
import { ExitSegment, Game } from "./game.ts";
import { random } from "./rng.ts";
import { Attrib, MazeLevel, Square, Status, Wall, XGoto } from "./types.ts";

const NORTH = 0;
const EAST = 1;
const SOUTH = 2;
const WEST = 3;

class ExitRunner extends ExitSegment {}

/** SHFTPOS — shift a maze position in party-relative coordinates. */
export function shftpos(g: Game, x: number, y: number, righshft: number,
                        frwdshft: number): [number, number] {
  const d = g.directio;
  if (d === NORTH) {
    x += righshft;
    y += frwdshft;
  } else if (d === EAST) {
    x += frwdshft;
    y -= righshft;
  } else if (d === SOUTH) {
    x -= righshft;
    y -= frwdshft;
  } else if (d === WEST) {
    x -= frwdshft;
    y += righshft;
  }
  return [(x + 20) % 20, (y + 20) % 20];
}

/** PRSTATS — sort party by status and repaint the roster window. */
export function prstats(g: Game): void {
  const con = g.con.gfx;
  for (let charx = 0; charx < g.partycnt - 1; charx++) {
    for (let tempx = charx + 1; tempx < g.partycnt; tempx++) {
      if (g.charactr[charx].status > g.charactr[tempx].status) {
        [g.charactr[charx], g.charactr[tempx]] =
          [g.charactr[tempx], g.charactr[charx]];
        [g.chardisk[charx], g.chardisk[tempx]] =
          [g.chardisk[tempx], g.chardisk[charx]];
      }
    }
  }
  con.clrrect(1, 17, 38, 6);
  let anyalive = false;
  for (let charx = 0; charx < g.partycnt; charx++) {
    const c = g.charactr[charx];
    con.gotoxy(1, 17 + charx);
    con.write(String(charx + 1));
    con.write(" ");
    con.write(c.name);
    con.gotoxy(19, 17 + charx);
    con.write(g.scn.alignNames[c.align].slice(0, 1));
    con.write("-");
    con.write(g.scn.classNames[c.cclass].slice(0, 3));
    const ac = c.armorcl - g.acmod2;
    if (ac >= 0) con.writeNum(ac, 3);
    else if (ac > -10) {
      con.write(" -");
      con.writeNum(Math.abs(ac), 1);
    } else con.write(" LO");
    if (c.status >= Status.DEAD) c.hpleft = 0;
    con.writeNum(c.hpleft, 5);
    const net = c.healpts - c.lostxyl[0];
    con.write(net === 0 ? " " : net < 0 ? "-" : "+");
    if (c.status === Status.OK) {
      anyalive = true;
      if (c.lostxyl[0] === 0) con.writeNum(c.hpmax, 4);
      else con.write("POISON");
    } else {
      con.write(g.scn.statusNames[c.status]);
    }
  }
  if (!anyalive) {
    g.xgoto = XGoto.XCEMETRY;
    throw new ExitRunner();
  }
}

/** DRAWMAZE — render the wireframe 3D view into the picture layer. */
export function drawmaze(g: Game, maze: MazeLevel, quickplt: boolean): void {
  const con = g.con.gfx;
  const gotlight = g.light > 0;
  let lightdis: number;
  if (gotlight) {
    lightdis = quickplt ? 3 : 5;
    g.light -= 1;
  } else {
    lightdis = 2;
  }

  let ul = 8;
  let lr = 72;
  let walwidth = 32;
  let doorwidt = 16;
  let doorfram = 8;
  let walheigh = 64;
  let x4draw = g.mazex;
  let y4draw = g.mazey;
  con.clearpic();
  let xlower = 0;
  let xupper = 81;

  const viewWall = (deltar: number, side: "F" | "L" | "R"): Wall => {
    const [x, y] = shftpos(g, x4draw, y4draw, deltar, 0);
    const d = g.directio;
    if (side === "F") return [maze.n, maze.e, maze.s, maze.w][d][x][y];
    if (side === "L") return [maze.w, maze.n, maze.e, maze.s][d][x][y];
    return [maze.e, maze.s, maze.w, maze.n][d][x][y];
  };

  const hidden = (w: Wall): boolean =>
    w === Wall.OPEN || w === Wall.WALL
    || (w === Wall.HIDEDOOR && !gotlight && (random() % 6) !== 3);

  const drawleft = (walltype: Wall): void => {
    xlower = ul;
    con.drawline(ul, ul, -1, -1, walwidth);
    con.drawline(ul, ul, 0, 1, walheigh);
    con.drawline(ul, lr, -1, 1, walwidth);
    con.drawline(ul - walwidth, ul - walwidth, 0, 1, walheigh + walheigh);
    if (hidden(walltype)) return;
    con.drawline(ul - doorfram, ul, -1, -1, doorwidt);
    con.drawline(ul - doorfram, ul, 0, 1, walheigh + doorfram);
    con.drawline(ul - doorfram - doorwidt, ul - doorwidt, 0, 1,
      walheigh + walwidth + doorfram);
  };

  const drawrigh = (walltype: Wall): void => {
    xupper = lr;
    con.drawline(lr, ul, 1, -1, walwidth);
    con.drawline(lr, ul, 0, 1, walheigh);
    con.drawline(lr, lr, 1, 1, walwidth);
    con.drawline(lr + walwidth, ul - walwidth, 0, 1, walheigh + walheigh);
    if (hidden(walltype)) return;
    con.drawline(lr + doorfram, ul, 1, -1, doorwidt);
    con.drawline(lr + doorfram, ul, 0, 1, walheigh + doorfram);
    con.drawline(lr + doorfram + doorwidt, ul - doorwidt, 0, 1,
      walheigh + walwidth + doorfram);
  };

  const drawfrnt = (frntwall: Wall, lrcent: number): void => {
    con.drawline(ul + lrcent, ul, 1, 0, walheigh);
    con.drawline(ul + lrcent, ul, 0, 1, walheigh);
    con.drawline(ul + lrcent + walheigh, ul, 0, 1, walheigh + 1);
    con.drawline(ul + lrcent, ul + walheigh, 1, 0, walheigh);
    if (hidden(frntwall)) return;
    con.drawline(ul + lrcent + doorfram, lr, 0, -1,
      walwidth + doorwidt + doorfram);
    con.drawline(ul + lrcent + walwidth + doorwidt + doorfram, lr, 0, -1,
      walwidth + doorwidt + doorfram);
    con.drawline(ul + lrcent + doorfram,
      lr - walwidth - doorwidt - doorfram, 1, 0, walwidth + doorwidt + 1);
  };

  while (lightdis > 0) {
    const sqredesc = maze.sqrextra[x4draw][y4draw];
    if (maze.sqretype[sqredesc] === Square.DARK) return;
    if (maze.sqretype[sqredesc] === Square.TRANSFER) {
      if (maze.aux0[sqredesc] === g.mazelev) {
        x4draw = maze.aux2[sqredesc];
        y4draw = maze.aux1[sqredesc];
      }
    }
    con.clrpict(xlower, 0, xupper, 79);

    let walltype = viewWall(0, "L");
    if (walltype !== Wall.OPEN) {
      drawleft(walltype);
    } else {
      walltype = viewWall(-1, "F");
      if (walltype !== Wall.OPEN) {
        drawfrnt(walltype, -(2 * walwidth));
        xlower = ul;
      }
    }

    walltype = viewWall(0, "R");
    if (walltype !== Wall.OPEN) {
      drawrigh(walltype);
    } else {
      walltype = viewWall(1, "F");
      if (walltype !== Wall.OPEN) {
        drawfrnt(walltype, 2 * walwidth);
        xupper = lr;
      }
    }

    walltype = viewWall(0, "F");
    if (walltype !== Wall.OPEN) {
      drawfrnt(walltype, 0);
      return;
    }

    walwidth = Math.floor(walwidth / 2);
    doorwidt = Math.floor(walwidth / 2);
    walheigh = walwidth * 2;
    doorfram = Math.floor(walwidth / 4);
    ul += walwidth;
    lr -= walwidth;
    [x4draw, y4draw] = shftpos(g, x4draw, y4draw, 0, 1);
    lightdis -= 1;
  }
}

/** ENCOUNTR — roll a wandering/lair encounter and hand off to COMBAT. */
function encountr(g: Game, maze: MazeLevel): never {
  const con = g.con.gfx;
  g.encb4run = true;
  con.clrrect(1, 11, 38, 4);
  con.gotoxy(14, 12);
  con.write("AN ENCOUNTER");
  let enctype = 1;
  while ((random() % 4) === 2 && enctype < 3) enctype += 1;
  const calc = maze.enmycalc[enctype - 1];
  let enccalc = 0;
  while ((random() % 100) < calc.percwors && enccalc < calc.worse01) {
    enccalc += 1;
  }
  const enemyi = calc.minenemy + (random() % calc.range0n)
    + calc.multwors * enccalc;
  if (g.chstalrm === 1) {
    g.attk012 = 2;
  } else if (maze.fights[g.mazex][g.mazey] === 1) {
    g.attk012 = g.fightmap[g.mazex][g.mazey] ? 2 : 1;
  } else {
    g.attk012 = 0;
  }
  g.enemyinx = enemyi;
  g.xgoto = XGoto.XCOMBAT;
  throw new ExitRunner();
}

export async function runner(g: Game): Promise<void> {
  const con = g.con.gfx;
  let quickplt = false;
  let inittturn = true;
  let needdrmz = true;
  const maze = g.scn.mazes[g.mazelev - 1];   // READMAZE

  const clroomfg = (x0: number, y0: number): void => {
    const stack: [number, number][] = [[x0, y0]];
    while (stack.length) {
      let [x, y] = stack.pop()!;
      x = (x + 20) % 20;
      y = (y + 20) % 20;
      if (!g.fightmap[x][y]) continue;
      g.fightmap[x][y] = false;
      if (maze.n[x][y] === Wall.OPEN) stack.push([x, y + 1]);
      if (maze.e[x][y] === Wall.OPEN) stack.push([x + 1, y]);
      if (maze.s[x][y] === Wall.OPEN) stack.push([x, y - 1]);
      if (maze.w[x][y] === Wall.OPEN) stack.push([x - 1, y]);
    }
  };

  const exitrun = (mazelvl: number): never => {
    g.mazelev = mazelvl;
    g.con.clearpic();
    g.xgoto = XGoto.XNEWMAZE;
    throw new ExitRunner();
  };

  // ---- special squares --------------------------------------------------

  const specsqar = async (): Promise<void> => {
    con.clrrect(1, 11, 38, 4);
    con.gotoxy(1, 11);
    const sqtype = maze.sqrextra[g.mazex][g.mazey];
    g.fizzles = 0;
    needdrmz = true;
    const st = maze.sqretype[sqtype];

    const quietxfr = (): void => {
      g.mazex = maze.aux2[sqtype];
      g.mazey = maze.aux1[sqtype];
      if (g.mazelev !== maze.aux0[sqtype]) exitrun(maze.aux0[sqtype]);
    };

    const rockwatr = async (): Promise<void> => {
      await g.pause2();
      for (let partyi = 0; partyi < g.partycnt; partyi++) {
        const c = g.charactr[partyi];
        if (c.status < Status.DEAD) {
          if ((random() % 25) + g.mazelev > c.attrib[Attrib.AGILITY]) {
            let hpdam = maze.aux0[sqtype];
            for (let i = 0; i < maze.aux2[sqtype]; i++) {
              hpdam += (random() % maze.aux1[sqtype]) + 1;
            }
            c.hpleft -= hpdam;
            if (c.hpleft < 0) {
              c.hpleft = 0;
              c.status = Status.DEAD;
              con.clrrect(1, 11, 38, 1);
              con.gotoxy(1, 11);
              con.write(c.name);
              con.write(" DIED");
              await g.pause2();
            }
          }
        }
      }
      prstats(g);
    };

    if (st === Square.FIZZLE) {
      g.fizzles = 1;
    } else if (st === Square.ROCKWATE) {
      g.mazelev = -99;
      g.xgoto = XGoto.XNEWMAZE;
      throw new ExitRunner();
    } else if (st === Square.BUTTONZ) {
      const minbut = maze.aux2[sqtype];
      const maxbut = maze.aux1[sqtype];
      con.write("THERE ARE BUTTONS ON THE WALL");
      con.gotoxy(1, 12);
      con.write("MARKED A THROUGH ");
      con.write(String.fromCharCode(65 + maxbut - minbut));
      con.write(".");
      con.gotoxy(1, 14);
      con.write("PRESS ONE (OR RETURN TO LEAVE THEM)");
      for (;;) {
        await g.getkey();
        if (g.inchar === CR
            || (g.inchar >= "A"
              && g.inchar <= String.fromCharCode(65 + maxbut - minbut))) {
          break;
        }
      }
      con.clrrect(1, 11, 38, 4);
      if (g.inchar === CR) return;
      if (maze.aux0[sqtype] > 0) {
        g.mazex = random() % 20;
        g.mazey = random() % 20;
      }
      exitrun(minbut + g.inchar.charCodeAt(0) - 65);
    } else if (st === Square.STAIRS) {
      if (inittturn) {
        con.write("STAIRS GOING ");
        con.write(g.mazelev > maze.aux0[sqtype] ? "UP." : "DOWN.");
        con.gotoxy(1, 12);
        con.write("TAKE THEM (Y/N) ?");
        for (;;) {
          await g.getkey();
          if (g.inchar === "Y" || g.inchar === "N") break;
        }
        if (g.inchar === "Y") quietxfr();
      }
    } else if (st === Square.PIT) {
      if (inittturn) {
        con.write("A PIT!");
        await rockwatr();
      }
    } else if (st === Square.OUCHY) {
      con.write("OUCH!");
      await rockwatr();
    } else if (st === Square.CHUTE) {
      con.write("A CHUTE!");
      con.gotoxy(1, 13);         // WC050 pause with quip
      con.write("PRESS A KEY TO SCRAMBLE");
      con.gotoxy(1, 14);
      con.write("BACK TO YOUR FEET!");
      await g.getkey();
      quietxfr();
    } else if (st === Square.SPINNER) {
      if (inittturn) {
        g.directio = random() % 4;
        drawmaze(g, maze, quickplt);
      }
    } else if (st === Square.TRANSFER) {
      quietxfr();
    } else if (st === Square.DARK) {
      con.gotoxy(2, 5);
      con.write("IT'S VERY");
      con.gotoxy(2, 6);
      con.write("DARK HERE");
      g.light = 0;
    } else if (st === Square.SCNMSG) {
      g.llbase04 = sqtype;
      g.xgoto = XGoto.XSCNMSG;
      g.xgoto2 = XGoto.XRUNNER;
      throw new ExitRunner();
    } else if (st === Square.ENCOUNTE) {
      // CHENCOUN
      if (maze.aux0[sqtype] === 0) return;
      if (!g.fightmap[g.mazex][g.mazey]) return;
      con.gotoxy(14, 12);
      con.write("AN ENCOUNTER");
      g.encb4run = false;
      g.attk012 = 2;
      g.xgoto = XGoto.XCOMBAT;
      g.enemyinx = maze.aux2[sqtype];
      if (maze.aux1[sqtype] > 1) {
        g.enemyinx += random() % maze.aux1[sqtype];
      }
      if (maze.aux0[sqtype] > 0) {
        maze.aux0[sqtype] -= 1;
        if (maze.aux0[sqtype] === 0) {
          maze.sqretype[sqtype] = Square.NORMAL;
        }
      }
      throw new ExitRunner();
    }
  };

  // ---- HP tick / movement -------------------------------------------------

  const updatehp = async (): Promise<void> => {
    let showpois = 0;
    for (let charx = 0; charx < g.partycnt; charx++) {
      const c = g.charactr[charx];
      if ((random() % 4) === 2) {
        c.hpleft = c.hpleft - c.lostxyl[0] + c.healpts;
      }
      if (c.hpleft <= 0) {
        c.lostxyl[0] = 0;
        if (c.status < Status.DEAD) {
          con.gotoxy(1, 11);
          con.write(c.name);
          con.write(" DIED");
          await g.pause2();
          con.clrrect(1, 11, 38, 1);
          c.hpleft = 0;
          c.status = Status.DEAD;
          prstats(g);
        }
      } else if (c.hpleft > c.hpmax) {
        c.hpleft = c.hpmax;
      }
      if (c.lostxyl[0] > 0) showpois = 1;   // WC045
    }
    if (showpois === 1 && !quickplt) prstats(g);   // WC048
  };

  const movefrwd = (): void => {
    needdrmz = true;
    inittturn = true;
    g.savex = g.mazex;
    g.savey = g.mazey;
    g.savelev = g.mazelev;
    if (g.directio === NORTH) g.mazey += 1;
    else if (g.directio === EAST) g.mazex += 1;
    else if (g.directio === SOUTH) g.mazey -= 1;
    else if (g.directio === WEST) g.mazex -= 1;
    g.mazey = (g.mazey + 20) % 20;
    g.mazex = (g.mazex + 20) % 20;
  };

  const bumpwall = (): void => {
    con.clrrect(4, 3, 5, 1);
    con.gotoxy(4, 3);
    con.write("OUCH!");
  };

  const wallAhead = (): Wall =>
    [maze.n, maze.e, maze.s, maze.w][g.directio][g.mazex][g.mazey];

  const forwrd = (): void => {
    inittturn = false;
    if (wallAhead() === Wall.OPEN) movefrwd();
    if (!inittturn) bumpwall();
  };

  const kick = (): void => {
    inittturn = false;
    if (wallAhead() !== Wall.WALL) movefrwd();
    if (!inittturn) bumpwall();
  };

  const doturn = (leftrigh: number): void => {
    needdrmz = true;
    g.directio = (g.directio + leftrigh) % 4;
  };

  const settime = async (): Promise<void> => {
    con.gotoxy(1, 13);
    con.write("NEW DELAY (1-5000) >");
    const timestr = await con.getline();
    con.clrrect(1, 13, 38, 1);
    if (timestr.length > 4 || !/^\d+$/.test(timestr)) return;
    const timeval = parseInt(timestr, 10);
    if (timeval > 0 && timeval <= 5000) g.timedlay = timeval;
  };

  const quikplot = (): void => {
    con.gotoxy(1, 13);
    con.write("QUICK PLOT ");
    quickplt = !quickplt;
    con.write(quickplt ? "ON" : "OFF");
    drawmaze(g, maze, quickplt);
    con.clrrect(1, 13, 38, 1);
  };

  const runinit = (): void => {
    g.con.graphics();
    con.clrrect(13, 1, 26, 4);
    con.clrrect(13, 6, 26, 4);
    con.gotoxy(13, 1);
    con.write("F)ORWARD  C)AMP    S)TATUS");
    con.gotoxy(13, 2);
    con.write("L)EFT     Q)UICK   A<-W->D");
    con.gotoxy(13, 3);
    con.write("R)IGHT    T)IME    CLUSTER");
    con.gotoxy(13, 4);
    con.write("K)ICK     I)NSPECT");
    con.gotoxy(13, 7);
    con.write("SPELLS :");
    prstats(g);
    needdrmz = true;
    inittturn = true;
  };

  // ---- RUNMAIN -----------------------------------------------------------

  try {
    clroomfg(g.mazex, g.mazey);
    for (;;) {
      runinit();
      for (;;) {
        con.gotoxy(22, 7);
        con.write(g.light > 0 ? "LIGHT" : "     ");
        con.gotoxy(22, 8);
        con.write(g.acmod2 > 0 ? "PROTECT" : "       ");
        if (needdrmz) drawmaze(g, maze, quickplt);
        const curSq = maze.sqretype[maze.sqrextra[g.mazex][g.mazey]];
        if (curSq === Square.NORMAL) g.fizzles = 0;   // WC051
        if (curSq !== Square.NORMAL) {
          if (g.xgoto2 !== XGoto.XSCNMSG && inittturn) await specsqar();
        }
        if (g.xgoto2 !== XGoto.XSCNMSG && inittturn) {
          con.clrrect(1, 11, 38, 4);
        }
        g.xgoto2 = XGoto.XRUNNER;
        needdrmz = false;

        if (((random() % 99) === 35
            || g.chstalrm === 1
            || g.fightmap[g.mazex][g.mazey])
          || (inittturn && g.inchar === "K"
            && maze.fights[g.mazex][g.mazey] === 1
            && (random() % 8) === 3)) {
          encountr(g, maze);
        }

        if (inittturn) await updatehp();
        inittturn = false;

        await g.getkey();
        if (g.inchar === "F" || g.inchar === "W") forwrd();
        else if (g.inchar === "A" || g.inchar === "L") doturn(3);
        else if (g.inchar === "D" || g.inchar === "R") doturn(1);
        else if (g.inchar === "K") kick();
        else if (g.inchar === "S") prstats(g);
        else if (g.inchar === "T") await settime();
        else if (g.inchar === "Q") quikplot();
        else if (g.inchar === "C") {
          g.xgoto = XGoto.XINSPCT2;
          g.con.write("\x0c");
          throw new ExitRunner();
        } else if (g.inchar === "I") {
          g.xgoto = XGoto.XINSAREA;
          g.con.write("\x0c");
          throw new ExitRunner();
        }
      }
    }
  } catch (e) {
    if (!(e instanceof ExitRunner)) throw e;
  }
}
