"""Scenario data access — replaces GETREC/GETRECW disk-block I/O.

The original reads typed records out of SCENARIO.DATA via a block cache
(GETREC with ZMAZE/ZENEMY/ZOBJECT/ZCHAR/ZEXP...).  Here the same data
lives in JSON under wizpy/data/, and the character roster is a JSON save
file (the moral equivalent of the character records on the scenario disk).
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from wizpy.engine.types import (
    Align, CClass, Enemy, EnemyCalc, HPRec, MazeLevel, ObjRec, ObjType,
    Race, Square, Status, Wall, Character, Possession,
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SAVE_DIR = Path(__file__).resolve().parent.parent / "saves"

ROSTER_FILE = SAVE_DIR / "roster.json"


def _load_json(name: str):
    with open(DATA_DIR / name) as f:
        return json.load(f)


class Scenario:
    """Loaded-once scenario database (the SCNTOC + record files)."""

    def __init__(self) -> None:
        toc = _load_json("scenario_toc.json")
        self.gamename: str = toc["gamename"]
        self.race_names: list[str] = toc["race_names"]
        self.class_names: list[str] = toc["class_names"]
        self.status_names: list[str] = toc["status_names"]
        self.align_names: list[str] = toc["align_names"]
        self.roster_size: int = toc["roster_size"]

        # SPELLGRP / SPELL012 / spell names, indexed 1..50
        self.spell_name: dict[int, str] = {}
        self.spell_group: dict[int, int] = {}
        self.spell_book: dict[int, str] = {}
        self.spell_target: dict[int, int] = {}
        for s in toc["spells"]:
            self.spell_name[s["id"]] = s["name"]
            self.spell_group[s["id"]] = s["group"]
            self.spell_book[s["id"]] = s["book"]
            self.spell_target[s["id"]] = s["target"]

        # TEXP — exp_tables[class][0..12]
        self.exp_tables: dict[CClass, list[int]] = {
            CClass[name]: vals for name, vals in toc["exp_tables"].items()
        }

        try:
            self.rewards: list[dict] = _load_json("rewards.json")
        except FileNotFoundError:
            self.rewards = []
        self.objects: list[ObjRec] = self._load_objects()
        self.enemies: list[Enemy] = self._load_enemies()
        self.mazes: list[MazeLevel] = self._load_mazes()

    # -- record loaders (GETREC equivalents) --------------------------------

    def _load_objects(self) -> list[ObjRec]:
        try:
            raw = _load_json("items.json")
        except FileNotFoundError:
            return []
        out = []
        for r in raw:
            out.append(ObjRec(
                name=r["name"], name_unknown=r["name_unknown"],
                objtype=ObjType(r["objtype"]), align=Align(r["align"]),
                cursed=r["cursed"], special=r["special"],
                changeto=r["changeto"], chgchanc=r["chgchanc"],
                price=r["price"], boltacxx=r["boltacxx"],
                spellpwr=r["spellpwr"], classuse=r["classuse"],
                healpts=r["healpts"],
                wepvsty2=r["wepvsty2"], wepvsty3=r["wepvsty3"],
                armormod=r["armormod"], wephitmd=r["wephitmd"],
                wephpdam=HPRec(**r["wephpdam"]),
                xtraswng=r["xtraswng"], crithitm=r["crithitm"],
                wepvstyp=r["wepvstyp"],
            ))
        return out

    def _load_enemies(self) -> list[Enemy]:
        try:
            raw = _load_json("monsters.json")
        except FileNotFoundError:
            return []
        out = []
        for r in raw:
            out.append(Enemy(
                name_unknown=r["name_unknown"],
                name_unknown_pl=r["name_unknown_pl"],
                name=r["name"], name_pl=r["name_pl"], pic=r.get("pic", 0),
                calc1=HPRec(**r["group_size"]), hprec=HPRec(**r["hprec"]),
                cclass=r["cclass"], ac=r["ac"], recsn=r["recsn"],
                recs=[HPRec(**d) for d in r["recs"]],
                expamt=r["expamt"], drainamt=r["drainamt"],
                healpts=r["healpts"], reward1=r["reward1"],
                reward2=r["reward2"], enmyteam=r["enmyteam"],
                teamperc=r["teamperc"], magspels=r["magspels"],
                prispels=r["prispels"], unique=r.get("unique", 0),
                breathe=r["breathe"], unaffct=r["unaffct"],
                wepvsty3=r["wepvsty3"], sppc=r["sppc"],
            ))
        return out

    def _load_mazes(self) -> list[MazeLevel]:
        try:
            raw = _load_json("maze.json")
        except FileNotFoundError:
            return []
        out = []
        for r in raw:
            out.append(MazeLevel(
                w=[[Wall(v) for v in col] for col in r["w"]],
                s=[[Wall(v) for v in col] for col in r["s"]],
                e=[[Wall(v) for v in col] for col in r["e"]],
                n=[[Wall(v) for v in col] for col in r["n"]],
                fights=r["fights"], sqrextra=r["sqrextra"],
                sqretype=[Square(v) for v in r["sqretype"]],
                aux0=r["aux0"], aux1=r["aux1"], aux2=r["aux2"],
                enmycalc=[EnemyCalc(**e) for e in r["enmycalc"]],
                events=r.get("events", []),
            ))
        return out

    # -- character roster (ZCHAR records) ------------------------------------

    def load_roster(self) -> list[Character]:
        SAVE_DIR.mkdir(exist_ok=True)
        if not ROSTER_FILE.exists():
            # A fresh scenario disk: every slot is an empty LOST record.
            return [self._blank_char() for _ in range(self.roster_size)]
        with open(ROSTER_FILE) as f:
            raw = json.load(f)
        roster = []
        for r in raw:
            c = Character(**{**r,
                "race": Race(r["race"]), "cclass": CClass(r["cclass"]),
                "status": Status(r["status"]), "align": Align(r["align"]),
                "hpdamrc": HPRec(**r["hpdamrc"]),
                "possessions": [Possession(**p) for p in r["possessions"]],
            })
            roster.append(c)
        while len(roster) < self.roster_size:
            roster.append(self._blank_char())
        return roster

    def save_roster(self, roster: list[Character]) -> None:
        SAVE_DIR.mkdir(exist_ok=True)
        raw = []
        for c in roster:
            d = asdict(c)
            d["race"] = int(c.race)
            d["cclass"] = int(c.cclass)
            d["status"] = int(c.status)
            d["align"] = int(c.align)
            raw.append(d)
        tmp = ROSTER_FILE.with_suffix(".tmp")
        with open(tmp, "w") as f:
            json.dump(raw, f, indent=1)
        tmp.replace(ROSTER_FILE)

    @staticmethod
    def _blank_char() -> Character:
        c = Character()
        c.status = Status.LOST  # LOST == free roster slot, as in CREATE
        return c
