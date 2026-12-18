# Plan: arcade and terminal visual modes

Today's look becomes "arcade" mode. A new "terminal" mode looks like a DOS screen, black and green, until an enemy is hit and a full-colour explosion plays. Terminal mode is the new default: the game opens in it, and arcade is one switch away.

## What stays the same

- Game rules, keys, scoring and speeds. `game.py` does not change.
- Arcade mode is still all images drawn in code, so its motion stays smooth.
- Arcade mode looks exactly as version 1.0.0 does. A test compares its art pixel for pixel.
- Only the default look changes. A player who wants the old game picks arcade.

## Terminal mode

- Black background and strictly one green, no shades: ship, enemies, shots, lives and text.
- Drawn with real text characters on the terminal grid, so movement steps one cell at a time.
- Stars are "." characters, scrolling slowly.
- Ship and enemies are character art built from text characters.
- The start screen and messages are styled like a DOS prompt.

## The surprise explosion

- It plays only in terminal mode, and only when a shot destroys an enemy.
- It is drawn as images over the text screen, so it moves smoothly while the rest stays on the grid.
- The enemy spins out of control and falls away, using rotated frames made at start-up.
- A small cartoon alien pops out and drifts off safely in a bubble. No gore.
- A large burst in many colours follows, with sparks and a shockwave ring.
- It is bigger and longer than the arcade explosion, about one second.
- An enemy that lands or hits the ship gets a plain green flash, so the colour is a reward.

## How it is built

1. Add a "visual mode" seam in `display.py`: a mode supplies its art, colours and effects, drawn as images or as text. Arcade moves behind it unchanged.
2. Make terminal the default. M on the start screen switches mode; a command-line option (`--mode arcade` or `--mode terminal`) picks the starting mode.
3. Show "M: switch mode" and the chosen mode on the start screen, in the same style as the arrow-key and space-bar lines, set apart from them by a blank line or rule.
4. Write the terminal-mode character art, with a contact sheet for each mode.
5. Build the explosion: a rotate helper, alien and spark art, and moving pieces the display animates.
6. Extend the self-test to both modes. The average frame stays under 33 ms with several explosions at once.
7. Update the README and screenshots to show terminal mode first, then a person play-tests both modes.

Each step is a bead under a new epic, built through do-work-merge and reviewed after it merges.

## Decided

- Terminal is the default mode.
- Mode is chosen with M on the start screen or a command-line option. It is not saved between runs.
- Strictly one green.
- Terminal screen uses real text characters; the explosion uses images.
- Ships as version 2.0.0.

## Still open

- Whether the terminal grid snapping feels right in play. The play-test in step 7 decides; images remain the fallback.
