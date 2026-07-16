/**
 * Headless engine tests — drive the real game with scripted keys,
 * mirroring wizpy/tests/test_smoke.py.
 */

import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { CR, Console, ESC } from "../src/ui/console.ts";
import { Game } from "../src/engine/game.ts";
import { MemoryRosterStore, Scenario } from "../src/engine/scenario.ts";
import { reseed, WizRandom } from "../src/engine/rng.ts";
import { CClass, Race, Status, XGoto } from "../src/engine/types.ts";
import { equipchr } from "../src/engine/utilitie.ts";
import { spellHash } from "../src/engine/camp.ts";

import { specials } from "../src/engine/specials.ts";
import { castle } from "../src/engine/castle.ts";
import { shops } from "../src/engine/shops.ts";
import { utilitie } from "../src/engine/utilitie.ts";
import { roller } from "../src/engine/roller.ts";
import { runner } from "../src/engine/runner.ts";
import { rewards } from "../src/engine/rewards.ts";
import { combat } from "../src/engine/combat.ts";
import { camp } from "../src/engine/camp.ts";
import { ExitSegment } from "../src/engine/game.ts";

const dataDir = join(process.cwd(), "src", "data");
const loadJson = (name: string) =>
  JSON.parse(readFileSync(join(dataDir, name), "utf8"));

const DATA = {
  toc: loadJson("scenario_toc.json"),
  items: loadJson("items.json"),
  monsters: loadJson("monsters.json"),
  maze: loadJson("maze.json"),
  rewards: loadJson("rewards.json"),
};

function makeGame(seed: [number, number, number, number]): {
  game: Game; con: Console;
} {
  reseed(seed);
  const con = new Console();
  const scn = new Scenario(DATA, new MemoryRosterStore());
  const game = new Game(con, scn);
  game.segments = {
    specials, castle, shops, utilitie, roller, runner, rewards, combat,
    camp,
  };
  game.sleepFn = () => Promise.resolve();   // full speed
  return { game, con };
}

class Script {
  done = false;
  error: unknown = null;

  constructor(public game: Game, public con: Console) {
    game.run().then(() => { this.done = true; },
      (e) => { this.error = e; this.done = true; });
  }

  send(keys: string): void {
    for (const ch of keys) this.con.feedKey(ch);
  }

  sendLine(text: string): void {
    this.send(text + CR);
  }

  async waitFor(text: string, timeout = 3000): Promise<boolean> {
    const deadline = Date.now() + timeout;
    while (Date.now() < deadline) {
      if (this.error) throw this.error;
      if (this.con.snapshot().join("\n").includes(text)) return true;
      await new Promise((r) => setTimeout(r, 5));
    }
    return false;
  }

  screen(): string {
    return this.con.snapshot().join("\n");
  }
}

async function bootToCastle(s: Script): Promise<void> {
  assert.ok(await s.waitFor("PROVING GROUNDS"), s.screen());
  s.send(CR);
  assert.ok(await s.waitFor("S)TART GAME"), s.screen());
  s.send("S");
  assert.ok(await s.waitFor("MARKET"), s.screen());
}

async function createFighter(s: Script, name: string): Promise<void> {
  s.send("E");
  assert.ok(await s.waitFor("L)EAVE THE"), s.screen());
  s.send("T");
  assert.ok(await s.waitFor("NAME >"), s.screen());
  s.sendLine(name);
  assert.ok(await s.waitFor("WANT TO CREATE IT"), s.screen());
  s.send("Y");
  assert.ok(await s.waitFor("CHOOSE A RACE"), s.screen());
  s.send("A");
  assert.ok(await s.waitFor("CHOOSE AN ALIGNMENT"), s.screen());
  s.send("A");
  assert.ok(await s.waitFor("ENTER [+,-]"), s.screen());
  s.send("+".repeat(30));
  for (let i = 0; i < 5; i++) {
    s.send(CR);
    s.send("+".repeat(30));
  }
  await new Promise((r) => setTimeout(r, 100));
  s.send(ESC);
  assert.ok(await s.waitFor("CHOOSE A CLASS"), s.screen());
  s.send("A");
  assert.ok(await s.waitFor("KEEP THIS CHARACTER"), s.screen());
  s.send("Y");
  assert.ok(await s.waitFor("TRAINING GROUNDS"), s.screen());
}

test("rng: byte-exact, deterministic, in range", () => {
  const r1 = new WizRandom([1, 2, 3, 4]);
  const r2 = new WizRandom([1, 2, 3, 4]);
  const seq1 = Array.from({ length: 1000 }, () => r1.random());
  const seq2 = Array.from({ length: 1000 }, () => r2.random());
  assert.deepEqual(seq1, seq2);
  assert.ok(seq1.every((v) => v >= 0 && v <= 32767));
  assert.ok(new Set(seq1).size > 900);
});

