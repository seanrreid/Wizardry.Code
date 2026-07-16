/**
 * HTML terminal UI — renders the 40x24 character grid in the phosphor
 * green look of the pygame port, plus the 82x80 wireframe picture layer
 * on a canvas overlay when the graphics page is active.
 */

import { COLS, Console, ROWS } from "./console.ts";

const FG = "#33ff66";
const BG = "#080c08";

export class DomUI {
  private pre: HTMLPreElement;
  private canvas: HTMLCanvasElement;
  private ctx: CanvasRenderingContext2D;
  private cellW = 0;
  private cellH = 0;
  private cursorOn = true;

  constructor(private console: Console, root: HTMLElement) {
    root.style.cssText = `
      display: inline-block; position: relative; background: ${BG};
      padding: 12px; border-radius: 6px;`;

    this.pre = document.createElement("pre");
    this.pre.style.cssText = `
      margin: 0; color: ${FG}; background: ${BG};
      font-family: "Menlo", "Monaco", "Courier New", monospace;
      font-size: 20px; line-height: 1.15; letter-spacing: 2px;
      text-shadow: 0 0 6px rgba(51,255,102,.55);`;
    root.appendChild(this.pre);

    this.canvas = document.createElement("canvas");
    this.canvas.style.cssText =
      "position: absolute; pointer-events: none;";
    root.appendChild(this.canvas);
    this.ctx = this.canvas.getContext("2d")!;

    document.addEventListener("keydown", (ev) => this.onKey(ev));
    setInterval(() => {
      this.cursorOn = !this.cursorOn;
      this.render();
    }, 500);
    console.onDirty = () => this.render();
    // measure a cell once the font is in
    requestAnimationFrame(() => {
      this.measure();
      this.render();
    });
  }

  private measure(): void {
    this.pre.textContent =
      Array.from({ length: ROWS }, () => "X".repeat(COLS)).join("\n");
    const r = this.pre.getBoundingClientRect();
    this.cellW = r.width / COLS;
    this.cellH = r.height / ROWS;
    this.canvas.width = r.width;
    this.canvas.height = r.height;
    this.canvas.style.left = `${this.pre.offsetLeft}px`;
    this.canvas.style.top = `${this.pre.offsetTop}px`;
  }

  private onKey(ev: KeyboardEvent): void {
    let ch: string | null = null;
    if (ev.key === "Enter") ch = "\r";
    else if (ev.key === "Escape") ch = "\x1b";
    else if (ev.key === "Backspace") ch = "\b";
    else if (ev.key.length === 1) ch = ev.key;
    if (ch !== null) {
      ev.preventDefault();
      this.console.feedKey(ch);
    }
  }

  render(): void {
    const rows = this.console.snapshot();
    let text = rows.join("\n");
    // block cursor
    if (this.cursorOn && this.console.x < COLS) {
      const { x, y } = this.console;
      const lines = text.split("\n");
      lines[y] = lines[y].slice(0, x) + "█" + lines[y].slice(x + 1);
      text = lines.join("\n");
    }
    this.pre.textContent = text;

    // wireframe maze viewport — 82x80 picture space scaled into the
    // 3D-view box (interior cols 1-11, rows 1-9 of the maze frame)
    this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    if (this.console.inGraphics && this.cellW > 0) {
      const pic = this.console.picLines;
      if (pic.length) {
        const ox = this.cellW;
        const oy = this.cellH;
        const sx = (11 * this.cellW) / 82;
        const sy = (9 * this.cellH) / 80;
        this.ctx.strokeStyle = FG;
        this.ctx.lineWidth = 2;
        this.ctx.shadowColor = FG;
        this.ctx.shadowBlur = 4;
        this.ctx.beginPath();
        for (const [x1, y1, x2, y2] of pic) {
          this.ctx.moveTo(ox + x1 * sx, oy + y1 * sy);
          this.ctx.lineTo(ox + x2 * sx, oy + y2 * sy);
        }
        this.ctx.stroke();
      }
    }
  }
}
