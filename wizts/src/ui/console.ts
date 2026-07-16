/**
 * Virtual Apple II screens + async keyboard input.
 * Translated from wizpy/ui/console.py.
 *
 * Two pages, as in the original:
 * - TEXT page — WRITE/WRITELN/GOTOXY (town, camp, training grounds),
 *   selected with textmode(). No auto-wrap: the cursor parks at col 40.
 * - GRAPHICS page — MVCURSOR/PRINTSTR/PRINTNUM/CLRRECT plus the maze
 *   frame and the 82x80 wireframe picture, selected with graphics().
 *
 * Because JS cannot block, getkey() returns a Promise; the whole engine
 * is async/await.
 *
 * Control characters honored on the text page:
 *   CHR(7) bell   CHR(8) backspace   CHR(11) clear to end of screen
 *   CHR(12) clear screen + home      CHR(29) clear to end of line
 */

import { churn } from "../engine/rng.ts";

export const COLS = 40;
export const ROWS = 24;

export const CR = "\r";
export const ESC = "\x1b";

class Grid {
  cells: string[][];
  x = 0;
  y = 0;

  constructor() {
    this.cells = Array.from({ length: ROWS }, () =>
      new Array<string>(COLS).fill(" "));
  }

  clear(): void {
    for (const row of this.cells) row.fill(" ");
    this.x = 0;
    this.y = 0;
  }
}

export type PicLine = [number, number, number, number];

/** The graphics page: MVCURSOR/PRINTSTR-style text + picture layer. */
export class GfxConsole {
  grid = new Grid();

  constructor(private p: Console) {}

  /** MVCURSOR */
  gotoxy(x: number, y: number): void {
    this.grid.x = Math.max(0, Math.min(x, COLS));
    this.grid.y = Math.max(0, Math.min(y, ROWS - 1));
  }

  /** PRINTSTR */
  write(s: string | number, width = 0): void {
    let str = String(s);
    if (width > str.length) str = " ".repeat(width - str.length) + str;
    const g = this.grid;
    for (const ch of str) {
      if (ch.charCodeAt(0) >= 32 && g.x < COLS && g.y < ROWS) {
        g.cells[g.y][g.x] = ch;
        g.x += 1;
      }
    }
    this.p.markDirty();
  }

  writeln(s: string | number = "", width = 0): void {
    this.write(s, width);
    this.grid.x = 0;
    this.grid.y = Math.min(this.grid.y + 1, ROWS - 1);
  }

  /** PRINTNUM */
  writeNum(n: number, width = 0): void {
    this.write(String(n), width);
  }

  /** CLRRECT */
  clrrect(x: number, y: number, width: number, height: number): void {
    for (let yy = y; yy < Math.min(y + height, ROWS); yy++) {
      for (let xx = x; xx < Math.min(x + width, COLS); xx++) {
        this.grid.cells[yy][xx] = " ";
      }
    }
    this.p.markDirty();
  }

  // picture layer passthroughs
  clearpic(): void { this.p.clearpic(); }
  clrpict(xl: number, yl: number, xu: number, yu: number): void {
    this.p.clrpict(xl, yl, xu, yu);
  }
  drawline(x: number, y: number, dh: number, dv: number, len: number): void {
    this.p.drawline(x, y, dh, dv, len);
  }
  getkey(): Promise<string> { return this.p.getkey(); }
  keyavail(): boolean { return this.p.keyavail(); }

  /** GETSTR — line input echoed on the graphics page. */
  async getline(): Promise<string> {
    const buf: string[] = [];
    const startx = this.grid.x;
    const starty = this.grid.y;
    for (;;) {
      const ch = await this.p.getkey();
      if (ch === CR) return buf.join("");
      if (ch === ESC) {
        this.clrrect(startx, starty, buf.length + 1, 1);
        this.gotoxy(startx, starty);
        buf.length = 0;
      } else if (ch.charCodeAt(0) === 8) {
        if (buf.length) {
          buf.pop();
          this.gotoxy(startx + buf.length, starty);
          this.write(" ");
          this.gotoxy(startx + buf.length, starty);
        }
      } else if (ch >= " " && buf.length < 22) {
        buf.push(ch);
        this.write(ch);
      }
    }
  }
}

/** Text page + input + display-mode flag. */
export class Console {
  text = new Grid();
  gfx = new GfxConsole(this);
  mode: "text" | "graphics" = "text";
  quitRequested = false;

  private keyQueue: string[] = [];
  private keyWaiters: ((ch: string) => void)[] = [];
  private dirty = true;
  onDirty: (() => void) | null = null;

  markDirty(): void {
    this.dirty = true;
    this.onDirty?.();
  }

  // -- mode ------------------------------------------------------------

  textmode(): void {
    this.mode = "text";
    this.markDirty();
  }

  graphics(): void {
    this.mode = "graphics";
    this.markDirty();
  }

  get inGraphics(): boolean {
    return this.mode === "graphics";
  }

  // -- text page output (WRITE/GOTOXY) -----------------------------------

