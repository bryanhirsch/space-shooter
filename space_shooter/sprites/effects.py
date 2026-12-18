"""Things made of light: the ship's shot, and an enemy blowing up."""

import math
import random

from space_shooter.sprites.canvas import Canvas
from space_shooter.sprites.palette import (
    BLUE, CLEAR, CYAN, MAROON, ORANGE, RED, SLATE, STEEL, WHITE, YELLOW,
    see_through,
)

EXPLOSION_SIZE = 48
SPIKES = 9

# Each frame of the fireball is a spiky star painted in layers, from the
# outside in, as (radius, color). The last one is a ring with a hole in it.
FIREBALL = (
    ((7, YELLOW), (4, WHITE)),
    ((14, ORANGE), (10, YELLOW), (5, WHITE)),
    ((22, RED), (17, ORANGE), (12, YELLOW), (6, WHITE)),
    ((23, MAROON), (21, RED), (17, ORANGE), (12, CLEAR)),
)


def shot():
    """A white bolt with a blue glow that fades out around it, 16 by 28."""
    canvas = Canvas(16, 28)
    canvas.ellipse(8, 14, 8, 14, see_through(BLUE, 45))
    canvas.ellipse(8, 14, 6.5, 12.5, see_through(BLUE, 110))
    canvas.ellipse(8, 14, 5, 11.5, see_through(CYAN, 180))
    canvas.ellipse(8, 14, 3.5, 10.5, CYAN)
    canvas.ellipse(8, 14, 2, 9, WHITE)
    return canvas.sprite()


def explosion():
    """The frames of an explosion, in order. Each is 48 by 48."""
    # A fixed seed, so the jagged shape is the same every time.
    dice = random.Random(11)
    reach = [dice.uniform(0.72, 1) for _ in range(SPIKES)]
    frames = []
    for number, layers in enumerate(FIREBALL):
        canvas = Canvas(EXPLOSION_SIZE, EXPLOSION_SIZE)
        for radius, color in layers:
            canvas.polygon(_star(radius, reach, turn=number * 0.3), color)
        frames.append(canvas.sprite())
    frames.append(_embers(reach))
    return tuple(frames)


def _embers(reach):
    """What is left at the end: sparks flying out, and a little smoke."""
    canvas = Canvas(EXPLOSION_SIZE, EXPLOSION_SIZE)
    for spike, length in enumerate(reach):
        angle = 1.2 + spike * math.tau / SPIKES
        x, y = _point(angle, 21 * length)
        canvas.rect(int(x) - 1, int(y) - 1, 2, 2, ORANGE)
        canvas.dot(int(x), int(y), YELLOW)
        x, y = _point(angle + 0.4, 12 * length)
        canvas.ellipse(x, y, 2.5, 2.5, SLATE if spike % 2 else STEEL)
    return canvas.sprite()


def _star(radius, reach, turn):
    """The corners of a star whose points reach out by different amounts."""
    corners = []
    for spike, length in enumerate(reach):
        angle = turn + spike * math.tau / SPIKES
        corners.append(_point(angle, radius * length))
        corners.append(_point(angle + math.pi / SPIKES, radius * 0.55))
    return corners


def _point(angle, distance):
    """A point at a distance from the middle of an explosion frame."""
    middle = EXPLOSION_SIZE / 2
    return middle + distance * math.cos(angle), middle + distance * math.sin(angle)
