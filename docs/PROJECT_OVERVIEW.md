# Project Overview: Space Shooter (working title)

## 1. What Is This Software?

A simple game a kid can play on the command line. It is a space shooter: something that moves, is played with the arrow keys and keyboard (not the mouse), and doesn't feel like school work.

The player is an 11-year-old who can read. They will play on the owner's Mac, in the Ghostty terminal. The game gives them something fun to play right in the terminal.

This is a greenfield project. No code exists yet.

**First version**

- The arrow keys move a ship, and the space bar fires.
- Enemies come down the screen.
- The player has lives and a score.
- The graphics should be impressive and unexpected for a terminal, but easy to implement: real pixel-art images of the ship, enemies, shots and explosions, gliding over a starfield, instead of letters and symbols. Section 2 explains how.

**Later**

- Levels that get harder
- Power-ups
- A saved high-score table
- Perhaps Pong as a second game, chosen from a menu

**What it keeps track of**

| Thing | Key fields | How it relates |
| --- | --- | --- |
| Game | score, lives left, state (playing, paused or over) | Has one ship, many enemies and many shots |
| Player ship | position | Belongs to one game and fires shots |
| Enemy | position, speed | Belongs to one game; removed when a shot hits it |
| Shot | position, direction | Fired by the ship; a hit removes the enemy and adds to the score |

In the first version, all of this lives in memory and disappears when the game closes. Saved high scores (player name, score, date) come later, stored in a file on the computer.

**What success looks like**

- The kid can start playing without help.
- They understand the controls within a minute or so.
- They choose to play again without being asked.

**How we know a change is good**

- Automated tests pass for the game rules: movement, hits, score, lives and game over.
- The game starts and quits cleanly.
- Someone has played a quick round to check that it still feels right.

## 2. Size, Type, Languages, Resource Constraints

- **Size:** small, a single-player game
- **Type:** command-line game that runs in real time
- **Language:** Python, using only what comes with it, so there is little or nothing extra to install. The owner's Mac has Python 3.14.7.
- **Platform:** macOS, in Ghostty. The owner's Mac has Ghostty 1.4.0.
- **Deadline:** none given

**How the graphics and controls use Ghostty**

- **Real images:** Ghostty supports the Kitty graphics protocol, which lets a program draw images directly in the terminal.
- **Less tearing:** Ghostty supports synchronized output, which lets the game signal when a frame is complete so that half-drawn frames are less visible.
- **Held keys:** the Kitty keyboard protocol can report when a key is pressed and released, not just typed. The aim is to let the player hold an arrow key while firing.

**Must never break**

- The controls respond right away.
- The game moves smoothly.
- Quitting or crashing always leaves the terminal usable.
- The content suits an 11-year-old: cartoon-style space enemies and no gore.

**Out of scope**

- Mouse control
- Sound
- Online play
- Accounts
- Ads
- Collecting any information about the kid

## 3. Potential SDLC Service Integrations

- **Source control:** git, on the local machine. The project folder is a git repository on the `main` branch, with no remote.
- **Considering for later:** GitHub
- **Everything else** (issue tracking, CI/CD, hosting, observability, comms, analytics, auth): none in use and none planned. The game runs offline.

## 4. Open Questions / Concerns

- Is there a deadline?
- Will the game feel smooth and responsive enough in a terminal? Drawing moving images from Python at a good frame rate has not been tried yet, so a small early prototype should test it.
- Does holding an arrow key while firing work well in Ghostty? Third-party sources list Ghostty as supporting the Kitty keyboard protocol, but this has not been tested on the owner's Mac.
- Will an 11-year-old find the game fun enough to come back to?
- Will the kid start the game with a typed command or something simpler?
- Should the game work in other terminals, perhaps with simpler graphics, or only in Ghostty?
- Where will the pixel art come from: drawn in code, made by hand, or taken from a free art pack?
- Is an arcade-style glow or curved-screen effect worth adding later? Ghostty can do this with custom shaders, but they are a Ghostty setting that affects all open terminals, not just the game.
- What should the game be called?
