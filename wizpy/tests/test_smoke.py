"""Headless smoke tests: drive the engine with scripted keys."""

from __future__ import annotations

import threading
import time
import unittest

from wizpy.engine import rng
from wizpy.engine.game import Game
from wizpy.engine.scenario import Scenario
from wizpy.ui.console import CR, ESC, Console


class ScriptedGame:
    """Run the engine on a thread, feeding scripted keys."""

    def __init__(self, tmp_roster=None):
        rng.reseed(b"\x12\x34\x56\x78")
        self.console = Console()
        self.game = Game(self.console)
        # isolate the roster from any real save
        self.game.roster = [Scenario._blank_char()
                            for _ in range(self.game.scn.roster_size)]
        self.game.scn.save_roster = lambda roster: None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.done = False

    def _run(self):
        try:
            self.game.run()
        except SystemExit:
            pass
        self.done = True

    def start(self):
        self.thread.start()
        # skip the SYSTEM.STARTUP splash: any key at the title, S to start
        if self.wait_for("PROVING GROUNDS"):
            self.send(CR)
        if self.wait_for("S)TART GAME"):
            self.send("S")

    def send(self, *keys: str):
        for k in keys:
            for ch in k:
                self.console.feed_key(ch)

    def send_line(self, text: str):
        self.send(text, CR)

    def wait_for(self, text: str, timeout=5.0) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            screen = "\n".join(self.console.snapshot())
            if text in screen:
                return True
            time.sleep(0.02)
        return False

    def screen(self) -> str:
        return "\n".join(self.console.snapshot())


class TestRNG(unittest.TestCase):
    def test_range_and_determinism(self):
        r1 = rng.WizRandom(b"\x01\x02\x03\x04")
        r2 = rng.WizRandom(b"\x01\x02\x03\x04")
        seq1 = [r1.random() for _ in range(1000)]
        seq2 = [r2.random() for _ in range(1000)]
        self.assertEqual(seq1, seq2)
        self.assertTrue(all(0 <= v <= 32767 for v in seq1))
        # not obviously degenerate
        self.assertGreater(len(set(seq1)), 900)


class TestCastleLoop(unittest.TestCase):
    def test_boot_to_castle_and_training(self):
        s = ScriptedGame()
        s.start()
        self.assertTrue(s.wait_for("CASTLE"), s.screen())
        self.assertTrue(s.wait_for("MARKET"), s.screen())
        # Edge of town -> training grounds
        s.send("E")
        self.assertTrue(s.wait_for("T)RAINING"), s.screen())
        s.send("T")
        self.assertTrue(s.wait_for("TRAINING GROUNDS"), s.screen())

    def test_create_character(self):
        s = ScriptedGame()
        s.start()
        self.assertTrue(s.wait_for("MARKET"), s.screen())
        s.send("E")
        self.assertTrue(s.wait_for("L)EAVE THE"), s.screen())
        s.send("T")
        self.assertTrue(s.wait_for("NAME >"), s.screen())
        s.send_line("CONAN")
        self.assertTrue(s.wait_for("WANT TO CREATE IT"), s.screen())
        s.send("Y")
        self.assertTrue(s.wait_for("CHOOSE A RACE"), s.screen())
        s.send("A")   # human
        self.assertTrue(s.wait_for("CHOOSE AN ALIGNMENT"), s.screen())
        s.send("A")   # good
        self.assertTrue(s.wait_for("ENTER [+,-]"), s.screen())
        # dump all points into strength until it stops, then luck; simplest:
        # press '+' 30 times on STRENGTH, RET x5 to LUCK, '+' 30 times
        s.send("+" * 30)
        for _ in range(5):
            s.send(CR)
            s.send("+" * 30)
        time.sleep(0.3)
        s.send(ESC)
        self.assertTrue(s.wait_for("CHOOSE A CLASS"), s.screen())
        s.send("A")   # fighter
        self.assertTrue(s.wait_for("KEEP THIS CHARACTER"), s.screen())
        s.send("Y")
        self.assertTrue(s.wait_for("TRAINING GROUNDS"), s.screen())
        roster_names = [c.name for c in s.game.roster]
        self.assertIn("CONAN", roster_names)
        conan = next(c for c in s.game.roster if c.name == "CONAN")
        self.assertEqual(conan.charlev, 1)
        self.assertGreaterEqual(conan.hpmax, 2)
        self.assertGreaterEqual(conan.gold, 90)


