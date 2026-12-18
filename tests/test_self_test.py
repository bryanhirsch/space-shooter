"""The self-test: the game playing by itself, and the report it writes."""

import json
import os
import signal
import tempfile
import types
import unittest
from pathlib import Path

from pty_helper import OTHER_TERMINAL, UNDONE_BY, PtySession, assert_restored
from screen_reader import ScreenReader

from space_shooter import self_test, sprites
from space_shooter.__main__ import NEEDS_GHOSTTY
from space_shooter.controls import EventKind, Key, KeyEvent, KeyParser
from space_shooter.game import FIELD_WIDTH, START_LIVES, Game
from space_shooter.graphics import ASK_SUPPORT
from space_shooter.loop import FRAMES_PER_SECOND
from space_shooter.self_test import LEFT, RIGHT, SPACE, Q, Recorder, ScriptedControls
from space_shooter.terminal import ENTER_GAME_MODE

READY = b"Press ENTER to start"
ACCEPTED = b"\x1b_Gi=999;OK\x1b\\"
REFUSED = b"\x1b_Gi=999;ENOTSUPPORTED:no images here\x1b\\"

PRESS, RELEASE = EventKind.PRESS, EventKind.RELEASE

REPORT_KEYS = {
    "completed", "graphics_supported", "seconds", "frames", "frames_per_second",
    "slowest_frames_per_second", "average_frame_ms", "slowest_frame_ms",
    "average_work_ms", "slowest_work_ms", "start_up_ms", "key_to_frame_ms",
    "slowest_key_to_frame_ms", "key_presses_timed", "score", "lives",
}  # fmt: skip


class Clock:
    """A clock that tests move by hand."""

    def __init__(self, now=100.0):
        self.now = now

    def __call__(self):
        return self.now


def arrow_presses(keys):
    """When each arrow key goes down in a script."""
    parser = KeyParser()
    return [
        seconds
        for seconds, data in keys
        for key, kind in parser.feed(data)
        if key in (Key.LEFT, Key.RIGHT) and kind is PRESS
    ]


class ScriptTest(unittest.TestCase):
    def test_script_starts_the_game_plays_and_quits_after_ten_seconds(self):
        keys = self_test.script()
        self.assertEqual(keys, sorted(keys))
        parser, down, events = KeyParser(), set(), []
        for seconds, data in keys:
            for key, kind in parser.feed(data):
                events.append((seconds, key, kind))
                # Every key goes down and comes up in turn.
                self.assertEqual(key in down, kind is RELEASE, (seconds, key))
                down.symmetric_difference_update({key})
        self.assertEqual(events[0][1:], (Key.ENTER, PRESS))
        self.assertEqual(events[-1], (10, Key.Q, PRESS))
        self.assertEqual(down, {Key.Q}, "every other key was let go")
        # The ship fires for nearly the whole game, and turns many times.
        fire = [seconds for seconds, key, _ in events if key is Key.SPACE]
        self.assertLess(fire[0], 1)
        self.assertGreater(fire[1], 9)
        self.assertGreaterEqual(len(arrow_presses(keys)), 8)

    def test_arrows_go_down_at_different_moments_between_frames(self):
        # A press just before a frame is shown sooner than one just after, so
        # the presses are spread over the time between two frames.
        moments = {
            round(seconds * FRAMES_PER_SECOND % 1, 1) % 1
            for seconds in arrow_presses(self_test.script())
        }
        self.assertGreaterEqual(len(moments), 4, moments)


