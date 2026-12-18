"""Writes a contact sheet: one PNG showing all the art, enlarged.

    python3 -m space_shooter.sprites --preview FILE
"""

import argparse

from space_shooter import sprites
from space_shooter.graphics import encode_png
from space_shooter.sprites.canvas import Sprite
from space_shooter.sprites.palette import SLATE

SPRITE_SCALE = 4
STARFIELD_SCALE = 2
GAP = 24  # pixels of the sheet between one image and the next


def contact_sheet():
    """Lay all the art out on one image, and return it.

    The sprites are shown over stars, as they are in the game, with the whole
    starfield on its own underneath.
    """
    rows = [
        [sprites.SHIP, *sprites.ENEMIES, sprites.SHOT, sprites.LIFE],
        list(sprites.EXPLOSION),
    ]
    rows = [[image.scaled(SPRITE_SCALE) for image in row] for row in rows]
    starfield = sprites.starfield().scaled(STARFIELD_SCALE)

    width = starfield.width + 2 * GAP
    top = GAP + sum(max(image.height for image in row) + GAP for row in rows)
    backdrop = sprites.starfield(width // SPRITE_SCALE + 1, top // SPRITE_SCALE + 1)
    sheet = _Sheet(width, top + starfield.height + GAP)
    sheet.paste(backdrop.scaled(SPRITE_SCALE), 0, 0)
    sheet.paste(Sprite(width, 4, bytes(SLATE) * width * 4), 0, top - GAP // 2 - 2)

    y = GAP
    for row in rows:
        x = GAP
        tallest = max(image.height for image in row)
        for image in row:
            sheet.paste(image, x, y + (tallest - image.height) // 2)
            x += image.width + GAP
        y += tallest + GAP
    sheet.paste(starfield, GAP, top)
    return Sprite(sheet.width, sheet.height, bytes(sheet.pixels))


class _Sheet:
    """A solid image that other images can be pasted onto."""

    def __init__(self, width, height):
        self.width, self.height = width, height
        self.pixels = bytearray(bytes(SLATE) * width * height)

    def paste(self, image, left, top):
        """Paste an image, letting the sheet show through its clear parts.

        The part of the image that is off the sheet is left out.
        """
        width = min(image.width, self.width - left)
        for y in range(min(image.height, self.height - top)):
            source = image.pixels[y * image.width * 4 :][: width * 4]
            start = ((top + y) * self.width + left) * 4
            if min(source[3::4]) == 255:
                self.pixels[start : start + len(source)] = source
                continue
            for x in range(0, len(source), 4):
                alpha = source[x + 3]
                for part in range(3):
                    old = self.pixels[start + x + part]
                    new = source[x + part]
                    self.pixels[start + x + part] = (
                        new * alpha + old * (255 - alpha) + 127
                    ) // 255


def main():
    parser = argparse.ArgumentParser(
        prog="python3 -m space_shooter.sprites",
        description="Write a PNG contact sheet showing all the art, enlarged.",
    )
    parser.add_argument("--preview", metavar="FILE", required=True)
    args = parser.parse_args()
    try:
        # Opened first, so a bad path fails before any drawing is done.
        with open(args.preview, "wb") as file:
            file.write(encode_png(*contact_sheet()))
    except OSError as error:
        parser.error(f"can't write {args.preview}: {error.strerror}")
    print(f"Wrote {args.preview}")


if __name__ == "__main__":
    main()
