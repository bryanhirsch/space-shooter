"""Starts the game: python3 -m space_shooter"""

import os
import re
import sys

from space_shooter.terminal import Terminal, is_ghostty

NEEDS_GHOSTTY = """\
Space Shooter needs the Ghostty terminal to draw its pictures.
Open Ghostty, go to this folder, and run: python3 -m space_shooter"""

PLACEHOLDER = b"\x1b[2J\x1b[H\r\n  SPACE SHOOTER\r\n\r\n  Press Q to quit\r\n"

# A key event from the Kitty keyboard protocol: code ; modifiers : event type.
KEY_EVENT = re.compile(rb"\x1b\[(\d+)(?:;(\d+)(?::(\d+))?)?u")
CTRL = 4
RELEASE = 3


def asks_to_quit(data):
    """Whether the input contains Q or Ctrl+C, as a key event or a plain byte."""
    for match in KEY_EVENT.finditer(data):
        code, modifiers, event = (int(group or 1) for group in match.groups())
        if event == RELEASE:
            continue
        if code == ord("q") or (code == ord("c") and (modifiers - 1) & CTRL):
            return True
    return any(byte in data for byte in (b"q", b"Q", b"\x03"))


def show_placeholder(terminal):
    terminal.write(PLACEHOLDER)
    data = b""
    while not asks_to_quit(data):
        received = terminal.read()
        if not received:
            return
        # Keep the end of the last read, in case a key event was split in two.
        data = data[-32:] + received


def main():
    on_a_terminal = sys.stdin.isatty() and sys.stdout.isatty()
    if not (on_a_terminal and is_ghostty(os.environ)):
        print(NEEDS_GHOSTTY)
        return 0
    try:
        with Terminal() as terminal:
            show_placeholder(terminal)
    except KeyboardInterrupt:
        pass  # Ctrl+C is a normal way to quit.
    return 0


if __name__ == "__main__":
    sys.exit(main())