  gotoxy(x: number, y: number): void {
    // GOTOXY(41, 0) parks the cursor off-screen
    this.text.x = Math.max(0, Math.min(x, COLS + 1));
    this.text.y = Math.max(0, Math.min(y, ROWS - 1));
  }

  write(s: string | number, width = 0): void {
    let str = String(s);
    if (width > str.length) str = " ".repeat(width - str.length) + str;
    for (const ch of str) this.putch(ch);
    this.markDirty();
  }

  writeln(s: string | number = "", width = 0): void {
    this.write(s, width);
    this.text.x = 0;
    this.text.y = Math.min(this.text.y + 1, ROWS - 1);
    this.markDirty();
  }

  writeNum(n: number, width = 0): void {
    this.write(String(n), width);
  }

  private putch(ch: string): void {
    const t = this.text;
    const code = ch.charCodeAt(0);
    if (code === 12) {          // clear screen + home
      t.clear();
    } else if (code === 11) {   // clear to end of screen
      for (let i = Math.min(t.x, COLS); i < COLS; i++) t.cells[t.y][i] = " ";
      for (let yy = t.y + 1; yy < ROWS; yy++) t.cells[yy].fill(" ");
    } else if (code === 29) {   // clear to end of line
      for (let i = Math.min(t.x, COLS); i < COLS; i++) t.cells[t.y][i] = " ";
    } else if (code === 8) {    // backspace
      if (t.x > 0) t.x -= 1;
    } else if (code === 7) {    // bell — ignore (WC008 removed it anyway)
      // no-op
    } else if (code === 13) {
      t.x = 0;
      t.y = Math.min(t.y + 1, ROWS - 1);
    } else {
      // no auto-wrap: past column 39 the cursor parks at 40
      if (t.x < COLS && t.y < ROWS) {
        t.cells[t.y][t.x] = ch;
        t.x += 1;
      }
    }
  }

  clear(): void {
    this.write("\x0c");
  }

  // -- picture layer (hi-res maze viewport, graphics page) ------------------

  picLines: PicLine[] = [];
  picClip: [number, number, number, number] = [0, 0, 81, 79];

  clearpic(): void {
    this.picLines = [];
    this.picClip = [0, 0, 81, 79];
    this.markDirty();
  }

  clrpict(xl: number, yl: number, xu: number, yu: number): void {
    this.picClip = [xl, yl, xu, yu];
  }

  /** DRAWLINE — a run of pixels from (x,y) stepping (dh,dv), clipped. */
  drawline(x: number, y: number, dh: number, dv: number, linelen: number): void {
    const [xl, yl, xu, yu] = this.picClip;
    let lo = 0;
    let hi = linelen - 1;
    for (const [pos, d, loB, hiB] of [
      [x, dh, xl, xu], [y, dv, yl, yu],
    ] as const) {
      if (d === 0) {
        if (pos < loB || pos > hiB) return;
      } else {
        let t1 = (loB - pos) / d;
        let t2 = (hiB - pos) / d;
        if (t1 > t2) [t1, t2] = [t2, t1];
        lo = Math.max(lo, t1 > 0 ? Math.ceil(t1 - 1e-4) : 0);
        hi = Math.min(hi, Math.floor(t2));
      }
    }
    if (lo > hi) return;
    this.picLines.push([x + dh * lo, y + dv * lo, x + dh * hi, y + dv * hi]);
    this.markDirty();
  }

  // -- input -------------------------------------------------------------

  /** GETKEY — await a key, uppercased. */
  getkey(): Promise<string> {
    const queued = this.keyQueue.shift();
    if (queued !== undefined) return Promise.resolve(queued.toUpperCase());
    churn(); // MVCURSOR(80,..) stirred the RNG while polling
    if (this.quitRequested) return Promise.reject(new QuitGame());
    return new Promise((resolve) => this.keyWaiters.push(resolve));
  }

  /** GETLINE — read a line echoed on the text page. */
  async getline(): Promise<string> {
    const buf: string[] = [];
    for (;;) {
      const ch = await this.getkey();
      if (ch === CR) return buf.join("");
      if (ch.charCodeAt(0) === 8) {
        if (buf.length) {
          buf.pop();
          this.write("\b \b");
        }
      } else if (ch >= " " && buf.length < 38) {
        buf.push(ch);
        this.write(ch);
      }
    }
  }

  keyavail(): boolean {
    return this.keyQueue.length > 0;
  }

  feedKey(ch: string): void {
    const waiter = this.keyWaiters.shift();
    if (waiter) waiter(ch.toUpperCase());
    else this.keyQueue.push(ch);
  }

  // -- display --------------------------------------------------------------

  /** Rows of the currently displayed page. */
  snapshot(): string[] {
    this.dirty = false;
    const grid = this.mode === "text" ? this.text : this.gfx.grid;
    return grid.cells.map((row) => row.join(""));
  }

  get x(): number {
    return this.mode === "text" ? this.text.x : this.gfx.grid.x;
  }

  get y(): number {
    return this.mode === "text" ? this.text.y : this.gfx.grid.y;
  }
}

/** Raised out of getkey() when the UI wants the engine to stop. */
export class QuitGame extends Error {}
