import os
import time
import unittest

from pty_helper import PtySession, assert_restored
from space_shooter.controls import Controls, EventKind, Key, KeyEvent, KeyParser

PRESS, REPEAT, RELEASE = EventKind.PRESS, EventKind.REPEAT, EventKind.RELEASE

# Each key's sequence, with a gap for the event type.
SEQUENCES = {
    Key.LEFT: b"\x1b[1;1:%dD",
    Key.RIGHT: b"\x1b[1;1:%dC",
    Key.SPACE: b"\x1b[32;1:%du",
    Key.P: b"\x1b[112;1:%du",
    Key.Q: b"\x1b[113;1:%du",
    Key.ENTER: b"\x1b[13;1:%du",
    Key.CTRL_C: b"\x1b[99;5:%du",
}


def sequence(key, kind):
    return SEQUENCES[key] % kind.value


class KeyParserTest(unittest.TestCase):
    def assert_events(self, data, *expected):
        self.assertEqual(KeyParser().feed(data), [KeyEvent(*e) for e in expected])

    def test_press_repeat_and_release_for_every_key(self):
        self.assertEqual(set(SEQUENCES), set(Key))
        for key in Key:
            for kind in EventKind:
                with self.subTest(key=key, kind=kind):
                    self.assert_events(sequence(key, kind), (key, kind))

    def test_missing_event_type_means_press(self):
        for data, key in {
            b"\x1b[D": Key.LEFT,
            b"\x1b[C": Key.RIGHT,
            b"\x1b[1;1D": Key.LEFT,
            b"\x1b[1;2C": Key.RIGHT,
            b"\x1b[32u": Key.SPACE,
            b"\x1b[112;1u": Key.P,
            b"\x1b[113u": Key.Q,
            b"\x1b[13u": Key.ENTER,
            b"\x1b[99;5u": Key.CTRL_C,
        }.items():
            with self.subTest(data):
                self.assert_events(data, (key, PRESS))

    def test_other_modifiers_do_not_hide_a_key(self):
        for data, key in {
            b"\x1b[1;65:1D": Key.LEFT,  # caps lock
            b"\x1b[1;129:1C": Key.RIGHT,  # num lock
            b"\x1b[113;2:1u": Key.Q,  # shift
            b"\x1b[99;69:1u": Key.CTRL_C,  # caps lock
        }.items():
            with self.subTest(data):
                self.assert_events(data, (key, PRESS))

    def test_c_needs_ctrl(self):
        self.assert_events(b"\x1b[99u\x1b[99;1:1u\x1b[99;2:1u\x1b[99;1:2u")

    def test_ctrl_released_before_c(self):
        self.assert_events(
            b"\x1b[99;5:1u\x1b[99;1:3u", (Key.CTRL_C, PRESS), (Key.CTRL_C, RELEASE)
        )

    def test_several_events_in_one_read(self):
        self.assert_events(
            b"\x1b[1;1:1D\x1b[32;1:1u\x1b[32;1:3u\x1b[1;1:2D\x1b[1;1:3D",
            (Key.LEFT, PRESS),
            (Key.SPACE, PRESS),
            (Key.SPACE, RELEASE),
            (Key.LEFT, REPEAT),
            (Key.LEFT, RELEASE),
        )

    def test_sequence_split_anywhere_across_two_reads(self):
        for key in Key:
            data = sequence(key, RELEASE)
            for cut in range(1, len(data)):
                with self.subTest(key=key, cut=cut):
                    parser = KeyParser()
                    self.assertEqual(parser.feed(data[:cut]), [])
                    self.assertEqual(parser.feed(data[cut:]), [KeyEvent(key, RELEASE)])

    def test_sequence_split_one_byte_at_a_time(self):
        parser = KeyParser()
        events = []
        for byte in sequence(Key.LEFT, PRESS) + sequence(Key.SPACE, RELEASE):
            events += parser.feed(bytes([byte]))
        self.assertEqual(
            events, [KeyEvent(Key.LEFT, PRESS), KeyEvent(Key.SPACE, RELEASE)]
        )

    def test_unknown_input_is_skipped(self):
        for name, data in {
            "other letter": b"\x1b[97;1:1u",
            "up arrow": b"\x1b[1;1:1A",
            "escape key": b"\x1b[27;1:1u",
            "delete key": b"\x1b[3;1:1~",
            "unknown event type": b"\x1b[113;1:9u",
            "not an arrow": b"\x1b[5;1:1C",
            "keyboard mode reply": b"\x1b[?11u",
            "mouse report": b"\x1b[<0;10;10M",
            "image reply": b"\x1b_Gi=1;ENOENT:q quit\x1b\\",
            "title reply": b"\x1b]2;quit\x07",
            "huge number": b"\x1b[" + b"1" * 5000 + b"u",
            "cut-off sequence": b"\x1b[1;1:",
            "cut-off image reply": b"\x1b_Gi=1;q",
            "lone escape": b"\x1b",
            "plain text": b"hello \r\n\xc3\xa9\x00",
        }.items():
            with self.subTest(name):
                # The key after it must still get through.
                self.assert_events(data + b"\x1b[1;1:1D", (Key.LEFT, PRESS))

    def test_image_reply_split_across_reads(self):
        parser = KeyParser()
        self.assertEqual(parser.feed(b"\x1b_Gi=1;EN"), [])
        self.assertEqual(parser.feed(b"OENT:q quit\x1b"), [])
        self.assertEqual(parser.feed(b"\\\x1b[113u"), [KeyEvent(Key.Q, PRESS)])

    def test_plain_q_and_ctrl_c_still_quit(self):
        for data, key in {b"q": Key.Q, b"Q": Key.Q, b"\x03": Key.CTRL_C}.items():
            with self.subTest(data):
                self.assert_events(data, (key, PRESS), (key, RELEASE))


