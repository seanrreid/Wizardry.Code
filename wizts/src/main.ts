/**
 * Browser entry point — wires data, engine segments, console, and DOM UI.
 */

import toc from "./data/scenario_toc.json";
import items from "./data/items.json";
import monsters from "./data/monsters.json";
import maze from "./data/maze.json";
import rewardsData from "./data/rewards.json";

import { Console, QuitGame } from "./ui/console.ts";
import { DomUI } from "./ui/dom_ui.ts";
import { Game } from "./engine/game.ts";
import { RosterStore, Scenario } from "./engine/scenario.ts";

import { specials } from "./engine/specials.ts";
import { castle } from "./engine/castle.ts";
import { shops } from "./engine/shops.ts";
import { utilitie } from "./engine/utilitie.ts";
import { roller } from "./engine/roller.ts";
import { runner } from "./engine/runner.ts";
import { rewards } from "./engine/rewards.ts";
import { combat } from "./engine/combat.ts";
import { camp } from "./engine/camp.ts";

class LocalRosterStore implements RosterStore {
  private key = "wizts-roster";
  load(): string | null {
    return localStorage.getItem(this.key);
  }
  save(data: string): void {
    localStorage.setItem(this.key, data);
  }
}

async function boot(): Promise<void> {
  const scenario = new Scenario(
    { toc, items, monsters, maze, rewards: rewardsData },
    new LocalRosterStore());
  const console_ = new Console();
  const game = new Game(console_, scenario);
  game.segments = {
    specials, castle, shops, utilitie, roller, runner, rewards, combat,
    camp,
  };

  const root = document.getElementById("wizardry")!;
  new DomUI(console_, root);

  for (;;) {
    try {
      await game.run();
      // Q)UIT — reboot to the title
    } catch (e) {
      if (!(e instanceof QuitGame)) throw e;
      return;
    }
  }
}

boot();
