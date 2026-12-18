"""The player's ship, and the small ship that stands for a life."""

from space_shooter.sprites.canvas import Canvas
from space_shooter.sprites.palette import (
    BLUE, CYAN, MAROON, NAVY, ORANGE, OUTLINE, RED, SILVER, SLATE, STEEL, WHITE,
    YELLOW,
)


def ship():
    """A silver and blue fighter pointing up, 48 by 32."""
    canvas = Canvas(48, 32)
    # Only the left half is drawn. mirror() makes the right half.
    canvas.polygon([(24, 13), (17, 15), (1, 23), (1, 27), (11, 27), (24, 25)], BLUE)
    canvas.rect(3, 13, 2, 11, SLATE)  # wing gun
    canvas.rect(3, 12, 2, 2, RED)
    canvas.polygon([(19, 19), (13, 27), (13, 30), (16, 30), (20, 27)], RED)  # fin
    canvas.polygon([(24, 1), (22, 3), (19, 12), (19, 25), (21, 28), (24, 28)], SILVER)
    canvas.polygon([(24, 1), (22, 3), (20.6, 7), (24, 7)], RED)  # nose
    canvas.rect(22, 18, 2, 8, STEEL)  # stripe down the body
    canvas.ellipse(24, 12.5, 3, 4.5, CYAN)  # cockpit
    canvas.polygon([(20, 28), (22, 31), (24, 31), (24, 28)], ORANGE)  # flame
    canvas.rect(23, 28, 1, 2, YELLOW)
    canvas.mirror()

    canvas.shade(BLUE, CYAN, NAVY)
    canvas.shade(SILVER, WHITE, STEEL)
    canvas.shade(RED, RED, MAROON)
    canvas.shade(CYAN, WHITE, BLUE)
    canvas.outline(OUTLINE)
    return canvas.sprite()


def life():
    """The same fighter drawn small, 24 by 16, to count the lives left."""
    canvas = Canvas(24, 16)
    canvas.polygon([(12, 6), (8, 7), (1, 11), (1, 13), (12, 13)], BLUE)
    canvas.polygon([(12, 1), (10, 4), (10, 14), (12, 14)], SILVER)
    canvas.rect(11, 1, 1, 3, RED)
    canvas.rect(11, 6, 1, 3, CYAN)
    canvas.rect(11, 14, 1, 1, ORANGE)
    canvas.mirror()

    canvas.shade(BLUE, CYAN, NAVY)
    canvas.shade(SILVER, SILVER, STEEL)
    canvas.outline(OUTLINE)
    return canvas.sprite()
