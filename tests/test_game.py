import ast
import math
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest import mock

from space_shooter import game as rules
from space_shooter.game import Enemy, Event, EventKind, Game, Inputs, Shot, State

FRAME = 1 / 60
LEFT = Inputs(left=True)
RIGHT = Inputs(right=True)
FIRE = Inputs(fire=True)


def play(game, seconds, inputs=Inputs()):
    """Advance the game frame by frame, and return every event."""
    events = []
    for _ in range(round(seconds / FRAME)):
        events += game.update(FRAME, inputs)
    return events


def snapshot(game):
    """Everything the player can see, in a form that can be compared."""
    return {
        "state": game.state,
        "score": game.score,
        "lives": game.lives,
        "ship": asdict(game.ship),
        "enemies": [asdict(enemy) for enemy in game.enemies],
        "shots": [asdict(shot) for shot in game.shots],
    }


def enemy_above_ship(game):
    return Enemy(game.ship.x, game.ship.y - 60, speed=40)


def enemy_near_bottom():
    """An enemy about to reach the bottom, well away from the ship's start."""
    return Enemy(Enemy.width, rules.FIELD_HEIGHT - Enemy.height / 2 - 1, speed=40)


class EmptySkyTest(unittest.TestCase):
    """Base for tests that place their own enemies: none appear by themselves."""

    def setUp(self):
        patcher = mock.patch.object(rules, "ENEMY_INTERVAL", math.inf)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.game = Game(seed=1)


class ShipMovementTest(EmptySkyTest):
    def test_moves_while_an_arrow_is_held(self):
        for inputs, direction in ((LEFT, -1), (RIGHT, 1)):
            with self.subTest(inputs):
                game = Game(seed=1)
                start = game.ship.x
                play(game, 0.5, inputs)
                moved = direction * rules.SHIP_SPEED * 0.5
                self.assertAlmostEqual(game.ship.x, start + moved)

    def test_stays_still_without_an_arrow_or_with_both(self):
        for inputs in (Inputs(), Inputs(left=True, right=True)):
            with self.subTest(inputs):
                before = asdict(self.game.ship)
                play(self.game, 0.5, inputs)
                self.assertEqual(asdict(self.game.ship), before)

    def test_stops_at_the_edges_and_can_leave_them(self):
        ship = self.game.ship
        play(self.game, 10, LEFT)
        self.assertEqual(ship.x - ship.width / 2, 0)
        play(self.game, 10, RIGHT)
        self.assertEqual(ship.x + ship.width / 2, rules.FIELD_WIDTH)
        play(self.game, 0.1, LEFT)
        self.assertLess(ship.x + ship.width / 2, rules.FIELD_WIDTH)


class FiringTest(EmptySkyTest):
    def frames_with_a_new_shot(self, seconds, inputs_for_frame):
        """Return the number of each frame in which a shot was fired."""
        fired = []
        seen = set()
        for frame in range(round(seconds / FRAME)):
            self.game.update(FRAME, inputs_for_frame(frame))
            new = set(self.game.shots) - seen
            self.assertLessEqual(len(new), 1)
            if new:
                fired.append(frame)
                seen |= new
        return fired

    def test_first_shot_is_immediate_and_leaves_from_the_ship(self):
        self.game.update(FRAME, FIRE)
        (shot,) = self.game.shots
        self.assertEqual(shot.x, self.game.ship.x)
        self.assertLess(shot.y, self.game.ship.y)

    def test_no_shots_without_fire(self):
        play(self.game, 2, RIGHT)
        self.assertEqual(self.game.shots, [])

    def test_holding_fire_shoots_at_a_steady_rate(self):
        seconds = 10
        fired = self.frames_with_a_new_shot(seconds, lambda frame: FIRE)
        self.assertAlmostEqual(len(fired), seconds / rules.SHOT_INTERVAL, delta=1)
        for earlier, later in zip(fired, fired[1:]):
            gap = (later - earlier) * FRAME
            self.assertAlmostEqual(gap, rules.SHOT_INTERVAL, delta=FRAME * 1.01)

    def test_tapping_fire_is_no_faster_than_holding_it(self):
        fired = self.frames_with_a_new_shot(
            10, lambda frame: Inputs(fire=frame % 2 == 0)
        )
        self.assertLessEqual(len(fired), 10 / rules.SHOT_INTERVAL + 1)

    def test_waiting_does_not_save_up_shots(self):
        play(self.game, 5)
        play(self.game, rules.SHOT_INTERVAL / 2, FIRE)
        self.assertEqual(len(self.game.shots), 1)

    def test_moves_and_fires_at_the_same_time(self):
        start = self.game.ship.x
        play(self.game, 0.5, Inputs(right=True, fire=True))
        self.assertGreater(self.game.ship.x, start)
        self.assertGreater(len({shot.x for shot in self.game.shots}), 1)

    def test_shots_travel_up_and_disappear_at_the_top(self):
        self.game.update(FRAME, FIRE)
        (shot,) = self.game.shots
        x, y = shot.x, shot.y
        play(self.game, 0.1)
        self.assertEqual(shot.x, x)
        self.assertAlmostEqual(shot.y, y - rules.SHOT_SPEED * 0.1)
        play(self.game, rules.FIELD_HEIGHT / rules.SHOT_SPEED)
        self.assertEqual(self.game.shots, [])


class EnemyArrivalTest(unittest.TestCase):
    def arrivals(self, game, seconds):
        """Play without losing, and return each enemy with its first position."""
        arrived = {}
        for _ in range(round(seconds / FRAME)):
            game.lives = rules.START_LIVES
            game.update(FRAME, Inputs())
            for enemy in game.enemies:
                arrived.setdefault(enemy, (enemy.x, enemy.y))
        return arrived

    def test_enemies_appear_at_the_top_in_random_columns(self):
        arrived = self.arrivals(Game(seed=1), 60)
        for x, y in arrived.values():
            self.assertAlmostEqual(y, Enemy.height / 2, delta=2)
            self.assertGreaterEqual(x, Enemy.width / 2)
            self.assertLessEqual(x, rules.FIELD_WIDTH - Enemy.width / 2)
        columns = {x for x, y in arrived.values()}
        self.assertGreater(len(columns), len(arrived) / 2)
        self.assertGreater(max(columns) - min(columns), rules.FIELD_WIDTH / 2)

    def test_enemies_move_straight_down_at_their_own_speed(self):
        game = Game(seed=1)
        play(game, rules.ENEMY_INTERVAL + FRAME)
        (enemy,) = game.enemies
        x, y = enemy.x, enemy.y
        play(game, 0.5)
        self.assertEqual(enemy.x, x)
        self.assertAlmostEqual(enemy.y, y + enemy.speed * 0.5)

    def test_game_does_not_get_harder(self):
        game = Game(seed=1)
        first = self.arrivals(game, 60)
        game.score = 1000
        second = self.arrivals(game, 60)
        new = [enemy for enemy in second if enemy not in first]
        self.assertAlmostEqual(len(new), len(first), delta=1)
        for enemy in (*first, *new):
            self.assertGreaterEqual(enemy.speed, rules.ENEMY_MIN_SPEED)
            self.assertLessEqual(enemy.speed, rules.ENEMY_MAX_SPEED)


class HitTest(EmptySkyTest):
    def test_hit_removes_both_and_scores(self):
        enemy = enemy_above_ship(self.game)
        self.game.enemies.append(enemy)
        self.game.update(FRAME, FIRE)
        events = play(self.game, 1)
        self.assertEqual(self.game.enemies, [])
        self.assertEqual(self.game.shots, [])
        self.assertEqual(self.game.score, 10)
        self.assertEqual(self.game.lives, 3)
        self.assertEqual(
            events, [Event(EventKind.ENEMY_DESTROYED, enemy.x, enemy.y)]
        )

    def test_score_adds_up(self):
        for hits in (1, 2, 3):
            self.game.enemies.append(enemy_above_ship(self.game))
            play(self.game, 1, FIRE)
            self.assertEqual(self.game.score, 10 * hits)

    def test_one_shot_removes_only_one_enemy(self):
        self.game.enemies += [Enemy(50, 50, speed=0) for _ in range(3)]
        self.game.shots.append(Shot(50, 50))
        self.game.update(FRAME, Inputs())
        self.assertEqual(len(self.game.enemies), 2)
        self.assertEqual(self.game.shots, [])
        self.assertEqual(self.game.score, 10)

    def test_shot_beside_an_enemy_misses(self):
        beside = 50 + (Enemy.width + Shot.width) / 2 + 1
        self.game.enemies.append(Enemy(50, 50, speed=0))
        self.game.shots.append(Shot(beside, 100))
        self.assertEqual(play(self.game, 2), [])
        self.assertEqual(len(self.game.enemies), 1)
        self.assertEqual(self.game.score, 0)

    def test_long_step_does_not_jump_a_shot_through_an_enemy(self):
        self.game.enemies.append(Enemy(50, 50, speed=0))
        self.game.shots.append(Shot(50, 150))
        self.game.update(2, Inputs())
        self.assertEqual(self.game.score, 10)


class LosingLivesTest(EmptySkyTest):
    def test_starts_with_three_lives(self):
        self.assertEqual(self.game.lives, 3)

    def test_enemy_touching_the_ship_costs_one_life(self):
        enemy = enemy_above_ship(self.game)
        self.game.enemies.append(enemy)
        events = play(self.game, 5)
        self.assertEqual(self.game.lives, 2)
        self.assertEqual(self.game.enemies, [])
        self.assertEqual(self.game.score, 0)
        self.assertEqual(events, [Event(EventKind.SHIP_HIT, enemy.x, enemy.y)])
        self.assertEqual(self.game.state, State.PLAYING)

    def test_enemy_reaching_the_bottom_costs_one_life(self):
        enemy = enemy_near_bottom()
        self.game.enemies.append(enemy)
        events = play(self.game, 5)
        self.assertEqual(self.game.lives, 2)
        self.assertEqual(self.game.enemies, [])
        self.assertEqual(self.game.score, 0)
        self.assertEqual(events, [Event(EventKind.ENEMY_LANDED, enemy.x, enemy.y)])
        self.assertEqual(self.game.state, State.PLAYING)


