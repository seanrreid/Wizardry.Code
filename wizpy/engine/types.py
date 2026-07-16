"""Global types ported from WIZ.TEXT (Wiz1A) — the PROGRAM WIZARDRY globals.

Each class/enum cites the Pascal type it mirrors.  Field names are
pythonic snake_case but kept recognizably close to the originals so the
Pascal can be diffed against this file.

TWIZLONG (a 3x4-digit decimal long, 0..999_999_999_999) is represented as
a plain Python int; `clamp_long` reproduces the original's ceiling.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, IntEnum

# TWIZLONG helpers ----------------------------------------------------------

WIZLONG_MAX = 999_999_999_999  # LOW/MID/HIGH each 0..9999


def clamp_long(value: int) -> int:
    return max(0, min(value, WIZLONG_MAX))


# Enumerations from WIZ.TEXT ------------------------------------------------

class XGoto(Enum):
    """TXGOTO — the scene dispatcher states."""
    XDONE = 0
    XTRAININ = 1
    XCASTLE = 2
    XGILGAMS = 3
    XINSPECT = 4
    XBOLTAC = 5
    XCANT = 6
    XRUNNER = 7
    XCOMBAT = 8
    XNEWMAZE = 9
    XCHK4WIN = 10
    XREWARD = 11
    XINSPCT2 = 12
    XEQUIP6 = 13
    XEQPDSP = 14
    XREORDER = 15
    XCEMETRY = 16
    XINSPCT3 = 17
    XBCK2CMP = 18
    XBCK2ROL = 19
    XCMP2EQ6 = 20
    XUNUSED = 21
    XREWARD2 = 22
    XSCNMSG = 23
    XCAMPSTF = 24
    XEDGTOWN = 25
    XINSAREA = 26
    XBK2CMP2 = 27


class Race(IntEnum):
    """TRACE"""
    NORACE = 0
    HUMAN = 1
    ELF = 2
    DWARF = 3
    GNOME = 4
    HOBBIT = 5


class CClass(IntEnum):
    """TCLASS"""
    FIGHTER = 0
    MAGE = 1
    PRIEST = 2
    THIEF = 3
    BISHOP = 4
    SAMURAI = 5
    LORD = 6
    NINJA = 7


class Align(IntEnum):
    """TALIGN"""
    UNALIGN = 0
    GOOD = 1
    NEUTRAL = 2
    EVIL = 3


class Status(IntEnum):
    """TSTATUS — ordering matters: code compares with < and >= (e.g. >= DEAD)."""
    OK = 0
    AFRAID = 1
    ASLEEP = 2
    PLYZE = 3
    STONED = 4
    DEAD = 5
    ASHES = 6
    LOST = 7


class Attrib(IntEnum):
    """TATTRIB"""
    STRENGTH = 0
    IQ = 1
    PIETY = 2
    VITALITY = 3
    AGILITY = 4
    LUCK = 5


class ObjType(IntEnum):
    """TOBJTYPE"""
    WEAPON = 0
    ARMOR = 1
    SHIELD = 2
    HELMET = 3
    GAUNTLET = 4
    SPECIAL = 5
    MISC = 6


class Wall(IntEnum):
    """TWALL"""
    OPEN = 0
    WALL = 1
    DOOR = 2
    HIDEDOOR = 3


class Square(IntEnum):
    """TSQUARE"""
    NORMAL = 0
    STAIRS = 1
    PIT = 2
    CHUTE = 3
    SPINNER = 4
    DARK = 5
    TRANSFER = 6
    OUCHY = 7
    BUTTONZ = 8
    ROCKWATE = 9
    FIZZLE = 10
    SCNMSG = 11
    ENCOUNTE = 12


class SpellTarget(IntEnum):
    """TSPEL012"""
    GENERIC = 0
    PERSON = 1
    GROUP = 2


# Records -------------------------------------------------------------------

@dataclass
class HPRec:
    """THPREC — dice spec: LEVEL d HPFAC + HPMINAD."""
    level: int = 0
    hpfac: int = 0
    hpminad: int = 0


@dataclass
class Possession:
    """TCHAR.POSS.POSSESS[i]"""
    equipped: bool = False
    cursed: bool = False
    identified: bool = False
    eqindex: int = 0  # index into the object (item) table


@dataclass
class Character:
    """TCHAR"""
    name: str = ""
    password: str = ""
    in_maze: bool = False
    race: Race = Race.NORACE
    cclass: CClass = CClass.FIGHTER
    age: int = 0                      # in weeks (AGE DIV 52 shown as years)
    status: Status = Status.OK
    align: Align = Align.UNALIGN
    attrib: list[int] = field(default_factory=lambda: [0] * 6)   # 0..18 each
    luckskil: list[int] = field(default_factory=lambda: [0] * 5)  # 0..31 each
    gold: int = 0                     # TWIZLONG
    possessions: list[Possession] = field(default_factory=list)  # max 8
    exp: int = 0                      # TWIZLONG
    maxlevac: int = 0
    charlev: int = 0
    hpleft: int = 0
    hpmax: int = 0
    # SPELLSKN — indexed by 1-based spell id (1=HALITO .. 50=KADORTO);
    # index 0 unused.  (Pascal declared 0..49 with range checks off.)
    spells_known: list[bool] = field(default_factory=lambda: [False] * 51)
    magesp: list[int] = field(default_factory=lambda: [0] * 7)    # points/level
    priestsp: list[int] = field(default_factory=lambda: [0] * 7)
    hpcalcmd: int = 0
    armorcl: int = 10
    healpts: int = 0
    crithitm: bool = False
    swingcnt: int = 0
    hpdamrc: HPRec = field(default_factory=HPRec)
    wepvsty2: list[list[bool]] = field(
        default_factory=lambda: [[False] * 14, [False] * 14])
    wepvsty3: list[list[bool]] = field(
        default_factory=lambda: [[False] * 7, [False] * 7])
    wepvstyp: list[bool] = field(default_factory=lambda: [False] * 14)
    # LOSTXYL variant record: LOCATION for dead bodies (x, y, level, 0),
    # POISNAMT for poison amounts, AWARDS for award bits — same 4 ints.
    lostxyl: list[int] = field(default_factory=lambda: [0] * 4)

    @property
    def poss_count(self) -> int:
        return len(self.possessions)


@dataclass
class ObjRec:
    """TOBJREC — an item definition from the scenario data."""
    name: str = ""
    name_unknown: str = ""
    objtype: ObjType = ObjType.MISC
    align: Align = Align.UNALIGN
    cursed: bool = False
    special: int = 0
    changeto: int = 0
    chgchanc: int = 0
    price: int = 0                    # TWIZLONG
    boltacxx: int = 0                 # stock at Boltac's (-1 = unlimited)
    spellpwr: int = 0
    classuse: list[bool] = field(default_factory=lambda: [False] * 8)
    healpts: int = 0
    wepvsty2: list[bool] = field(default_factory=lambda: [False] * 16)
    wepvsty3: list[bool] = field(default_factory=lambda: [False] * 16)
    armormod: int = 0
    wephitmd: int = 0
    wephpdam: HPRec = field(default_factory=HPRec)
    xtraswng: int = 0
    crithitm: bool = False
    wepvstyp: list[bool] = field(default_factory=lambda: [False] * 14)


@dataclass
class EnemyCalc:
    """TMAZE.ENMYCALC[i]"""
    minenemy: int = 0
    multwors: int = 0
    worse01: int = 0
    range0n: int = 0
    percwors: int = 0


@dataclass
class MazeLevel:
    """TMAZE — one 20x20 dungeon level. Indexed [x][y], y increases north."""
    w: list[list[Wall]] = field(default_factory=list)
    s: list[list[Wall]] = field(default_factory=list)
    e: list[list[Wall]] = field(default_factory=list)
    n: list[list[Wall]] = field(default_factory=list)
    fights: list[list[int]] = field(default_factory=list)
    sqrextra: list[list[int]] = field(default_factory=list)   # 0..15
    sqretype: list[Square] = field(default_factory=list)      # 16 entries
    aux0: list[int] = field(default_factory=lambda: [0] * 16)
    aux1: list[int] = field(default_factory=lambda: [0] * 16)
    aux2: list[int] = field(default_factory=lambda: [0] * 16)
    enmycalc: list[EnemyCalc] = field(default_factory=lambda: [
        EnemyCalc(), EnemyCalc(), EnemyCalc()])
    # port extension: named special events (SCNMSG aux1 indexes this)
    events: list[str] = field(default_factory=list)


@dataclass
class Enemy:
    """TENEMY — a monster definition from the scenario data."""
    name_unknown: str = ""
    name_unknown_pl: str = ""
    name: str = ""
    name_pl: str = ""
    pic: int = 0
    calc1: HPRec = field(default_factory=HPRec)   # group-size dice
    hprec: HPRec = field(default_factory=HPRec)
    cclass: int = 0
    ac: int = 0
    recsn: int = 0                    # number of attacks
    recs: list[HPRec] = field(default_factory=list)   # up to 7 attack dice
    expamt: int = 0                   # TWIZLONG
    drainamt: int = 0
    healpts: int = 0
    reward1: int = 0
    reward2: int = 0
    enmyteam: int = 0
    teamperc: int = 0
    magspels: int = 0
    prispels: int = 0
    unique: int = 0
    breathe: int = 0
    unaffct: int = 0
    wepvsty3: list[bool] = field(default_factory=lambda: [False] * 16)
    sppc: list[bool] = field(default_factory=lambda: [False] * 16)


@dataclass
class BattleEnemyGroup:
    """TENEMY2 — one of the four enemy groups during combat."""
    identified: bool = False
    alivecnt: int = 0
    enmycnt: int = 0
    enemyid: int = 0
    # TEMP04: per-monster combat state (up to 9 per group)
    monsters: list[dict] = field(default_factory=list)
    b: Enemy = field(default_factory=Enemy)