class TestMazeLoop(unittest.TestCase):
    def _make_party_and_enter_maze(self, s: ScriptedGame):
        s.start()
        self.assertTrue(s.wait_for("MARKET"), s.screen())
        # create BORIS the fighter
        s.send("E")
        s.wait_for("L)EAVE THE")
        s.send("T")
        s.wait_for("NAME >")
        s.send_line("BORIS")
        s.wait_for("WANT TO CREATE IT")
        s.send("Y")
        s.wait_for("CHOOSE A RACE")
        s.send("A")
        s.wait_for("CHOOSE AN ALIGNMENT")
        s.send("A")
        s.wait_for("ENTER [+,-]")
        s.send("+" * 30)
        for _ in range(5):
            s.send(CR)
            s.send("+" * 30)
        time.sleep(0.3)
        s.send(ESC)
        s.wait_for("CHOOSE A CLASS")
        s.send("A")
        s.wait_for("KEEP THIS CHARACTER")
        s.send("Y")
        s.wait_for("TRAINING GROUNDS")
        s.send(CR)                     # empty name -> castle
        self.assertTrue(s.wait_for("MARKET"), s.screen())
        s.send("G")                    # Gilgamesh's tavern
        self.assertTrue(s.wait_for("A)DD A MEMBER"), s.screen())
        s.send("A")
        s.wait_for("WHO WILL JOIN")
        s.send_line("BORIS")
        time.sleep(0.2)
        s.send(CR)                     # leave tavern
        self.assertTrue(s.wait_for("MARKET"), s.screen())
        s.send("E")                    # edge of town
        self.assertTrue(s.wait_for("M)AZE"), s.screen())
        s.send("M")                    # enter maze -> equip -> camp

    def test_enter_maze_and_walk(self):
        s = ScriptedGame()
        s._maze_ok = len(s.game.scn.mazes) == 10
        self.assertTrue(s._maze_ok, "maze.json missing/short")
        self._make_party_and_enter_maze(s)
        self.assertTrue(s.wait_for("CAMP"), s.screen())
        s.send("L")                    # leave camp -> equip6 -> runner
        self.assertTrue(s.wait_for("F)ORWARD"), s.screen())
        # (0,0) is the stairs square: answer the take-stairs prompt
        if s.wait_for("TAKE THEM", timeout=1.0):
            s.send("N")
        # walk: turn right (east) and step forward a few times
        s.send("R")
        for _ in range(3):
            s.send("F")
            time.sleep(0.1)
            if s.wait_for("TAKE THEM", timeout=0.2):
                s.send("N")
        time.sleep(0.3)
        self.assertIn("F)ORWARD", s.screen())
        # camp again and check the party is alive
        s.send("C")
        self.assertTrue(s.wait_for("CAMP"), s.screen())
        self.assertEqual(s.game.charactr[0].name, "BORIS")
        self.assertGreater(s.game.charactr[0].hpleft, 0)


class TestCombat(unittest.TestCase):
    def test_fight_bubbly_slimes(self):
        from wizpy.engine import combat as combat_mod
        from wizpy.engine import rewards as rewards_mod
        from wizpy.engine.game import ExitSegment
        from wizpy.engine.types import CClass, Race, Status, XGoto

        rng.reseed(b"\x99\x88\x77\x66")
        console = Console()
        game = Game(console)
        game.scn.save_roster = lambda roster: None

        hero = game.charactr[0]
        hero.name = "AJAX"
        hero.race = Race.HUMAN
        hero.cclass = CClass.FIGHTER
        hero.status = Status.OK
        hero.align = 1
        hero.attrib = [18, 10, 10, 18, 18, 18]
        hero.charlev = 5
        hero.maxlevac = 5
        hero.hpmax = 40
        hero.hpleft = 40
        hero.luckskil = [10] * 5
        game.partycnt = 1
        game.chardisk[0] = 0
        game.mazelev = 1
        game.enemyinx = 0     # BUBBLY SLIME
        game.attk012 = 0
        game.xgoto = XGoto.XCOMBAT
        console.graphics()   # combat is entered from the maze (GRAPHICS)

        from wizpy.engine.utilitie import equipchr
        equipchr(game, 0, equipall=True)
        hero.hpleft = hero.hpmax

        result = {}

        def run():
            try:
                combat_mod.combat(game)
            except ExitSegment:
                pass
            result["xgoto_after_combat"] = game.xgoto
            if game.xgoto in (XGoto.XREWARD, XGoto.XREWARD2):
                try:
                    rewards_mod.rewards(game)
                except ExitSegment:
                    pass
            result["done"] = True

        t = threading.Thread(target=run, daemon=True)
        t.start()

        # a tiny bot answering combat prompts
        deadline = time.time() + 20
        while not result.get("done") and time.time() < deadline:
            screen = "\n".join(console.snapshot())
            if "'S OPTIONS" in screen and "F)IGHT" in screen:
                console.feed_key("F")
                time.sleep(0.05)
            elif "FIGHT AGAINST GROUP" in screen:
                console.feed_key("1")
                time.sleep(0.05)
            elif "LEAVE IN PEACE" in screen:
                console.feed_key("F")
                time.sleep(0.05)
            elif "PRESS [RETURN] TO FIGHT" in screen:
                console.feed_key(CR)
                time.sleep(0.05)
            elif "A CHEST" in screen and "O)PEN" in screen:
                console.feed_key("O")
                time.sleep(0.05)
                console.feed_key("1")
                time.sleep(0.05)
            else:
                time.sleep(0.02)
        self.assertTrue(result.get("done"),
                        "combat did not finish:\n"
                        + "\n".join(console.snapshot()))
        self.assertEqual(hero.status, Status.OK)
        self.assertGreater(hero.exp, 0, "no XP awarded")


if __name__ == "__main__":
    unittest.main()
