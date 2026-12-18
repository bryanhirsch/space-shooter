"""Tools for drawing pixel art: a canvas to draw on, and the finished image."""

import itertools
from typing import NamedTuple

from space_shooter.sprites.palette import CLEAR


class Sprite(NamedTuple):
    """A finished image, as graphics.add_image() takes it:

    graphics.add_image(*sprite)
    """

    width: int
    height: int
    pixels: bytes  # 4 bytes each: red, green, blue, alpha

    def scaled(self, factor):
        """The same image, with each pixel factor times as wide and as tall."""
        stride = self.width * 4
        rows = []
        for start in range(0, len(self.pixels), stride):
            row = self.pixels[start : start + stride]
            wide = b"".join(row[i : i + 4] * factor for i in range(0, stride, 4))
            rows.append(wide * factor)
        return Sprite(self.width * factor, self.height * factor, b"".join(rows))


class Canvas:
    """A grid of pixels to draw on, transparent to begin with.

    x grows to the right and y grows downward. Pixel (x, y) is the square from
    (x, y) to (x + 1, y + 1), and a shape colors the pixels whose centers are
    inside it.
    """

    def __init__(self, width, height, color=CLEAR):
        self.width, self.height = width, height
        self.rows = [[color] * width for _ in range(height)]

    def dot(self, x, y, color):
        """Color one pixel, if it is on the canvas."""
        if 0 <= x < self.width and 0 <= y < self.height:
            self.rows[y][x] = color

    def rect(self, left, top, width, height, color):
        for y in range(top, top + height):
            for x in range(left, left + width):
                self.dot(x, y, color)

    def ellipse(self, x, y, radius_x, radius_y, color):
        self._fill(
            color,
            lambda px, py: ((px - x) / radius_x) ** 2 + ((py - y) / radius_y) ** 2 <= 1,
        )

    def polygon(self, points, color):
        self._fill(color, lambda x, y: _inside(points, x, y))

    def _fill(self, color, contains):
        for y, row in enumerate(self.rows):
            for x in range(self.width):
                if contains(x + 0.5, y + 0.5):
                    row[x] = color

    def mirror(self):
        """Copy the left half onto the right half, flipped."""
        half = self.width // 2
        for row in self.rows:
            row[self.width - half :] = row[half - 1 :: -1]

    def shade(self, color, light, dark):
        """Light every area of a color along its top, and darken its bottom."""
        edges = []
        for y, row in enumerate(self.rows):
            for x, pixel in enumerate(row):
                if pixel != color:
                    continue
                if y == 0 or self.rows[y - 1][x] != color:
                    edges.append((x, y, light))
                elif y == self.height - 1 or self.rows[y + 1][x] != color:
                    edges.append((x, y, dark))
        for x, y, shade in edges:
            self.rows[y][x] = shade

    def outline(self, color):
        """Draw a line around everything, on the clear pixels that touch it."""
        edge = set()
        for y, row in enumerate(self.rows):
            for x, pixel in enumerate(row):
                if pixel != CLEAR:
                    edge.update(((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)))
        for x, y in edge:
            if 0 <= x < self.width and 0 <= y < self.height:
                if self.rows[y][x] == CLEAR:
                    self.rows[y][x] = color

    def sprite(self):
        flat = itertools.chain.from_iterable
        return Sprite(self.width, self.height, bytes(flat(flat(self.rows))))


def _inside(points, x, y):
    """Whether a point is inside a polygon, given as a list of its corners."""
    inside = False
    for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
        # Count the sides that a line going right from the point crosses.
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside
