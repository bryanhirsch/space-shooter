"""The game's pixel art. All of it is drawn by code, in one shared palette.

    from space_shooter import sprites

    ship = graphics.add_image(*sprites.SHIP.scaled(3))
    stars = graphics.add_background(*sprites.starfield())

Sprites have transparent backgrounds, and one pixel of art is half a game unit
(PIXELS_PER_UNIT), so the ship and the enemies are the sizes the game rules
give them. The shot's glow reaches a little past the shot itself.

To see all the art enlarged on one PNG contact sheet:

    python3 -m space_shooter.sprites --preview FILE
"""

from space_shooter.sprites import effects, enemies, ship
from space_shooter.sprites.canvas import Sprite
from space_shooter.sprites.starfield import starfield

__all__ = [
    "ENEMIES", "EXPLOSION", "LIFE", "PIXELS_PER_UNIT", "SHIP", "SHOT", "Sprite",
    "starfield",
]

PIXELS_PER_UNIT = 2

SHIP = ship.ship()
LIFE = ship.life()  # a small ship, to show a life that is left
ENEMIES = (enemies.saucer(), enemies.bug(), enemies.raider())
SHOT = effects.shot()
EXPLOSION = effects.explosion()  # the frames, in the order to show them
