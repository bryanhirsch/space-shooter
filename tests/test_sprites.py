import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pty_helper import PROJECT_ROOT
from test_graphics import FakeTerminal, decode_png
from space_shooter import game, sprites
from space_shooter.graphics import Graphics
from space_shooter.sprites import palette
from space_shooter.sprites.canvas import Sprite

EXPLOSION = {
    f"explosion {number}": frame
    for number, frame in enumerate(sprites.EXPLOSION, start=1)
}
# The solid things, which have an outline all the way round.
OUTLINED = {
    "ship": sprites.SHIP,
    **{f"enemy {n}": enemy for n, enemy in enumerate(sprites.ENEMIES, start=1)},
    "life": sprites.LIFE,
}
SPRITES = {**OUTLINED, "shot": sprites.SHOT, **EXPLOSION}

PALETTE = {color[:3] for color in palette.PALETTE}


def pixels(image):
    """Return the image's pixels as (red, green, blue, alpha) tuples."""
    data = image.pixels
    return [tuple(data[i : i + 4]) for i in range(0, len(data), 4)]


def rows(image):
    """Return the image's pixels as a list of rows."""
    flat = pixels(image)
    return [flat[i : i + image.width] for i in range(0, len(flat), image.width)]


def visible(image):
    return [pixel for pixel in pixels(image) if pixel[3]]


def brightness(color):
    red, green, blue = color[:3]
    return 0.299 * red + 0.587 * green + 0.114 * blue


def in_game_pixels(size):
    """Turn a size in game units into a size in pixels of the art."""
    width, height = size
    return width * sprites.PIXELS_PER_UNIT, height * sprites.PIXELS_PER_UNIT


class SpriteTest(unittest.TestCase):
    def test_there_is_enough_art(self):
        self.assertGreaterEqual(len(sprites.ENEMIES), 3)
        self.assertGreaterEqual(len(sprites.EXPLOSION), 4)

    def test_sizes(self):
        expected = {
            "ship": (48, 32),
            "enemy 1": (40, 32),
            "enemy 2": (40, 32),
            "enemy 3": (40, 32),
            "life": (24, 16),
            "shot": (16, 28),
            **{name: (48, 48) for name in EXPLOSION},
        }
        for name, image in SPRITES.items():
            with self.subTest(name):
                self.assertEqual((image.width, image.height), expected[name])
                self.assertEqual(len(image.pixels), image.width * image.height * 4)

    def test_sizes_match_the_game_rules(self):
        ship, enemy = in_game_pixels(game.SHIP_SIZE), in_game_pixels(game.ENEMY_SIZE)
        self.assertEqual(sprites.SHIP[:2], ship)
        for image in sprites.ENEMIES:
            self.assertEqual(image[:2], enemy)
        # The shot's glow and the explosion reach past what they belong to.
        shot_width, shot_height = in_game_pixels(game.SHOT_SIZE)
        self.assertGreater(sprites.SHOT.width, shot_width)
        self.assertGreater(sprites.SHOT.height, shot_height)
        for frame in sprites.EXPLOSION:
            self.assertGreaterEqual(frame.width, enemy[0])
            self.assertGreaterEqual(frame.height, enemy[1])
        self.assertLess(sprites.LIFE.width, sprites.SHIP.width)
        self.assertLess(sprites.LIFE.height, sprites.SHIP.height)

    def test_no_image_is_blank(self):
        for name, image in SPRITES.items():
            with self.subTest(name):
                seen = visible(image)
                self.assertGreaterEqual(len(seen), 20)
                self.assertGreaterEqual(len({pixel[:3] for pixel in seen}), 2)

    def test_backgrounds_are_transparent(self):
        for name, image in SPRITES.items():
            with self.subTest(name):
                grid = rows(image)
                corners = [grid[y][x] for y in (0, -1) for x in (0, -1)]
                self.assertEqual(corners, [palette.CLEAR] * 4)
                unseen = [pixel for pixel in pixels(image) if not pixel[3]]
                self.assertEqual(set(unseen), {palette.CLEAR})
                self.assertGreater(len(unseen), len(grid) * image.width * 0.2)

    def test_everything_uses_the_shared_palette(self):
        images = {**SPRITES, "starfield": sprites.starfield()}
        for name, image in images.items():
            with self.subTest(name):
                colors = {pixel[:3] for pixel in visible(image)}
                self.assertLessEqual(colors, PALETTE)

    def test_solid_sprites_are_outlined_all_the_way_round(self):
        for name, image in OUTLINED.items():
            with self.subTest(name):
                grid = rows(image)
                for y, row in enumerate(grid):
                    for x, pixel in enumerate(row):
                        if pixel == palette.CLEAR or pixel == palette.OUTLINE:
                            continue
                        self.assertEqual(pixel[3], 255, "solid sprites are opaque")
                        # Not at the image's edge, and not next to the background.
                        self.assertTrue(0 < x < image.width - 1, (x, y))
                        self.assertTrue(0 < y < image.height - 1, (x, y))
                        around = (
                            grid[y - 1][x], grid[y + 1][x], row[x - 1], row[x + 1]
                        )
                        self.assertNotIn(palette.CLEAR, around, (x, y))

    def test_outline_stands_out_against_the_starfield(self):
        outline = brightness(palette.OUTLINE)
        background = pixels(sprites.starfield())
        clear = [
            pixel for pixel in background if abs(brightness(pixel) - outline) > 125
        ]
        self.assertGreater(len(clear), len(background) * 0.97)

    def test_starfield_is_dark_enough_for_bright_sprites(self):
        background = pixels(sprites.starfield())
        dark = [pixel for pixel in background if brightness(pixel) < 70]
        self.assertGreater(len(dark), len(background) * 0.9)

    def test_images_differ_from_each_other(self):
        self.assertEqual(len(set(SPRITES.values())), len(SPRITES))

    def test_graphics_can_send_every_image(self):
        terminal = FakeTerminal()
        graphics = Graphics(terminal.write, lambda: terminal.size)
        images = [*SPRITES.values(), sprites.starfield(64, 40)]
        for image in images:
            graphics.add_image(*image)
        graphics.show()
        self.assertEqual(list(terminal.images.values()), [tuple(i) for i in images])

    def test_scaled_repeats_each_pixel(self):
        a, b, c, d = (bytes([n, n, n, 255]) for n in (1, 2, 3, 4))
        image = Sprite(2, 2, a + b + c + d)
        bigger = image.scaled(3)
        self.assertEqual(
            bigger,
            Sprite(6, 6, (a * 3 + b * 3) * 3 + (c * 3 + d * 3) * 3),
        )
        self.assertEqual(image.scaled(1), image)


class StarfieldTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.starfield = sprites.starfield()
        cls.rows = rows(cls.starfield)
        counts = {}
        for pixel in pixels(cls.starfield):
            counts[pixel] = counts.get(pixel, 0) + 1
        cls.counts = counts
        # The most common colour is empty space.
        cls.space = max(counts, key=counts.get)

    def is_star(self, pixel):
        return brightness(pixel) >= 70

    def test_default_size_covers_the_field(self):
        size = in_game_pixels((game.FIELD_WIDTH, game.FIELD_HEIGHT))
        self.assertEqual(self.starfield[:2], size)
        self.assertEqual(len(self.starfield.pixels), size[0] * size[1] * 4)

    def test_other_sizes(self):
        for width, height in ((64, 40), (301, 173)):
            with self.subTest(width=width, height=height):
                image = sprites.starfield(width, height)
                self.assertEqual(image[:2], (width, height))
                self.assertEqual(len(image.pixels), width * height * 4)
                self.assertGreater(len(set(pixels(image))), 2)

    def test_opaque_everywhere(self):
        self.assertEqual({pixel[3] for pixel in self.counts}, {255})

    def test_same_every_time(self):
        self.assertEqual(sprites.starfield(), self.starfield)

    def test_stars_come_in_different_sizes(self):
        """Count how many star pixels touch each star pixel."""
        height, width = len(self.rows), self.starfield.width
        sizes = set()
        for y, row in enumerate(self.rows):
            for x, pixel in enumerate(row):
                if not self.is_star(pixel):
                    continue
                around = (
                    self.rows[(y - 1) % height][x],
                    self.rows[(y + 1) % height][x],
                    row[x - 1] if x else self.space,
                    row[x + 1] if x < width - 1 else self.space,
                )
                sizes.add(sum(self.is_star(other) for other in around))
        # 0: a star of one pixel. 4: the middle of a cross-shaped star.
        self.assertLessEqual({0, 4}, sizes)

    def test_stars_differ_in_brightness(self):
        stars = {round(brightness(p)) for p in self.counts if self.is_star(p)}
        self.assertGreaterEqual(len(stars), 3)
        self.assertGreater(max(stars) - min(stars), 100)

    def test_nebula_is_faint_and_partial(self):
        total = sum(self.counts.values())
        nebula = sum(
            count
            for pixel, count in self.counts.items()
            if pixel != self.space and not self.is_star(pixel)
        )
        self.assertGreater(nebula, total * 0.05)
        self.assertLess(nebula, total * 0.6)
        self.assertGreater(self.counts[self.space], total * 0.4)

    def test_wraps_from_bottom_to_top_without_a_seam(self):
        """The background scrolls, so its last row is followed by its first.

        A nebula cut off at the bottom edge would change more across that seam
        than a nebula changes anywhere else.
        """

        def clouds(top):
            """Count what isn't empty space, in blocks 16 wide and 4 high.

            Four rows are one whole dither pattern, so mixed shades even out.
            """
            band = self.rows[top : top + 4]
            return [
                sum(pixel != self.space for row in band for pixel in row[x : x + 16])
                for x in range(0, self.starfield.width, 16)
            ]

        def change(upper, lower):
            return sum(abs(a - b) for a, b in zip(upper, lower))

        bands = [clouds(top) for top in range(0, len(self.rows), 4)]
        inside = [change(a, b) for a, b in zip(bands, bands[1:])]
        self.assertGreater(
            sum(bands[-1]), self.starfield.width * 4 // 10, "no nebula at the seam"
        )
        self.assertLessEqual(change(bands[-1], bands[0]), max(inside))


