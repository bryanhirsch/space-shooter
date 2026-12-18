"""Draws the game: the art as images, and the score and messages as text.

    display = Display(terminal.write)
    display.draw(game, started, events, seconds)    # once a frame

The field from the game rules is made as big as the window allows, below a top
row that shows the score and the lives. Any part of the window left over, beside
the field or above and below it, is dimmed by a curtain, so the player can see
where the field ends. Every image is behind the text, so the words can always
be read.
"""

import itertools
from dataclasses import dataclass
from typing import NamedTuple

from space_shooter import sprites
from space_shooter.game import FIELD_HEIGHT, FIELD_WIDTH, START_LIVES, State
from space_shooter.graphics import FRAME_END, FRAME_START, Graphics, window_size
from space_shooter.sprites.palette import (
    CYAN, RED, SLATE, SPACE, WHITE, YELLOW, see_through,
)

# The smallest window the game can be played in.
MIN_SCALE = 1.5  # window pixels for each game unit
MIN_COLUMNS, MIN_ROWS = 40, 12

HUD_ROWS = 1
LIFE_GAP = 4  # window pixels between two life icons

STAR_SPEED = 30  # pixels of the starfield image per second
EXPLOSION_FRAME_SECONDS = 0.07

# Dragging a window's edge changes its size many times a second. The art is
# only redrawn at the new size once the size has stayed the same this long.
SETTLE_SECONDS = 0.25

# Stacking order. All of it is negative, which puts it behind the text.
CURTAIN_Z, ENEMY_Z, SHOT_Z, SHIP_Z, EXPLOSION_Z, HUD_Z = -6, -5, -4, -3, -2, -1

CURTAIN_COLOR = see_through(SPACE, 170)
CURTAIN_EDGE_COLOR = SLATE
CURTAIN_EDGE = 2  # window pixels
MIN_CURTAIN = 8  # window pixels; a gap smaller than this is left as it is

# Where the enemies on the start screen go, in game units.
SHOWCASE_Y = 30
SHOWCASE_GAP = 60

ERASE_ROW = b"\x1b[%d;1H\x1b[2K"
PLAIN = b"\x1b[m"

CONTROLS = (
    ("\u2190 \u2192", "move your ship"),
    ("SPACE", "fire"),
    ("P", "pause"),
    ("Q", "quit"),
)
START_TEXT = (
    (YELLOW, "S P A C E   S H O O T E R"),
    (None, ""),
    *((WHITE, f"{key:<8}{action:<14}") for key, action in CONTROLS),
    (None, ""),
    (CYAN, "Press ENTER to start"),
)
PAUSED_TEXT = (
    (YELLOW, "PAUSED"),
    (None, ""),
    (CYAN, "Press P to keep playing"),
)
TOO_SMALL_TEXT = (
    (None, "This window is too small for Space Shooter."),
    (None, "Make it bigger to play, or press Q to quit."),
)


def game_over_text(score):
    return (
        (RED, "GAME OVER"),
        (None, ""),
        (WHITE, f"Final score: {score}"),
        (None, ""),
        (CYAN, "Press ENTER to play again"),
        (CYAN, "Press Q to quit"),
    )


class Layout(NamedTuple):
    """Where the field is in the window."""

    scale: float  # window pixels for each game unit
    left: float  # the field's top left corner, in window pixels
    top: float


def layout_for(size):
    """Fit the field into a window, or return None if the window is too small."""
    hud = HUD_ROWS * size.cell_height
    scale = min(size.width / FIELD_WIDTH, (size.height - hud) / FIELD_HEIGHT)
    if scale < MIN_SCALE or size.columns < MIN_COLUMNS or size.rows < MIN_ROWS:
        return None
    left = (size.width - FIELD_WIDTH * scale) / 2
    top = hud + (size.height - hud - FIELD_HEIGHT * scale) / 2
    return Layout(scale, left, top)


