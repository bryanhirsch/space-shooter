"""Draws images in the terminal with the Kitty graphics protocol.

    graphics = Graphics(terminal.write)
    ship = graphics.add_image(width, height, rgba_pixels)
    graphics.place("ship", ship, x, y)
    graphics.show()

Each image is sent to the terminal once. After that, moving it only sends its
new position. Positions are in pixels from the window's top left corner.

To measure drawing speed, run this in Ghostty. It takes 5 seconds:

    python3 -m space_shooter.graphics --self-test --report FILE
"""

import argparse
import base64
import fcntl
import itertools
import json
import math
import random
import re
import select
import struct
import sys
import termios
import time
import zlib
from typing import NamedTuple

from space_shooter.terminal import Terminal

# The terminal shows everything between these two at once, as one frame.
FRAME_START = b"\x1b[?2026h"
FRAME_END = b"\x1b[?2026l"

BACKGROUND_Z = -1_000_000
CHUNK_SIZE = 4096  # the most image data the protocol allows in one command


class WindowSize(NamedTuple):
    columns: int
    rows: int
    cell_width: int
    cell_height: int

    @property
    def width(self):
        return self.columns * self.cell_width

    @property
    def height(self):
        return self.rows * self.cell_height


def window_size():
    """Read the window's size from the terminal.

    Ghostty counts leftover space at the window's edge in its pixel size, so
    cell_height can be a pixel or so too big. An image moving down then pauses
    for one pixel as it enters each row.
    """
    reply = fcntl.ioctl(sys.stdout.fileno(), termios.TIOCGWINSZ, bytes(8))
    rows, columns, width, height = struct.unpack("HHHH", reply)
    rows, columns = rows or 24, columns or 80
    return WindowSize(columns, rows, width // columns or 8, height // rows or 16)


def encode_png(width, height, pixels):
    """Encode pixels, 4 bytes each (red, green, blue, alpha), as a PNG file."""
    if len(pixels) != width * height * 4:
        raise ValueError(f"expected {width}x{height} pixels of 4 bytes each")
    stride = width * 4
    rows = b"".join(
        b"\0" + pixels[start : start + stride]
        for start in range(0, len(pixels), stride)
    )
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)  # 8-bit RGBA
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", header)
        + _png_chunk(b"IDAT", zlib.compress(rows))
        + _png_chunk(b"IEND", b"")
    )


def _png_chunk(kind, data):
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))


class Image(NamedTuple):
    """An image the terminal has, or will have after the next show()."""

    id: int
    width: int
    height: int


class _Placement(NamedTuple):
    image_id: int
    number: int
    command: bytes


