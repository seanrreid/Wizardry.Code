/**
 * Scenario data access — replaces GETREC/disk-block I/O.
 * Translated from wizpy/engine/scenario.py.
 *
 * Raw JSON data (same files as the Python port, from community
 * extractions of SCENARIO.DATA — see wizpy/DATA-NOTES.md) is passed in,
 * so the browser bundle and node tests can load it their own way.
 * The character roster persists through a pluggable store
 * (localStorage in the browser, memory in tests).
 */

import {
  Align, CClass, Character, Enemy, EnemyCalc, HPRec, MazeLevel, ObjRec,
  ObjType, Race, Square, Status, Wall, newCharacter, newEnemy,
} from "./types.ts";

export interface RosterStore {
  load(): string | null;
  save(data: string): void;
}

export class MemoryRosterStore implements RosterStore {
  private data: string | null = null;
  load(): string | null { return this.data; }
  save(data: string): void { this.data = data; }
}

export interface ScenarioData {
  toc: any;
  items: any[];
  monsters: any[];
  maze: any[];
  rewards: any[];
}

export class Scenario {
  gamename: string;
  raceNames: string[];
  classNames: string[];
  statusNames: string[];
  alignNames: string[];
  rosterSize: number;

  spellName: Record<number, string> = {};
  spellGroup: Record<number, number> = {};
  spellBook: Record<number, string> = {};
  spellTarget: Record<number, number> = {};

  expTables: Record<number, number[]> = {};

  objects: ObjRec[];
  enemies: Enemy[];
  mazes: MazeLevel[];
  rewards: any[];

  constructor(data: ScenarioData, private store: RosterStore) {
    const toc = data.toc;
    this.gamename = toc.gamename;
    this.raceNames = toc.race_names;
    this.classNames = toc.class_names;
    this.statusNames = toc.status_names;
    this.alignNames = toc.align_names;
    this.rosterSize = toc.roster_size;

    for (const s of toc.spells) {
      this.spellName[s.id] = s.name;
      this.spellGroup[s.id] = s.group;
      this.spellBook[s.id] = s.book;
      this.spellTarget[s.id] = s.target;
    }

    for (const [name, vals] of Object.entries(toc.exp_tables)) {
      this.expTables[CClass[name as keyof typeof CClass]] = vals as number[];
    }

    this.objects = data.items.map((r: any): ObjRec => ({
      name: r.name,
      nameUnknown: r.name_unknown,
      objtype: r.objtype as ObjType,
      align: r.align as Align,
      cursed: r.cursed,
      special: r.special,
      changeto: r.changeto,
      chgchanc: r.chgchanc,
      price: r.price,
      boltacxx: r.boltacxx,
      spellpwr: r.spellpwr,
      classuse: r.classuse,
      healpts: r.healpts,
      wepvsty2: r.wepvsty2,
      wepvsty3: r.wepvsty3,
      armormod: r.armormod,
      wephitmd: r.wephitmd,
      wephpdam: r.wephpdam as HPRec,
      xtraswng: r.xtraswng,
      crithitm: r.crithitm,
      wepvstyp: r.wepvstyp,
    }));

    this.enemies = data.monsters.map((r: any): Enemy => ({
      nameUnknown: r.name_unknown,
      nameUnknownPl: r.name_unknown_pl,
      name: r.name,
      namePl: r.name_pl,
      pic: r.pic ?? 0,
      calc1: r.group_size as HPRec,
      hprecRec: r.hprec as HPRec,
      cclass: r.cclass,
      ac: r.ac,
      recsn: r.recsn,
      recs: r.recs as HPRec[],
      expamt: r.expamt,
      drainamt: r.drainamt,
      healpts: r.healpts,
      reward1: r.reward1,
      reward2: r.reward2,
      enmyteam: r.enmyteam,
      teamperc: r.teamperc,
      magspels: r.magspels,
      prispels: r.prispels,
      unique: r.unique ?? -1,
      breathe: r.breathe,
      unaffct: r.unaffct,
      wepvsty3: r.wepvsty3,
      sppc: r.sppc,
    }));

    this.mazes = data.maze.map((r: any): MazeLevel => ({
      w: r.w as Wall[][],
      s: r.s as Wall[][],
      e: r.e as Wall[][],
      n: r.n as Wall[][],
      fights: r.fights,
      sqrextra: r.sqrextra,
      sqretype: r.sqretype as Square[],
      aux0: r.aux0,
      aux1: r.aux1,
      aux2: r.aux2,
      enmycalc: r.enmycalc as EnemyCalc[],
      events: r.events ?? [],
    }));

    this.rewards = data.rewards;
  }

  // -- character roster (ZCHAR records) --------------------------------------

  loadRoster(): Character[] {
    const raw = this.store.load();
    let roster: Character[];
    if (!raw) {
      // A fresh scenario disk: every slot is an empty LOST record.
      roster = [];
    } else {
      roster = (JSON.parse(raw) as Character[]);
    }
    while (roster.length < this.rosterSize) {
      const c = newCharacter();
      c.status = Status.LOST;   // LOST == free roster slot, as in CREATE
      roster.push(c);
    }
    return roster;
  }

  saveRoster(roster: Character[]): void {
    this.store.save(JSON.stringify(roster));
  }
}
