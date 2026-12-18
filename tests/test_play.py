"""Plays the real game through a pseudo-terminal, by its keys and its screen."""

import re
import signal
import time
import unittest

from pty_helper import WINDOW, assert_restored
from screen_reader import (
    ENTER,
    ENTER_REPEAT,
    LEFT,
    LEFT_UP,
    P,
    P_REPEAT,
    RIGHT,
    RIGHT_REPEAT,
    RIGHT_UP,
    SPACE,
    SPACE_UP,
    Play,
)
from test_graphics import SIZE

from space_shooter import sprites
from space_shooter.display import HUD_ROWS, curtain, resized
from space_shooter.game import (
    ENEMY_MAX_SPEED,
    FIELD_WIDTH,
    START_LIVES,
    Game,
    Inputs,
    Ship,
)
from space_shooter.graphics import WindowSize
from space_shooter.loop import MAX_FRAME_SECONDS

# With this seed the first enemy comes down the middle, onto the ship's shots.
MIDDLE_SEED = 50

# A window too small to play in: its rows, columns, width and height.
SMALL_WINDOW = 10, 30, 240, 160
SMALL_SIZE = WindowSize(columns=30, rows=10, cell_width=8, cell_height=16)

# The game with time.sleep() replaced by watching the clock. A busy computer
# can wake a sleeping program late, which would hide how fast the game can go.
WAIT_BY_THE_CLOCK = """
import time

def wait(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        pass

time.sleep = wait

from space_shooter.__main__ import main
main(seed=1)
"""

EVERY_ENEMY = sprites.ENEMIES
RIGHT_EDGE = FIELD_WIDTH - Ship.width / 2


def seeded(seed, speed=1):
    """The arguments that start the game the way tests may: see loop.run()."""
    return ["-c", f"from space_shooter.__main__ import main; main({seed}, {speed})"]