class GameOverTest(EmptySkyTest):
    def lose(self):
        self.game.enemies += [enemy_near_bottom() for _ in range(3)]
        return play(self.game, 1)

    def test_game_is_over_at_zero_lives(self):
        for lives_left in (2, 1, 0):
            self.assertEqual(self.game.state, State.PLAYING)
            self.game.enemies.append(enemy_near_bottom())
            play(self.game, 1)
            self.assertEqual(self.game.lives, lives_left)
        self.assertEqual(self.game.state, State.OVER)

    def test_lives_stop_at_zero(self):
        self.game.enemies += [enemy_near_bottom() for _ in range(5)]
        events = play(self.game, 1)
        self.assertEqual(self.game.lives, 0)
        self.assertEqual(len(events), 3)

    def test_nothing_moves_when_over(self):
        self.lose()
        self.game.enemies.append(Enemy(50, 50, speed=40))
        self.game.shots.append(Shot(90, 90))
        before = snapshot(self.game)
        events = play(self.game, 5, Inputs(left=True, fire=True))
        self.assertEqual(events, [])
        self.assertEqual(snapshot(self.game), before)

    def test_long_step_stops_when_the_game_ends(self):
        bystander = Enemy(50, 20, speed=40)
        self.game.enemies += [enemy_near_bottom() for _ in range(3)] + [bystander]
        self.game.update(2, Inputs())
        self.assertEqual(self.game.state, State.OVER)
        self.assertLess(bystander.y, 25)

    def test_pause_key_does_not_revive_a_finished_game(self):
        self.lose()
        self.game.toggle_pause()
        self.assertEqual(self.game.state, State.OVER)


class PauseTest(unittest.TestCase):
    BUSY = Inputs(right=True, fire=True)

    def test_nothing_moves_while_paused(self):
        game = Game(seed=1)
        play(game, 2, self.BUSY)
        self.assertTrue(game.enemies and game.shots)
        game.toggle_pause()
        self.assertEqual(game.state, State.PAUSED)
        before = snapshot(game)
        self.assertEqual(play(game, 10, LEFT), [])
        self.assertEqual(snapshot(game), before)

    def test_resuming_continues_from_the_same_point(self):
        paused, unpaused = Game(seed=1), Game(seed=1)
        play(paused, 2, self.BUSY)
        paused.toggle_pause()
        play(paused, 10, self.BUSY)
        paused.toggle_pause()
        self.assertEqual(paused.state, State.PLAYING)
        play(paused, 2, self.BUSY)
        play(unpaused, 4, self.BUSY)
        self.assertEqual(snapshot(paused), snapshot(unpaused))


class RestartTest(unittest.TestCase):
    def assert_starts_afresh(self, game):
        game.restart()
        self.assertEqual(snapshot(game), snapshot(Game()))
        # The waits for the next shot and the next enemy start again too.
        game.update(FRAME, FIRE)
        self.assertEqual(len(game.shots), 1)
        play(game, rules.ENEMY_INTERVAL - 3 * FRAME)
        self.assertEqual(game.enemies, [])

    def test_restart_after_game_over(self):
        game = Game(seed=1)
        game.score = 50
        play(game, 120, Inputs(left=True))
        self.assertEqual(game.state, State.OVER)
        self.assert_starts_afresh(game)

    def test_restart_during_play_and_while_paused(self):
        for pause in (False, True):
            with self.subTest(pause=pause):
                game = Game(seed=1)
                play(game, 2, Inputs(left=True, fire=True))
                self.assertTrue(game.enemies and game.shots)
                if pause:
                    game.toggle_pause()
                self.assert_starts_afresh(game)


class RepeatableTest(unittest.TestCase):
    def record(self, seed):
        """Play two games with a fixed script, and return every frame."""
        game = Game(seed=seed)
        frames = []
        for _ in range(2):
            for frame in range(60 * 60):
                inputs = Inputs(
                    left=frame // 50 % 3 == 0,
                    right=frame // 50 % 3 == 1,
                    fire=frame // 200 % 2 == 0,
                )
                events = game.update(FRAME, inputs)
                frames.append((snapshot(game), events))
            game.restart()
        return frames

    def test_same_seed_and_inputs_give_the_same_game(self):
        first = self.record(seed=7)
        self.assertEqual(first, self.record(seed=7))
        # The script must reach the interesting rules, or this proves little.
        kinds = {event.kind for _, events in first for event in events}
        self.assertIn(EventKind.ENEMY_DESTROYED, kinds)
        self.assertIn(EventKind.ENEMY_LANDED, kinds)

    def test_different_seeds_give_different_games(self):
        self.assertNotEqual(self.record(seed=7), self.record(seed=8))


class SeparationTest(unittest.TestCase):
    def test_rules_import_nothing_else_from_the_game(self):
        tree = ast.parse(Path(rules.__file__).read_text("utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = ["." * node.level + (node.module or "")]
            else:
                continue
            for name in names:
                self.assertFalse(name.startswith((".", "space_shooter")), name)


if __name__ == "__main__":
    unittest.main()