def resized(sprite, factor):
    """The same image, factor times as wide and as tall, to the nearest pixel."""
    width = max(1, round(sprite.width * factor))
    height = max(1, round(sprite.height * factor))
    stride = sprite.width * 4
    columns = [x * sprite.width // width * 4 for x in range(width)]
    rows = {}  # the rows already made, by the row of the sprite they come from
    pixels = []
    for y in range(height):
        source = y * sprite.height // height
        if source not in rows:
            row = sprite.pixels[source * stride : (source + 1) * stride]
            rows[source] = b"".join(row[start : start + 4] for start in columns)
        pixels.append(rows[source])
    return sprites.Sprite(width, height, b"".join(pixels))


def curtain(width, height):
    """A dark sheet that the stars show through dimly, with a line around it."""
    edge = bytes(CURTAIN_EDGE_COLOR) * CURTAIN_EDGE
    middle = bytes(CURTAIN_COLOR) * (width - 2 * CURTAIN_EDGE)
    top = bytes(CURTAIN_EDGE_COLOR) * width * CURTAIN_EDGE
    pixels = top + (edge + middle + edge) * (height - 2 * CURTAIN_EDGE) + top
    return sprites.Sprite(width, height, pixels)


class _Line(NamedTuple):
    row: int  # rows and columns count from 1
    column: int
    color: tuple | None  # None is the terminal's own text color
    text: str


class _Images(NamedTuple):
    """The art, at the size that fits the window."""

    made_for: tuple  # the window size these were made for
    curtain: object  # None if the field fills the window
    ship: object
    shot: object
    life: object
    enemies: list
    explosion: list


@dataclass
class _Explosion:
    number: int
    x: float
    y: float
    age: float = 0.0  # seconds


class _Numbers:
    """Gives each thing a number that it keeps for as long as it is in the game."""

    def __init__(self):
        self._unused = itertools.count(1)
        self._numbers = {}

    def of(self, things):
        """Return (thing, number) for each of the things."""
        old = self._numbers
        self._numbers = {
            thing: old.get(thing) or next(self._unused) for thing in things
        }
        return self._numbers.items()


class Display:
    """Draws each frame of the game, and of the screens around it.

    write sends bytes to the terminal, as Terminal.write does.
    """

    def __init__(self, write, get_size=window_size):
        self.too_small = False  # updated by draw()
        self._write = write
        self._get_size = get_size
        self._size = get_size()
        self._graphics = Graphics(write, lambda: self._size)
        self._stars = self._graphics.add_background(*sprites.starfield())
        self._scroll = 0.0
        self._layout = None
        self._images = None
        self._settling = 0.0  # seconds until the window's size counts as settled
        self._text = None  # the lines on screen; None means every row needs erasing
        self._enemies = _Numbers()
        self._shots = _Numbers()
        self._explosion_numbers = itertools.count(1)
        self._explosions = []

    def draw(self, game, started, events=(), seconds=0.0):
        """Draw one frame.

        started is False while the start screen is showing. events are what
        game.update() returned for this frame, and seconds is how long the
        frame lasted, which moves the stars and the explosions on.
        """
        self._measure(seconds)
        self._graphics.remove_all()
        if self.too_small:
            lines = self._centered(TOO_SMALL_TEXT)
        else:
            if not started or game.state is State.PLAYING:
                self._scroll += STAR_SPEED * seconds
                self._scroll %= self._stars.height
            self._graphics.set_background(self._stars, self._scroll)
            self._draw_curtains()
            if started:
                lines = self._draw_game(game, events, seconds)
            else:
                lines = self._draw_start_screen(game)
        self._show_text(lines)
        self._graphics.show()

    def _measure(self, seconds):
        """Fit the game to the window, which may have changed size."""
        size = self._get_size()
        if size != self._size:
            self._size = size
            self._settling = SETTLE_SECONDS
            self._text = None
        self._settling = max(self._settling - seconds, 0)
        self._layout = layout_for(size)
        self.too_small = self._layout is None
        if self.too_small:
            return
        if self._images is None or (
            self._images.made_for != size and not self._settling
        ):
            self._images = self._add_images(size, self._layout)

    def _add_images(self, size, layout):
        factor = layout.scale / sprites.PIXELS_PER_UNIT
        row_height = size.cell_height

        add_image = self._graphics.add_image

        def add(sprite, factor=factor):
            return add_image(*resized(sprite, factor))

        # The field touches two opposite edges of the space below the top row.
        # A curtain covers the gap at one of the other two, and is shown twice.
        beside, above = round(layout.left), round(layout.top) - HUD_ROWS * row_height
        hanging = None
        if beside >= MIN_CURTAIN:
            hanging = add_image(*curtain(beside, size.height - HUD_ROWS * row_height))
        elif above >= MIN_CURTAIN:
            hanging = add_image(*curtain(size.width, above))

        return _Images(
            made_for=size,
            curtain=hanging,
            ship=add(sprites.SHIP),
            shot=add(sprites.SHOT),
            # A life icon is never taller than the row it is shown in.
            life=add(sprites.LIFE, min(factor, (row_height - 2) / sprites.LIFE.height)),
            enemies=[add(enemy) for enemy in sprites.ENEMIES],
            explosion=[add(frame) for frame in sprites.EXPLOSION],
        )

    def _draw_curtains(self):
        hanging = self._images.curtain
        if not hanging:
            return
        scale, left, top = self._layout
        place = self._graphics.place
        if hanging.width < self._size.width:
            hud = HUD_ROWS * self._size.cell_height
            place("left curtain", hanging, left - hanging.width, hud, CURTAIN_Z)
            place("right curtain", hanging, left + FIELD_WIDTH * scale, hud, CURTAIN_Z)
        else:
            place("top curtain", hanging, 0, top - hanging.height, CURTAIN_Z)
            place("bottom curtain", hanging, 0, top + FIELD_HEIGHT * scale, CURTAIN_Z)

    def _draw_start_screen(self, game):
        images = self._images
        self._place("ship", images.ship, game.ship.x, game.ship.y, SHIP_Z)
        left = FIELD_WIDTH / 2 - SHOWCASE_GAP * (len(images.enemies) - 1) / 2
        for number, image in enumerate(images.enemies):
            x = left + number * SHOWCASE_GAP
            self._place(("showcase", number), image, x, SHOWCASE_Y, ENEMY_Z)
        return self._centered(START_TEXT)

    def _draw_game(self, game, events, seconds):
        images = self._images
        for enemy, number in self._enemies.of(game.enemies):
            image = images.enemies[number % len(images.enemies)]
            self._place(("enemy", number), image, enemy.x, enemy.y, ENEMY_Z)
        for shot, number in self._shots.of(game.shots):
            self._place(("shot", number), images.shot, shot.x, shot.y, SHOT_Z)
        self._place("ship", images.ship, game.ship.x, game.ship.y, SHIP_Z)
        self._draw_explosions(game, events, seconds)

        lines = self._draw_score_and_lives(game)
        if game.state is State.PAUSED:
            lines += self._centered(PAUSED_TEXT)
        elif game.state is State.OVER:
            lines += self._centered(game_over_text(game.score))
        return lines

    def _draw_explosions(self, game, events, seconds):
        frames = self._images.explosion
        # Explosions stop while the game is paused, but they finish after the
        # game is over, so the last one doesn't stay on the screen.
        if game.state is not State.PAUSED:
            for explosion in self._explosions:
                explosion.age += seconds
        # Every event is an enemy being removed, so each one gets an explosion.
        for event in events:
            number = next(self._explosion_numbers)
            self._explosions.append(_Explosion(number, event.x, event.y))
        self._explosions = [
            explosion
            for explosion in self._explosions
            if explosion.age < len(frames) * EXPLOSION_FRAME_SECONDS
        ]
        for explosion in self._explosions:
            frame = frames[int(explosion.age / EXPLOSION_FRAME_SECONDS)]
            name = "explosion", explosion.number
            self._place(name, frame, explosion.x, explosion.y, EXPLOSION_Z)

    def _draw_score_and_lives(self, game):
        size, life = self._size, self._images.life
        # Room is kept for every life, so the words don't move as lives go.
        step = life.width + LIFE_GAP
        left = size.width - size.cell_width - START_LIVES * step
        top = (HUD_ROWS * size.cell_height - life.height) / 2
        for number in range(game.lives):
            x = left + number * step
            self._graphics.place(("life", number), life, x, top, HUD_Z)
        lives = f"LIVES {game.lives}"
        return [
            _Line(1, 2, WHITE, f"SCORE {game.score}"),
            _Line(1, left // size.cell_width - len(lives), WHITE, lives),
        ]

    def _place(self, name, image, x, y, z):
        """Show an image with its middle at a position given in game units."""
        scale, left, top = self._layout
        self._graphics.place(
            name,
            image,
            left + x * scale - image.width / 2,
            top + y * scale - image.height / 2,
            z,
        )

    def _centered(self, block):
        """Turn (color, text) pairs into lines in the middle of the window."""
        columns, rows = self._size.columns, self._size.rows
        # In a window with too few rows, the first lines are the ones to show.
        top = max((rows - len(block)) // 2, 0) + 1
        return [
            _Line(top + number, (columns - len(text)) // 2 + 1, color, text)
            for number, (color, text) in enumerate(block)
            if text
        ]

    def _show_text(self, lines):
        """Write the lines, if they differ from the ones already on screen."""
        if lines == self._text:
            return
        columns, rows = self._size.columns, self._size.rows
        if self._text is None:
            # Rows are erased one by one, because erasing the whole screen at
            # once would take the images off it too.
            used = range(1, rows + 1)
        else:
            used = sorted({line.row for line in self._text})
        parts = [ERASE_ROW % row for row in used]
        for row, column, color, text in lines:
            # Text that doesn't fit is cut short, so it can't wrap or scroll.
            column = max(column, 1)
            text = text[: columns - column + 1]
            if 1 <= row <= rows and text:
                parts.append(b"\x1b[%d;%dH" % (row, column))
                parts.append(_style(color) + text.encode() + PLAIN)
        self._write(FRAME_START + b"".join(parts) + FRAME_END)
        self._text = lines


def _style(color):
    """The code that starts bold text in a color."""
    if color is None:
        return b"\x1b[1m"
    return b"\x1b[1;38;2;%d;%d;%dm" % color[:3]