class PlayTest(unittest.TestCase):
    def start(self, play):
        """Go from the start screen into the game."""
        play.wait_for_text("Press ENTER to start")
        play.send(ENTER)
        play.wait_for_text("SCORE 0")
        self.wait_for(play, sprites.SHIP)

    def wait_for(self, play, sprite):
        """Wait until a piece of the art is on screen."""
        play.wait_until(lambda: play.screen.placed(sprite), "waiting for some art")

    def wait_for_ship(self, play, beyond):
        """Wait until the ship is further right than a place in the field."""
        play.wait_until(
            lambda: self.ship_x(play) > beyond, "waiting for the ship to move right"
        )

    def wait_for_resume(self, play):
        play.wait_until(
            lambda: "PAUSED" not in play.screen.text(), "waiting for the game to go on"
        )

    def ship_x(self, play):
        (ship,) = play.screen.placed(sprites.SHIP)
        play.screen.assert_in_field(self, ship)
        return play.screen.position(ship)[0]

    def enemies(self, play):
        return [p for look in EVERY_ENEMY for p in play.screen.placed(look)]

    def explosions(self, play):
        """The number of each explosion frame showing, and its placement."""
        return [
            (number, placement)
            for number, frame in enumerate(sprites.EXPLOSION)
            for placement in play.screen.placed(frame)
        ]

    def frame_count(self, play):
        return len(play.screen.images.frames)

    def test_start_screen_shows_the_controls(self):
        with Play() as play:
            play.wait_for_text("Press ENTER to start")
            self.wait_for(play, sprites.SHIP)
            text = play.screen.text()
            for words in (
                "move your ship",
                "SPACE   fire",
                "P       pause",
                "Q       quit",
            ):
                self.assertIn(words, text)
            self.assertNotIn("SCORE", text)
            self.assertIsNotNone(play.screen.background())
            # The arrows, P and a held Enter key don't start the game.
            play.send(LEFT + RIGHT + P + ENTER_REPEAT)
            play.watch_for(0.4)
            self.assertIn("Press ENTER to start", play.screen.text())
            play.quit(self)
        assert_restored(self, play.session)

    def test_space_starts_the_game_too(self):
        with Play() as play:
            play.wait_for_text("Press ENTER to start")
            play.send(SPACE)
            play.wait_for_text("SCORE 0")
            self.assertNotIn("ENTER", play.screen.text())
            play.quit(self)

    def test_arrow_held_while_firing(self):
        with Play() as play:  # python3 -m space_shooter, as the player starts it
            self.start(play)
            shots = {}  # where across the field each shot was fired, in order

            def note_shots():
                for placement in play.screen.placed(sprites.SHOT):
                    play.screen.assert_in_field(self, placement)
                    shots.setdefault(placement["p"], play.screen.position(placement)[0])

            play.screen.on_frame = note_shots
            start = self.ship_x(play)
            self.assertAlmostEqual(start, FIELD_WIDTH / 2, delta=1)

            # The arrow goes down and stays down, and then so does space.
            play.send(RIGHT)
            play.send(SPACE)
            play.wait_until(
                lambda: self.ship_x(play) > RIGHT_EDGE - 1,
                "waiting for the ship to reach the right edge",
            )
            fired = list(shots.values())
            self.assertGreaterEqual(len(fired), 3)
            # Each shot left the ship further right than the one before it,
            # so the ship kept moving while it fired.
            self.assertGreaterEqual(fired[0], start)
            for earlier, later in zip(fired[:2], fired[1:3]):
                self.assertGreater(later, earlier + 20)

            # The ship stops at the edge, and turns round when the arrows swap.
            play.watch_for(0.3)
            self.assertAlmostEqual(self.ship_x(play), RIGHT_EDGE, delta=1)
            play.send(RIGHT_UP + LEFT)
            play.wait_until(
                lambda: self.ship_x(play) < RIGHT_EDGE - 80,
                "waiting for the ship to move left",
            )
            self.assertLess(min(shots.values()), RIGHT_EDGE)
            self.assertLess(list(shots.values())[-1], RIGHT_EDGE - 20)

            # Letting go of both stops the ship and the firing.
            play.send(LEFT_UP + SPACE_UP)
            play.wait_until(
                lambda: not play.screen.placed(sprites.SHOT),
                "waiting for the last shots to leave",
            )
            stopped, fired = self.ship_x(play), len(shots)
            play.watch_for(0.4)
            self.assertEqual(self.ship_x(play), stopped)
            self.assertEqual(len(shots), fired)
            play.quit(self)
        assert_restored(self, play.session)

    def test_pause_and_resume(self):
        with Play() as play:
            self.start(play)
            play.send(RIGHT)
            self.wait_for_ship(play, beyond=165)

            play.send(P)
            play.wait_for_text("PAUSED")
            self.assertIn("Press P to keep playing", play.screen.text())
            paused_at, frames = self.ship_x(play), self.frame_count(play)
            # A held P key repeats, and still pauses only once.
            for key in (P_REPEAT, P_REPEAT, SPACE):
                play.send(key)
                play.watch_for(0.25)
            self.assertIn("PAUSED", play.screen.text())
            self.assertEqual(self.frame_count(play), frames, "nothing moves")

            play.send(P)
            self.wait_for_resume(play)
            # Space went down during the pause and is still down, so it fires.
            self.wait_for(play, sprites.SHOT)
            # The arrow was down before the pause. The pause forgot it, in case
            # it was let go meanwhile, so the ship waits for the key's next word.
            play.watch_for(0.4)
            self.assertEqual(self.ship_x(play), paused_at)
            self.assertGreater(self.frame_count(play), frames)
            play.send(RIGHT_REPEAT)
            self.wait_for_ship(play, beyond=paused_at + 5)

            # Quitting works from a pause as well.
            play.send(P)
            play.wait_for_text("PAUSED")
            play.quit(self)
        assert_restored(self, play.session)

    def test_enemy_explodes_where_it_is_hit(self):
        expected = Game(MIDDLE_SEED)
        while not expected.enemies:
            expected.update(1 / 60, Inputs())
        self.assertAlmostEqual(expected.enemies[0].x, FIELD_WIDTH / 2, delta=5)

        with Play(seeded(MIDDLE_SEED)) as play:
            self.start(play)
            shown = set()  # the ids of every image that was on screen
            enemy_at = []  # where the first enemy was, frame by frame
            first_enemy = []  # its placement number
            explosion = []  # the explosion frames that showed, in order

            def note_frame():
                placements = play.screen.images.placements.values()
                shown.update(str(placement["i"]) for placement in placements)
                for number, placement in self.explosions(play):
                    explosion.append((number, play.screen.position(placement)))
                for placement in self.enemies(play):
                    # Placement numbers go up, so the lowest is the first enemy.
                    first_enemy[:] = [min([placement["p"], *first_enemy])]
                    if placement["p"] == first_enemy[0]:
                        enemy_at.append(play.screen.position(placement))

            play.screen.on_frame = note_frame
            # Fire once the enemy is well on its way, so it is seen first.
            play.wait_until(
                lambda: enemy_at and enemy_at[-1][1] > 20, "waiting for the enemy"
            )
            play.send(SPACE)
            play.wait_for_text("SCORE 10")
            play.wait_until(
                lambda: explosion and not self.explosions(play),
                "waiting for the explosion to finish",
            )
            still_there = [placement["p"] for placement in self.enemies(play)]
            self.assertNotIn(first_enemy[0], still_there, "the enemy is gone")
            self.assertIn(f"LIVES {START_LIVES}", play.screen.row(1))

            # The explosion started with its first frame and ran forwards. A
            # slow computer may skip frames, but never shows them out of order.
            numbers = [number for number, _ in explosion]
            self.assertEqual(numbers[0], 0)
            self.assertEqual(numbers, sorted(numbers))
            self.assertGreater(len(set(numbers)), 1)
            # It was where the enemy had got to, give or take one frame's move.
            enemy_x, enemy_y = enemy_at[-1]
            self.assertAlmostEqual(enemy_x, expected.enemies[0].x, delta=1)
            one_frame = ENEMY_MAX_SPEED * MAX_FRAME_SECONDS
            for _, (x, y) in explosion:
                self.assertAlmostEqual(x, enemy_x, delta=1)
                self.assertAlmostEqual(y, enemy_y, delta=1 + one_frame)

            self.assert_all_art_is_images(play, shown)
            play.quit(self)

    def assert_all_art_is_images(self, play, shown):
        """Check that every picture came from the sprites, and no text draws."""
        factor = play.screen.factor
        life_factor = min(factor, (SIZE.cell_height - 2) / sprites.LIFE.height)
        stars = sprites.starfield()
        beside = round(play.screen.layout.left)
        art = {
            # The window is wider than the field, which leaves room at the sides.
            "curtain": curtain(beside, SIZE.height - HUD_ROWS * SIZE.cell_height),
            "ship": resized(sprites.SHIP, factor),
            "shot": resized(sprites.SHOT, factor),
            "life": resized(sprites.LIFE, life_factor),
            # The stars are sent twice over, one copy above the other, to scroll.
            "stars": stars._replace(height=stars.height * 2, pixels=stars.pixels * 2),
        }
        for number, sprite in enumerate(EVERY_ENEMY):
            art["enemy", number] = resized(sprite, factor)
        for number, sprite in enumerate(sprites.EXPLOSION):
            art["explosion", number] = resized(sprite, factor)
        ids = {name: play.screen.image_of(sprite) for name, sprite in art.items()}
        self.assertNotIn(None, ids.values(), "every piece of art was sent as an image")
        sent = sorted(play.screen.images.images)
        self.assertEqual(sorted(ids.values()), sent, "and nothing else was sent")
        # The ship, an enemy, a shot, an explosion and the stars were all shown.
        for name in ("ship", "shot", "life", "stars", "curtain", ("explosion", 0)):
            self.assertIn(ids[name], shown, name)
        self.assertTrue(shown & {ids["enemy", n] for n in range(len(EVERY_ENEMY))})
        # Text is used for words and numbers only.
        for text in play.screen.written:
            self.assertRegex(text, r"\A[A-Za-z0-9 :.,\u2190\u2192]+\Z")

    def test_game_over(self):
        with Play(seeded(1, speed=20)) as play:
            self.start(play)
            play.wait_for_text("GAME OVER")
            text = play.screen.text()
            for words in ("Final score: 0", "ENTER to play again", "Q to quit"):
                self.assertIn(words, text)
            self.assertEqual(play.screen.row(1).split(), ["SCORE", "0", "LIVES", "0"])

            play.watch_for(1)  # the last explosion finishes
            self.assertEqual(self.explosions(play), [])
            # Nothing moves any more, whatever is pressed except Enter and Q.
            frames, ship = self.frame_count(play), self.ship_x(play)
            for key in (ENTER_REPEAT, RIGHT + SPACE, P):
                play.send(key)
                play.watch_for(0.25)
            self.assertEqual(self.frame_count(play), frames)
            self.assertEqual(self.ship_x(play), ship)
            self.assertIn("GAME OVER", play.screen.text())
            self.assertNotIn("PAUSED", play.screen.text())
            play.quit(self)
        assert_restored(self, play.session)

    def test_play_again(self):
        with Play(seeded(MIDDLE_SEED, speed=4), timeout=40) as play:
            self.start(play)
            play.send(SPACE)
            play.wait_for_text("GAME OVER")
            score = int(re.search(r"Final score: (\d+)", play.screen.text())[1])
            self.assertGreaterEqual(score, 10)
            self.assertEqual(
                play.screen.row(1).split(), ["SCORE", str(score), "LIVES", "0"]
            )

            play.send(SPACE_UP + ENTER)
            play.wait_until(
                lambda: "GAME OVER" not in play.screen.text(), "waiting for a new game"
            )
            self.assertEqual(play.screen.row(1).split(), ["SCORE", "0", "LIVES", "3"])
            self.assertNotIn("Final score", play.screen.text())
            self.assertAlmostEqual(self.ship_x(play), FIELD_WIDTH / 2, delta=1)
            # The new game is under way: enemies come, and the ship answers.
            play.wait_until(lambda: self.enemies(play), "waiting for an enemy")
            play.send(LEFT)
            play.wait_until(
                lambda: self.ship_x(play) < FIELD_WIDTH / 2 - 5,
                "waiting for the ship to move",
            )
            play.quit(self)
        assert_restored(self, play.session)

    def test_hiccup_does_not_make_things_jump(self):
        with Play(seeded(MIDDLE_SEED)) as play:
            self.start(play)
            heights = []  # how far down the enemy is, frame by frame

            def note_enemy():
                if enemies := self.enemies(play):
                    first = min(enemies, key=lambda placement: placement["p"])
                    heights.append(play.screen.position(first)[1])

            play.screen.on_frame = note_enemy
            play.wait_until(lambda: heights, "waiting for an enemy")

            # Hold the whole game still for a second, as a busy computer might.
            play.session.signal(signal.SIGSTOP)
            play.watch_for(0.2)
            before, frames = heights[-1], len(heights)
            time.sleep(1)
            play.session.signal(signal.SIGCONT)
            play.wait_until(lambda: len(heights) > frames, "waiting for the next frame")

            # A second of falling would be 25 units or more.
            moved = heights[frames] - before
            self.assertLessEqual(moved, ENEMY_MAX_SPEED * MAX_FRAME_SECONDS + 1)
            self.assertGreaterEqual(moved, 0)
            play.quit(self)

    def test_frames_per_second(self):
        with Play(["-c", WAIT_BY_THE_CLOCK]) as play:
            self.start(play)
            play.send(SPACE)  # shots move in every frame
            self.wait_for(play, sprites.SHOT)
            frames, began = self.frame_count(play), time.monotonic()
            play.watch_for(1)
            seconds = time.monotonic() - began
            rate = (self.frame_count(play) - frames) / seconds
            self.assertGreaterEqual(rate, 30)
            play.quit(self)

    def test_window_too_small(self):
        with Play(window=SMALL_WINDOW) as play:
            play.screen.resize(SMALL_SIZE)
            play.wait_for_text("too small")
            self.assertEqual(play.screen.images.placements, {})

            # A frame for the old size is still inside the bigger window, so
            # the reader is told about a bigger window first, a smaller last.
            play.screen.resize(SIZE)
            play.session.resize(*WINDOW)
            play.wait_for_text("Press ENTER to start")
            self.assertNotIn("too small", play.screen.text())
            self.start(play)
            play.send(RIGHT)
            self.wait_for_ship(play, beyond=165)

            play.session.resize(*SMALL_WINDOW)
            play.wait_for_text("too small")
            play.screen.resize(SMALL_SIZE)
            play.watch_for(0.3)
            self.assertEqual(play.screen.images.placements, {})
            self.assertNotIn("SCORE", play.screen.text())

            # The game waited: it comes back paused, and P carries on.
            play.screen.resize(SIZE)
            play.session.resize(*WINDOW)
            play.wait_for_text("PAUSED")
            self.assertNotIn("too small", play.screen.text())
            self.wait_for(play, sprites.SHIP)
            waited_at = self.ship_x(play)
            self.assertLess(waited_at, RIGHT_EDGE - 1)
            play.send(P)
            self.wait_for_resume(play)
            play.send(RIGHT_REPEAT)
            self.wait_for_ship(play, beyond=waited_at + 5)
            play.quit(self)
        assert_restored(self, play.session)


if __name__ == "__main__":
    unittest.main()
