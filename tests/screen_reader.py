"""Follows what the game draws, as the terminal would: its images and its text.

    reader = ScreenReader()
    reader.feed(output)       # the bytes the game wrote, in any size pieces
    reader.text()             # the words on screen now
    reader.placed(sprite)     # where an image is showing now
    reader.on_frame = check   # called after every frame of images
    reader.written            # every piece of text the game has written
    reader.images             # the FakeTerminal that follows the image commands

Playing a game through a pseudo-terminal:

    with Play() as play:
        play.wait_for_text("ENTER to start")
        play.send(ENTER)
        play.screen           # a ScreenReader of everything drawn so far
"""

import re

from pty_helper import PtySession
from test_graphics import FRAME, SIZE, FakeTerminal

from space_shooter import sprites
from space_shooter.display import layout_for, resized
from space_shooter.game import FIELD_HEIGHT, FIELD_WIDTH
from space_shooter.terminal import ENTER_GAME_MODE

# Key events, as Ghostty sends them with the Kitty keyboard protocol.
LEFT, LEFT_UP = b"\x1b[1;1:1D", b"\x1b[1;1:3D"
RIGHT, RIGHT_REPEAT, RIGHT_UP = b"\x1b[1;1:1C", b"\x1b[1;1:2C", b"\x1b[1;1:3C"
SPACE, SPACE_UP = b"\x1b[32;1:1u", b"\x1b[32;1:3u"
ENTER, ENTER_REPEAT = b"\x1b[13;1:1u", b"\x1b[13;1:2u"
P, P_REPEAT, Q = b"\x1b[112;1:1u", b"\x1b[112;1:2u", b"\x1b[113;1:1u"

# Everything a frame of text may contain.
TEXT_COMMAND = re.compile(
    rb"\x1b\[(?P<row>\d+);(?P<column>\d+)H"
    rb"|(?P<erase_row>\x1b\[2K)"
    rb"|\x1b\[[\d;]*m"
    rb"|(?P<text>[^\x1b]+)"
)


class ScreenReader:
    def __init__(self, size=SIZE):
        self.images = FakeTerminal(size)
        self.stray = b""  # output that was not part of any frame
        self.written = []
        self.on_frame = lambda: None
        self._rows = {}  # row: {column: character}
        self._unread = b""

    def feed(self, data):
        self._unread += data
        while frame := FRAME.search(self._unread):
            self.stray += self._unread[: frame.start()]
            self._unread = self._unread[frame.end() :]
            if b"\x1b_G" in frame[1]:
                self.images.write(frame[0])
                self.on_frame()
            else:
                self._write_text(frame[1])

    def resize(self, size):
        self.images.size = size
        for row in [row for row in self._rows if row > size.rows]:
            del self._rows[row]

    def text(self):
        """The words on screen, with the rows from top to bottom."""
        return "\n".join(self.row(row) for row in sorted(self._rows))

    def row(self, row):
        characters = self._rows.get(row, {})
        columns = range(1, max(characters, default=0) + 1)
        return "".join(characters.get(column, " ") for column in columns)

    def placed(self, sprite, factor=None):
        """The placements showing a sprite, at the size the game draws it."""
        image = self.image_of(resized(sprite, factor or self.factor))
        return [
            placement
            for (shown, _), placement in sorted(self.images.placements.items())
            if shown == image
        ]

    def image_of(self, sprite):
        """The id of the image with exactly these pixels, or None if not sent."""
        images = self.images.images
        found = [key for key, value in images.items() if value == tuple(sprite)]
        assert len(found) <= 1, "the same image was sent more than once"
        return found[0] if found else None

    def background(self):
        """The placement that is stretched over the whole window, if any."""
        size = self.images.size
        stretched = [
            placement
            for placement in self.images.placements.values()
            if (placement.get("c"), placement.get("r")) == (size.columns, size.rows)
        ]
        return stretched[0] if stretched else None

    @property
    def layout(self):
        return layout_for(self.images.size)

    @property
    def factor(self):
        """How much bigger the game draws a sprite than the art is."""
        return self.layout.scale / sprites.PIXELS_PER_UNIT

    def position(self, placement):
        """The middle of a whole image that is showing, in game units."""
        scale, left, top = self.layout
        width, height, _ = self.images.images[str(placement["i"])]
        return (
            (placement["left"] - placement["x"] + width / 2 - left) / scale,
            (placement["top"] - placement["y"] + height / 2 - top) / scale,
        )

    def assert_in_field(self, test, placement):
        """Fail unless the middle of an image is inside the field."""
        x, y = self.position(placement)
        test.assertTrue(0 <= x <= FIELD_WIDTH and 0 <= y <= FIELD_HEIGHT, (x, y))

    def _write_text(self, frame):
        position, row, column = 0, None, None
        while position < len(frame):
            command = TEXT_COMMAND.match(frame, position)
            assert command, f"unexpected output: {frame[position:][:80]!r}"
            position = command.end()
            if command["row"]:
                row, column = int(command["row"]), int(command["column"])
            elif command["erase_row"]:
                self._rows.pop(row, None)
            elif command["text"]:
                size = self.images.size
                self.written.append(command["text"].decode())
                for character in command["text"].decode():
                    assert 1 <= row <= size.rows and 1 <= column <= size.columns
                    self._rows.setdefault(row, {})[column] = character
                    column += 1


class Play:
    """The game running in a pseudo-terminal, with a ScreenReader following it."""

    def __init__(self, *args, **kwargs):
        self.session = PtySession(*args, **kwargs)
        self.screen = ScreenReader()
        self._fed = 0

    def __enter__(self):
        self.session.__enter__()
        return self

    def __exit__(self, *exc_info):
        self.session.__exit__(*exc_info)

    def send(self, data):
        self.session.send(data)

    def read(self):
        """Give the screen reader the output collected so far."""
        output = self.session.output
        self.screen.feed(output[self._fed :])
        self._fed = len(output)

    def wait_until(self, condition, doing):
        def read_and_check():
            self.read()
            return condition()

        self.session.wait_until(read_and_check, doing)

    def wait_for_text(self, text):
        self.wait_until(lambda: text in self.screen.text(), f"waiting for {text!r}")

    def watch_for(self, seconds):
        """Let the game run for a while, and read what it drew."""
        self.session.collect_for(seconds)
        self.read()

    def quit(self, test):
        """Press Q, and check that the game ends and wrote nothing but frames."""
        self.send(Q)
        test.assertEqual(self.session.wait(), 0)
        self.read()
        test.assertEqual(self.screen.stray, ENTER_GAME_MODE)
