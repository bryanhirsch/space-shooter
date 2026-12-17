import base64
import json
import re
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from pty_helper import PtySession, assert_restored
from space_shooter.graphics import (
    ASK_SUPPORT,
    Graphics,
    WindowSize,
    encode_png,
    supported,
)

FRAME_START = b"\x1b[?2026h"
FRAME_END = b"\x1b[?2026l"
FRAME = re.compile(re.escape(FRAME_START) + rb"(.*?)" + re.escape(FRAME_END), re.DOTALL)

# The only two things a frame may contain: a cursor move or an image command.
COMMAND = re.compile(
    rb"\x1b\[(?P<row>\d+);(?P<column>\d+)H"
    rb"|\x1b_G(?P<keys>[^;\x1b]*)(?:;(?P<data>[^\x1b]*))?\x1b\\"
)

SIZE = WindowSize(columns=80, rows=24, cell_width=16, cell_height=32)
RED = bytes([255, 0, 0, 255])


def decode_png(png):
    """Return the width, height and RGBA pixels, checking every checksum."""
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    chunks, position = {}, 8
    while position < len(png):
        (length,) = struct.unpack_from(">I", png, position)
        body = png[position + 4 : position + 8 + length]
        (checksum,) = struct.unpack_from(">I", png, position + 8 + length)
        assert checksum == zlib.crc32(body)
        chunks[body[:4]] = body[4:]
        position += 12 + length
    assert list(chunks) == [b"IHDR", b"IDAT", b"IEND"]
    width, height, *kind = struct.unpack(">IIBBBBB", chunks[b"IHDR"])
    assert kind == [8, 6, 0, 0, 0]  # 8-bit RGBA, not interlaced
    rows = zlib.decompress(chunks[b"IDAT"])
    stride = 1 + width * 4
    assert len(rows) == stride * height
    assert not any(rows[::stride])  # no row filters
    return width, height, b"".join(
        rows[start + 1 : start + stride] for start in range(0, len(rows), stride)
    )


class FakeTerminal:
    """Follows the image commands it is sent, as the real terminal would."""

    def __init__(self, size=SIZE):
        self.size = size
        self.images = {}  # image id: (width, height, pixels)
        self.placements = {}  # (image id, placement id): keys, plus left and top
        self.frames = []  # the commands in each frame, as dicts of keys
        self._upload = None

    def write(self, data):
        """Take one frame, which must be wrapped in synchronized output."""
        match = FRAME.fullmatch(data)
        assert match, f"not exactly one wrapped frame: {data[:80]!r}"
        commands, cursor, position = [], None, 0
        while position < len(match[1]):
            command = COMMAND.match(match[1], position)
            assert command, f"unexpected output: {match[1][position:][:80]!r}"
            position = command.end()
            if command["row"]:
                cursor = int(command["row"]), int(command["column"])
                continue
            keys = dict(
                pair.split("=") for pair in command["keys"].decode().split(",")
            )
            assert keys["q"] == "2", "the terminal would reply into the game's input"
            commands.append(keys)
            if "a" not in keys or keys["a"] == "t":
                self._receive(keys, command["data"])
            elif keys["a"] == "p":
                self._place(keys, cursor)
            else:
                assert (keys["a"], keys["d"]) == ("d", "i"), keys
                del self.placements[keys["i"], keys["p"]]
        assert self._upload is None, "image upload not finished"
        self.frames.append(commands)

    def _receive(self, keys, data):
        assert len(data) <= 4096
        if self._upload is None:
            assert keys["f"] == "100"
            self._upload = keys["i"], b""
        image, received = self._upload
        self._upload = image, received + data
        if keys["m"] == "0":
            assert image not in self.images, "image sent twice"
            png = base64.b64decode(received + data, validate=True)
            self.images[image] = decode_png(png)
            self._upload = None

    def _place(self, keys, cursor):
        width, height, _ = self.images[keys["i"]]
        row, column = cursor
        offset_x, offset_y = int(keys.get("X", 0)), int(keys.get("Y", 0))
        assert keys["C"] == "1", "placing must not move the cursor or scroll"
        assert 1 <= row <= self.size.rows and 1 <= column <= self.size.columns
        assert offset_x < self.size.cell_width and offset_y < self.size.cell_height
        assert int(keys["x"]) + int(keys["w"]) <= width
        assert int(keys["y"]) + int(keys["h"]) <= height
        self.placements[keys["i"], keys["p"]] = {
            **{key: int(value) for key, value in keys.items() if key != "a"},
            "left": (column - 1) * self.size.cell_width + offset_x,
            "top": (row - 1) * self.size.cell_height + offset_y,
        }

    def only_placement(self):
        (placement,) = self.placements.values()
        return placement

    def sent_images(self):
        return [keys["i"] for frame in self.frames for keys in frame if "f" in keys]