class Graphics:
    """Keeps track of what should be on screen, and draws what changed.

    Nothing reaches the terminal until show(), which draws one frame.
    """

    def __init__(self, write, get_size=window_size):
        self.size = get_size()  # updated by show()
        self._write = write
        self._get_size = get_size
        self._image_ids = itertools.count(1)
        self._placement_numbers = itertools.count(1)
        self._unsent = []  # commands that send new images
        self._wanted = {}  # name: (image, x, y, z)
        self._background = None  # (image, scroll)
        self._shown = {}  # name: the _Placement on screen; None is the background

    def add_image(self, width, height, pixels):
        """Add an image from RGBA pixels, to use with place()."""
        image = Image(next(self._image_ids), width, height)
        self._unsent.append(_send_command(image.id, encode_png(width, height, pixels)))
        return image

    def add_background(self, width, height, pixels):
        """Add an image to use with set_background()."""
        # Two copies, one above the other, so any scroll position is one
        # unbroken piece of the image.
        return self.add_image(width, height * 2, pixels * 2)._replace(height=height)

    def place(self, name, image, x, y, z=0):
        """Show an image, or move the one that already has this name.

        Higher z is in front. Negative z is behind text.
        """
        self._wanted[name] = image, round(x), round(y), z

    def remove(self, name):
        self._wanted.pop(name, None)

    def set_background(self, image, scroll=0):
        """Stretch a background over the window, behind everything else.

        It is moved down by scroll, in pixels of the image, and wraps around.
        """
        self._background = image, round(scroll)

    def remove_all(self):
        """Clear the screen. Images stay in the terminal, ready to place again."""
        self._wanted.clear()
        self._background = None

    def show(self):
        """Draw every change since the last frame, and return the bytes written."""
        size = self._get_size()
        resized = size != self.size
        self.size = size

        commands, self._unsent = self._unsent, []
        shown = {}
        for name, image, position in self._visible():
            old = self._shown.get(name)
            if old and old.image_id == image.id:
                number = old.number
            else:
                number = next(self._placement_numbers)
            command = _place_command(image, number, **position)
            shown[name] = _Placement(image.id, number, command)
            if resized or shown[name] != old:
                commands.append(command)
        for name, old in self._shown.items():
            if name not in shown or shown[name].number != old.number:
                commands.append(_graphics(f"a=d,d=i,i={old.image_id},p={old.number}"))
        self._shown = shown

        if not commands:
            return 0
        frame = FRAME_START + b"".join(commands) + FRAME_END
        self._write(frame)
        return len(frame)

    def _visible(self):
        """Yield the name, image and position of everything inside the window."""
        size = self.size
        if self._background:
            image, scroll = self._background
            yield None, image, {
                "row": 0, "column": 0, "z": BACKGROUND_Z,
                "crop": (0, -scroll % image.height, image.width, image.height),
                "extra": f",c={size.columns},r={size.rows}",
            }
        for name, (image, x, y, z) in self._wanted.items():
            # Only the part inside the window can be drawn.
            left, right = max(x, 0), min(x + image.width, size.width)
            top, bottom = max(y, 0), min(y + image.height, size.height)
            if left >= right or top >= bottom:
                continue
            column, offset_x = divmod(left, size.cell_width)
            row, offset_y = divmod(top, size.cell_height)
            yield name, image, {
                "row": row, "column": column, "z": z,
                "crop": (left - x, top - y, right - left, bottom - top),
                "extra": f",X={offset_x},Y={offset_y}",
            }


def _graphics(keys, data=b""):
    # q=2: the terminal must not reply, because replies arrive as key presses.
    return b"\x1b_G%b,q=2;%b\x1b\\" % (keys.encode(), data)


def _send_command(image_id, png):
    data = base64.b64encode(png)
    chunks = [data[i : i + CHUNK_SIZE] for i in range(0, len(data), CHUNK_SIZE)]
    commands = []
    for number, chunk in enumerate(chunks, start=1):
        more = int(number < len(chunks))
        start = f"a=t,f=100,i={image_id}," if number == 1 else ""
        commands.append(_graphics(f"{start}m={more}", chunk))
    return b"".join(commands)


def _place_command(image, number, row, column, z, crop, extra):
    x, y, width, height = crop
    # Placing the same image and number again moves it. C=1 leaves the cursor
    # alone, so an image at the bottom can't scroll the screen.
    return b"\x1b[%d;%dH" % (row + 1, column + 1) + _graphics(
        f"a=p,i={image.id},p={number},x={x},y={y},w={width},h={height},z={z},C=1{extra}"
    )


# --- Self-test ---

SELF_TEST_SECONDS = 5
FRAMES_PER_SECOND = 60

# Ask whether the terminal would accept a 1x1 image, without showing it.
ASK_SUPPORT = b"\x1b_Gi=999,s=1,v=1,a=q,t=d,f=24;AAAA\x1b\\"
SUPPORT_REPLY = re.compile(rb"\x1b_Gi=999;([^\x1b]*)\x1b\\")


def supported(replies):
    """Whether the terminal accepts images, or None if it didn't answer."""
    reply = SUPPORT_REPLY.search(replies)
    return reply and reply[1] == b"OK"


