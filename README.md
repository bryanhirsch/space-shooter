# Space Shooter

A space shooter you play in the terminal, with real pixel-art pictures instead
of letters and symbols. Shoot the enemies before they land or crash into your
ship. You have 3 lives, and every enemy you hit is worth 10 points.

## Start the game

You need a Mac with the [Ghostty](https://ghostty.org) terminal and Python 3.
There is nothing else to install.

Open Ghostty, go to this folder, and run:

```bash
python3 -m space_shooter
```

The start screen lists the keys. Press Enter to begin.

| Key | What it does |
|-----|--------------|
| Left and right arrows | Move your ship. You can hold one while you fire. |
| Space | Fire. Hold it down to keep firing. |
| P | Pause, and carry on again |
| Enter | Play again after the game is over |
| Q | Quit |

The game fits itself to the window, so a bigger window gives bigger pictures.
If the window is too small to play in, the game says so and waits for you to
make it bigger.

## Run the tests

```bash
python3 -m unittest discover -s tests
```

The tests play the real game through a pseudo-terminal, so they don't need
Ghostty.

## See the art

All the pictures are drawn by code in `space_shooter/sprites/`. To see them
enlarged on one sheet, write a PNG file and open it:

```bash
python3 -m space_shooter.sprites --preview /tmp/space-shooter-art.png
open /tmp/space-shooter-art.png
```
