"""Puts the terminal into game mode, and always puts it back."""

import contextlib
import os
import select
import signal
import sys
import termios
import tty

ENTER_GAME_MODE = (
    b"\x1b[?1049h"  # alternate screen
    b"\x1b[?25l"  # hide the cursor
    b"\x1b[>11u"  # Kitty keyboard: all keys as escape codes, with releases
)

# The terminal keeps separate keyboard modes and images for each screen, so
# both are undone before leaving the alternate screen.
LEAVE_GAME_MODE = (
    b"\x1b\\"  # end any image command that was cut off partway
    b"\x1b[<u"  # previous keyboard mode
    b"\x1b_Ga=d,d=A,q=2\x1b\\"  # delete all images and free their data
    b"\x1b[?25h"  # show the cursor
    b"\x1b[?1049l"  # normal screen
)

QUIT_SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)


def is_ghostty(environ):
    return (
        environ.get("TERM_PROGRAM") == "ghostty"
        or environ.get("TERM") == "xterm-ghostty"
    )


class Terminal:
    """Context manager that holds the terminal in game mode.

    The terminal is restored when the block ends, when it raises, and when one
    of QUIT_SIGNALS arrives. Write to the terminal only through write(), so no
    buffered output can appear after it is restored.
    """

    def __init__(self):
        self._input = sys.stdin.fileno()
        self._output = sys.stdout.fileno()
        self._active = False

    def __enter__(self):
        with _signals_held():
            self._saved_settings = termios.tcgetattr(self._input)
            self._saved_handlers = {
                signum: signal.signal(signum, self._quit_on_signal)
                for signum in QUIT_SIGNALS
            }
            self._active = True
            try:
                tty.setraw(self._input)
                _write_all(self._output, ENTER_GAME_MODE)
            except BaseException:
                self.restore()
                raise
        return self

    def __exit__(self, *exc_info):
        self.restore()

    def restore(self):
        """Undo everything __enter__ did. Does nothing if already restored."""
        with _signals_held():
            if not self._active:
                return
            self._active = False
            # Both steps fail if the terminal window is gone, which leaves
            # nothing to restore.
            with contextlib.suppress(OSError):
                _write_all(self._output, LEAVE_GAME_MODE)
            with contextlib.suppress(termios.error):
                # TCSAFLUSH drops unread key events, so the shell doesn't get them.
                termios.tcsetattr(self._input, termios.TCSAFLUSH, self._saved_settings)
            for signum, handler in self._saved_handlers.items():
                signal.signal(signum, handler)

    def read(self):
        """Wait for input and return it; empty means the terminal has closed."""
        return os.read(self._input, 1024)

    def write(self, data):
        _write_all(self._output, data)

    def _quit_on_signal(self, signum, frame):
        # Restore before raising: the signal may have arrived outside the
        # with block's protection, such as just before __exit__ starts.
        self.restore()
        if signum == signal.SIGINT:
            raise KeyboardInterrupt
        raise SystemExit(128 + signum)


@contextlib.contextmanager
def _signals_held():
    """Delay QUIT_SIGNALS until the block ends, so it can't be cut short."""
    previous = signal.pthread_sigmask(signal.SIG_BLOCK, QUIT_SIGNALS)
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, previous)


def _write_all(fd, data):
    while data:
        try:
            data = data[os.write(fd, data) :]
        except BlockingIOError:
            select.select([], [fd], [])
