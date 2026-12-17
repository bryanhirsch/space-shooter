"""The rules of the game, with no terminal code.

Positions are the centers of things, in game units: x grows to the right and y
grows downward from the top left corner of the field. Everything stays entirely
inside the field, so the display never has to draw part of an image.
"""

import enum
import math
import random
from dataclasses import dataclass

# Sizes in game units, as (width, height).
FIELD_WIDTH, FIELD_HEIGHT = 320, 200
SHIP_SIZE = 24, 16
ENEMY_SIZE = 20, 16
SHOT_SIZE = 4, 10

# Speeds in game units per second, and intervals in seconds.
SHIP_SPEED = 170
SHOT_SPEED = 240
SHOT_INTERVAL = 0.25
ENEMY_MIN_SPEED = 25
ENEMY_MAX_SPEED = 40
ENEMY_INTERVAL = 1.5

START_LIVES = 3
ENEMY_POINTS = 10
SHIP_Y = FIELD_HEIGHT - 12

# Longer updates are split into steps of at most this many seconds, so a shot
# can't jump over an enemy between one step and the next.
MAX_STEP = 1 / 60

UP = -1


class State(enum.Enum):
    PLAYING = "playing"
    PAUSED = "paused"
    OVER = "over"


class EventKind(enum.Enum):
    ENEMY_DESTROYED = "enemy destroyed"  # by a shot
    SHIP_HIT = "ship hit"  # an enemy touched the ship
    ENEMY_LANDED = "enemy landed"  # an enemy reached the bottom


@dataclass(frozen=True)
class Event:
    """Something that happened, and the position of the enemy it happened to."""

    kind: EventKind
    x: float
    y: float


@dataclass(frozen=True)
class Inputs:
    """The controls that are held down."""

    left: bool = False
    right: bool = False
    fire: bool = False


# Ships, enemies and shots are compared by identity (eq=False), so two enemies
# in the same place are still two enemies, and each can be a dictionary key.


@dataclass(eq=False)
class Ship:
    x: float
    y: float

    width, height = SHIP_SIZE


@dataclass(eq=False)
class Enemy:
    x: float
    y: float
    speed: float

    width, height = ENEMY_SIZE


@dataclass(eq=False)
class Shot:
    x: float
    y: float
    direction: int = UP

    width, height = SHOT_SIZE


class Game:
    """One player's game. The same seed and inputs always give the same result."""

    def __init__(self, seed=None):
        self._random = random.Random(seed)
        self.restart()

    def restart(self):
        self.state = State.PLAYING
        self.score = 0
        self.lives = START_LIVES
        self.ship = Ship(FIELD_WIDTH / 2, SHIP_Y)
        self.enemies = []
        self.shots = []
        self._until_shot = 0
        self._until_enemy = ENEMY_INTERVAL

    def toggle_pause(self):
        """Pause or resume. Does nothing once the game is over."""
        if self.state is State.PLAYING:
            self.state = State.PAUSED
        elif self.state is State.PAUSED:
            self.state = State.PLAYING

    def update(self, seconds, inputs):
        """Advance the game, and return a list of the events that happened."""
        events = []
        steps = math.ceil(seconds / MAX_STEP)
        for _ in range(steps):
            if self.state is not State.PLAYING:
                break
            self._step(seconds / steps, inputs, events)
        return events

    def _step(self, seconds, inputs, events):
        self._move_ship(seconds, inputs)
        self._move_shots(seconds)
        self._move_enemies(seconds)
        self._fire(seconds, inputs)
        self._add_enemies(seconds)
        self._hit_enemies(events)
        self._lose_lives(events)

    def _move_ship(self, seconds, inputs):
        ship = self.ship
        ship.x += (inputs.right - inputs.left) * SHIP_SPEED * seconds
        ship.x = min(max(ship.x, ship.width / 2), FIELD_WIDTH - ship.width / 2)

    def _move_shots(self, seconds):
        for shot in self.shots:
            shot.y += shot.direction * SHOT_SPEED * seconds
        self.shots = [shot for shot in self.shots if shot.y >= shot.height / 2]

    def _move_enemies(self, seconds):
        for enemy in self.enemies:
            enemy.y += enemy.speed * seconds

    # Both timers below carry the time by which they ran over into the next
    # wait, so the average rate doesn't depend on the frame rate.

    def _fire(self, seconds, inputs):
        if inputs.fire and self._until_shot <= 0:
            nose = self.ship.y - self.ship.height / 2
            self.shots.append(Shot(self.ship.x, nose - Shot.height / 2))
            self._until_shot += SHOT_INTERVAL
        # Stop counting once ready, so waiting doesn't save up shots.
        if self._until_shot > 0:
            self._until_shot -= seconds

    def _add_enemies(self, seconds):
        self._until_enemy -= seconds
        if self._until_enemy <= 0:
            margin = Enemy.width / 2
            x = self._random.uniform(margin, FIELD_WIDTH - margin)
            speed = self._random.uniform(ENEMY_MIN_SPEED, ENEMY_MAX_SPEED)
            self.enemies.append(Enemy(x, Enemy.height / 2, speed))
            self._until_enemy += ENEMY_INTERVAL

    def _hit_enemies(self, events):
        for shot in list(self.shots):
            for enemy in self.enemies:
                if _touching(shot, enemy):
                    self.shots.remove(shot)
                    self.enemies.remove(enemy)
                    self.score += ENEMY_POINTS
                    events.append(Event(EventKind.ENEMY_DESTROYED, enemy.x, enemy.y))
                    break

    def _lose_lives(self, events):
        for enemy in list(self.enemies):
            if _touching(self.ship, enemy):
                kind = EventKind.SHIP_HIT
            elif enemy.y + enemy.height / 2 >= FIELD_HEIGHT:
                kind = EventKind.ENEMY_LANDED
            else:
                continue
            self.enemies.remove(enemy)
            self.lives -= 1
            events.append(Event(kind, enemy.x, enemy.y))
            if self.lives == 0:
                self.state = State.OVER
                return


def _touching(a, b):
    """Whether the rectangles around two things overlap."""
    return (
        abs(a.x - b.x) < (a.width + b.width) / 2
        and abs(a.y - b.y) < (a.height + b.height) / 2
    )
