"""Runs a Python program in a pseudo-terminal that looks like Ghostty.

    with PtySession() as session:
        session.wait_for(b"Press Q")
        session.send(b"q")
        session.wait()
    session.output            # everything the program wrote, as bytes
    session.wait_until(...)   # collect output until a condition is true
    session.collect_for(0.5)  # collect output for half a second
    session.resize(...)       # change the window's size
    session.settings_before   # terminal settings before it started
    session.settings()        # terminal settings now

Every wait shares one deadline, and leaving the block kills a program that is
still running, so a hung program fails a test instead of hanging it.
"""

import fcntl
import os
import pty
import select
import struct
import subprocess
import sys
import termios
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GHOSTTY = {"TERM": "xterm-ghostty", "TERM_PROGRAM": "ghostty"}
OTHER_TERMINAL = {"TERM": "xterm-256color", "TERM_PROGRAM": "Apple_Terminal"}

# Each change the game makes to the terminal, and the sequence that undoes it.
UNDONE_BY = {
    b"\x1b[?1049h": b"\x1b[?1049l",  # alternate screen
    b"\x1b[?25l": b"\x1b[?25h",  # hidden cursor
    b"\x1b[>11u": b"\x1b[<u",  # Kitty keyboard protocol
}
DELETE_IMAGES = b"\x1b_Ga=d,d=A,q=2\x1b\\"

# The window's size: rows, columns, then width and height in pixels.
WINDOW = 24, 80, 1280, 768


class PtySession:
    def __init__(
        self, args=("-m", "space_shooter"), env=GHOSTTY, timeout=10, window=WINDOW
    ):
        self.output = b""
        self._deadline = time.monotonic() + timeout
        # The slave end stays open here, so its settings can still be read
        # after the program has gone.
        self._master, self._slave = pty.openpty()
        self.resize(*window)
        self.settings_before = self.settings()
        self._process = subprocess.Popen(
            [sys.executable, *args],
            stdin=self._slave,
            stdout=self._slave,
            stderr=self._slave,
            cwd=PROJECT_ROOT,
            env={**os.environ, **env},
            start_new_session=True,
        )

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        if self._process.poll() is None:
            self._process.kill()
            self._process.wait()
        os.close(self._master)
        self._master = None
        self._final_settings = termios.tcgetattr(self._slave)
        os.close(self._slave)
        self._slave = None

    def settings(self):
        """The terminal's settings now, or as they were when the session ended."""
        if self._slave is None:
            return self._final_settings
        return termios.tcgetattr(self._slave)

    def resize(self, rows, columns, width, height):
        size = struct.pack("HHHH", rows, columns, width, height)
        fcntl.ioctl(self._slave, termios.TIOCSWINSZ, size)

    def send(self, data):
        os.write(self._master, data)

    def signal(self, signum):
        self._process.send_signal(signum)

    def wait_for(self, expected):
        """Collect output until it contains the expected bytes."""
        while expected not in self.output:
            if self._process.poll() is not None and not self._collect(0):
                raise AssertionError(
                    f"program exited before writing {expected!r}: {self.output!r}"
                )
            self._collect(0.05)
            self._check_deadline(f"waiting for {expected!r}")

    def wait_until(self, condition, doing="waiting for a condition"):
        """Collect output until the condition, a function, returns true."""
        while not condition():
            if self._process.poll() is not None and not self._collect(0):
                raise AssertionError(f"program exited while {doing}: {self.output!r}")
            self._collect(0.05)
            self._check_deadline(doing)

    def collect_for(self, seconds):
        """Collect output for a length of time, whatever the program does."""
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            self._collect(min(left, 0.05))

    def wait(self):
        """Collect output until the program exits, and return its exit status."""
        while self._process.poll() is None:
            self._collect(0.05)
            self._check_deadline("waiting for the program to exit")
        while self._collect(0):
            pass
        return self._process.returncode

    def _collect(self, seconds):
        if not select.select([self._master], [], [], seconds)[0]:
            return False
        self.output += os.read(self._master, 65536)
        return True

    def _check_deadline(self, doing):
        if time.monotonic() > self._deadline:
            raise TimeoutError(f"timed out {doing}: {self.output!r}")


def assert_restored(test, session):
    """Fail unless the program changed the terminal and then undid every change."""
    test.assertEqual(session.settings(), session.settings_before)
    for change, undo in UNDONE_BY.items():
        test.assertIn(change, session.output)
        test.assertGreater(
            session.output.rfind(undo),
            session.output.rfind(change),
            f"{change!r} was not undone",
        )
    test.assertIn(DELETE_IMAGES, session.output)
