# Project Manifest: Space Shooter (working title)

## Overview

Space Shooter is a simple game a kid can play on the command line. The player is an 11-year-old who can read. They steer a ship with the arrow keys and fire with the space bar while enemies come down the screen, and they have lives and a score. It gives them something fun to play right in the terminal that doesn't feel like school work. What sets it apart is graphics that are impressive and unexpected for a terminal: real pixel-art images gliding over a starfield, instead of letters and symbols. It is a greenfield project with no code yet, and it will run on the owner's Mac in the Ghostty terminal.

The first version is the space shooter alone. Planned for later: levels that get harder, power-ups, a saved high-score table, and perhaps Pong as a second game chosen from a menu.

## Tech Stack

| Layer | Technology | Notes |
|-------|------------|-------|
| Language | Python | Standard library only. The owner's Mac has Python 3.14.7. |
| Platform | macOS, Ghostty terminal | The owner's Mac has Ghostty 1.4.0. |
| Graphics | Kitty graphics protocol | Draws the ship, enemies, shots and explosions as real images. Frame rate from Python is not yet proven. |
| Frame display | Synchronized output | Signals when a frame is complete, to reduce tearing. |
| Input | Keyboard, through the Kitty keyboard protocol | Reports key press and release, so an arrow key can be held while firing. Not yet tested on the owner's Mac. |
| Storage | None in the first version | All state is in memory. Saved high scores come later, in a file on the computer. |
| Testing | `unittest` | (default: part of the standard library, so nothing to install) |
| Linting | None chosen | |

## Project Structure

(proposed — update when scaffolded)

```
test-project/
├── docs/                  # Project overview and this manifest
├── space_shooter/
│   ├── __main__.py        # Starts the game: python3 -m space_shooter
│   ├── game.py            # Game rules: movement, hits, score, lives, state; no terminal code
│   ├── loop.py            # Real-time loop: read input, update, draw
│   ├── controls.py        # Keyboard input, including press and release
│   ├── graphics.py        # Image drawing and frame display
│   ├── terminal.py        # Terminal setup, and restoring it on quit or crash
│   └── sprites/           # Pixel art: ship, enemies, shots, explosions, starfield
└── tests/
    └── test_game.py       # Tests for the game rules
```

## Domain Model

All of these live in memory and disappear when the game closes.

- **Game**: score, lives left, state (playing | paused | over)
- **Player ship**: position
- **Enemy**: position, speed
- **Shot**: position, direction

Relationships:

- A Game has one Player ship, many Enemies and many Shots.
- The Player ship fires Shots.
- A Shot that hits an Enemy removes the Enemy and adds to the Game's score.

Planned for later, not in the first version:

- **High score**: player name, score, date. Stored in a file on the computer.

## Conventions

(default — update when scaffolded)

- File naming: `snake_case.py` for modules, `PascalCase` for classes, `snake_case` for functions and variables
- Test files: `tests/test_*.py`, run with `python3 -m unittest discover -s tests`
- API routes: not applicable; the game has no API
- Commits: Conventional Commits, such as `feat: add enemy movement`
- Branches: `main`, plus short-lived branches such as `feat/enemy-movement`

## Constraints

Must never break:

- The controls respond right away.
- The game moves smoothly.
- Quitting or crashing always leaves the terminal usable.
- The content suits an 11-year-old: cartoon-style space enemies and no gore.

Limits:

- Python using only what comes with it, so there is little or nothing extra to install
- Runs on macOS in Ghostty, offline
- Keyboard only
- Impressive graphics, but easy to implement
- No deadline given

Out of scope:

- Mouse control
- Sound
- Online play
- Accounts
- Ads
- Collecting any information about the kid

Not yet decided; don't assume an answer:

- Whether there is a deadline
- Whether image drawing from Python is smooth enough. A small early prototype should test this, along with holding an arrow key while firing.
- Whether an 11-year-old will find the game fun enough to come back to
- Whether other terminals are supported, perhaps with simpler graphics, or only Ghostty
- Where the pixel art comes from: drawn in code, made by hand, or free existing art
- Whether the kid starts the game with a typed command or something simpler
- Whether to add a glow or curved-screen effect later. In Ghostty this is a setting that affects all open terminals, not just the game.
- The game's name

---

## Key Flows

(derived — confirm with the people who use it)

1. **Play a game**: the kid starts the game → sees the ship over the starfield → steers with the arrow keys and fires with the space bar → hits enemies to raise the score → loses lives → runs out of lives → sees the game-over screen and final score
2. **Play again**: the game-over screen appears → the kid chooses to play again → score and lives reset → a new game starts
3. **Pause and resume**: the kid pauses → everything on screen stops → the kid resumes → play continues from the same point
4. **Quit**: the kid quits at any point → the game closes → the terminal works as it did before

## Services to Connect

| Service | Purpose | Config |
|---------|---------|--------|
| git | Source control on the local machine | Repository on the `main` branch, with no remote |
| GitHub | Possible later home for the code | Only being considered; not set up |

The game itself connects to nothing.

## Success Criteria

### Per-Feature Success

- [ ] Automated tests pass for the game rules: movement, hits, score, lives and game over
- [ ] The game starts and quits cleanly
- [ ] Someone has played a quick round, and it still feels right

### Project-Level Success

- [ ] The kid can start playing without help
- [ ] The kid understands the controls within a minute or so
- [ ] The kid chooses to play again without being asked

---

## Review Standards

(default — customize for this project)

### Spec Compliance

- Every change matches the Domain Model's fields, relationships and game states.
- Every change stays within Constraints and adds nothing listed as out of scope.
- A change to a game rule comes with a test for that rule.

### Style

- Code follows the naming in Conventions.
- Game rules stay separate from terminal code, so they can be tested without a terminal.
- No third-party packages are added.

### Security

- The game makes no network connections.
- The game collects and stores no information about the kid. Saved high scores, when added, stay on the computer.
- Terminal settings are restored on every exit path, including errors and Ctrl+C.

### Severity Scale

- **Low**: cosmetic issues, minor inconsistencies
- **Medium**: functional gaps, missing edge cases
- **High**: terminal left unusable, unresponsive controls, unsuitable content, data loss, security vulnerability, spec violation

---

## Release Criteria

(default — customize for this project)

### Required (all must PASS)

1. [ ] All automated tests pass on a clean checkout
2. [ ] The game starts in Ghostty on the owner's Mac with nothing extra to install
3. [ ] The terminal works normally after quitting, after Ctrl+C and after a forced error
4. [ ] An arrow key can be held while firing
5. [ ] Someone has played a full round, from start to game over
6. [ ] All content suits an 11-year-old

### Informational (reported but non-blocking)

- Average and slowest frame rate during a round
- Delay between a key press and the ship moving
- Number of automated tests
