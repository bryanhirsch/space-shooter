"""The real-time loop: read the keys, move the game on, and draw, over and over."""

import sys
import time

from space_shooter.controls import Controls, EventKind, Key
from space_shooter.display import Display
from space_shooter.game import Game, Inputs, State

FRAMES_PER_SECOND = 60

# The longest time one frame may move the game on. After a hiccup, such as the
# computer being busy, the game carries on from where it was instead of jumping.
MAX_FRAME_SECONDS = 0.1

QUIT_KEYS = {Key.Q, Key.CTRL_C}
START_KEYS = {Key.ENTER, Key.SPACE}


def run(terminal, seed=None, speed=1):
    """Show the start screen, then play until the player quits.

    The other two arguments are for tests. The same seed always sends the same
    enemies, and a speed above 1 makes game time pass that many times faster,
    which reaches game over sooner.
    """
    controls = Controls(sys.stdin.fileno())
    display = Display(terminal.write)
    game = Game(seed)
    started = False
    last = time.monotonic()
    while True:
        began = time.monotonic()
        seconds = min(began - last, MAX_FRAME_SECONDS)
        last = began

        try:
            key_events = controls.poll()
        except EOFError:
            return  # the terminal has closed
        # A key that is held sends repeats, which count for quitting only.
        if any(
            key in QUIT_KEYS and kind is not EventKind.RELEASE
            for key, kind in key_events
        ):
            return
        pressed = {key for key, kind in key_events if kind is EventKind.PRESS}
        if not started:
            started = bool(pressed & START_KEYS)
        elif Key.P in pressed:
            _toggle_pause(game, controls)
        elif Key.ENTER in pressed and game.state is State.OVER:
            game.restart()

        events = []
        if started:
            inputs = Inputs(
                left=Key.LEFT in controls.held,
                right=Key.RIGHT in controls.held,
                # A tap can be over before the next frame, and still fires.
                fire=Key.SPACE in controls.held or Key.SPACE in pressed,
            )
            events = game.update(seconds * speed, inputs)
        display.draw(game, started, events, seconds)
        if display.too_small and started and game.state is State.PLAYING:
            # Nothing can be seen, so the game waits for a bigger window.
            _toggle_pause(game, controls)

        time.sleep(max(began + 1 / FRAMES_PER_SECOND - time.monotonic(), 0))


def _toggle_pause(game, controls):
    game.toggle_pause()
    if game.state is State.PAUSED:
        # A key let go during the pause must not still count as held after it.
        controls.clear_held()
