"""Plays the game by itself for 10 seconds, and measures how fast it runs.

    python3 -m space_shooter --self-test --report FILE

The real game runs, with the real loop and the real drawing. Only the keys are
different: they come from a script, by the clock, as the bytes Ghostty sends
for them. The report is a JSON file with these measurements:

    completed                  false if someone quit the self-test early
    graphics_supported         whether the terminal said it accepts images:
                               true, false, or null if it never answered
    seconds                    how long the script ran
    frames                     how many frames were drawn
    frames_per_second          the average, and the rate at the longest gap
    slowest_frames_per_second      between two frames
    average_frame_ms           from one frame being drawn to the next, which
    slowest_frame_ms               includes the wait until the next is due
    average_work_ms            the part of a frame spent reading the keys,
    slowest_work_ms                moving the game on and drawing
    start_up_ms                from setting up the terminal to the first frame,
                               which sends every image; not counted above
    key_to_frame_ms            from an arrow key going down to the end of
    slowest_key_to_frame_ms        drawing the first frame with the ship moved
    key_presses_timed          how many arrow presses that was measured for
    score, lives               how the game stood at the end

A key press here starts inside the game. The time a real press takes to get
from the keyboard to the game, and the time the terminal takes to put a frame
on the screen, are not in these numbers.
"""

import collections
import json
import sys
import time

from space_shooter import loop
from space_shooter.controls import Controls, EventKind, Key, KeyParser
from space_shooter.graphics import ASK_SUPPORT, supported
from space_shooter.terminal import Terminal

SELF_TEST_SECONDS = 10

# With this seed the ship shoots some of the enemies, one gets past it, and the
# game is still going when the time is up.
SEED = 6

# The keys, as Ghostty sends them: going down, and coming up again.
ENTER = b"\x1b[13;1:1u", b"\x1b[13;1:3u"
SPACE = b"\x1b[32;1:1u", b"\x1b[32;1:3u"
LEFT = b"\x1b[1;1:1D", b"\x1b[1;1:3D"
RIGHT = b"\x1b[1;1:1C", b"\x1b[1;1:3C"
Q = b"\x1b[113;1:1u", b"\x1b[113;1:3u"

# When the script does things, in seconds from the first frame.
START_AT = 0.6  # Enter leaves the start screen
FIRE_AT = 0.9  # space goes down, and stays down
STEER_AT = 1.0  # the first arrow goes down

# The ship sweeps from side to side over the middle of the field, with a rest
# at each turn. A sweep and a rest together are not a whole number of frames,
# so the arrow presses fall at different moments between two frames.
SWEEP_SECONDS = 0.74
REST_SECONDS = 0.13

# Which way the ship goes for each arrow: x grows to the right.
DIRECTION = {Key.LEFT: -1, Key.RIGHT: 1}


def script():
    """The keys the self-test presses, as (seconds, bytes) in order of time."""
    keys = [(START_AT, ENTER[0]), (START_AT + 0.1, ENTER[1]), (FIRE_AT, SPACE[0])]
    last_release = SELF_TEST_SECONDS - 0.2
    at, hold, arrow = STEER_AT, SWEEP_SECONDS / 2, RIGHT
    while at + hold <= last_release:
        keys += [(at, arrow[0]), (at + hold, arrow[1])]
        at += hold + REST_SECONDS
        hold, arrow = SWEEP_SECONDS, LEFT if arrow is RIGHT else RIGHT
    keys += [(last_release, SPACE[1]), (SELF_TEST_SECONDS, Q[0])]
    return sorted(keys)


