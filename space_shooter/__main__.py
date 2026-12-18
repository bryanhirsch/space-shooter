"""Starts the game: python3 -m space_shooter"""

import os
import sys

from space_shooter import loop
from space_shooter.terminal import Terminal, is_ghostty

NEEDS_GHOSTTY = """\
Space Shooter needs the Ghostty terminal to draw its pictures.
Open Ghostty, go to this folder, and run: python3 -m space_shooter"""


def main(seed=None, speed=1):
    """Play the game. Tests pass a seed and a speed; see loop.run()."""
    on_a_terminal = sys.stdin.isatty() and sys.stdout.isatty()
    if not (on_a_terminal and is_ghostty(os.environ)):
        print(NEEDS_GHOSTTY)
        return 0
    try:
        with Terminal() as terminal:
            loop.run(terminal, seed, speed)
    except KeyboardInterrupt:
        pass  # Ctrl+C is a normal way to quit.
    return 0


if __name__ == "__main__":
    sys.exit(main())