class ScriptedControlsTest(unittest.TestCase):
    def setUp(self):
        self.keyboard, self.typing = os.pipe()
        self.addCleanup(os.close, self.keyboard)
        self.addCleanup(lambda: self.typing is None or os.close(self.typing))
        self.clock = Clock()
        keys = [(0.5, RIGHT[0]), (1.0, RIGHT[1] + LEFT[0] + SPACE[0]), (2.0, Q[0])]
        self.controls = ScriptedControls(self.keyboard, keys, self.clock)

    def poll_at(self, seconds):
        self.clock.now = 100.0 + seconds
        return self.controls.poll()

    def test_keys_are_pressed_at_their_times(self):
        self.assertEqual(self.poll_at(0), [])  # the script starts at this poll
        self.assertEqual(self.poll_at(0.49), [])
        self.assertEqual(self.controls.held, set())

        self.assertEqual(self.poll_at(0.5), [KeyEvent(Key.RIGHT, PRESS)])
        self.assertEqual(self.controls.held, {Key.RIGHT})
        self.assertEqual(self.poll_at(0.6), [])
        self.assertEqual(self.controls.held, {Key.RIGHT}, "the key stays down")

        self.assertEqual(
            self.poll_at(1.0),
            [
                KeyEvent(Key.RIGHT, RELEASE),
                KeyEvent(Key.LEFT, PRESS),
                KeyEvent(Key.SPACE, PRESS),
            ],
        )
        self.assertEqual(self.controls.held, {Key.LEFT, Key.SPACE})
        self.assertFalse(self.controls.finished)

        self.assertEqual(self.poll_at(2.5), [KeyEvent(Key.Q, PRESS)])
        self.assertTrue(self.controls.finished)
        self.assertEqual(self.controls.seconds, 2.5)

    def test_a_press_is_timed_from_the_script_not_from_the_poll(self):
        self.poll_at(0)
        self.poll_at(0.513)  # the next frame, a little after the key went down
        self.assertEqual(self.controls.presses, [(Key.RIGHT, 100.5)])
        self.poll_at(0.53)
        self.assertEqual(self.controls.presses, [], "each press is given once")
        # Keys that were due in the same frame keep their own times.
        self.poll_at(2.2)
        self.assertEqual(
            self.controls.presses,
            [(Key.LEFT, 101.0), (Key.SPACE, 101.0), (Key.Q, 102.0)],
        )

    def test_the_real_keyboard_can_only_quit(self):
        self.poll_at(0)
        os.write(self.typing, b"\x1b[1;1:1D" + ACCEPTED + b"\x1b[32;1:1u")
        self.assertEqual(self.poll_at(0.1), [])
        self.assertEqual(self.controls.held, set(), "a real arrow doesn't steer")
        self.assertIn(ACCEPTED, self.controls.received)

        os.write(self.typing, b"\x1b[113;1:1u")
        self.assertEqual(self.poll_at(0.2), [KeyEvent(Key.Q, PRESS)])
        self.assertFalse(self.controls.finished, "the script was cut short")
        os.write(self.typing, b"\x1b[99;5u")
        self.assertEqual(self.poll_at(0.3), [KeyEvent(Key.CTRL_C, PRESS)])

    def test_closed_terminal(self):
        self.poll_at(0)
        os.close(self.typing)
        self.typing = None
        with self.assertRaises(EOFError):
            self.poll_at(0.1)


