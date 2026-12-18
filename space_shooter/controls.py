"""Reads the keyboard without waiting, as press and release events."""

import enum
import os
import re
import select
from typing import NamedTuple


class Key(enum.Enum):
    LEFT = enum.auto()
    RIGHT = enum.auto()
    SPACE = enum.auto()
    P = enum.auto()
    Q = enum.auto()
    ENTER = enum.auto()
    CTRL_C = enum.auto()


class EventKind(enum.Enum):
    """What happened to a key. The values are the Kitty keyboard protocol's."""

    PRESS = 1
    REPEAT = 2
    RELEASE = 3


class KeyEvent(NamedTuple):
    key: Key
    kind: EventKind


ESCAPE = 0x1B
CTRL = 4

# A control sequence: ESC [ parameters, then one final character.
SEQUENCE = re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")

# The start of a control sequence, or of a longer reply from the terminal, such
# as the answer to an image command. A reply runs until the next ESC or BEL.
UNFINISHED = re.compile(rb"\x1b(?:\[[0-?]*[ -/]*|[P_\]^X][^\x07\x1b]*)?")

# The sequences that report keys: ESC [ code ; modifiers : event, then a letter.
KEY_SEQUENCE = re.compile(rb"\x1b\[(\d{0,7})(?:;(\d{0,7})(?::(\d{0,7}))?)?([CDu])")

KEYS = {
    (1, b"D"): Key.LEFT,
    (1, b"C"): Key.RIGHT,
    (ord(" "), b"u"): Key.SPACE,
    (ord("p"), b"u"): Key.P,
    (ord("q"), b"u"): Key.Q,
    (ord("\r"), b"u"): Key.ENTER,
    (ord("c"), b"u"): Key.CTRL_C,
}

# Quitting works even if the terminal sends plain characters instead of events.
PLAIN_KEYS = {ord("q"): Key.Q, ord("Q"): Key.Q, 0x03: Key.CTRL_C}


class KeyParser:
    """Turns bytes from the terminal into key events, skipping everything else."""

    def __init__(self):
        self._unfinished = b""

    def feed(self, data):
        """Return the events completed by this data.

        A sequence cut off at the end of the data is kept for the next call.
        """
        data = self._unfinished + data
        events = []
        position = 0
        while position < len(data):
            if data[position] != ESCAPE:
                if key := PLAIN_KEYS.get(data[position]):
                    # A plain character has no release of its own.
                    events.append(KeyEvent(key, EventKind.PRESS))
                    events.append(KeyEvent(key, EventKind.RELEASE))
                position += 1
            elif match := SEQUENCE.match(data, position):
                if event := _key_event(match.group()):
                    events.append(event)
                position = match.end()
            else:
                end = UNFINISHED.match(data, position).end()
                if end == len(data):
                    break
                position = end
        self._unfinished = data[position:]
        return events


class Controls:
    """The keyboard: what just happened, and which keys are down now.

    Call poll() once a frame, also while the game is paused. A key tapped
    between two polls is in the events but no longer in held.
    """

    def __init__(self, input_fd):
        self.held = set()
        self._input = input_fd
        self._parser = KeyParser()

    def poll(self):
        """Return the key events that have arrived, without waiting for any.

        Raises EOFError if the terminal has closed.
        """
        return self.feed(self.read())

    def read(self):
        """Return the bytes that have arrived, which may be none, without waiting.

        Raises EOFError if the terminal has closed.
        """
        if not select.select([self._input], [], [], 0)[0]:
            return b""
        data = os.read(self._input, 4096)
        if not data:
            raise EOFError("the terminal has closed")
        return data

    def feed(self, data):
        """Take bytes from the terminal, and return the key events they complete."""
        events = self._parser.feed(data)
        for key, kind in events:
            if kind is EventKind.RELEASE:
                self.held.discard(key)
            else:
                self.held.add(key)
        return events

    def clear_held(self):
        """Forget the held keys. Call when pausing, so none of them can stick."""
        self.held.clear()


def _key_event(sequence):
    """Return the event a control sequence reports, or None if it isn't ours."""
    match = KEY_SEQUENCE.fullmatch(sequence)
    if not match:
        return None
    # A number that is left out means 1: no modifiers, and a press.
    code, modifiers, event = (int(group or 1) for group in match.groups()[:3])
    key = KEYS.get((code, match[4]))
    if key is None:
        return None
    try:
        kind = EventKind(event)
    except ValueError:
        return None
    # C counts only with Ctrl, but Ctrl may be let go first, so any release does.
    if key is Key.CTRL_C and kind is not EventKind.RELEASE:
        if not (modifiers - 1) & CTRL:
            return None
    return KeyEvent(key, kind)