class PreviewTest(unittest.TestCase):
    def run_preview(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "space_shooter.sprites", *args],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def assert_shown_enlarged(self, name, image, sheet, sheet_width):
        """Check that every solid pixel of the image is on the sheet, enlarged.

        Its most colorful solid strip is looked for first, to find where the
        image might be.
        """
        best, where = [], None
        for y, row in enumerate(rows(image)):
            start = 0
            for end in range(len(row) + 1):
                if end == len(row) or row[end][3] != 255:
                    strip = row[start:end]
                    if (len(set(strip)), len(strip)) > (len(set(best)), len(best)):
                        best, where = strip, (start, y)
                    start = end + 1
        solid = [
            (x, y, bytes(pixel))
            for y, row in enumerate(rows(image))
            for x, pixel in enumerate(row)
            if pixel[3] == 255
        ]

        def shown_at(left, top, factor):
            """Check two opposite corners of each enlarged pixel."""
            if left < 0 or top < 0:
                return False
            for x, y, color in solid:
                for corner in (0, factor - 1):
                    at_x, at_y = left + x * factor + corner, top + y * factor + corner
                    at = (at_y * sheet_width + at_x) * 4
                    if at_x >= sheet_width or sheet[at : at + 4] != color:
                        return False
            return True

        for factor in range(2, 9):
            strip = b"".join(bytes(pixel) * factor for pixel in best)
            found = sheet.find(strip)
            while found != -1:
                at_y, at_x = divmod(found // 4, sheet_width)
                left, top = at_x - where[0] * factor, at_y - where[1] * factor
                if found % 4 == 0 and shown_at(left, top, factor):
                    return
                found = sheet.find(strip, found + 1)
        self.fail(f"{name} is not on the contact sheet enlarged")

    def test_writes_a_contact_sheet_of_all_the_art(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sheet.png"
            result = self.run_preview("--preview", str(path))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(str(path), result.stdout)
            width, height, sheet = decode_png(path.read_bytes())
            self.assertEqual(sorted(Path(folder).iterdir()), [path])
        self.assertEqual(set(sheet[3::4]), {255}, "the sheet is opaque")
        images = {**SPRITES, "starfield": sprites.starfield()}
        self.assertGreater(width, 2 * max(i.width for i in images.values()))
        self.assertGreater(height, 2 * sum({i.height for i in images.values()}))
        for name, image in images.items():
            with self.subTest(name):
                self.assert_shown_enlarged(name, image, sheet, width)

    def test_file_that_cannot_be_written(self):
        with tempfile.TemporaryDirectory() as folder:
            result = self.run_preview("--preview", str(Path(folder) / "no" / "x.png"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("can't write", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_preview_file_is_required(self):
        result = self.run_preview()
        self.assertEqual(result.returncode, 2)
        self.assertIn("--preview", result.stderr)


if __name__ == "__main__":
    unittest.main()
