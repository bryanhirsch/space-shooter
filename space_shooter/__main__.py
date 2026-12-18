"""Starts the game: python3 -m space_shooter

To have the game play by itself for 10 seconds and measure its speed:

    python3 -m space_shooter --self-test --report FILE
"""

import argparse
import os
import sys

from space_shooter import loop, self_test
from space_shooter.terminal import Terminal, is_ghostty

NEEDS_GHOSTTY = """\
Space Shooter needs the Ghostty terminal to draw its pictures.
Open Ghostty, go to this folder, and run: python3 -m space_shooter"""


def main(seed=None, speed=1):
    """Play the game. Tests pass a seed and a speed; see loop.run()."""
    if not _in_ghostty():
        print(NEEDS_GHOSTTY)
        return 0
    try:
        with Terminal() as terminal:
            loop.run(terminal, seed, speed)
    except KeyboardInterrupt:
        pass  # Ctrl+C is a normal way to quit.
    return 0


def command_line(arguments=None):
    """Do what the command line asks: play, or run the self-test."""
    parser = argparse.ArgumentParser(
        prog="python3 -m space_shooter",
        description="A space shooter for the Ghostty terminal. "
        "Run it with no options to play.",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="play by itself for 10 seconds and measure the speed",
    )
    parser.add_argument(
        "--report",
        metavar="FILE",
        help="where --self-test writes its measurements, as JSON",
    )
    args = parser.parse_args(arguments)
    if args.self_test != (args.report is not None):
        parser.error("--self-test and --report FILE go together")
    if not args.self_test:
        return main()

    if not _in_ghostty():
        print(NEEDS_GHOSTTY)
        return 1  # nothing was measured
    # Opened first, so a bad path fails before the screen changes.
    try:
        report_file = open(args.report, "w", encoding="utf-8")
    except OSError as error:
        parser.error(f"can't write the report: {error}")
    with report_file:
        return self_test.main(report_file)


def _in_ghostty():
    on_a_terminal = sys.stdin.isatty() and sys.stdout.isatty()
    return on_a_terminal and is_ghostty(os.environ)


if __name__ == "__main__":
    sys.exit(command_line())
