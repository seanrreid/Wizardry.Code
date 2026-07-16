/**
 * Global types ported from WIZ.TEXT (Wiz1A) via wizpy/engine/types.py.
 * TWIZLONG is a plain number saturated at 999,999,999,999 (ADDLONGS cap).
 */

export const WIZLONG_MAX = 999_999_999_999;

export function clampLong(value: number): number {
  return Math.max(0, Math.min(Math.floor(value), WIZLONG_MAX));
}

/** TXGOTO — the scene dispatcher states. */
export enum XGoto {
  XDONE, XTRAININ, XCASTLE, XGILGAMS, XINSPECT, XBOLTAC,
  XCANT, XRUNNER, XCOMBAT, XNEWMAZE, XCHK4WIN, XREWARD,
  XINSPCT2, XEQUIP6, XEQPDSP, XREORDER, XCEMETRY, XINSPCT3,
  XBCK2CMP, XBCK2ROL, XCMP2EQ6, XUNUSED, XREWARD2, XSCNMSG,
  XCAMPSTF, XEDGTOWN, XINSAREA, XBK2CMP2,
}

export enum Race { NORACE, HUMAN, ELF, DWARF, GNOME, HOBBIT }

export enum CClass { FIGHTER, MAGE, PRIEST, THIEF, BISHOP, SAMURAI, LORD, NINJA }

export enum Align { UNALIGN, GOOD, NEUTRAL, EVIL }

/** TSTATUS — ordering matters: code compares with < and >= (e.g. >= DEAD). */
export enum Status { OK, AFRAID, ASLEEP, PLYZE, STONED, DEAD, ASHES, LOST }

export enum Attrib { STRENGTH, IQ, PIETY, VITALITY, AGILITY, LUCK }

export enum ObjType { WEAPON, ARMOR, SHIELD, HELMET, GAUNTLET, SPECIAL, MISC }

export enum Wall { OPEN, WALL, DOOR, HIDEDOOR }

export enum Square {
  NORMAL, STAIRS, PIT, CHUTE, SPINNER, DARK, TRANSFER,
  OUCHY, BUTTONZ, ROCKWATE, FIZZLE, SCNMSG, ENCOUNTE,
}

/** THPREC — dice spec: level d hpfac + hpminad. */
export interface HPRec {
  level: number;
  hpfac: number;
  hpminad: number;
}

export function hprec(level = 0, hpfac = 0, hpminad = 0): HPRec {
  return { level, hpfac, hpminad };
}

/** TCHAR.POSS.POSSESS[i] */
export interface Possession {
  equipped: boolean;
  cursed: boolean;
  identified: boolean;
  eqindex: number;
}

export function possession(p: Partial<Possession> = {}): Possession {
  return { equipped: false, cursed: false, identified: false, eqindex: 0, ...p };
}

/** TCHAR */
export interface Character {
  name: string;
  password: string;
  inMaze: boolean;
  race: Race;
  cclass: CClass;
  age: number;                    // in weeks
  status: Status;
  align: Align;
  attrib: number[];               // 6 x 0..18
  luckskil: number[];             // 5 x 0..31
  gold: number;                   // TWIZLONG
  possessions: Possession[];      // max 8
  exp: number;                    // TWIZLONG
  maxlevac: number;
  charlev: number;
  hpleft: number;
  hpmax: number;
  // SPELLSKN — indexed by 1-based spell id (1=HALITO .. 50=KADORTO)
  spellsKnown: boolean[];         // 51 entries, index 0 unused
  magesp: number[];               // 7 groups (0-based = group 1..7)
  priestsp: number[];
  hpcalcmd: number;
  armorcl: number;
  healpts: number;
  crithitm: boolean;
  swingcnt: number;
  hpdamrc: HPRec;
  wepvsty2: boolean[][];          // [2][14]
  wepvsty3: boolean[][];          // [2][7]
  wepvstyp: boolean[];            // [14]
  // LOSTXYL variant record: LOCATION (x,y,level) / POISNAMT[1] at [0] /
  // AWARDS bits at [3]
  lostxyl: number[];              // [4]
}

