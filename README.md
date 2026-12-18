# Space Shooter

A space shooter you play in the terminal, with real pixel-art pictures instead
of letters and symbols. Shoot the enemies before they land or crash into your
ship. You have 3 lives, and every enemy you hit is worth 10 points.

## Start the game

You need a Mac with the [Ghostty](https://ghostty.org) terminal and Python 3.
There is nothing else to install.

1. Open Ghostty.
2. Go to this folder, the one this README is in, with the `cd` command. For
   example, if the folder is called `test-project` and is in Documents:

   ```bash
   cd ~/Documents/test-project
   ```

3. Run:

   ```bash
   python3 -m space_shooter
   ```

The start screen lists the keys. Press Enter to begin.

## Controls

| Key | What it does |
|-----|--------------|
| Left and right arrows | Move your ship. You can hold one while you fire. |
| Space | Fire. Hold it down to keep firing. |
| P | Pause, and carry on again |
| Enter | Start the game, and play again after the game is over |
| Q | Quit |

You lose a life when an enemy touches your ship or gets past you to the bottom.
When all your lives are gone the game is over, and it shows your final score.

The game fits itself to the window, so a bigger window gives bigger pictures.
If the window is too small to play in, the game says so and waits for you to
make it bigger.

## If it says Ghostty is needed

You may see this instead of the game:

```
Space Shooter needs the Ghostty terminal to draw its pictures.
Open Ghostty, go to this folder, and run: python3 -m space_shooter
```

Nothing is broken. The game looked at where it was started, saw that it wasn't
a Ghostty window, and stopped without changing anything. What to do depends on
where you were:

- **In another terminal app**, such as the Mac's own Terminal, iTerm, or the
  terminal inside a code editor: open Ghostty and start the game there.
- **Ghostty isn't on this Mac yet**: get it from <https://ghostty.org>, open
  it, and start the game there.
- **In Ghostty, but inside tmux**: start the game in a plain Ghostty window
  instead.

## Make it easier or harder

The numbers that set how hard the game is are near the top of
`space_shooter/game.py`. Open that file in a text editor, change a number, save
the file, and start the game again.

| Name in `game.py` | Now | What it sets | Easier if you |
|-------------------|-----|--------------|---------------|
| `START_LIVES` | 3 | Lives you start with | raise it |
| `ENEMY_INTERVAL` | 1.5 | Seconds between one new enemy and the next | raise it |
| `ENEMY_MIN_SPEED` | 25 | How fast the slowest enemy comes down | lower it |
| `ENEMY_MAX_SPEED` | 40 | How fast the fastest enemy comes down | lower it |
| `SHIP_SPEED` | 170 | How fast your ship moves | raise it |
| `SHOT_INTERVAL` | 0.25 | Seconds between shots while space is held | lower it |
| `SHOT_SPEED` | 240 | How fast your shots go up | raise it |
| `ENEMY_POINTS` | 10 | Points for each enemy you hit | (no change; it only sets the score) |

To make the game harder, go the other way. Each enemy gets a speed somewhere
between the slowest and the fastest. Speeds are in game units per second, and
the field is 320 units wide and 200 tall, so an enemy with a speed of 40 takes
about 5 seconds to come down.

Two sets of numbers to try:

- **Easier**: `START_LIVES = 5` and `ENEMY_INTERVAL = 2.5`
- **Harder**: `ENEMY_INTERVAL = 0.8` and `ENEMY_MAX_SPEED = 70`

The tests check the game with the numbers it came with. After you change one,
some tests fail, and that is expected. Put the numbers back as they are in the
table before you use the tests to check anything else.

## Run the tests

```bash
python3 -m unittest discover -s tests
```

This takes about a minute, and ends with `OK` if everything passed. The tests
play the real game through a pseudo-terminal, so they don't need Ghostty, and
all you see while they run is a row of dots.

## Measure the speed

The game can play by itself for 10 seconds and write down how fast it ran. Run
this in Ghostty:

```bash
python3 -m space_shooter --self-test --report /tmp/space-shooter-report.json
```

Press Q if you want to stop it early. The report is a small file you can open
in a text editor. These are the numbers to look at first:

| Name in the report | What it means |
|--------------------|---------------|
| `graphics_supported` | `true` if the terminal said it accepts pictures. `false` or `null` means it didn't. |
| `frames_per_second` | How many pictures a second the game drew. It aims for 60, and 30 or more looks smooth. |
| `average_frame_ms`, `slowest_frame_ms` | The time from one picture to the next, in thousandths of a second: the average, and the longest gap. |
| `key_to_frame_ms` | The time from an arrow key going down to the picture that shows the ship moving. |

The report holds a few more numbers. They are all described at the top of
`space_shooter/self_test.py`.

## See the art

All the pictures are drawn by code in `space_shooter/sprites/`. To see them
enlarged on one sheet, write a PNG file and open it:

```bash
python3 -m space_shooter.sprites --preview /tmp/space-shooter-art.png
open /tmp/space-shooter-art.png
```