test("spell hash matches the Pascal constants", () => {
  const checks: Record<string, number> = {
    HALITO: 4178, MOGREF: 2409, KATINO: 3983, DUMAPIC: 3245,
    TILTOWAIT: 11157, KALKI: 1449, DIOS: 2301, BADIOS: 3675,
    KANDI: 1185, DI: 180, BADI: 382, KADORTO: 6673, MALIKTO: 5514,
    LOKTOFEIT: 8330, LATUMAPIC: 6491,
  };
  for (const [name, want] of Object.entries(checks)) {
    assert.equal(spellHash(name), want, name);
  }
});

test("boot to castle and training grounds", async () => {
  const { game, con } = makeGame([0x12, 0x34, 0x56, 0x78]);
  const s = new Script(game, con);
  await bootToCastle(s);
  s.send("E");
  assert.ok(await s.waitFor("T)RAINING"), s.screen());
  s.send("T");
  assert.ok(await s.waitFor("TRAINING GROUNDS"), s.screen());
});

test("create character, form party, enter maze, walk", async () => {
  const { game, con } = makeGame([0x11, 0x22, 0x33, 0x44]);
  const s = new Script(game, con);
  await bootToCastle(s);
  await createFighter(s, "BORIS");
  s.send(CR);   // empty name -> castle
  assert.ok(await s.waitFor("MARKET"), s.screen());
  s.send("G");
  assert.ok(await s.waitFor("A)DD A MEMBER"), s.screen());
  s.send("A");
  await s.waitFor("WHO WILL JOIN");
  s.sendLine("BORIS");
  await new Promise((r) => setTimeout(r, 50));
  s.send(CR);   // leave tavern
  assert.ok(await s.waitFor("MARKET"), s.screen());
  s.send("E");
  assert.ok(await s.waitFor("M)AZE"), s.screen());
  s.send("M");  // enter maze -> equip -> camp
  assert.ok(await s.waitFor("CAMP"), s.screen());
  s.send("L");  // leave camp -> runner
  assert.ok(await s.waitFor("F)ORWARD"), s.screen());
  if (await s.waitFor("TAKE THEM", 300)) s.send("N");
  s.send("R");  // face east
  for (let i = 0; i < 3; i++) {
    s.send("F");
    await new Promise((r) => setTimeout(r, 30));
    if (await s.waitFor("TAKE THEM", 100)) s.send("N");
  }
  await new Promise((r) => setTimeout(r, 100));
  assert.ok(s.screen().includes("F)ORWARD"), s.screen());
  s.send("C");  // camp
  assert.ok(await s.waitFor("CAMP"), s.screen());
  assert.equal(game.charactr[0].name, "BORIS");
  assert.ok(game.charactr[0].hpleft > 0);
});

test("combat: fight bubbly slimes to victory and XP", async () => {
  reseed([0x99, 0x88, 0x77, 0x66]);
  const con = new Console();
  const scn = new Scenario(DATA, new MemoryRosterStore());
  const game = new Game(con, scn);
  game.sleepFn = () => Promise.resolve();

  const hero = game.charactr[0];
  hero.name = "AJAX";
  hero.race = Race.HUMAN;
  hero.cclass = CClass.FIGHTER;
  hero.status = Status.OK;
  hero.align = 1;
  hero.attrib = [18, 10, 10, 18, 18, 18];
  hero.charlev = 5;
  hero.maxlevac = 5;
  hero.hpmax = 40;
  hero.hpleft = 40;
  hero.luckskil = [10, 10, 10, 10, 10];
  game.partycnt = 1;
  game.chardisk[0] = 0;
  game.mazelev = 1;
  game.enemyinx = 0;     // BUBBLY SLIME
  game.attk012 = 0;
  game.xgoto = XGoto.XCOMBAT;
  con.graphics();        // combat is entered from the maze

  await equipchr(game, 0, true);
  hero.hpleft = hero.hpmax;

  let done = false;
  const run = (async () => {
    try {
      await combat(game);
    } catch (e) {
      if (!(e instanceof ExitSegment)) throw e;
    }
    if (game.xgoto === XGoto.XREWARD || game.xgoto === XGoto.XREWARD2) {
      try {
        await rewards(game);
      } catch (e) {
        if (!(e instanceof ExitSegment)) throw e;
      }
    }
    done = true;
  })();

  const deadline = Date.now() + 15000;
  while (!done && Date.now() < deadline) {
    const screen = con.snapshot().join("\n");
    if (screen.includes("'S OPTIONS") && screen.includes("F)IGHT")) {
      con.feedKey("F");
    } else if (screen.includes("FIGHT AGAINST GROUP")) {
      con.feedKey("1");
    } else if (screen.includes("LEAVE IN PEACE")) {
      con.feedKey("F");
    } else if (screen.includes("PRESS [RETURN] TO FIGHT")) {
      con.feedKey(CR);
    } else if (screen.includes("A CHEST") && screen.includes("O)PEN")) {
      con.feedKey("O");
      await new Promise((r) => setTimeout(r, 20));
      con.feedKey("1");
    }
    await new Promise((r) => setTimeout(r, 10));
  }
  await run;
  assert.ok(done, "combat did not finish:\n" + con.snapshot().join("\n"));
  assert.equal(hero.status, Status.OK);
  assert.ok(hero.exp > 0, "no XP awarded");
});