class ControlsTest(unittest.TestCase):
    def setUp(self):
        read_end, self.write_end = os.pipe()
        self.addCleanup(os.close, read_end)
        self.addCleanup(self.close_input)
        self.controls = Controls(read_end)

    def close_input(self):
        if self.write_end is not None:
            os.close(self.write_end)
            self.write_end = None

    def poll(self, *events):
        os.write(self.write_end, b"".join(sequence(*event) for event in events))
        return self.controls.poll()

    def test_poll_returns_events(self):
        events = self.poll((Key.ENTER, PRESS), (Key.ENTER, RELEASE))
        self.assertEqual(
            events, [KeyEvent(Key.ENTER, PRESS), KeyEvent(Key.ENTER, RELEASE)]
        )

    def test_arrow_stays_held_while_firing(self):
        for arrow in (Key.LEFT, Key.RIGHT):
            with self.subTest(arrow):
                self.poll((arrow, PRESS))
                self.assertEqual(self.controls.held, {arrow})
                for _ in range(3):
                    self.poll((Key.SPACE, PRESS))
                    self.assertEqual(self.controls.held, {arrow, Key.SPACE})
                    self.poll((Key.SPACE, RELEASE))
                    self.assertEqual(self.controls.held, {arrow})
                self.poll((arrow, RELEASE))
                self.assertEqual(self.controls.held, set())

    def test_repeat_keeps_a_key_held(self):
        self.poll((Key.LEFT, PRESS), (Key.LEFT, REPEAT), (Key.LEFT, REPEAT))
        self.assertEqual(self.controls.held, {Key.LEFT})

    def test_release_of_a_key_that_is_not_held(self):
        self.poll((Key.LEFT, RELEASE))
        self.assertEqual(self.controls.held, set())

    def test_key_released_while_paused_does_not_stick(self):
        self.poll((Key.LEFT, PRESS), (Key.P, PRESS))
        self.controls.clear_held()
        self.assertEqual(self.controls.held, set())
        self.poll((Key.LEFT, RELEASE), (Key.P, RELEASE))
        self.assertEqual(self.controls.held, set())
        self.poll((Key.RIGHT, PRESS))
        self.assertEqual(self.controls.held, {Key.RIGHT})

    def test_closed_input_raises(self):
        self.close_input()
        with self.assertRaises(EOFError):
            self.controls.poll()


# Polls with nothing to read, then with half a key event, before taking real
# input. If a poll waited, the next line would never be printed.
POLL_IN_GAME_MODE = r"""
import sys
import time
from space_shooter.controls import Controls, Key
from space_shooter.terminal import Terminal

with Terminal() as terminal:
    controls = Controls(sys.stdin.fileno())
    assert controls.poll() == []
    terminal.write(b"polled")
    quitting = False
    while not quitting:
        for event in controls.poll():
            held = ",".join(sorted(key.name for key in controls.held))
            line = f"<{event.key.name} {event.kind.name} held={held}>"
            terminal.write(line.encode())
            quitting = event.key is Key.Q
        terminal.write(b".")
        time.sleep(0.005)
"""


class ControlsInTerminalTest(unittest.TestCase):
    def test_polling_never_waits_and_an_arrow_stays_held_while_firing(self):
        with PtySession(["-c", POLL_IN_GAME_MODE]) as session:
            session.wait_for(b"polled")
            session.send(b"\x1b[1;1")
            time.sleep(0.1)
            # Frames keep coming while half a key event is waiting.
            frames = session.output.count(b".")
            session.wait_for(b"." * (frames + 10))
            session.send(b":1D")
            session.wait_for(b"<LEFT PRESS held=LEFT>")
            session.send(b"\x1b[32;1:1u")
            session.wait_for(b"<SPACE PRESS held=LEFT,SPACE>")
            session.send(b"\x1b[32;1:3u")
            session.wait_for(b"<SPACE RELEASE held=LEFT>")
            session.send(b"\x1b[113;1:1u")
            self.assertEqual(session.wait(), 0, session.output)
        assert_restored(self, session)


if __name__ == "__main__":
    unittest.main()
