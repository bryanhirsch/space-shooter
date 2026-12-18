# Space Shooter

A space shooter you play in the terminal, with real pixel-art pictures instead
of letters and symbols. It is still being built: for now it opens a placeholder
screen.

## Start the game

You need a Mac with the [Ghostty](https://ghostty.org) terminal and Python 3.
There is nothing else to install.

Open Ghostty, go to this folder, and run:

```bash
python3 -m space_shooter
```

Press Q to quit.

## See the art

All the pictures are drawn by code in `space_shooter/sprites/`. To see them
enlarged on one sheet, write a PNG file and open it:

```bash
python3 -m space_shooter.sprites --preview /tmp/space-shooter-art.png
open /tmp/space-shooter-art.png
```