class RecorderTest(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.controls = types.SimpleNamespace(presses=[], finished=True, seconds=10.0)
        self.recorder = Recorder(self.controls, self.clock)
        self.game = Game(1)

    def frame(self, began, drawn, presses=(), ship_moves=0):
        """Draw one frame. The times are in seconds after the clock's start."""
        self.controls.presses = [(key, 100 + pressed) for key, pressed in presses]
        self.game.ship.x += ship_moves
        self.clock.now = 100 + drawn
        self.recorder.frame(self.game, 100 + began)

    def test_report(self):
        self.frame(0.200, 0.250)  # the first frame sends the images
        self.frame(0.266, 0.268, [(Key.RIGHT, 0.260)], ship_moves=3)
        self.frame(0.283, 0.288, [(Key.LEFT, 0.270)], ship_moves=-3)
        self.game.score, self.game.lives = 30, 2
        self.assertEqual(
            self.recorder.report(graphics_supported=True),
            {
                "completed": True,
                "graphics_supported": True,
                "seconds": 10.0,
                "frames": 3,
                "frames_per_second": 52.6,  # gaps of 18 and 20 ms
                "slowest_frames_per_second": 50.0,
                "average_frame_ms": 19.0,
                "slowest_frame_ms": 20.0,
                "average_work_ms": 3.5,  # 2 and 5 ms; the first isn't counted
                "slowest_work_ms": 5.0,
                "start_up_ms": 250.0,
                "key_to_frame_ms": 13.0,  # 8 and 18 ms
                "slowest_key_to_frame_ms": 18.0,
                "key_presses_timed": 2,
                "score": 30,
                "lives": 2,
            },
        )

    def test_a_press_is_timed_only_if_the_frame_shows_the_ship_going_its_way(self):
        self.frame(0.0, 0.01)
        self.frame(0.1, 0.11, [(Key.RIGHT, 0.09)])  # at the wall, say
        self.frame(0.2, 0.21, [(Key.LEFT, 0.19)], ship_moves=3)  # the wrong way
        self.frame(0.3, 0.31, [(Key.SPACE, 0.29)], ship_moves=3)  # not an arrow
        self.frame(0.4, 0.41, ship_moves=3)  # no key went down
        report = self.recorder.report(None)
        self.assertEqual(report["key_presses_timed"], 0)
        self.assertIsNone(report["key_to_frame_ms"])
        self.assertIsNone(report["slowest_key_to_frame_ms"])
        self.assertIsNone(report["graphics_supported"])

    def test_report_with_nothing_measured(self):
        self.controls.finished, self.controls.seconds = False, 0.0
        report = self.recorder.report(None)
        self.assertEqual(set(report), REPORT_KEYS)
        self.assertEqual(report.pop("frames"), 0)
        self.assertEqual(report.pop("key_presses_timed"), 0)
        self.assertIs(report.pop("completed"), False)
        self.assertEqual(report.pop("seconds"), 0.0)
        self.assertEqual(set(report.values()), {None})
        json.dumps(report)


class SelfTestTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "report.json"

    def self_test(self, timeout=10, **kwargs):
        args = ["-m", "space_shooter", "--self-test", "--report", self.path]
        return PtySession(args, timeout=timeout, **kwargs)

    def report(self):
        return json.loads(self.path.read_text("utf-8"))

    def test_plays_by_itself_for_ten_seconds_and_writes_the_report(self):
        with self.self_test(timeout=30) as session:
            session.wait_for(ASK_SUPPORT)
            session.send(ACCEPTED)
            self.assertEqual(session.wait(), 0, session.output[-500:])
        assert_restored(self, session)
        self.assertTrue(session.output.endswith(f"Wrote {self.path}\r\n".encode()))

        report = self.report()
        self.assertEqual(set(report), REPORT_KEYS)
        self.assertIs(report["completed"], True)
        self.assertIs(report["graphics_supported"], True)
        self.assertGreaterEqual(report["seconds"], 10)
        self.assertLess(report["seconds"], 10.5)

        # Smooth: 30 frames a second or better, counting the waits.
        self.assertLess(report["average_frame_ms"], 33)
        self.assertGreaterEqual(report["frames_per_second"], 30)
        self.assertGreaterEqual(report["slowest_frame_ms"], report["average_frame_ms"])
        self.assertLess(report["average_work_ms"], report["average_frame_ms"])
        self.assertGreaterEqual(report["slowest_work_ms"], report["average_work_ms"])
        self.assertGreater(report["start_up_ms"], 0)
        seconds_drawing = (report["frames"] - 1) * report["average_frame_ms"] / 1000
        self.assertAlmostEqual(seconds_drawing, report["seconds"], delta=0.1)

        # Every arrow press moved the ship, and soon.
        presses = len(arrow_presses(self_test.script()))
        self.assertEqual(report["key_presses_timed"], presses)
        self.assertGreater(report["key_to_frame_ms"], 0)
        self.assertLess(report["key_to_frame_ms"], 33)
        self.assertGreaterEqual(
            report["slowest_key_to_frame_ms"], report["key_to_frame_ms"]
        )

        # It was a real round: enemies were shot, and the game was still on.
        self.assertGreaterEqual(report["score"], 10)
        self.assertIn(report["lives"], range(1, START_LIVES + 1))
        self.assert_a_round_was_drawn(session.output, report)

    def assert_a_round_was_drawn(self, output, report):
        """Follow the output as the terminal would, and check what it showed."""
        screen = ScreenReader()
        ship, seen = [], set()

        def note_frame():
            for placement in screen.placed(sprites.SHIP):
                ship.append(screen.position(placement)[0])
            art = {"shot": sprites.SHOT, "explosion": sprites.EXPLOSION[0]}
            art |= {("enemy", n): look for n, look in enumerate(sprites.ENEMIES)}
            seen.update(name for name, look in art.items() if screen.placed(look))

        screen.on_frame = note_frame
        screen.feed(output)
        self.assertEqual(screen.stray, ENTER_GAME_MODE + ASK_SUPPORT)
        self.assertIn("Press ENTER to start", screen.written)
        self.assertNotIn("GAME OVER", screen.written)
        self.assertNotIn("PAUSED", screen.written)
        self.assertEqual(
            screen.row(1).split(),
            ["SCORE", str(report["score"]), "LIVES", str(report["lives"])],
        )
        # The ship went both ways from the middle, where it starts.
        self.assertGreater(max(ship), FIELD_WIDTH / 2 + 40)
        self.assertLess(min(ship), FIELD_WIDTH / 2 - 40)
        self.assertLessEqual({"shot", "explosion"}, seen)
        self.assertTrue(seen & {("enemy", n) for n in range(len(sprites.ENEMIES))})
        frames = len(screen.images.frames)
        self.assertLessEqual(frames, report["frames"])
        self.assertGreater(frames, report["frames"] / 2)

    def test_quitting_early_says_so_in_the_report(self):
        for name, answer, stop, supported in (
            ("Q, no answer about images", b"", lambda s: s.send(Q[0]), None),
            ("Ctrl+C key, images refused", REFUSED, lambda s: s.send(b"\x1b[99;5u"), False),
            ("SIGINT, images accepted", ACCEPTED, lambda s: s.signal(signal.SIGINT), True),
        ):  # fmt: skip
            with self.subTest(name):
                with self.self_test() as session:
                    session.wait_for(ASK_SUPPORT)
                    session.send(answer)
                    session.wait_for(READY)
                    session.collect_for(0.3)
                    stop(session)
                    self.assertEqual(session.wait(), 1, session.output[-500:])
                assert_restored(self, session)
                self.assertNotIn(b"Traceback", session.output)
                self.assertIn(b"stopped early", session.output)
                report = self.report()
                self.assertEqual(set(report), REPORT_KEYS)
                self.assertIs(report["completed"], False)
                self.assertIs(report["graphics_supported"], supported)
                self.assertLess(report["seconds"], 5)
                self.assertGreater(report["frames"], 1)

    def test_other_terminal_gets_the_friendly_message(self):
        with self.self_test(env=OTHER_TERMINAL) as session:
            self.assertEqual(session.wait(), 1)
        self.assertEqual(session.settings(), session.settings_before)
        self.assertEqual(session.output.decode().split(), NEEDS_GHOSTTY.split())
        self.assertFalse(self.path.exists(), "nothing was measured")

    def test_wrong_options_leave_the_terminal_alone(self):
        missing_folder = self.path / "missing" / "report.json"
        for args, message in (
            (["--self-test"], b"go together"),
            (["--report", self.path], b"go together"),
            (["--self-test", "--report", missing_folder], b"can't write the report"),
            (["--no-such-option"], b"usage:"),
        ):
            with self.subTest(args):
                with PtySession(["-m", "space_shooter", *args]) as session:
                    self.assertEqual(session.wait(), 2)
                self.assertEqual(session.settings(), session.settings_before)
                self.assertIn(message, session.output)
                for change in UNDONE_BY:
                    self.assertNotIn(change, session.output)
                self.assertFalse(self.path.exists())

    def test_help_explains_the_self_test(self):
        with PtySession(["-m", "space_shooter", "--help"]) as session:
            self.assertEqual(session.wait(), 0)
        self.assertNotIn(ENTER_GAME_MODE, session.output)
        for words in (b"no options to play", b"--self-test", b"--report", b"10 seconds"):
            self.assertIn(words, session.output)


if __name__ == "__main__":
    unittest.main()
