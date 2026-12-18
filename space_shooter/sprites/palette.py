"""The one set of colors that all the art is drawn with.

A color is (red, green, blue, alpha), each from 0 to 255.
"""

CLEAR = (0, 0, 0, 0)  # transparent


def _solid(red, green, blue):
    return red, green, blue, 255


# The starfield: empty space, then two nebulas from faint to strong.
SPACE = _solid(9, 9, 26)
DUSK = _solid(20, 16, 46)
INDIGO = _solid(34, 22, 66)
PLUM = _solid(54, 28, 86)
DEEP_SEA = _solid(12, 26, 50)
LAGOON = _solid(16, 44, 68)

# Metal and stars.
WHITE = _solid(255, 255, 255)
SILVER = _solid(204, 216, 236)
STEEL = _solid(132, 150, 186)
SLATE = _solid(78, 88, 128)
INK = _solid(30, 26, 58)

# Bright colors, most of them with a darker partner for shading.
CYAN = _solid(110, 232, 255)
BLUE = _solid(48, 140, 248)
NAVY = _solid(34, 72, 172)
RED = _solid(246, 70, 80)
MAROON = _solid(158, 34, 72)
ORANGE = _solid(255, 148, 42)
YELLOW = _solid(255, 224, 84)
CREAM = _solid(255, 246, 196)
LIME = _solid(184, 246, 96)
GREEN = _solid(88, 208, 84)
FOREST = _solid(32, 132, 84)
PINK = _solid(255, 124, 196)
MAGENTA = _solid(200, 58, 156)
LILAC = _solid(186, 150, 255)
PURPLE = _solid(132, 84, 228)

PALETTE = frozenset({
    SPACE, DUSK, INDIGO, PLUM, DEEP_SEA, LAGOON,
    WHITE, SILVER, STEEL, SLATE, INK,
    CYAN, BLUE, NAVY, RED, MAROON, ORANGE, YELLOW, CREAM,
    LIME, GREEN, FOREST, PINK, MAGENTA, LILAC, PURPLE,
})

# The line around the ship, the enemies and the life icon. It is far brighter
# than space and the nebulas, so their shapes are clear wherever they fly.
OUTLINE = WHITE


def see_through(color, alpha):
    """The same color, letting what is behind it show. Alpha 255 is solid."""
    return *color[:3], alpha
