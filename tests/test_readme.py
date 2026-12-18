"""The README has to keep up with the game it describes."""

import re
import types
import unittest
from pathlib import Path

from space_shooter import game
from space_shooter.__main__ import NEEDS_GHOSTTY
from space_shooter.self_test import Recorder

README = (Path(__file__).resolve().parent.parent / "README.md").read_text("utf-8")

# A row of the tuning table: | `NAME` | value | ...
TUNING_ROW = re.compile(r"^\| `([A-Z_]+)` \| ([\d.]+) \|", re.MULTILINE)
# A setting to try: `NAME = value`
SUGGESTION = re.compile(r"`([A-Z_]+) = [\d.]+`")
# A row of the report table: | `name`, `name` | ...
REPORT_ROW = re.compile(r"^\| (`[a-z_]+`(?:, `[a-z_]+`)*) \|", re.MULTILINE)

TUNING = {
    "START_LIVES", "ENEMY_INTERVAL", "ENEMY_MIN_SPEED", "ENEMY_MAX_SPEED",
    "SHIP_SPEED", "SHOT_INTERVAL", "SHOT_SPEED", "ENEMY_POINTS",
}  # fmt: skip


class ReadmeTest(unittest.TestCase):
    def test_commands(self):
        for command in (
            "python3 -m space_shooter\n",
            "python3 -m unittest discover -s tests\n",
            "python3 -m space_shooter --self-test --report ",
        ):
            self.assertIn(command, README)

    def test_controls(self):
        for key in ("| Left and right arrows |", "| Space |", "| P |", "| Enter |", "| Q |"):
            self.assertIn(key, README)

    def test_ghostty_message_is_quoted_as_the_game_prints_it(self):
        self.assertIn(NEEDS_GHOSTTY, README)

    def test_tuning_table_gives_the_numbers_the_game_comes_with(self):
        rows = dict(TUNING_ROW.findall(README))
        self.assertEqual(set(rows), TUNING)
        for name, value in rows.items():
            with self.subTest(name):
                self.assertEqual(float(value), getattr(game, name))
        self.assertIn("`space_shooter/game.py`", README)
        self.assertIn(f"You have {game.START_LIVES} lives", README)
        self.assertIn(f"worth {game.ENEMY_POINTS} points", README)
        self.assertIn(
            f"{game.FIELD_WIDTH} units wide and {game.FIELD_HEIGHT} tall", README
        )

    def test_settings_to_try_are_real_names(self):
        suggested = SUGGESTION.findall(README)
        self.assertTrue(suggested)
        self.assertLessEqual(set(suggested), TUNING)

    def test_report_names_are_the_ones_the_self_test_writes(self):
        controls = types.SimpleNamespace(presses=[], finished=False, seconds=0.0)
        report = Recorder(controls).report(None)
        named = re.findall(r"[a-z_]+", " ".join(REPORT_ROW.findall(README)))
        self.assertGreaterEqual(len(named), 4)
        self.assertLessEqual(set(named), set(report))


if __name__ == "__main__":
    unittest.main()
