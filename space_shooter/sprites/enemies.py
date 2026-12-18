"""The enemies: a saucer, a bug and a raider. Each is 40 by 32."""

from space_shooter.sprites.canvas import Canvas
from space_shooter.sprites.palette import (
    BLUE, CREAM, CYAN, FOREST, GREEN, INK, LILAC, LIME, MAGENTA, MAROON, ORANGE,
    OUTLINE, PINK, PURPLE, RED, SLATE, STEEL, WHITE, YELLOW,
)

# Only the left half of each enemy is drawn. mirror() makes the right half.


def saucer():
    """A pink flying saucer with a glass dome and a row of lights."""
    canvas = Canvas(40, 32)
    canvas.rect(19, 3, 1, 3, STEEL)  # aerial
    canvas.rect(19, 1, 1, 2, YELLOW)
    canvas.ellipse(20, 14, 9, 9, CYAN)  # dome
    canvas.ellipse(20, 26, 8, 4, PURPLE)  # underside
    canvas.ellipse(20, 19.5, 19, 6.5, PINK)  # disc
    canvas.rect(1, 20, 19, 2, MAGENTA)
    for x in (4, 10, 16):
        canvas.rect(x, 20, 2, 2, YELLOW)  # lights
    canvas.rect(14, 8, 2, 3, WHITE)  # shine on the glass
    canvas.mirror()

    canvas.shade(PINK, WHITE, MAGENTA)
    canvas.shade(CYAN, WHITE, BLUE)
    canvas.shade(PURPLE, PURPLE, INK)
    canvas.outline(OUTLINE)
    return canvas.sprite()


def bug():
    """A green space bug with feelers, claws and a frown."""
    canvas = Canvas(40, 32)
    canvas.polygon([(13, 9), (15, 8), (10, 2), (8, 3)], FOREST)  # feeler
    canvas.rect(7, 1, 3, 3, YELLOW)
    claw = [(10, 14), (3, 9), (1, 11), (1, 17), (4, 19), (4, 14), (9, 19)]
    canvas.polygon(claw, FOREST)
    leg = [(11, 21), (5, 26), (5, 30), (8, 30), (8, 27), (13, 24)]
    canvas.polygon(leg, FOREST)
    canvas.polygon([(15, 24), (13, 30), (16, 30), (18, 25)], FOREST)
    canvas.ellipse(20, 16.5, 12, 10, GREEN)  # body
    canvas.ellipse(15.5, 14.5, 4, 4.5, WHITE)  # eye
    canvas.rect(16, 14, 3, 4, INK)
    canvas.polygon([(10, 8), (20, 12), (20, 14), (10, 10)], FOREST)  # frown
    canvas.rect(16, 22, 4, 2, INK)  # mouth
    canvas.rect(17, 22, 1, 1, WHITE)
    canvas.mirror()

    canvas.shade(GREEN, LIME, FOREST)
    canvas.outline(OUTLINE)
    return canvas.sprite()


def raider():
    """An orange enemy fighter pointing down, with a yellow visor."""
    canvas = Canvas(40, 32)
    canvas.rect(16, 1, 3, 3, PURPLE)  # engine glow
    canvas.rect(17, 1, 2, 1, LILAC)
    canvas.polygon(
        [(20, 8), (12, 5), (3, 9), (1, 25), (4, 27), (9, 17), (20, 21)], RED
    )  # wing
    canvas.polygon([(13, 8), (6, 11), (5, 17), (12, 13)], MAROON)  # wing stripe
    canvas.rect(1, 22, 2, 5, SLATE)  # wing gun
    canvas.polygon([(20, 3), (15, 3), (13, 11), (17, 26), (20, 31)], ORANGE)  # body
    canvas.polygon([(20, 13), (16, 13), (18, 22), (20, 24)], YELLOW)  # visor
    canvas.mirror()

    canvas.shade(RED, RED, MAROON)
    canvas.shade(ORANGE, YELLOW, RED)
    canvas.shade(YELLOW, CREAM, ORANGE)
    canvas.outline(OUTLINE)
    return canvas.sprite()
