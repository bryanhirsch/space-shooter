import signal
import time
import unittest

from pty_helper import (
    OTHER_TERMINAL,
    UNDONE_BY,
    PtySession,
    assert_restored,
)
from space_shooter.terminal import is_ghostty

READY = b"Press Q to quit"

CRASH_IN_GAME = """
import space_shooter.__main__ as program

def crash(terminal):
    terminal.write(b"about to crash")
    raise RuntimeError("forced error")

program.show_placeholder = crash
program.main()
"""

RESTORE_TWICE = """
from space_shooter.terminal import Terminal

with Terminal() as terminal:
    terminal.restore()
    terminal.restore()
terminal.restore()
"""

FAIL_AFTER_SETUP_STARTS = """
import space_shooter.terminal as terminal

real_write = terminal._write_all
calls = []

def fail_once(fd, data):
    real_write(fd, data)
    calls.append(data)
    if len(calls) == 1:
        raise RuntimeError("forced error")

terminal._write_all = fail_once
with terminal.Terminal():
    print("never reached")
"""


class RestoreTest(unittest.TestCase):
    def quit_with(self, action):
        """Start the program, quit it with the action, and check the terminal."""
        with PtySession() as session:
            session.wait_for(READY)
            self.assertNotEqual(
                session.settings(), session.settings_before, "raw mode never started"
            )
            action(session)
            status = session.wait()
        assert_restored(self, session)
        self.assertNotIn(b"Traceback", session.output)
        return status

    def test_q_key_events(self):
        for name, data in {
            "press": b"\x1b[113u",
            "press with event type": b"\x1b[113;1:1u",
            "shift": b"\x1b[113;2u",
            "caps lock": b"\x1b[113;65u",
            "plain byte": b"q",
        }.items():
            with self.subTest(name):
                self.assertEqual(self.quit_with(lambda s: s.send(data)), 0)

    def test_ctrl_c_key_events(self):
        for name, data in {
            "press": b"\x1b[99;5u",
            "press with event type": b"\x1b[99;5:1u",
            "caps lock": b"\x1b[99;69u",
            "plain byte": b"\x03",
        }.items():
            with self.subTest(name):
                self.assertEqual(self.quit_with(lambda s: s.send(data)), 0)

    def test_sigint(self):
        self.assertEqual(self.quit_with(lambda s: s.signal(signal.SIGINT)), 0)

    def test_sigterm(self):
        status = self.quit_with(lambda s: s.signal(signal.SIGTERM))
        self.assertEqual(status, 128 + signal.SIGTERM)

    def test_sighup(self):
        status = self.quit_with(lambda s: s.signal(signal.SIGHUP))
        self.assertEqual(status, 128 + signal.SIGHUP)

    def test_exception_in_game(self):
        with PtySession(["-c", CRASH_IN_GAME]) as session:
            status = session.wait()
        assert_restored(self, session)
        self.assertEqual(status, 1)
        # The error is printed after the game's screen is gone, so it can be read.
        left_screen = session.output.rfind(UNDONE_BY[b"\x1b[?1049h"])
        self.assertGreater(session.output.find(b"forced error"), left_screen)

    def test_exception_during_setup(self):
        with PtySession(["-c", FAIL_AFTER_SETUP_STARTS]) as session:
            status = session.wait()
        assert_restored(self, session)
        self.assertEqual(status, 1)
        self.assertNotIn(b"never reached", session.output)

    def test_restoring_twice_is_harmless(self):
        with PtySession(["-c", RESTORE_TWICE]) as session:
            status = session.wait()
        self.assertEqual(status, 0, session.output)
        assert_restored(self, session)
        # A second keyboard "pop" would undo a setting the game didn't make.
        for undo in UNDONE_BY.values():
            self.assertEqual(session.output.count(undo), 1)

    def test_other_keys_do_not_quit(self):
        with PtySession(timeout=2) as session:
            session.wait_for(READY)
            # Space, C without Ctrl, an arrow, and Q being released.
            session.send(b"\x1b[32u\x1b[99u\x1b[1;1:1C\x1b[113;1:3u")
            with self.assertRaises(TimeoutError):
                session.wait()

    def test_key_event_split_across_reads(self):
        def send_in_two_parts(session):
            session.send(b"\x1b[99")
            time.sleep(0.2)
            session.send(b";5u")

        self.assertEqual(self.quit_with(send_in_two_parts), 0)


class OtherTerminalTest(unittest.TestCase):
    def test_friendly_message_and_untouched_terminal(self):
        with PtySession(env=OTHER_TERMINAL) as session:
            status = session.wait()
        self.assertEqual(status, 0)
        self.assertIn(b"Ghostty", session.output)
        self.assertNotIn(b"\x1b", session.output)
        self.assertEqual(session.settings(), session.settings_before)

    def test_ghostty_detection(self):
        self.assertTrue(is_ghostty({"TERM_PROGRAM": "ghostty"}))
        self.assertTrue(is_ghostty({"TERM": "xterm-ghostty"}))
        self.assertFalse(is_ghostty(OTHER_TERMINAL))
        self.assertFalse(is_ghostty({}))


class PtyHelperTest(unittest.TestCase):
    def test_hung_program_times_out(self):
        with PtySession(["-c", "import time; time.sleep(60)"], timeout=0.3) as session:
            with self.assertRaises(TimeoutError):
                session.wait()


if __name__ == "__main__":
    unittest.main()