class GraphicsTest(unittest.TestCase):
    def setUp(self):
        self.terminal = FakeTerminal()
        self.graphics = Graphics(self.terminal.write, lambda: self.terminal.size)

    def add_square(self, side=40):
        return self.graphics.add_image(side, side, RED * side * side)

    def assert_visible(self, left, top, x, y, w, h):
        """Check the only image's corner, and which part of it is showing."""
        placement = self.terminal.only_placement()
        expected = {"left": left, "top": top, "x": x, "y": y, "w": w, "h": h}
        self.assertEqual({key: placement[key] for key in expected}, expected)

    def test_image_is_sent_once_and_moved_without_resending(self):
        ship = self.add_square()
        for x in range(100):
            self.graphics.place("ship", ship, x, 500)
            self.graphics.show()
            self.assert_visible(x, 500, 0, 0, 40, 40)
        self.assertEqual(len(self.terminal.frames), 100)
        self.assertEqual(len(self.terminal.sent_images()), 1)
        for frame in self.terminal.frames[1:]:
            self.assertEqual([keys["a"] for keys in frame], ["p"])

    def test_large_image_arrives_whole(self):
        # Pixels that don't compress, so the image needs many chunks.
        pixels = b"".join(zlib.crc32(bytes([n % 256, n // 256])).to_bytes(4)
                          for n in range(100 * 60))
        self.graphics.add_image(100, 60, pixels)
        self.graphics.show()
        self.assertGreater(len(self.terminal.frames[0]), 2)
        self.assertEqual(list(self.terminal.images.values()), [(100, 60, pixels)])

    def test_fractional_positions_are_rounded(self):
        self.graphics.place("ship", self.add_square(), 10.6, 20.2)
        self.graphics.show()
        self.assert_visible(11, 20, 0, 0, 40, 40)

    def test_images_are_cropped_at_every_edge(self):
        ship = self.add_square()
        width, height = SIZE.width, SIZE.height
        for name, position, expected in (
            ("left", (-15, 50), (0, 50, 15, 0, 25, 40)),
            ("top", (50, -15), (50, 0, 0, 15, 40, 25)),
            ("right", (width - 10, 50), (width - 10, 50, 0, 0, 10, 40)),
            ("bottom", (50, height - 10), (50, height - 10, 0, 0, 40, 10)),
        ):
            with self.subTest(name):
                self.graphics.place("ship", ship, *position)
                self.graphics.show()
                self.assert_visible(*expected)

    def test_image_outside_the_window_is_hidden_until_it_returns(self):
        ship = self.add_square()
        for x, visible in ((0, 1), (-40, 0), (-41, 0), (-39, 1), (SIZE.width, 0)):
            self.graphics.place("ship", ship, x, 0)
            self.graphics.show()
            self.assertEqual(len(self.terminal.placements), visible, x)
        self.assertEqual(len(self.terminal.sent_images()), 1)

    def test_one_image_can_be_shown_in_many_places(self):
        enemy = self.add_square()
        for number in range(12):
            self.graphics.place(("enemy", number), enemy, number * 50, 0)
        self.graphics.show()
        lefts = sorted(p["left"] for p in self.terminal.placements.values())
        self.assertEqual(lefts, [number * 50 for number in range(12)])
        self.assertEqual(len(self.terminal.sent_images()), 1)

    def test_stacking_order(self):
        image = self.add_square()
        background = self.graphics.add_background(4, 4, RED * 16)
        self.graphics.place("front", image, 0, 0, z=5)
        self.graphics.place("back", image, 0, 0, z=-5)
        self.graphics.set_background(background)
        self.graphics.show()
        order = sorted(p["z"] for p in self.terminal.placements.values())
        self.assertEqual(order[1:], [-5, 5])
        self.assertLess(order[0], -5)

    def test_changing_a_picture_replaces_the_old_one(self):
        first, second = self.add_square(), self.add_square()
        for image in (first, second, first):
            self.graphics.place("enemy", image, 0, 0)
            self.graphics.show()
            self.assertEqual(self.terminal.only_placement()["i"], image.id)
        self.assertEqual(len(self.terminal.sent_images()), 2)

    def test_remove(self):
        image = self.add_square()
        self.graphics.place("ship", image, 0, 0)
        self.graphics.place("shot", image, 100, 0)
        self.graphics.show()
        self.graphics.remove("shot")
        self.graphics.remove("never placed")
        self.graphics.show()
        self.assertEqual(self.terminal.only_placement()["left"], 0)

    def test_remove_all_keeps_images_for_reuse(self):
        image = self.add_square()
        background = self.graphics.add_background(4, 4, RED * 16)
        for _ in range(2):
            self.graphics.place("ship", image, 0, 0)
            self.graphics.set_background(background)
            self.graphics.show()
            self.assertEqual(len(self.terminal.placements), 2)
            self.graphics.remove_all()
            self.graphics.show()
            self.assertEqual(self.terminal.placements, {})
        self.assertEqual(len(self.terminal.sent_images()), 2)

    def test_background_fills_the_window_and_scrolls_without_resending(self):
        rows = [bytes([row, 0, 0, 255]) * 20 for row in range(10)]
        background = self.graphics.add_background(20, 10, b"".join(rows))
        for scroll in (0, 1, 9, 10, 23.4):
            self.graphics.set_background(background, scroll)
            self.graphics.show()
            placement = self.terminal.only_placement()
            self.assertEqual((placement["left"], placement["top"]), (0, 0))
            self.assertEqual((placement["c"], placement["r"]), (80, 24))
            self.assertEqual((placement["w"], placement["h"]), (20, 10))
            # Scrolling moves the picture down, and it wraps around.
            (_, _, pixels), = self.terminal.images.values()
            visible = pixels[placement["y"] * 80 :][: 10 * 80]
            shift = round(scroll) % 10
            self.assertEqual(visible, b"".join(rows[10 - shift :] + rows[: 10 - shift]))
        self.assertEqual(len(self.terminal.sent_images()), 1)

    def test_nothing_is_written_when_nothing_changed(self):
        self.graphics.place("ship", self.add_square(), 0, 0)
        self.assertGreater(self.graphics.show(), 0)
        self.assertEqual(self.graphics.show(), 0)
        self.assertEqual(len(self.terminal.frames), 1)

    def test_resizing_the_window_draws_everything_again(self):
        self.graphics.place("ship", self.add_square(), 300, 200)
        self.graphics.set_background(self.graphics.add_background(4, 4, RED * 16))
        self.graphics.show()
        for size in (WindowSize(50, 20, 16, 32), WindowSize(60, 15, 22, 41)):
            self.terminal.size = size
            self.terminal.placements.clear()
            self.graphics.show()
            self.assertEqual(self.graphics.size, size)
            background, ship = sorted(
                self.terminal.placements.values(), key=lambda p: p["z"]
            )
            self.assertEqual((background["c"], background["r"]), size[:2])
            self.assertEqual((ship["left"], ship["top"]), (300, 200))
        self.assertEqual(len(self.terminal.sent_images()), 2)

    def test_wrong_amount_of_pixel_data_is_rejected(self):
        with self.assertRaises(ValueError):
            encode_png(2, 2, RED * 3)


class WindowSizeTest(unittest.TestCase):
    def print_size(self, setup=""):
        code = f"{setup}\nfrom space_shooter.graphics import window_size as s\nprint(s())"
        with PtySession(["-c", code]) as session:
            self.assertEqual(session.wait(), 0, session.output)
        return session.output

    def test_reads_cells_and_pixels(self):
        self.assertIn(
            b"WindowSize(columns=80, rows=24, cell_width=16, cell_height=32)",
            self.print_size(),
        )

    def test_terminal_that_does_not_report_its_size(self):
        no_size = (
            "import fcntl, termios\n"
            "fcntl.ioctl(1, termios.TIOCSWINSZ, bytes(8))"
        )
        self.assertIn(
            b"WindowSize(columns=80, rows=24, cell_width=8, cell_height=16)",
            self.print_size(no_size),
        )


class SelfTestTest(unittest.TestCase):
    def test_reply_to_the_support_question(self):
        self.assertIs(supported(b"\x1b_Gi=999;OK\x1b\\"), True)
        self.assertIs(supported(b"\x1b[32u\x1b_Gi=999;OK\x1b\\\x1b[32u"), True)
        self.assertIs(supported(b"\x1b_Gi=999;EINVAL: no\x1b\\"), False)
        self.assertIsNone(supported(b"\x1b[32u"))
        self.assertIsNone(supported(b""))

    def test_self_test(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.json"
            args = ["-m", "space_shooter.graphics", "--self-test", "--report", path]
            with PtySession(args, timeout=30) as session:
                session.wait_for(ASK_SUPPORT)
                session.send(b"\x1b_Gi=999;OK\x1b\\")
                self.assertEqual(session.wait(), 0, session.output[-500:])
            report = json.loads(path.read_text("utf-8"))
        assert_restored(self, session)

        self.assertIs(report["graphics_supported"], True)
        self.assertGreaterEqual(report["seconds"], 5)
        self.assertLess(report["seconds"], 6)
        self.assertLess(report["average_frame_ms"], 33)
        self.assertGreaterEqual(report["slowest_frame_ms"], report["average_frame_ms"])

        # Replay everything it drew. The fake terminal rejects an unwrapped
        # frame and an image that is sent twice.
        terminal = FakeTerminal()
        drawing = session.output.partition(ASK_SUPPORT)[2]
        drawing = drawing[: drawing.rindex(FRAME_END) + len(FRAME_END)]
        frames = [match[0] for match in FRAME.finditer(drawing)]
        self.assertEqual(b"".join(frames), drawing, "output outside a frame")
        terminal.write(frames[0])
        self.assertEqual(len(terminal.images), 4)
        for frame in frames[1:]:
            terminal.write(frame)
            # 1 ship, 12 enemies, 10 shots and the starfield
            self.assertEqual(len(terminal.placements), 24)
        self.assertEqual(report["frames"], len(frames) - 1)
        moving = sum(len(frame) for frame in frames[1:]) / report["frames"]
        self.assertAlmostEqual(report["bytes_per_frame"], moving, delta=1)
        for commands in terminal.frames[1:]:
            self.assertEqual({keys["a"] for keys in commands}, {"p"})


if __name__ == "__main__":
    unittest.main()