class TestScene:
    """1 ship, 12 enemies, 10 shots and a starfield, all moving."""

    def __init__(self, graphics):
        self.graphics = graphics
        self.ship = _add_shape(graphics, 96, 96, (90, 200, 255), _in_triangle)
        self.enemy = _add_shape(graphics, 72, 72, (120, 230, 90), _in_circle)
        self.shot = _add_shape(graphics, 12, 36, (255, 220, 80), _in_circle)
        # Half the window's resolution, which is a quarter of the image data.
        width, height = graphics.size.width // 2, graphics.size.height // 2
        self.starfield = graphics.add_background(
            width, height, _starfield(width, height)
        )

    def move(self, seconds):
        place = self.graphics.place
        self.graphics.set_background(self.starfield, seconds * 60)
        place("ship", self.ship, *self._within(self.ship, _swing(seconds), 1), z=2)
        for n in range(12):
            across, down = _swing(seconds * 0.8 + n), _swing(seconds * 0.6 + n * 2)
            place(("enemy", n), self.enemy, *self._within(self.enemy, across, down))
        for n in range(10):
            up = (seconds * 0.7 + n / 10) % 1
            position = self._within(self.shot, (n + 0.5) / 10, 1 - up)
            place(("shot", n), self.shot, *position, z=1)

    def _within(self, image, across, down):
        """Turn fractions of the window into a position that keeps it inside."""
        size = self.graphics.size
        return (size.width - image.width) * across, (size.height - image.height) * down


def _swing(angle):
    return 0.5 + 0.5 * math.sin(angle)


def _in_circle(x, y):
    return x * x + y * y <= 1


def _in_triangle(x, y):
    return abs(x) <= (y + 1) / 2


def _add_shape(graphics, width, height, color, contains):
    """Add a one-color shape. contains takes x and y from -1 to 1."""
    inside, outside = bytes([*color, 255]), bytes(4)
    pixels = b"".join(
        inside
        if contains((x + 0.5) / width * 2 - 1, (y + 0.5) / height * 2 - 1)
        else outside
        for y in range(height)
        for x in range(width)
    )
    return graphics.add_image(width, height, pixels)


def _starfield(width, height):
    pixels = bytearray(bytes([8, 8, 28, 255]) * (width * height))
    for _ in range(width * height // 1500):
        start = random.randrange(width * height) * 4
        pixels[start : start + 3] = bytes([random.randint(90, 255)] * 3)
    return bytes(pixels)


def run_self_test():
    """Move test images, and return the measurements for the report."""
    replies = b""
    frame_times, frame_sizes = [], []
    with Terminal() as terminal:
        terminal.write(ASK_SUPPORT)
        graphics = Graphics(terminal.write)
        scene = TestScene(graphics)
        graphics.show()  # sends the images, so it isn't measured as a frame

        start = time.perf_counter()
        while (began := time.perf_counter()) < start + SELF_TEST_SECONDS:
            scene.move(began - start)
            frame_sizes.append(graphics.show())
            frame_times.append(time.perf_counter() - began)
            # Collect input until the next frame is due.
            next_frame = began + 1 / FRAMES_PER_SECOND
            while (wait := next_frame - time.perf_counter()) > 0:
                if select.select([sys.stdin], [], [], wait)[0]:
                    replies += terminal.read()
        seconds = time.perf_counter() - start
    return {
        "graphics_supported": supported(replies),
        "average_frame_ms": round(sum(frame_times) / len(frame_times) * 1000, 3),
        "slowest_frame_ms": round(max(frame_times) * 1000, 3),
        "bytes_per_frame": round(sum(frame_sizes) / len(frame_sizes)),
        "frames": len(frame_times),
        "seconds": round(seconds, 2),
        # Includes waiting, so it shows if the system wakes the game up late.
        "frames_per_second": round(len(frame_times) / seconds, 1),
    }


def main():
    parser = argparse.ArgumentParser(
        prog="python3 -m space_shooter.graphics",
        description="Move test images for 5 seconds and measure the drawing speed.",
    )
    parser.add_argument("--self-test", action="store_true", required=True)
    parser.add_argument("--report", metavar="FILE", required=True)
    args = parser.parse_args()
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        parser.error("the self-test must run in a terminal")
    # Opened first, so a bad path fails before the screen changes.
    with open(args.report, "w", encoding="utf-8") as report:
        json.dump(run_self_test(), report, indent=2)
        report.write("\n")
    print(f"Wrote {args.report}")


if __name__ == "__main__":
    main()