class ScriptedControls(Controls):
    """Controls that press the keys of a script, each at its time by the clock.

    The real keyboard is still read, but only its keys for quitting count.
    """

    def __init__(self, input_fd, keys, clock=time.monotonic):
        super().__init__(input_fd)
        self.received = b""  # everything the terminal sent, such as its replies
        self.presses = []  # (key, when it went down) for the latest poll
        self.finished = False  # True once every key of the script is pressed
        self.seconds = 0.0  # from the first poll to the latest
        self._keys = collections.deque(keys)
        self._clock = clock
        self._start = None
        self._keyboard = KeyParser()

    def poll(self):
        data = self.read()
        self.received += data
        events = [
            event for event in self._keyboard.feed(data) if event.key in loop.QUIT_KEYS
        ]

        now = self._clock()
        if self._start is None:
            self._start = now
        self.seconds = now - self._start
        self.presses = []
        while self._keys and self._keys[0][0] <= self.seconds:
            seconds, data = self._keys.popleft()
            for event in self.feed(data):
                events.append(event)
                if event.kind is EventKind.PRESS:
                    # The key went down when the script said, which is some
                    # time before this poll found it.
                    self.presses.append((event.key, self._start + seconds))
        self.finished = not self._keys
        return events


class Recorder:
    """Times each frame of a game that ScriptedControls are playing."""

    def __init__(self, controls, clock=time.monotonic):
        self._controls = controls
        self._clock = clock
        self._created = clock()
        self._drawn = []  # when each frame was finished
        self._work = []  # how long each frame took to make, in seconds
        self._key_delays = []
        self._ship_x = None
        self._game = None

    def frame(self, game, began):
        """Note a frame that has just been drawn. began is when it started."""
        drawn = self._clock()
        self._drawn.append(drawn)
        self._work.append(drawn - began)
        moved = 0 if self._ship_x is None else game.ship.x - self._ship_x
        self._ship_x = game.ship.x
        for key, pressed in self._controls.presses:
            # A press is timed only if this frame shows the ship going its way.
            if DIRECTION.get(key, 0) * moved > 0:
                self._key_delays.append(drawn - pressed)
        self._game = game

    def report(self, graphics_supported):
        """Return the measurements, as the dictionary to write as JSON."""
        # The first frame sends every image, so it counts as starting up.
        drawn, work = self._drawn, self._work[1:]
        gaps = [later - earlier for earlier, later in zip(drawn, drawn[1:])]
        game = self._game
        return {
            "completed": self._controls.finished,
            "graphics_supported": graphics_supported,
            "seconds": round(self._controls.seconds, 2),
            "frames": len(drawn),
            "frames_per_second": _rate(_average(gaps)),
            "slowest_frames_per_second": _rate(max(gaps, default=None)),
            "average_frame_ms": _ms(_average(gaps)),
            "slowest_frame_ms": _ms(max(gaps, default=None)),
            "average_work_ms": _ms(_average(work)),
            "slowest_work_ms": _ms(max(work, default=None)),
            "start_up_ms": _ms(drawn[0] - self._created if drawn else None),
            "key_to_frame_ms": _ms(_average(self._key_delays)),
            "slowest_key_to_frame_ms": _ms(max(self._key_delays, default=None)),
            "key_presses_timed": len(self._key_delays),
            "score": game and game.score,
            "lives": game and game.lives,
        }


# A self-test that was quit early may have nothing to measure, which is None.


def _average(numbers):
    return sum(numbers) / len(numbers) if numbers else None


def _ms(seconds):
    return None if seconds is None else round(seconds * 1000, 3)


def _rate(seconds):
    return None if seconds is None else round(1 / seconds, 1)


def run():
    """Play the script in the terminal, and return the report."""
    controls = ScriptedControls(sys.stdin.fileno(), script())
    recorder = Recorder(controls)
    try:
        with Terminal() as terminal:
            terminal.write(ASK_SUPPORT)
            loop.run(terminal, SEED, controls=controls, on_frame=recorder.frame)
    except KeyboardInterrupt:
        pass  # Ctrl+C ends the self-test early, and the report says so.
    return recorder.report(supported(controls.received))


def main(report_file):
    """Run the self-test and write its report to a file that is open."""
    report = run()
    json.dump(report, report_file, indent=2)
    report_file.write("\n")
    print(f"Wrote {report_file.name}")
    if not report["completed"]:
        print("The self-test was stopped early, so the report is not complete.")
        return 1
    return 0