export function newCharacter(): Character {
  return {
    name: "", password: "", inMaze: false,
    race: Race.NORACE, cclass: CClass.FIGHTER,
    age: 0, status: Status.OK, align: Align.UNALIGN,
    attrib: [0, 0, 0, 0, 0, 0],
    luckskil: [0, 0, 0, 0, 0],
    gold: 0, possessions: [], exp: 0,
    maxlevac: 0, charlev: 0, hpleft: 0, hpmax: 0,
    spellsKnown: new Array(51).fill(false),
    magesp: [0, 0, 0, 0, 0, 0, 0],
    priestsp: [0, 0, 0, 0, 0, 0, 0],
    hpcalcmd: 0, armorcl: 10, healpts: 0,
    crithitm: false, swingcnt: 0,
    hpdamrc: hprec(),
    wepvsty2: [new Array(14).fill(false), new Array(14).fill(false)],
    wepvsty3: [new Array(7).fill(false), new Array(7).fill(false)],
    wepvstyp: new Array(14).fill(false),
    lostxyl: [0, 0, 0, 0],
  };
}

/** TOBJREC — an item definition from the scenario data. */
export interface ObjRec {
  name: string;
  nameUnknown: string;
  objtype: ObjType;
  align: Align;
  cursed: boolean;
  special: number;
  changeto: number;
  chgchanc: number;
  price: number;
  boltacxx: number;
  spellpwr: number;
  classuse: boolean[];            // 8
  healpts: number;
  wepvsty2: boolean[];            // 16
  wepvsty3: boolean[];            // 16
  armormod: number;
  wephitmd: number;
  wephpdam: HPRec;
  xtraswng: number;
  crithitm: boolean;
  wepvstyp: boolean[];            // 14
}

/** TMAZE.ENMYCALC[i] */
export interface EnemyCalc {
  minenemy: number;
  multwors: number;
  worse01: number;
  range0n: number;
  percwors: number;
}

/** TMAZE — one 20x20 dungeon level, indexed [x][y], y increases north. */
export interface MazeLevel {
  w: Wall[][];
  s: Wall[][];
  e: Wall[][];
  n: Wall[][];
  fights: number[][];
  sqrextra: number[][];
  sqretype: Square[];             // 16
  aux0: number[];
  aux1: number[];
  aux2: number[];
  enmycalc: EnemyCalc[];          // 3
  events: string[];               // port extension (SCNMSG aux1 indexes this)
}

/** TENEMY — a monster definition from the scenario data. */
export interface Enemy {
  nameUnknown: string;
  nameUnknownPl: string;
  name: string;
  namePl: string;
  pic: number;
  calc1: HPRec;                   // group-size dice
  hprecRec: HPRec;
  cclass: number;
  ac: number;
  recsn: number;
  recs: HPRec[];
  expamt: number;
  drainamt: number;
  healpts: number;
  reward1: number;
  reward2: number;
  enmyteam: number;
  teamperc: number;
  magspels: number;
  prispels: number;
  unique: number;
  breathe: number;
  unaffct: number;
  wepvsty3: boolean[];            // 16
  sppc: boolean[];                // 16
}

export function newEnemy(): Enemy {
  return {
    nameUnknown: "", nameUnknownPl: "", name: "", namePl: "",
    pic: 0, calc1: hprec(), hprecRec: hprec(), cclass: 0, ac: 0,
    recsn: 0, recs: [], expamt: 0, drainamt: 0, healpts: 0,
    reward1: 0, reward2: 0, enmyteam: -1, teamperc: 0,
    magspels: 0, prispels: 0, unique: -1, breathe: 0, unaffct: 0,
    wepvsty3: new Array(16).fill(false),
    sppc: new Array(16).fill(false),
  };
}
