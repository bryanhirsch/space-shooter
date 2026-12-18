"""The background: stars at three distances, over two faint nebulas."""

import random

from space_shooter.sprites.canvas import Canvas
from space_shooter.sprites.palette import (
    CREAM, CYAN, DEEP_SEA, DUSK, INDIGO, LAGOON, LILAC, PLUM, SILVER, SLATE,
    SPACE, STEEL, WHITE,
)

# Each nebula's colors, from its faint edge to its middle.
NEBULAS = ((DUSK, INDIGO, PLUM), (DEEP_SEA, LAGOON))

# Colors are mixed by giving neighboring pixels different cut-off points, in
# this repeating pattern, so one shade fades into the next in a pixel-art way.
DITHER = (
    (0, 8, 2, 10),
    (12, 4, 14, 6),
    (3, 11, 1, 9),
    (15, 7, 13, 5),
)


def starfield(width=640, height=400, seed=3):
    """Draw a starfield that covers the whole background, with no clear parts.

    Its bottom edge joins up with its top edge, so it can scroll forever. The
    same size and seed always give the same picture.
    """
    dice = random.Random(seed)
    canvas = Canvas(width, height, SPACE)
    for shades in NEBULAS:
        _add_nebula(canvas, dice, shades)

    area = width * height
    # Far stars are small, dim and many. Near stars are big, bright and few.
    for _ in range(area // 260):
        _add_star(canvas, dice, SLATE)
    for _ in range(area // 900):
        _add_star(canvas, dice, dice.choice((STEEL, SILVER)))
    for _ in range(area // 6000):
        _add_star(canvas, dice, WHITE, arms=dice.choice((SILVER, CYAN, CREAM, LILAC)))
    return canvas.sprite()


def _add_nebula(canvas, dice, shades):
    """Add a cloud made of soft round puffs that drift across the picture."""
    width, height = canvas.width, canvas.height
    thickness = [[0.0] * width for _ in range(height)]
    x, y = dice.uniform(0, width * 0.6), dice.uniform(0, height)
    for _ in range(18):
        x += dice.uniform(-0.06, 0.2) * height
        y += dice.uniform(-0.12, 0.12) * height
        radius = dice.uniform(0.1, 0.22) * height
        for row in range(int(y - radius), int(y + radius) + 1):
            # Rows past the top or bottom wrap round to the other edge.
            line = thickness[row % height]
            left, right = max(int(x - radius), 0), min(int(x + radius) + 1, width)
            for column in range(left, right):
                distance = ((column - x) ** 2 + (row - y) ** 2) / radius**2
                if distance < 1:
                    line[column] += (1 - distance) ** 2

    # Anything at least this thick gets the strongest shade.
    thick = max(map(max, thickness)) * 0.7
    for row, line in enumerate(thickness):
        for column, amount in enumerate(line):
            if amount:
                step = DITHER[row % 4][column % 4] / 16
                shade = int(amount / thick * len(shades) + step)
                if shade:
                    canvas.rows[row][column] = shades[min(shade, len(shades)) - 1]


def _add_star(canvas, dice, color, arms=None):
    """Add a star of one pixel, or a cross of five if it has arms."""
    x, y = dice.randrange(canvas.width), dice.randrange(canvas.height)
    canvas.dot(x, y, color)
    if arms:
        for across, down in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            canvas.dot(x + across, (y + down) % canvas.height, arms)
