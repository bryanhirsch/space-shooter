import unittest
from unittest import mock

from screen_reader import ScreenReader
from test_graphics import SIZE

from space_shooter import sprites
from space_shooter.display import (
    EXPLOSION_FRAME_SECONDS,
    HUD_ROWS,
    MIN_SCALE,
    SETTLE_SECONDS,
    Display,
    curtain,
    layout_for,
    resized,
)
from space_shooter.game import (
    FIELD_HEIGHT,
    FIELD_WIDTH,
    START_LIVES,
    Enemy,
    Event,
    EventKind,
    Game,
    Shot,
    State,
)
from space_shooter.graphics import WindowSize

# Too few pixels for the art, and then too few rows for the words.
TINY = WindowSize(columns=80, rows=24, cell_width=4, cell_height=8)
SHORT = WindowSize(columns=80, rows=8, cell_width=16, cell_height=96)
BIG = WindowSize(columns=100, rows=30, cell_width=20, cell_height=40)
# Windows that are narrower than the field's shape, and exactly its shape.
TALL = WindowSize(columns=40, rows=30, cell_width=16, cell_height=32)
EXACT = WindowSize(columns=80, rows=26, cell_width=16, cell_height=32)

STARFIELD = sprites.starfield()


def setUpModule():
    # Drawing the stars takes a moment, so every display here shares one copy.
    patcher = mock.patch.object(sprites, "starfield", lambda: STARFIELD)
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


class LayoutTest(unittest.TestCase):
    def test_field_fills_the_window_below_the_top_row(self):
        for name, size in (
            ("height is the limit", SIZE),
            ("width is the limit", WindowSize(40, 30, 16, 32)),
        ):
            with self.subTest(name):
                scale, left, top = layout_for(size)
                hud = HUD_ROWS * size.cell_height
                width, height = FIELD_WIDTH * scale, FIELD_HEIGHT * scale
                self.assertGreaterEqual(top, hud)
                # It touches two opposite edges, and is centered between the others.
                self.assertTrue(width == size.width or height == size.height - hud)
                self.assertAlmostEqual(left, size.width - width - left)
                self.assertAlmostEqual(top - hud, size.height - height - top)

    def test_window_too_small(self):
        self.assertIsNone(layout_for(TINY))
        self.assertIsNone(layout_for(SHORT))
        self.assertIsNone(layout_for(WindowSize(20, 24, 64, 32)))  # too few columns
        # Big enough for the art means big enough to play.
        columns = int(FIELD_WIDTH * MIN_SCALE) // 8
        self.assertIsNotNone(layout_for(WindowSize(columns + 1, 24, 8, 16)))


class ResizedTest(unittest.TestCase):
    def test_whole_number_factor_repeats_every_pixel(self):
        for factor in (1, 2, 3):
            self.assertEqual(resized(sprites.SHIP, factor), sprites.SHIP.scaled(factor))

    def test_any_factor_gives_the_nearest_size_in_the_same_colors(self):
        ship = sprites.SHIP
        for factor in (0.75, 1.84, 2.5):
            with self.subTest(factor):
                width, height, pixels = resized(ship, factor)
                self.assertEqual(width, round(ship.width * factor))
                self.assertEqual(height, round(ship.height * factor))
                self.assertEqual(len(pixels), width * height * 4)
                self.assertEqual(_colors(pixels), _colors(ship.pixels))
                self.assertEqual(pixels[:4], bytes(4), "the corner is clear")

    def test_tiny_factor_still_gives_an_image(self):
        self.assertEqual(resized(sprites.LIFE, 0.001)[:2], (1, 1))


def _colors(pixels):
    return {pixels[start : start + 4] for start in range(0, len(pixels), 4)}


class DisplayTest(unittest.TestCase):
    def setUp(self):
        self.size = SIZE
        self.screen = ScreenReader()
        self.display = Display(self.screen.feed, lambda: self.size)
        self.game = Game(seed=1)

    def draw(self, started=True, events=(), seconds=0.0):
        self.display.draw(self.game, started, events, seconds)

    def resize(self, size):
        self.size = size
        self.screen.resize(size)

    def assert_at(self, placement, x, y):
        """Check where the middle of an image is, in game units."""
        shown_x, shown_y = self.screen.position(placement)
        # Images are placed on whole pixels, and their sizes are whole pixels.
        pixel = 1 / self.screen.layout.scale
        self.assertAlmostEqual(shown_x, x, delta=pixel)
        self.assertAlmostEqual(shown_y, y, delta=pixel)

    def test_start_screen_shows_the_controls_and_the_art(self):
        self.draw(started=False)
        text = self.screen.text()
        for words in (
            "S P A C E   S H O O T E R",
            "\u2190 \u2192     move your ship",
            "SPACE   fire",
            "P       pause",
            "Q       quit",
            "Press ENTER to start",
        ):
            self.assertIn(words, text)
        self.assertNotIn("SCORE", text)
        self.assertIsNotNone(self.screen.background())
        (ship,) = self.screen.placed(sprites.SHIP)
        self.assert_at(ship, self.game.ship.x, self.game.ship.y)
        for enemy in sprites.ENEMIES:
            self.assertEqual(len(self.screen.placed(enemy)), 1)

    def test_start_screen_goes_when_the_game_starts(self):
        self.draw(started=False)
        self.draw()
        self.assertNotIn("ENTER", self.screen.text())
        for enemy in sprites.ENEMIES:
            self.assertEqual(self.screen.placed(enemy), [])

    def test_everything_in_the_game_is_drawn_where_the_rules_put_it(self):
        self.game.ship.x = 40
        self.game.enemies += [Enemy(100, 50, 30), Enemy(250, 120, 30)]
        self.game.shots += [Shot(40, 100), Shot(300, 20)]
        self.draw()
        (ship,) = self.screen.placed(sprites.SHIP)
        self.assert_at(ship, 40, self.game.ship.y)
        shots = self.screen.placed(sprites.SHOT)
        self.assertEqual(len(shots), 2)
        for shot, placement in zip(self.game.shots, shots):
            self.assert_at(placement, shot.x, shot.y)
        enemies = [p for look in sprites.ENEMIES for p in self.screen.placed(look)]
        self.assertEqual(len(enemies), 2)
        positions = sorted(self.screen.position(placement) for placement in enemies)
        for enemy, (x, y) in zip(self.game.enemies, positions):
            self.assertAlmostEqual(x, enemy.x, delta=0.5)
            self.assertAlmostEqual(y, enemy.y, delta=0.5)

    def test_moving_sends_no_image_again(self):
        self.game.enemies.append(Enemy(100, 50, 30))
        self.game.shots.append(Shot(40, 100))
        self.draw()
        sent = self.screen.images.sent_images()
        for _ in range(30):
            self.game.ship.x += 3
            self.game.enemies[0].y += 1
            self.game.shots[0].y -= 2
            self.draw(seconds=1 / 60)
        self.assertEqual(self.screen.images.sent_images(), sent)
        (ship,) = self.screen.placed(sprites.SHIP)
        self.assert_at(ship, self.game.ship.x, self.game.ship.y)

    def test_art_is_behind_the_text(self):
        self.game.enemies.append(Enemy(100, 50, 30))
        self.game.shots.append(Shot(40, 100))
        self.draw(events=[Event(EventKind.ENEMY_DESTROYED, 200, 80)])
        placements = self.screen.images.placements.values()
        self.assertGreater(len(placements), 5)
        for placement in placements:
            self.assertLess(placement["z"], 0)

    def curtains(self, width, height):
        """Where the curtains of this size hang, as their top left corners."""
        image = self.screen.image_of(curtain(width, height))
        self.assertIsNotNone(image, "no curtain of this size was sent")
        placements = self.screen.images.placements
        hanging = [p for (shown, _), p in placements.items() if shown == image]
        # A curtain is behind everything except the stars.
        lowest = sorted(placement["z"] for placement in placements.values())
        self.assertEqual({p["z"] for p in hanging}, {lowest[1]})
        self.assertLess(lowest[0], lowest[1])
        return sorted((p["left"], p["top"]) for p in hanging)

    def test_curtains_hang_beside_the_field_in_a_wide_window(self):
        for started in (False, True):
            with self.subTest(started=started):
                self.draw(started)
                scale, left, top = self.screen.layout
                hud = HUD_ROWS * SIZE.cell_height
                self.assertEqual(top, hud)
                right = round(left + FIELD_WIDTH * scale)
                hanging = self.curtains(round(left), SIZE.height - hud)
                self.assertEqual(hanging, [(0, hud), (right, hud)])
                self.assertEqual(right + round(left), SIZE.width)

    def test_curtains_hang_above_and_below_the_field_in_a_tall_window(self):
        self.resize(TALL)
        self.draw(seconds=SETTLE_SECONDS)
        scale, left, top = self.screen.layout
        hud = HUD_ROWS * TALL.cell_height
        self.assertEqual(left, 0)
        bottom = round(top + FIELD_HEIGHT * scale)
        self.assertEqual(
            self.curtains(TALL.width, round(top) - hud), [(0, hud), (0, bottom)]
        )
        self.assertEqual(bottom + round(top) - hud, TALL.height)

    def test_no_curtains_when_the_field_fills_the_window(self):
        self.size = EXACT
        screen = ScreenReader(EXACT)
        Display(screen.feed, lambda: self.size).draw(self.game, started=True)
        self.assertEqual(screen.layout, (4, 0, HUD_ROWS * EXACT.cell_height))
        # The stars, the ship and the lives are all there is to show.
        self.assertEqual(len(screen.images.placements), 2 + START_LIVES)
        self.assertEqual(len(screen.images.sent_images()), self.sprite_count + 1)

    sprite_count = 3 + len(sprites.ENEMIES) + len(sprites.EXPLOSION)

    def test_enemies_keep_their_looks_and_differ(self):
        def look_of(enemy):
            """Which of the enemy pictures is showing where this enemy is."""
            (look,) = [
                number
                for number, sprite in enumerate(sprites.ENEMIES)
                for placement in self.screen.placed(sprite)
                if abs(self.screen.position(placement)[0] - enemy.x) < 1
            ]
            return look

        first, middle, last = (Enemy(40 + 50 * n, 50, 30) for n in range(3))
        self.game.enemies += [first, middle, last]
        self.draw()
        looks = {enemy: look_of(enemy) for enemy in self.game.enemies}
        self.assertEqual(sorted(looks.values()), [0, 1, 2])
        # One enemy goes and the others move on, looking as they did.
        self.game.enemies.remove(middle)
        for enemy in self.game.enemies:
            enemy.y += 10
        self.draw()
        self.assertEqual(look_of(first), looks[first])
        self.assertEqual(look_of(last), looks[last])
        self.assertEqual(self.screen.placed(sprites.ENEMIES[looks[middle]]), [])

    def test_score_and_lives(self):
        self.game.score = 120
        self.draw()
        top_row = self.screen.row(1)
        self.assertTrue(top_row.startswith(" SCORE 120"), top_row)
        self.assertIn(f"LIVES {START_LIVES}", top_row)
        life = sprites.LIFE
        factor = min(self.screen.factor, (SIZE.cell_height - 2) / life.height)
        icons = self.screen.placed(life, factor)
        self.assertEqual(len(icons), START_LIVES)
        words_end = (top_row.index("LIVES") + len("LIVES 3")) * SIZE.cell_width
        for icon in icons:
            # Each icon is in the top row, to the right of the words.
            self.assertGreaterEqual(icon["left"], words_end)
            self.assertLessEqual(icon["top"] + icon["h"], SIZE.cell_height)
            self.assertLessEqual(icon["left"] + icon["w"], SIZE.width)
        self.assertEqual(len({icon["left"] for icon in icons}), START_LIVES)

        self.game.lives = 1
        self.game.score = 130
        self.draw()
        self.assertIn("SCORE 130", self.screen.row(1))
        self.assertIn("LIVES 1", self.screen.row(1))
        self.assertEqual(self.screen.placed(life, factor), [icons[0]])

    def explosion_frames(self):
        """The numbers of the explosion frames that are showing."""
        return [
            number
            for number, frame in enumerate(sprites.EXPLOSION)
            for placement in self.screen.placed(frame)
        ]

    def test_explosion_plays_every_frame_where_the_enemy_was(self):
        self.draw(events=[Event(EventKind.ENEMY_DESTROYED, 200, 80)])
        shown = []
        while frames := self.explosion_frames():
            self.assertEqual(len(frames), 1, "one frame at a time")
            (placement,) = self.screen.placed(sprites.EXPLOSION[frames[0]])
            self.assert_at(placement, 200, 80)
            shown += frames
            self.draw(seconds=EXPLOSION_FRAME_SECONDS / 4)
        # Every frame in order, each for its full time: 4 draws.
        every_frame = range(len(sprites.EXPLOSION))
        self.assertEqual(shown, [number for number in every_frame for _ in range(4)])
        self.assertGreaterEqual(len(every_frame), 4)

    def test_every_kind_of_event_gets_an_explosion(self):
        events = [Event(kind, 50 + 60 * n, 100) for n, kind in enumerate(EventKind)]
        self.draw(events=events)
        self.assertEqual(len(self.screen.placed(sprites.EXPLOSION[0])), len(EventKind))

    def test_explosion_waits_while_paused_and_finishes_after_game_over(self):
        self.draw(events=[Event(EventKind.ENEMY_DESTROYED, 200, 80)])
        self.game.state = State.PAUSED
        for _ in range(20):
            self.draw(seconds=EXPLOSION_FRAME_SECONDS)
        self.assertEqual(self.explosion_frames(), [0])
        self.game.state = State.OVER
        for _ in range(len(sprites.EXPLOSION)):
            self.draw(seconds=EXPLOSION_FRAME_SECONDS)
        self.assertEqual(self.explosion_frames(), [])

    def test_stars_move_only_while_playing(self):
        def scroll():
            return self.screen.background()["y"]

        self.draw(started=False)
        start = scroll()
        self.draw(started=False, seconds=0.5)
        self.assertNotEqual(scroll(), start, "the start screen's stars move")
        self.draw(seconds=0.5)
        playing = scroll()
        self.assertNotEqual(playing, start)
        for state in (State.PAUSED, State.OVER):
            self.game.state = state
            self.draw(seconds=0.5)
            self.assertEqual(scroll(), playing, state)

    def test_paused_and_game_over_messages(self):
        self.game.score = 70
        self.draw()
        self.assertNotIn("PAUSED", self.screen.text())
        self.game.state = State.PAUSED
        self.draw()
        self.assertIn("PAUSED", self.screen.text())
        self.assertIn("Press P to keep playing", self.screen.text())
        self.game.state = State.OVER
        self.draw()
        text = self.screen.text()
        self.assertNotIn("PAUSED", text)
        for words in (
            "GAME OVER",
            "Final score: 70",
            "Press ENTER to play again",
            "Press Q to quit",
        ):
            self.assertIn(words, text)
        self.game.restart()
        self.draw()
        self.assertEqual(self.screen.text().split(), ["SCORE", "0", "LIVES", "3"])

    def test_text_is_only_written_when_it_changes(self):
        self.draw()
        written = len(self.screen.written)
        for _ in range(10):
            self.game.ship.x += 1
            self.draw(seconds=1 / 60)
        self.assertEqual(len(self.screen.written), written)

    def test_window_too_small_gets_a_friendly_message(self):
        self.draw(started=False)
        for size in (TINY, SHORT):
            with self.subTest(size):
                self.resize(size)
                self.draw(started=False)
                self.assertTrue(self.display.too_small)
                self.assertEqual(self.screen.images.placements, {})
                self.assertEqual(
                    self.screen.text().split("\n"),
                    [
                        (" " * 18) + "This window is too small for Space Shooter.",
                        (" " * 18) + "Make it bigger to play, or press Q to quit.",
                    ],
                )

    def test_message_is_cut_to_fit_a_very_small_window(self):
        self.resize(WindowSize(columns=12, rows=1, cell_width=8, cell_height=16))
        self.draw(started=False)
        self.assertEqual(self.screen.text(), "This window ")

    def test_window_too_small_from_the_very_start(self):
        self.size = TINY
        screen = ScreenReader(TINY)
        display = Display(screen.feed, lambda: self.size)
        display.draw(self.game, started=False)
        self.assertTrue(display.too_small)
        self.assertIn("too small", screen.text())
        self.assertIn("press Q to quit", screen.text())
        screen.resize(SIZE)
        self.size = SIZE
        display.draw(self.game, started=False)
        self.assertFalse(display.too_small)
        self.assertIn("Press ENTER to start", screen.text())
        self.assertNotIn("too small", screen.text())
        self.assertEqual(len(screen.placed(sprites.SHIP)), 1)

    def test_game_is_drawn_again_when_the_window_grows_back(self):
        self.draw()
        self.resize(TINY)
        self.draw()
        self.assertTrue(self.display.too_small)
        self.resize(SIZE)
        self.draw()
        self.assertFalse(self.display.too_small)
        self.assertEqual(self.screen.text().split(), ["SCORE", "0", "LIVES", "3"])
        self.assertEqual(len(self.screen.placed(sprites.SHIP)), 1)
        self.assertIsNotNone(self.screen.background())

    def test_art_is_made_again_for_a_new_window_size_once_it_settles(self):
        self.game.enemies.append(Enemy(100, 50, 30))
        self.draw()
        old_factor = self.screen.factor
        sent = len(self.screen.images.sent_images())
        self.resize(BIG)
        new_factor = self.screen.factor
        self.assertNotEqual(new_factor, old_factor)

        # While the size may still be changing, the art it has is moved.
        self.draw(seconds=SETTLE_SECONDS / 2)
        self.assertEqual(len(self.screen.images.sent_images()), sent)
        self.assertEqual(len(self.screen.placed(sprites.SHIP, old_factor)), 1)
        self.assertIn("SCORE 0", self.screen.row(1))

        self.draw(seconds=SETTLE_SECONDS)
        self.assertEqual(self.screen.placed(sprites.SHIP, old_factor), [])
        (ship,) = self.screen.placed(sprites.SHIP, new_factor)
        self.assert_at(ship, self.game.ship.x, self.game.ship.y)
        # The sprites and the curtain are sent again, but not the stars, which
        # the terminal stretches.
        self.assertEqual(sent, self.sprite_count + 2)
        self.assertEqual(
            len(self.screen.images.sent_images()), sent + self.sprite_count + 1
        )
        self.assertEqual(self.screen.background()["c"], BIG.columns)


if __name__ == "__main__":
    unittest.main()
