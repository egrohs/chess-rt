import os
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

from chess_rt import Game, Piece, Projectile, cell_center, PANEL_X, QUEUE_FIRST_Y


class MovementTests(unittest.TestCase):
    def setUp(self):
        self.game = Game()
        self.game.board.pieces = []
        self.game.paused = False
        self.game.ai_timer = 1000

    def tearDown(self):
        pygame.quit()

    def add(self, kind, side, row, col):
        piece = Piece(kind, side, row, col)
        piece.cooldown = 1000
        self.game.board.pieces.append(piece)
        return piece

    def tick(self, count=1):
        for _ in range(count):
            self.game.update(0.05)

    def order(self, piece, destination):
        self.game.handle_click(cell_center(piece.row, piece.col))
        self.game.handle_click(cell_center(*destination))

    def test_rook_advances_and_resumes_after_blocker_leaves(self):
        rook = self.add("R", "white", 7, 0)
        blocker = self.add("P", "black", 7, 3)
        other = self.add("P", "white", 6, 6)
        self.order(rook, (7, 5))
        self.order(other, (5, 6))
        self.tick(100)
        self.assertEqual((rook.row, rook.col), (7, 2))
        self.assertFalse(rook.is_moving)
        self.assertEqual(len(self.game.move_queue), 2)
        self.assertFalse(other.is_moving)
        blocker.alive = False
        self.tick(160)
        self.assertEqual((rook.row, rook.col), (7, 5))
        self.assertEqual((other.row, other.col), (5, 6))
        self.assertFalse(self.game.move_queue)

    def test_dynamic_collision_does_not_discard_order(self):
        rook = self.add("R", "white", 7, 0)
        self.order(rook, (7, 3))
        self.tick(25)
        blocker = self.add("P", "black", 7, 2)
        self.tick(70)
        self.assertEqual((rook.row, rook.col), (7, 1))
        self.assertFalse(rook.is_moving)
        self.assertEqual(self.game.move_queue[0][1], (7, 3))
        blocker.alive = False
        self.tick(60)
        self.assertEqual((rook.row, rook.col), (7, 3))

    def test_two_square_pawn_move_waits_for_second_square(self):
        pawn = self.add("P", "white", 6, 1)
        blocker = self.add("P", "black", 4, 1)
        self.order(pawn, (4, 1))
        self.tick(50)
        self.assertEqual((pawn.row, pawn.col), (5, 1))
        self.assertTrue(pawn.has_moved)
        self.assertFalse(pawn.is_moving)
        blocker.alive = False
        self.tick(30)
        self.assertEqual((pawn.row, pawn.col), (4, 1))
        self.assertFalse(self.game.move_queue)

    def test_pawn_capture_waits_for_enemy_to_leave(self):
        pawn = self.add("P", "white", 6, 1)
        enemy = self.add("P", "black", 5, 2)
        self.order(pawn, (5, 2))
        self.tick(10)
        self.assertFalse(pawn.is_moving)
        enemy.alive = False
        self.tick(35)
        self.assertEqual((pawn.row, pawn.col), (5, 2))

    def test_knight_waits_at_origin_until_landing_is_free(self):
        knight = self.add("N", "white", 7, 1)
        enemy = self.add("P", "black", 5, 2)
        self.order(knight, (5, 2))
        self.tick(30)
        self.assertEqual((knight.row, knight.col), (7, 1))
        self.assertFalse(knight.is_moving)
        enemy.alive = False
        self.tick(50)
        self.assertEqual((knight.row, knight.col), (5, 2))

    def test_waiting_order_can_be_cancelled(self):
        rook = self.add("R", "white", 7, 0)
        self.add("P", "black", 7, 2)
        self.order(rook, (7, 4))
        self.tick(60)
        self.assertEqual((rook.row, rook.col), (7, 1))
        self.game.handle_click((PANEL_X + 25, QUEUE_FIRST_Y + 5))
        self.assertFalse(self.game.move_queue)

    def test_black_orders_also_progress_until_blocked(self):
        rook = self.add("R", "black", 0, 0)
        blocker = self.add("P", "white", 0, 3)
        self.game.black_move_queue.append((rook, (0, 5), False))
        self.tick(100)
        self.assertEqual((rook.row, rook.col), (0, 2))
        blocker.alive = False
        self.tick(100)
        self.assertEqual((rook.row, rook.col), (0, 5))
        self.assertFalse(self.game.black_move_queue)

    def test_automatic_capture_advance_resumes(self):
        rook = self.add("R", "white", 7, 0)
        victim = self.add("P", "black", 7, 4)
        victim.hp = 1
        projectile = Projectile(rook, victim)
        projectile.x, projectile.y = victim.x, victim.y
        self.game.projectiles = [projectile]
        self.game.update_projectiles(0.01)
        self.add("P", "white", 7, 3)
        self.tick(100)
        self.assertEqual((rook.row, rook.col), (7, 2))
        self.assertEqual(self.game.move_queue[0][1], (7, 4))
        self.game.board.at(7, 3).alive = False
        self.tick(70)
        self.assertEqual((rook.row, rook.col), (7, 4))
        self.assertFalse(self.game.move_queue)

    def test_castling_still_moves_king_and_rook(self):
        king = self.add("K", "white", 7, 4)
        rook = self.add("R", "white", 7, 7)
        self.order(king, (7, 6))
        self.tick(50)
        self.assertEqual((king.row, king.col), (7, 6))
        self.assertEqual((rook.row, rook.col), (7, 5))
        self.assertFalse(self.game.move_queue)


if __name__ == "__main__":
    unittest.main()
