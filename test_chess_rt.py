import json
import os
import tempfile
import warnings
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame

from chess_rt import (
    Board, Game, Piece, Projectile, cell_center, PANEL_X, QUEUE_FIRST_Y,
    QUEUE_NAV_Y, QUEUE_ROW_HEIGHT, WIDTH, KINDS, PROJECTILE_COLORS,
    LIGHT_SQUARE, DARK_SQUARE, LOG_BUTTON_RECT, LOG_CLOSE_RECT, LOG_PREVIEW_ROWS,
    BOARD_X, BOARD_Y, CELL, PROMOTION_BOXES, PIECE_STATS, PIECE_SPEEDS, PIECE_VALUES,
    load_piece_stats, load_spells, SPELLS, SPELL_MENU_ROWS, SPELL_START_RECT, AUTO_ADVANCE_RECT,
    SPELL_CARD_RECTS, closest_direction, DEFAULT_FEN, FEN_INPUT_RECT,
)


def aim(piece, row, col):
    current_row = int((piece.y - BOARD_Y) // CELL)
    current_col = int((piece.x - BOARD_X) // CELL)
    piece.attack_direction = closest_direction(piece.kind, piece.side,
                                               row - current_row, col - current_col)
    piece.manual_attack_direction = True


class PieceConfigTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "piece_stats.csv"
        self.csv = (
            "kind,hp,damage,projectile_speed,cooldown,movement_speed,value\n"
            "K,100,13,400,1,120,9999\n"
            "Q,240,21,350,2.5,75,9\n"
            "R,100,13,400,1,120,5\n"
            "B,100,13,400,1,120,12\n"
            "N,100,13,400,1,120,3\n"
            "P,100,13,400,1,120,1\n"
        )

    def test_loads_configured_values_for_both_sides_and_promotions(self):
        self.path.write_text(self.csv, encoding="utf-8")
        stats, speeds, values = load_piece_stats(self.path)
        self.assertEqual(stats["Q"], (240, 21, 350, 2.5))
        self.assertEqual(speeds["Q"], 75)
        self.assertEqual(values["Q"], 9)
        self.assertEqual(values["B"], 12)
        with patch.dict(PIECE_STATS, stats), patch.dict(PIECE_SPEEDS, speeds), \
                patch.dict(PIECE_VALUES, values):
            for side in ("white", "black"):
                piece = Piece("Q", side, 4, 4)
                self.assertEqual((piece.hp, piece.damage, piece.projectile_speed,
                                  piece.fire_rate, piece.speed), (240, 21, 350, 2.5, 75))
            game = Game()
            try:
                pawn = Piece("P", "white", 0, 3)
                game.promote_pawn(pawn, "Q")
                self.assertEqual((pawn.hp, pawn.damage, pawn.projectile_speed,
                                  pawn.fire_rate, pawn.speed), (240, 21, 350, 2.5, 75))
                shooter = Piece("B", "black", 0, 0)
                target = Piece("Q", "white", 4, 4)
                defender = Piece("R", "white", 4, 2)
                aim(defender, 4, 4)
                game.board.pieces = [shooter, target, defender]
                shot = Projectile(shooter, target)
                shot.x, shot.y = target.x, target.y
                game.projectiles = [shot]
                game.update_projectiles(.01)
                self.assertEqual(target.hp, 240)
                self.assertIn("Valor: 12", game.piece_info_lines(shooter)[0])
            finally:
                pygame.quit()

    def test_invalid_configuration_reports_error(self):
        cases = (
            self.csv.replace("kind,hp,", "type,hp,"),
            self.csv + "P,100,13,400,1,120,1\n",
            self.csv.replace("P,100,13,400,1,120,1\n", ""),
            self.csv.replace("Q,240,21", "X,240,21"),
            self.csv.replace("Q,240,21", "Q,bad,21"),
            self.csv.replace("Q,240,21,350,2.5", "Q,240,21,350,0"),
            self.csv.replace("Q,240,21,350,2.5", "Q,240,21,nan,2.5"),
            self.csv.replace("Q,240,21,350,2.5,75,9", "Q,240,21,350,2.5,75,9,extra"),
        )
        for contents in cases:
            with self.subTest(contents=contents):
                self.path.write_text(contents, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "piece_stats.csv"):
                    load_piece_stats(self.path)

    def test_missing_configuration_raises_error(self):
        with self.assertRaises(FileNotFoundError):
            load_piece_stats(self.path)


class GameTestCase(unittest.TestCase):
    def setUp(self):
        self.log_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.log_directory.cleanup)
        self.log_path = Path(self.log_directory.name) / "matches.jsonl"
        patcher = patch("chess_rt.MATCH_LOG_PATH", self.log_path)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.game = Game()
        self.game.board.pieces = []
        self.game.spell_setup = False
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

    def click_panel(self, position):
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position))
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=position))
        self.assertTrue(self.game.handle_events())

    def drag_panel(self, start, end):
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=start))
        pygame.event.post(pygame.event.Event(pygame.MOUSEMOTION, pos=end, rel=(0, end[1] - start[1]),
                                             buttons=(1, 0, 0)))
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=end))
        self.assertTrue(self.game.handle_events())


class MatchMetricsTests(GameTestCase):
    def test_pause_statistics_and_clicks_use_wall_time(self):
        self.game.paused = True
        with patch("chess_rt.time.monotonic", side_effect=[100, 103, 105, 109, 112, 114, 118]):
            self.game.start_match()
            self.game.paused = False
            self.game.paused = True
            self.game.paused = False
            self.game.set_paused(True, "promotion")
            pygame.event.clear()
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                                 pos=(0, 0)))
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3,
                                                 pos=(0, 0)))
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=4,
                                                 pos=(0, 0)))
            self.game.handle_events()
            self.game.save_match_metrics("abandoned", "quit")
            self.game.save_match_metrics("abandoned", "quit")
        records = [json.loads(line) for line in self.log_path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record["clicks"], {"left": 1, "middle": 0, "right": 1, "other": 0})
        self.assertEqual(record["pause_count"], 3)
        self.assertEqual([p["seconds"] for p in record["pauses"]], [3, 4, 2])
        self.assertEqual([p["reason"] for p in record["pauses"]],
                         ["initial", "manual", "promotion"])
        self.assertEqual(record["pause_average_seconds"], 3)
        self.assertEqual(record["pause_max_seconds"], 4)
        self.assertEqual(record["wall_seconds"], 14)

    def test_victory_persists_projectile_deaths_and_combat_stats(self):
        self.game.start_match()
        shooter = self.add("R", "white", 4, 0)
        target = self.add("P", "black", 4, 3)
        king = self.add("K", "black", 5, 0)
        shooter.cooldown = 0
        target.hp = 1
        king.hp = 1
        aim(shooter, 4, 3)
        self.game.fire_weapons()
        self.assertEqual(self.game.metrics.shots["white"], 1)
        self.game.projectiles[0].x, self.game.projectiles[0].y = target.x, target.y
        self.game.auto_advance_enabled = False
        self.game.update_projectiles(.01)
        aim(shooter, 5, 0)
        shooter.cooldown = 0
        self.game.fire_weapons()
        self.assertEqual(self.game.metrics.shots["white"], 2)
        self.game.projectiles[0].x, self.game.projectiles[0].y = king.x, king.y
        self.game.update_projectiles(.01)
        record = json.loads(self.log_path.read_text(encoding="utf-8"))
        self.assertEqual(record["result"], "victory")
        self.assertEqual(record["end_reason"], "king_destroyed")
        self.assertEqual(record["projectile_hits"]["white"], 2)
        self.assertEqual(record["damage_dealt"]["white"], 2)
        self.assertEqual([death["piece"] for death in record["deaths"]], ["P", "K"])
        self.assertTrue(all(death["cause"] == "projectile"
                            and death["attacker_piece"] == "R"
                            for death in record["deaths"]))
        self.assertEqual(record["surviving_pieces"], {"white": 1, "black": 0})
        self.assertIn("Q", record["piece_stats"])

    def test_quit_and_restart_save_once_and_setup_does_not_log(self):
        self.game.start_match()
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
        self.assertTrue(self.game.handle_events())
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        self.assertFalse(self.game.handle_events())
        records = [json.loads(line) for line in self.log_path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(records), 1)
        self.assertEqual((records[0]["result"], records[0]["end_reason"]),
                         ("abandoned", "restart"))

    def test_failed_write_warns_and_can_be_retried(self):
        self.game.start_match()
        with patch("chess_rt.MATCH_LOG_PATH", self.log_path.parent):
            with self.assertWarnsRegex(RuntimeWarning, "Nao foi possivel salvar metricas"):
                self.game.save_match_metrics("victory", "king_destroyed")
        self.assertFalse(self.game.metrics.saved)
        self.game.save_match_metrics("abandoned", "quit")
        self.assertTrue(self.game.metrics.saved)
        self.assertEqual(json.loads(self.log_path.read_text(encoding="utf-8"))["result"],
                         "victory")


class FenSetupTests(GameTestCase):
    def test_default_fen_matches_standard_setup(self):
        board = Board()
        expected = [(piece.kind, piece.side, piece.row, piece.col) for piece in board.pieces]
        board.load_fen(DEFAULT_FEN)
        actual = [(piece.kind, piece.side, piece.row, piece.col) for piece in board.pieces]
        self.assertEqual(actual, expected)
        self.assertEqual(len(board.pieces), 32)
        self.assertTrue(all(not piece.has_moved for piece in board.pieces))

    def test_custom_fen_preserves_castling_rights_and_pawn_start(self):
        board = Board()
        board.load_fen("r3k2r/1p6/8/8/8/3P4/P7/R3K2R b Kq - 7 12")
        for square, moved in (((7, 4), False), ((7, 7), False), ((7, 0), True),
                              ((0, 4), False), ((0, 0), False), ((0, 7), True),
                              ((6, 0), False), ((5, 3), True), ((1, 1), False)):
            with self.subTest(square=square):
                self.assertEqual(board.at(*square).has_moved, moved)
        self.assertIn((7, 6), board.legal_moves(board.at(7, 4)))
        self.assertNotIn((7, 2), board.legal_moves(board.at(7, 4)))
        self.assertIn((0, 2), board.legal_moves(board.at(0, 4)))
        self.assertNotIn((0, 6), board.legal_moves(board.at(0, 4)))

    def test_invalid_fen_is_rejected_without_changing_board(self):
        board = Board()
        original = board.pieces[:]
        invalid = (
            "", "8/8/8/8/8/8/8/8 w - - 0 1",
            "4k3/8/8/8/8/8/8/4K2 w - - 0 1",
            "4k3/8/8/8/8/8/8/3xK3 w - - 0 1",
            "4k3/8/8/8/8/8/8/4K3 x - - 0 1",
            "4k3/8/8/8/8/8/8/4K3 w K - 0 1",
            "4k3/8/8/8/8/8/8/4K3 w KK - 0 1",
            "4k3/8/8/8/8/8/8/4K3 w - e3 0 1",
            "4k3/8/8/8/8/8/8/4K3 w - - -1 1",
            "4k3/8/8/8/8/8/8/4K3 w - - 0 0",
            "P3k3/8/8/8/8/8/8/4K3 w - - 0 1",
        )
        for fen in invalid:
            with self.subTest(fen=fen), self.assertRaises(ValueError):
                board.load_fen(fen)
            self.assertEqual(board.pieces, original)

    def test_fen_input_paste_start_and_metrics(self):
        fen = "4k3/8/8/3p4/8/8/4P3/4K3 b - e3 0 12"
        self.game.spell_setup = True
        self.game.paused = True
        self.assertEqual(self.game.fen_text, DEFAULT_FEN)
        self.click_panel(FEN_INPUT_RECT.center)
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a,
                                             mod=pygame.KMOD_CTRL))
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_v,
                                             mod=pygame.KMOD_CTRL))
        with patch("pygame.scrap.get_text", return_value=fen):
            self.game.handle_events()
        self.assertEqual(self.game.fen_text, fen)
        self.game.draw()
        self.click_panel(SPELL_START_RECT.center)
        self.assertFalse(self.game.spell_setup)
        self.assertTrue(self.game.paused)
        self.assertEqual(len(self.game.board.pieces), 4)
        self.assertEqual(self.game.board.at(3, 3).kind, "P")
        self.assertEqual(self.game.board.at(6, 4).side, "white")
        self.game.save_match_metrics("abandoned", "quit")
        self.assertEqual(json.loads(self.log_path.read_text(encoding="utf-8"))["initial_fen"], fen)

    def test_invalid_input_stays_in_menu_and_reset_restores_default(self):
        self.game.spell_setup = True
        self.game.fen_text = "invalid"
        self.click_panel(SPELL_START_RECT.center)
        self.assertTrue(self.game.spell_setup)
        self.assertIsNone(self.game.metrics)
        self.assertTrue(self.game.fen_error)
        self.assertTrue(self.game.fen_focused)
        self.game.draw()
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a,
                                             mod=pygame.KMOD_CTRL))
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_v,
                                             mod=pygame.KMOD_CTRL))
        with patch("pygame.scrap.get_text", return_value=DEFAULT_FEN):
            self.game.handle_events()
        self.click_panel(SPELL_START_RECT.center)
        self.assertFalse(self.game.spell_setup)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
        self.game.handle_events()
        self.assertEqual(self.game.fen_text, DEFAULT_FEN)

    def test_editing_text_does_not_trigger_setup_shortcuts(self):
        self.game.spell_setup = True
        self.click_panel(FEN_INPUT_RECT.center)
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a,
                                             unicode="a", mod=0))
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1,
                                             unicode="1", mod=0))
        self.game.handle_events()
        self.assertIn("a1", self.game.fen_text)
        self.assertTrue(self.game.auto_advance_enabled)
        self.assertEqual(self.game.selected_spells, [])

    def test_clipboard_failure_is_visible(self):
        self.game.spell_setup = True
        self.click_panel(FEN_INPUT_RECT.center)
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_v,
                                             mod=pygame.KMOD_CTRL))
        with patch("pygame.scrap.get_text", side_effect=pygame.error("indisponivel")):
            self.game.handle_events()
        self.assertIn("Falha ao colar", self.game.fen_error)
        self.assertEqual(self.game.fen_text, DEFAULT_FEN)


class SpellTests(GameTestCase):
    def select_cards(self, *spell_ids):
        self.game.selected_spells = list(spell_ids)
        self.game.start_match()

    def cast(self, spell_id, piece):
        self.game.select_spell(spell_id)
        self.game.spell_click((piece.x, piece.y))

    def test_setup_ui_limits_cards_and_starts_paused(self):
        self.game.spell_setup = True
        self.game.paused = True
        self.game.draw()
        for rect in SPELL_MENU_ROWS:
            self.click_panel(rect.center)
        self.assertEqual(len(self.game.selected_spells), 3)
        self.assertTrue(self.game.spell_setup)
        self.click_panel(SPELL_MENU_ROWS[0].center)
        self.click_panel(SPELL_MENU_ROWS[3].center)
        self.assertEqual(len(self.game.selected_spells), 3)
        self.click_panel(SPELL_START_RECT.center)
        self.assertFalse(self.game.spell_setup)
        self.assertTrue(self.game.paused)
        self.assertEqual(list(self.game.spell_charges.values()), [1, 1, 1])

    def test_auto_advance_setup_toggle_and_restart(self):
        self.game.spell_setup = True
        self.assertTrue(self.game.auto_advance_enabled)
        self.click_panel(AUTO_ADVANCE_RECT.center)
        self.assertFalse(self.game.auto_advance_enabled)
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a))
        self.game.handle_events()
        self.assertTrue(self.game.auto_advance_enabled)
        self.click_panel(AUTO_ADVANCE_RECT.center)
        self.click_panel(SPELL_START_RECT.center)
        self.assertFalse(self.game.auto_advance_enabled)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
        self.game.handle_events()
        self.assertTrue(self.game.spell_setup)
        self.assertTrue(self.game.auto_advance_enabled)

    def test_hotkey_cast_and_restart_returns_to_setup(self):
        piece = self.add("R", "white", 4, 4)
        self.select_cards("haste")
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F1))
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                             pos=cell_center(4, 4)))
        self.game.handle_events()
        self.assertIn("haste", piece.effects)
        self.assertEqual(self.game.spell_charges["haste"], 0)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
        self.game.handle_events()
        self.assertTrue(self.game.spell_setup)
        self.assertEqual(self.game.selected_spells, [])
        self.assertEqual(self.game.spell_charges, {})
        self.assertTrue(all(not p.effects for p in self.game.board.living()))

    def test_cast_paused_freezes_duration_and_cancel_preserves_charge(self):
        piece = self.add("R", "white", 4, 4)
        self.select_cards("shield")
        self.game.paused = True
        self.click_panel(SPELL_CARD_RECTS[0].center)
        self.assertEqual(self.game.spell_targeting, "shield")
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        self.assertTrue(self.game.handle_events())
        self.assertEqual(self.game.spell_charges["shield"], 1)
        self.cast("shield", piece)
        self.assertEqual(piece.effects["shield"][0], 5)
        self.game.update(2)
        self.assertEqual(piece.effects["shield"][0], 5)
        self.game.paused = False
        self.game.update(2)
        self.assertEqual(piece.effects["shield"][0], 3)
        self.game.update(3)
        self.assertNotIn("shield", piece.effects)
        self.assertEqual(self.game.spell_charges["shield"], 0)
        self.game.select_spell("shield")
        self.assertIsNone(self.game.spell_targeting)

    def test_shield_reduces_damage_after_armor(self):
        shooter = self.add("R", "black", 0, 0)
        target = self.add("Q", "white", 4, 4)
        defender = self.add("R", "white", 4, 2)
        self.select_cards("shield")
        self.cast("shield", target)
        shot = Projectile(shooter, target)
        shot.x, shot.y = target.x, target.y
        self.game.projectiles = [shot]
        self.game.update_projectiles(.01)
        self.assertEqual(target.hp, target.max_hp - 6.5)
        defender.alive = False
        self.assertEqual(target.effects["shield"][0], 5)
        self.assertIn("Escudo: 5.0 s", self.game.piece_info_lines(target))

    def test_haste_expires_mid_update_and_preserves_base_speed(self):
        piece = self.add("R", "white", 4, 0)
        self.select_cards("haste")
        with patch.dict(SPELLS["haste"], {"duration": .5, "power": 2}):
            self.cast("haste", piece)
        self.assertTrue(self.game.board.move_piece(piece, (4, 3)))
        self.game.update(1)
        self.assertAlmostEqual(piece.x, cell_center(4, 0)[0] + 180)
        self.assertEqual(piece.speed, 120)
        self.assertNotIn("haste", piece.effects)

    def test_silence_prevents_new_shots_but_not_projectiles_in_flight(self):
        shooter = self.add("R", "black", 4, 0)
        target = self.add("R", "white", 4, 4)
        shooter.cooldown = 0
        shot = Projectile(shooter, target)
        shot.x, shot.y = target.x, target.y
        self.game.projectiles = [shot]
        self.select_cards("silence")
        self.cast("silence", shooter)
        self.game.fire_weapons()
        self.assertEqual(self.game.projectiles, [shot])
        self.game.update_projectiles(.01)
        self.assertEqual(target.hp, target.max_hp - shooter.damage)
        self.game.update_spell_effects(5)
        self.game.fire_weapons()
        self.assertEqual(len(self.game.projectiles), 1)

    def test_diversion_legal_move_clears_orders_and_stays_paused(self):
        enemy = self.add("R", "black", 4, 4)
        self.select_cards("diversion")
        self.game.black_move_queue = [(enemy, (4, 7), False)]
        self.game.paused = True
        self.cast("diversion", enemy)
        self.game.spell_click(cell_center(5, 5))
        self.assertEqual(self.game.spell_charges["diversion"], 1)
        self.assertFalse(enemy.is_moving)
        self.game.spell_click(cell_center(4, 6))
        self.assertEqual(enemy.dest, (4, 6))
        self.assertTrue(enemy.is_moving)
        self.assertEqual(self.game.black_move_queue, [])
        self.assertTrue(self.game.paused)
        self.assertEqual(self.game.spell_charges["diversion"], 0)
        self.game.update(1)
        self.assertEqual((enemy.row, enemy.col), (4, 4))

    def test_diversion_rejects_king_moving_piece_and_reserved_square(self):
        king = self.add("K", "black", 0, 4)
        rook = self.add("R", "black", 4, 0)
        reserver = self.add("N", "white", 2, 0)
        self.assertTrue(self.game.board.move_piece(reserver, (4, 1)))
        self.select_cards("diversion")
        self.cast("diversion", king)
        self.assertIsNone(self.game.spell_target)
        self.game.spell_click((rook.x, rook.y))
        self.game.spell_click(cell_center(4, 1))
        self.assertFalse(rook.is_moving)
        self.assertEqual(self.game.spell_charges["diversion"], 1)

    def test_diversion_does_not_interrupt_black_king_response(self):
        king = self.add("K", "black", 0, 0)
        rook = self.add("R", "black", 1, 0)
        self.game.black_king_response = {"king": king, "phase": "ready_clear",
                                         "piece": rook, "destination": (2, 0)}
        self.select_cards("diversion")
        self.cast("diversion", rook)
        self.assertIsNone(self.game.spell_target)
        self.assertEqual(self.game.spell_charges["diversion"], 1)

    def test_effects_clear_on_promotion(self):
        piece = self.add("P", "white", 0, 4)
        self.select_cards("shield")
        self.cast("shield", piece)
        self.game.promote_pawn(piece, "Q")
        self.assertEqual(piece.effects, {})

    def test_csv_errors_are_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "spells.csv"
            original = (Path(__file__).resolve().parent / "assets" / "spells.csv").read_text(
                encoding="utf-8")
            for content in (original.replace("silence,Silencio", "unknown,Silencio"),
                            original.replace("shield,Escudo", "diversion,Escudo"),
                            original.replace("5,0.5", "5,nan"),
                            original.replace("5,0.5", "5,2"),
                            original.replace("5,1.5", "0,1.5")):
                path.write_text(content, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "spells.csv"):
                    load_spells(path)


class DamageForecastTests(GameTestCase):
    def test_forecast_sums_firing_rates_and_shares_damage_rules(self):
        target = self.add("Q", "white", 4, 4)
        first = self.add("R", "black", 4, 0)
        second = self.add("B", "black", 1, 1)
        first.fire_rate = 2
        second.fire_rate = .5
        aim(first, 4, 4)
        aim(second, 4, 4)
        defender = self.add("R", "white", 4, 3)
        aim(defender, 4, 4)
        self.assertEqual(self.game.board.incoming_damage_rate(target), 26)
        first.x, first.y = cell_center(4, 5)
        aim(first, 4, 4)
        self.assertEqual(self.game.board.incoming_damage_rate(target), 32.5)
        target.effects["shield"] = (5, .5)
        self.assertEqual(self.game.board.incoming_damage_rate(target), 16.25)
        second.effects["silence"] = (5, 1)
        self.assertEqual(self.game.board.incoming_damage_rate(target), 3.25)
        first.is_moving = True
        self.assertEqual(self.game.board.incoming_damage_rate(target), 0)

    def test_armor_comparison_and_king_damage_rule(self):
        target = self.add("Q", "white", 4, 4)
        defender = self.add("R", "white", 4, 3)
        shooter = self.add("Q", "black", 4, 7)
        aim(defender, 4, 4)
        aim(shooter, 4, 4)
        self.assertEqual(self.game.board.incoming_damage_rate(target), 0)
        shooter.kind = "B"
        shooter.x, shooter.y = cell_center(1, 1)
        aim(shooter, 4, 4)
        self.assertEqual(self.game.board.incoming_damage_rate(target), 13)
        shooter.kind = "K"
        shooter.damage = 100
        shooter.x, shooter.y = cell_center(3, 4)
        aim(shooter, 4, 4)
        self.assertEqual(self.game.board.incoming_damage_rate(target), 0)
        defender.alive = False
        self.assertEqual(self.game.board.incoming_damage_rate(target), 100)

    def test_forecast_relocates_piece_and_defenders_without_changing_state(self):
        target = self.add("R", "white", 4, 4)
        defender = self.add("R", "white", 5, 0)
        aim(defender, 5, 5)
        self.add("R", "black", 0, 5)
        old = (target.row, target.col, target.x, target.y, target.is_moving)
        self.assertEqual(self.game.board.damage_rate_at(target, (5, 5)), 0)
        self.assertEqual(self.game.board.damage_rate_at(target, (3, 5)), 13)
        self.assertEqual((target.row, target.col, target.x, target.y, target.is_moving), old)

    def test_castling_forecast_accounts_for_rook_new_position(self):
        king = self.add("K", "white", 7, 4)
        rook = self.add("R", "white", 7, 7)
        self.add("R", "black", 7, 0)
        self.assertEqual(self.game.board.damage_rate_at(king, (7, 6)), 0)
        self.assertEqual((rook.row, rook.col, rook.x, rook.y),
                         (7, 7, *cell_center(7, 7)))

    def test_destination_hover_and_drag_display_forecast(self):
        target = self.add("R", "white", 4, 4)
        self.add("R", "black", 0, 5)
        self.game.selected = target
        with patch.object(self.game, "draw_text") as draw:
            self.game.draw_piece_tooltip(cell_center(4, 5))
            self.assertTrue(any("~13" in call.args[0] for call in draw.call_args_list))
        self.game.selected = None
        self.game.board_drag = {"piece": target, "dragging": True}
        with patch.object(self.game, "draw_text") as draw:
            self.game.draw_piece_tooltip(cell_center(4, 5))
            self.assertTrue(any("~13" in call.args[0] for call in draw.call_args_list))


class PieceTooltipTests(GameTestCase):
    def test_hover_detects_both_sides_and_tracks_moving_piece(self):
        white = self.add("R", "white", 7, 0)
        black = self.add("N", "black", 0, 1)
        self.assertIs(self.game.hovered_piece((white.x, white.y)), white)
        self.assertIs(self.game.hovered_piece((black.x, black.y)), black)
        self.assertTrue(self.game.board.move_piece(black, (2, 2)))
        self.game.update_pieces(.5)
        self.assertIs(self.game.hovered_piece((black.x, black.y)), black)
        self.assertIsNone(self.game.hovered_piece(cell_center(0, 1)))
        black.alive = False
        self.assertIsNone(self.game.hovered_piece((black.x, black.y)))

    def test_tooltip_reports_live_stats_and_defense(self):
        piece = self.add("R", "black", 4, 4)
        defender = self.add("R", "black", 4, 1)
        aim(defender, 4, 4)
        piece.hp = 74
        piece.cooldown = .4
        lines = self.game.piece_info_lines(piece)
        self.assertIn("Torre preta  |  Valor: 5", lines)
        self.assertIn("HP: 74 / 100  |  Dano: 13", lines)
        self.assertIn("Armadura: 13  |  Defensores: 1", lines)
        self.assertIn("Recarga: 0.4 s restante / 1 s", lines)
        self.assertIn("Atacante de valor menor ignora a armadura", lines)
        defender.alive = False
        self.assertIn("Armadura: 0  |  Defensores: 0", self.game.piece_info_lines(piece))

    def test_tooltip_reports_king_immunity_and_knight_jump(self):
        king = self.add("K", "white", 7, 4)
        self.add("R", "white", 7, 0)
        self.assertIn("Rei: nao recebe armadura", self.game.piece_info_lines(king))
        self.assertIn("Armadura: 0  |  Defensores: 0", self.game.piece_info_lines(king))
        self.game.alert_king_damage(king)
        self.assertIn("Sob ataque: pausa tatica",
                      self.game.piece_info_lines(king))
        knight = self.add("N", "black", 0, 1)
        self.assertTrue(self.game.board.move_piece(knight, (2, 2)))
        self.game.update_pieces(.2)
        lines = self.game.piece_info_lines(knight)
        self.assertIn("Em movimento para c6: nao atira nem defende", lines)
        self.assertIn("Em salto: nao pode ser atingido nem defendido", lines)

    def test_tooltip_stays_on_screen_and_does_not_change_selection_or_pause(self):
        piece = self.add("R", "white", 7, 7)
        self.game.selected = piece
        self.game.paused = True
        with patch.object(self.game, "draw_text") as draw_text:
            self.game.draw_piece_tooltip((piece.x, piece.y))
        self.assertTrue(draw_text.called)
        for call in draw_text.call_args_list:
            text, x, y = call.args[:3]
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertLessEqual(x + self.game.small_font.size(text)[0], WIDTH)
            self.assertLessEqual(y + self.game.small_font.get_linesize(), self.game.screen.get_height())
        self.assertIs(self.game.selected, piece)
        self.assertTrue(self.game.paused)

    def test_tooltip_hidden_during_modal_and_drag(self):
        piece = self.add("R", "white", 7, 0)
        position = (piece.x, piece.y)
        with patch.object(self.game, "draw_text") as draw_text:
            self.game.log_open = True
            self.game.draw_piece_tooltip(position)
            self.game.log_open = False
            self.game.promotion_queue = [piece]
            self.game.draw_piece_tooltip(position)
            self.game.promotion_queue = []
            self.game.board_drag = {"piece": piece, "dragging": True}
            self.game.draw_piece_tooltip(position)
            draw_text.assert_not_called()


class MovementTests(GameTestCase):
    def test_white_pawn_promotion_choices_restore_status_and_preserve_identity(self):
        for index, kind in enumerate(("Q", "R", "B", "N")):
            with self.subTest(kind=kind):
                self.game.board.pieces = []
                self.game.move_queue = []
                self.game.active_white_order = None
                self.game.promotion_queue = []
                self.game.paused = False
                pawn = self.add("P", "white", 1, 3)
                pawn.hp = pawn.max_hp / 2
                pawn.cooldown = pawn.fire_rate / 2 + 1
                shot = Projectile(pawn, self.add("R", "black", 3, 5))
                self.assertTrue(self.game.board.move_piece(pawn, (0, 3)))
                self.game.update_pieces(1)
                self.assertTrue(self.game.paused)
                self.assertEqual(self.game.promotion_queue, [pawn])
                pawn.flash = .1
                self.game.draw()
                pygame.event.clear()
                pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                                     pos=PROMOTION_BOXES[index].center))
                self.game.handle_events()
                self.assertFalse(self.game.paused)
                self.assertIs(self.game.board.at(0, 3), pawn)
                self.assertEqual(pawn.kind, kind)
                self.assertEqual((pawn.max_hp, pawn.damage, pawn.projectile_speed,
                                  pawn.fire_rate), PIECE_STATS[kind])
                self.assertEqual(pawn.hp, pawn.max_hp)
                self.assertEqual(pawn.cooldown, 0)
                self.assertEqual(pawn.flash, 0)
                self.assertTrue(pawn.has_moved)
                self.assertEqual(shot.owner_kind, "P")
                self.assertEqual(shot.damage, PIECE_STATS["P"][1])
                self.assertIn("promovido", self.game.game_log[-1])

    def test_black_pawn_promotes_to_queen_automatically(self):
        pawn = self.add("P", "black", 6, 3)
        pawn.hp = 10
        pawn.cooldown = 10
        pawn.flash = 2
        self.assertTrue(self.game.board.move_piece(pawn, (7, 3)))
        self.game.update_pieces(1)
        self.assertEqual(pawn.kind, "Q")
        self.assertEqual(pawn.hp, pawn.max_hp)
        self.assertEqual(pawn.cooldown, 0)
        self.assertEqual(pawn.flash, 0)
        self.assertTrue(pawn.has_moved)
        self.assertFalse(self.game.paused)
        self.assertFalse(self.game.promotion_queue)
        self.assertIn("Peao preto promovido", self.game.game_log[-1])

    def test_projectile_target_remains_after_promotion(self):
        pawn = self.add("P", "white", 1, 3)
        shooter = self.add("R", "black", 3, 5)
        shot = Projectile(shooter, pawn)
        self.assertTrue(self.game.board.move_piece(pawn, (0, 3)))
        self.game.update_pieces(1)
        self.game.choose_promotion("R")
        self.assertIs(shot.target, pawn)
        shot.x, shot.y = pawn.x, pawn.y
        self.game.projectiles = [shot]
        self.game.update_projectiles(.01)
        self.assertEqual(pawn.hp, pawn.max_hp - shooter.damage)

    def test_promotion_pauses_before_followup_and_rejects_space(self):
        pawn = self.add("P", "white", 1, 3)
        self.game.enqueue_player_move(pawn, (0, 3))
        self.tick(20)
        self.assertTrue(self.game.paused)
        self.assertEqual(self.game.promotion_queue, [pawn])
        position = pawn.x, pawn.y
        self.tick(20)
        self.assertEqual((pawn.x, pawn.y), position)
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
        self.game.handle_events()
        self.assertTrue(self.game.paused)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_4))
        self.game.handle_events()
        self.assertEqual(pawn.kind, "N")
        self.assertFalse(self.game.paused)

    def test_simultaneous_promotions_wait_for_each_choice(self):
        first = self.add("P", "white", 1, 2)
        second = self.add("P", "white", 1, 4)
        self.assertTrue(self.game.board.move_piece(first, (0, 2)))
        self.assertTrue(self.game.board.move_piece(second, (0, 4)))
        self.game.update_pieces(1)
        self.assertEqual(self.game.promotion_queue, [first, second])
        self.game.choose_promotion("R")
        self.assertTrue(self.game.paused)
        self.game.choose_promotion("B")
        self.assertFalse(self.game.paused)
        self.assertEqual((first.kind, second.kind), ("R", "B"))

    def test_promotion_does_not_override_king_alert_pause(self):
        king = self.add("K", "white", 6, 0)
        pawn = self.add("P", "white", 1, 4)
        self.game.alert_king_damage(king)
        self.assertTrue(self.game.board.move_piece(pawn, (0, 4)))
        self.game.update_pieces(1)
        self.game.choose_promotion("Q")
        self.assertTrue(self.game.paused)
        self.assertIs(self.game.king_alert["king"], king)

    def test_move_sound_only_on_successful_arrival(self):
        rook = self.add("R", "white", 7, 0)
        with patch.object(self.game, "play_sound") as play:
            self.assertTrue(self.game.board.move_piece(rook, (7, 1)))
            self.game.update_pieces(.1)
            play.assert_not_called()
            self.game.update_pieces(1)
            play.assert_called_once_with("move")
            self.game.update_pieces(.1)
            play.assert_called_once_with("move")

    def test_move_sound_only_at_final_queued_destination_for_both_sides(self):
        for side, row in (("white", 7), ("black", 0)):
            with self.subTest(side=side):
                self.game.board.pieces = []
                self.game.move_queue = []
                self.game.black_move_queue = []
                self.game.active_white_order = None
                rook = self.add("R", side, row, 0)
                queue = self.game.move_queue if side == "white" else self.game.black_move_queue
                queue.append((rook, (row, 3), False))
                start = (self.game.start_next_queued_move if side == "white"
                         else self.game.start_black_capture_moves)
                with patch.object(self.game, "play_sound") as play:
                    for column in (1, 2, 3):
                        start()
                        self.game.update_pieces(1)
                        self.assertEqual((rook.row, rook.col), (row, column))
                        self.assertEqual(play.call_count, int(column == 3))
                    play.assert_called_once_with("move")

    def test_move_sound_waits_through_blocking_and_plays_after_order_cancelled(self):
        rook = self.add("R", "white", 7, 0)
        blocker = self.add("P", "black", 7, 2)
        self.game.move_queue = [(rook, (7, 4), False)]
        with patch.object(self.game, "play_sound") as play:
            self.game.start_next_queued_move()
            self.game.update_pieces(1)
            self.game.start_next_queued_move()
            self.assertFalse(rook.is_moving)
            play.assert_not_called()
            blocker.alive = False
            self.game.start_next_queued_move()
            self.game.move_queue.clear()
            self.game.update_pieces(1)
            play.assert_called_once_with("move")

    def test_move_sound_not_played_for_collision(self):
        rook = self.add("R", "white", 7, 0)
        self.assertTrue(self.game.board.move_piece(rook, (7, 1)))
        self.add("P", "black", 7, 1)
        with patch.object(self.game, "play_sound") as play:
            self.game.update_pieces(1)
            play.assert_not_called()
        self.assertFalse(rook.is_moving)

    def test_castling_move_sound_plays_when_each_piece_arrives(self):
        king = self.add("K", "white", 7, 4)
        self.add("R", "white", 7, 7)
        self.game.move_queue = [(king, (7, 6), False)]
        self.game.start_next_queued_move()
        with patch.object(self.game, "play_sound") as play:
            self.game.update_pieces(2)
            self.assertEqual([call.args for call in play.call_args_list],
                             [("move",), ("move",)])

    def test_blocked_order_timer_freezes_on_pause_and_clears_after_release(self):
        rook = self.add("R", "white", 7, 0)
        blocker = self.add("P", "black", 7, 1)
        self.order(rook, (7, 3))
        order = self.game.move_queue[0]
        self.game.draw_panel()
        self.assertEqual(self.game.blocked_order_seconds(order), 0)
        self.tick(45)
        self.assertEqual(self.game.blocked_order_seconds(order), 2)
        self.game.paused = True
        self.tick(50)
        self.assertEqual(self.game.blocked_order_seconds(order), 2)
        blocker.alive = False
        self.game.draw_panel()
        self.assertIsNone(self.game.blocked_order_seconds(order))
        self.game.paused = False
        self.tick(60)
        self.assertEqual((rook.row, rook.col), (7, 3))
        self.assertFalse(self.game.move_queue)

    def test_reserved_destination_is_marked_blocked_and_other_order_runs(self):
        black = self.add("R", "black", 4, 2)
        knight = self.add("N", "white", 6, 3)
        pawn = self.add("P", "white", 6, 6)
        self.assertTrue(self.game.board.move_piece(black, (4, 4)))
        self.game.enqueue_player_move(knight, (4, 4))
        self.game.enqueue_player_move(pawn, (5, 6))
        blocked = next(order for order in self.game.move_queue if order[0] is knight)
        self.game.refresh_blocked_orders()
        self.assertEqual(self.game.blocked_order_seconds(blocked), 0)
        self.assertTrue(pawn.is_moving)
        self.assertFalse(knight.is_moving)
        self.game.draw_panel()
        self.assertIsNotNone(self.game.blocked_order_seconds(blocked))

    def test_blocked_timers_use_order_identity_and_ignore_later_same_piece(self):
        rook = self.add("R", "white", 7, 0)
        self.add("P", "black", 7, 1)
        first = (rook, (7, 2), False)
        duplicate = tuple([rook, (7, 2), False])
        self.assertIsNot(first, duplicate)
        self.game.move_queue = [first, duplicate]
        self.game.refresh_blocked_orders()
        self.assertEqual(self.game.blocked_order_seconds(first), 0)
        self.assertIsNone(self.game.blocked_order_seconds(duplicate))
        self.game.elapsed += 3
        self.game.move_queue.pop(0)
        self.game.refresh_blocked_orders()
        self.assertIsNone(self.game.blocked_order_seconds(first))
        self.assertEqual(self.game.blocked_order_seconds(duplicate), 0)

    def test_move_patterns_cover_all_piece_types_and_castling(self):
        examples = {
            "R": ((4, 6), (5, 5)), "B": ((5, 5), (4, 6)),
            "Q": ((5, 5), (6, 5)), "N": ((6, 5), (5, 5)),
            "K": ((5, 5), (6, 4)), "P": ((3, 4), (2, 5)),
        }
        for kind, (valid, invalid) in examples.items():
            with self.subTest(kind=kind):
                piece = Piece(kind, "white", 4, 4)
                self.assertTrue(self.game.board.valid_move_pattern(piece, (4, 4), valid, False))
                self.assertFalse(self.game.board.valid_move_pattern(piece, (4, 4), invalid, False))
        king = Piece("K", "white", 7, 4)
        self.assertTrue(self.game.board.valid_move_pattern(king, (7, 4), (7, 6), False))
        self.assertFalse(self.game.board.valid_move_pattern(king, (7, 4), (7, 6), True))
        pawn = Piece("P", "black", 1, 4)
        self.assertTrue(self.game.board.valid_move_pattern(pawn, (1, 4), (3, 4), False))
        self.assertFalse(self.game.board.valid_move_pattern(pawn, (1, 4), (3, 4), True))
        self.assertTrue(self.game.board.valid_move_pattern(pawn, (1, 4), (2, 5), False))
        self.assertFalse(self.game.board.valid_move_pattern(pawn, (1, 4), (0, 4), False))

    def test_invalid_drag_is_rejected_without_affecting_other_orders(self):
        for kind, origin, destination in (("R", (7, 0), (6, 1)),
                                          ("P", (6, 4), (4, 5))):
            with self.subTest(kind=kind):
                self.game.board.pieces = []
                self.game.move_queue = []
                piece = self.add(kind, "white", *origin)
                self.game.start_board_drag(cell_center(*origin))
                self.game.board_drag["dragging"] = True
                self.game.finish_board_drag(cell_center(*destination))
                self.assertFalse(self.game.move_queue)
                self.assertFalse(piece.is_moving)
                self.assertIn("invalido", self.game.message)

    def test_queued_orders_use_projected_origin_and_invalidated_orders_are_discarded(self):
        rook = self.add("R", "white", 7, 0)
        self.add("P", "black", 7, 1)
        self.game.enqueue_player_move(rook, (7, 3))
        self.game.enqueue_player_move(rook, (5, 3))
        self.assertEqual([order[1] for order in self.game.move_queue], [(7, 3), (5, 3)])
        self.game.move_queue.pop(0)
        self.game.start_next_queued_move()
        self.assertFalse(self.game.move_queue)
        self.assertIn("descartada", self.game.message)

    def test_automatic_order_with_nonstandard_direct_pattern_is_preserved(self):
        rook = self.add("R", "white", 7, 0)
        self.game.move_queue = [(rook, (5, 2), True)]
        self.game.start_next_queued_move()
        self.assertTrue(rook.is_moving)
        self.assertEqual(self.game.move_queue[0][1], (5, 2))

    def test_rook_advances_and_resumes_after_blocker_leaves(self):
        rook = self.add("R", "white", 7, 0)
        blocker = self.add("P", "black", 7, 3)
        other = self.add("P", "white", 6, 6)
        self.order(rook, (7, 5))
        self.order(other, (5, 6))
        self.tick(100)
        self.assertEqual((rook.row, rook.col), (7, 2))
        self.assertFalse(rook.is_moving)
        self.assertEqual(len(self.game.move_queue), 1)
        self.assertEqual((other.row, other.col), (5, 6))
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
        self.click_panel((PANEL_X + 25, QUEUE_FIRST_Y + 5))
        self.assertFalse(self.game.move_queue)

    def test_blocked_order_yields_then_regains_priority(self):
        rook = self.add("R", "white", 7, 0)
        blocker = self.add("P", "white", 7, 2)
        other = self.add("P", "white", 6, 6)
        self.order(rook, (7, 4))
        self.order(blocker, (6, 2))
        self.order(other, (5, 6))
        for _ in range(100):
            self.tick()
            if (blocker.row, blocker.col) == (6, 2):
                break
        self.assertEqual((rook.row, rook.col), (7, 1))
        self.assertEqual((blocker.row, blocker.col), (6, 2))
        self.assertFalse(other.is_moving)
        self.assertIs(self.game.active_white_order[0], rook)
        self.tick(100)
        self.assertEqual((rook.row, rook.col), (7, 4))
        self.assertEqual((other.row, other.col), (5, 6))

    def test_reorder_pending_while_nonfirst_priority_is_active(self):
        rook = self.add("R", "white", 7, 0)
        self.add("P", "black", 7, 1)
        pawn = self.add("P", "white", 6, 4)
        bishop = self.add("B", "white", 7, 7)
        self.order(rook, (7, 3))
        self.order(pawn, (5, 4))
        self.order(bishop, (5, 5))
        self.assertIs(self.game.active_white_order[0], pawn)
        x = PANEL_X + 25
        self.drag_panel((x, QUEUE_FIRST_Y + 2 * QUEUE_ROW_HEIGHT + 5),
                        (x, QUEUE_FIRST_Y + QUEUE_ROW_HEIGHT + 5))
        self.assertEqual([o[0] for o in self.game.move_queue], [bishop, rook, pawn])
        self.assertIs(self.game.active_white_order[0], pawn)
        self.game.draw()
        self.click_panel((x, QUEUE_FIRST_Y + QUEUE_ROW_HEIGHT + 5))
        self.assertEqual([o[0] for o in self.game.move_queue], [rook, pawn])

    def test_blocked_order_does_not_allow_later_move_of_same_piece(self):
        rook = self.add("R", "white", 7, 0)
        self.add("P", "black", 7, 1)
        other = self.add("P", "white", 6, 4)
        self.game.move_queue = [(rook, (7, 3), False), (rook, (6, 0), False),
                                (other, (5, 4), False)]
        self.game.start_next_queued_move()
        self.assertFalse(rook.is_moving)
        self.assertTrue(other.is_moving)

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

    def test_auto_advance_setting_applies_to_kills_by_both_sides(self):
        for enabled in (True, False):
            for side in ("white", "black"):
                with self.subTest(enabled=enabled, side=side):
                    self.game.board.pieces = []
                    self.game.move_queue = []
                    self.game.black_move_queue = []
                    self.game.auto_advance_enabled = enabled
                    shooter = self.add("R", side, 4, 0)
                    enemy_side = "black" if side == "white" else "white"
                    victim = self.add("P", enemy_side, 4, 3)
                    victim.hp = 1
                    manual = (shooter, (3, 0), False)
                    queue = self.game.move_queue if side == "white" else self.game.black_move_queue
                    queue.append(manual)
                    shot = Projectile(shooter, victim)
                    shot.x, shot.y = victim.x, victim.y
                    self.game.projectiles = [shot]
                    self.game.update_projectiles(.01)
                    self.assertFalse(victim.alive)
                    self.assertEqual(queue, ([(shooter, (4, 3), True), manual]
                                             if enabled else [manual]))
                    self.assertTrue(any("abateu" in entry for entry in self.game.game_log))

    def test_capture_advance_priority_waits_for_active_move_without_teleport(self):
        active = self.add("R", "white", 7, 0)
        waiting = self.add("P", "white", 6, 4)
        shooter = self.add("R", "white", 4, 0)
        victim = self.add("P", "black", 4, 3)
        self.order(active, (7, 1))
        self.order(waiting, (5, 4))
        active_order = self.game.active_white_order
        victim.hp = 1
        projectile = Projectile(shooter, victim)
        projectile.x, projectile.y = victim.x, victim.y
        self.game.projectiles = [projectile]
        self.game.update_projectiles(.01)
        self.assertIs(self.game.active_white_order, active_order)
        self.assertEqual((shooter.x, shooter.y), cell_center(4, 0))
        self.assertFalse(shooter.is_moving)
        self.assertEqual([o[0] for o in self.game.move_queue], [active, shooter, waiting])
        self.tick(18)
        self.assertTrue(shooter.is_moving)
        self.assertFalse(waiting.is_moving)
        self.assertEqual((shooter.row, shooter.col), (4, 0))
        self.tick(100)
        self.assertEqual((shooter.row, shooter.col), (4, 3))
        self.assertEqual((waiting.row, waiting.col), (5, 4))

    def test_capture_priority_fifo_and_reordering_stays_within_priority(self):
        first = self.add("R", "white", 7, 0)
        second = self.add("R", "white", 7, 2)
        manual_piece = self.add("P", "white", 6, 4)
        manual = (manual_piece, (5, 4), False)
        self.game.move_queue = [manual]
        self.game.enqueue_capture_advance(first, (6, 0))
        self.game.enqueue_capture_advance(second, (6, 2))
        self.assertEqual([o[0] for o in self.game.move_queue], [first, second, manual_piece])
        x = PANEL_X + 25
        self.drag_panel((x, QUEUE_FIRST_Y + 5),
                        (x, QUEUE_FIRST_Y + 2 * QUEUE_ROW_HEIGHT + 5))
        self.assertEqual([o[0] for o in self.game.move_queue], [first, second, manual_piece])
        self.assertIn("prioridade", self.game.message)
        self.drag_panel((x, QUEUE_FIRST_Y + QUEUE_ROW_HEIGHT + 5),
                        (x, QUEUE_FIRST_Y + 5))
        self.assertEqual([o[0] for o in self.game.move_queue], [second, first, manual_piece])
        self.click_panel((x, QUEUE_FIRST_Y + 5))
        self.assertEqual([o[0] for o in self.game.move_queue], [first, manual_piece])

    def test_black_capture_advance_precedes_pending_order_for_same_piece(self):
        rook = self.add("R", "black", 0, 0)
        self.game.black_move_queue = [(rook, (0, 3), False)]
        self.game.enqueue_capture_advance(rook, (2, 0))
        self.assertEqual([o[1] for o in self.game.black_move_queue], [(2, 0), (0, 3)])
        self.game.start_black_capture_moves()
        self.assertEqual(rook.dest, (1, 0))

    def test_blocked_priority_order_yields_to_another_piece(self):
        rook = self.add("R", "white", 7, 0)
        self.add("P", "black", 7, 1)
        self.add("P", "black", 6, 0)
        pawn = self.add("P", "white", 6, 4)
        self.game.move_queue = [(pawn, (5, 4), False)]
        self.game.enqueue_capture_advance(rook, (7, 1))
        self.game.start_next_queued_move()
        self.assertFalse(rook.is_moving)
        self.assertTrue(pawn.is_moving)
        self.assertIs(self.game.move_queue[0][0], rook)

    def test_castling_still_moves_king_and_rook(self):
        king = self.add("K", "white", 7, 4)
        rook = self.add("R", "white", 7, 7)
        self.order(king, (7, 6))
        self.tick(50)
        self.assertEqual((king.row, king.col), (7, 6))
        self.assertEqual((rook.row, rook.col), (7, 5))
        self.assertFalse(self.game.move_queue)

    def test_queued_castling_rechecks_threats_before_execution(self):
        king = self.add("K", "white", 7, 4)
        rook = self.add("R", "white", 7, 7)
        self.game.move_queue = [(king, (7, 6), False)]
        enemy = self.add("R", "black", 0, 5)
        self.game.start_next_queued_move()
        self.assertFalse(king.is_moving or rook.is_moving)
        self.assertEqual(len(self.game.move_queue), 1)
        enemy.alive = False
        self.game.start_next_queued_move()
        self.assertTrue(king.is_moving and rook.is_moving)

    def test_king_order_waits_for_threat_to_clear_for_both_sides(self):
        for side in ("white", "black"):
            with self.subTest(side=side):
                self.game.board.pieces = []
                self.game.move_queue = []
                self.game.black_move_queue = []
                self.game.active_white_order = None
                king = self.add("K", side, 4, 4)
                queue = self.game.move_queue if side == "white" else self.game.black_move_queue
                queue.append((king, (3, 5), False))
                enemy = self.add("R", "black" if side == "white" else "white", 0, 5)
                aim(enemy, 3, 5)
                start = (self.game.start_next_queued_move if side == "white"
                         else self.game.start_black_capture_moves)
                start()
                self.assertFalse(king.is_moving)
                self.assertEqual(len(queue), 1)
                enemy.alive = False
                start()
                self.assertTrue(king.is_moving)

    def test_king_continues_if_threat_appears_after_move_starts(self):
        king = self.add("K", "white", 4, 4)
        self.assertTrue(self.game.board.move_piece(king, (3, 5)))
        self.add("R", "black", 0, 5)
        self.game.update_pieces(2)
        self.assertFalse(king.is_moving)
        self.assertEqual((king.row, king.col), (3, 5))

    def test_white_king_threatened_order_reports_waiting(self):
        king = self.add("K", "white", 4, 4)
        self.add("R", "black", 0, 5)
        self.game.enqueue_player_move(king, (3, 5))
        self.assertFalse(king.is_moving)
        self.assertEqual(len(self.game.move_queue), 1)
        self.assertIn("ameacado", self.game.message)

    def test_white_king_order_waits_if_escape_becomes_threatened(self):
        king = self.add("K", "white", 4, 4)
        ally = self.add("R", "white", 7, 0)
        self.assertTrue(self.game.board.move_piece(ally, (7, 1)))
        self.game.alert_king_damage(king)
        self.game.enqueue_player_move(king, (3, 5))
        self.add("R", "black", 0, 5)
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
        self.game.handle_events()
        self.tick(30)
        self.assertFalse(self.game.paused)
        self.assertFalse(king.is_moving)
        self.assertEqual(self.game.move_queue[0][1], (3, 5))

    def test_head_on_collision_stops_both_without_damage(self):
        white = self.add("R", "white", 4, 0)
        black = self.add("R", "black", 4, 2)
        self.assertTrue(self.game.board.move_piece(white, (4, 2)))
        self.assertTrue(self.game.board.move_piece(black, (4, 0)))
        for _ in range(20):
            self.game.update_pieces(.05)
        self.assertFalse(white.is_moving or black.is_moving)
        self.assertEqual((white.row, white.col), (4, 0))
        self.assertEqual((black.row, black.col), (4, 2))
        self.assertTrue(white.alive and black.alive)
        self.assertEqual(white.hp, white.max_hp)
        self.assertEqual(black.hp, black.max_hp)

    def test_bishops_pass_close_on_distinct_squares(self):
        first = self.add("B", "white", 2, 2)
        second = self.add("B", "black", 2, 3)
        self.assertTrue(self.game.board.move_piece(first, (3, 3)))
        self.assertTrue(self.game.board.move_piece(second, (3, 2)))
        for _ in range(25):
            self.game.update_pieces(.05)
        self.assertEqual((first.row, first.col), (3, 3))
        self.assertEqual((second.row, second.col), (3, 2))
        self.assertFalse(first.is_moving or second.is_moving)

    def test_first_bishop_reserves_square_and_other_waits_until_it_leaves(self):
        for first_side in ("white", "black"):
            with self.subTest(first_side=first_side):
                self.game.board.pieces = []
                self.game.move_queue = []
                self.game.black_move_queue = []
                self.game.active_white_order = None
                white = self.add("B", "white", 5, 3)
                black = self.add("B", "black", 3, 5)
                first = white if first_side == "white" else black
                second = black if first_side == "white" else white
                self.game.move_queue.append((white, (4, 4), False))
                self.game.black_move_queue.append((black, (4, 4), False))
                start_first = (self.game.start_next_queued_move if first_side == "white"
                               else self.game.start_black_capture_moves)
                start_second = (self.game.start_black_capture_moves if first_side == "white"
                                else self.game.start_next_queued_move)
                start_first()
                start_second()
                self.assertTrue(first.is_moving)
                self.assertFalse(second.is_moving)
                second_origin = (second.x, second.y)
                self.tick(40)
                self.assertEqual((first.row, first.col), (4, 4))
                self.assertFalse(second.is_moving)
                self.assertEqual((second.x, second.y), second_origin)
                self.assertTrue(self.game.board.move_piece(first, (5, 5)))
                self.tick(80)
                self.assertEqual((first.row, first.col), (5, 5))
                self.assertEqual((second.row, second.col), (4, 4))
                self.assertFalse(second.is_moving)

    def test_reservation_released_on_interruption_or_destruction(self):
        for outcome in ("interrupted", "destroyed"):
            with self.subTest(outcome=outcome):
                self.game.board.pieces = []
                first = self.add("R", "black", 4, 0)
                second = self.add("R", "white", 4, 2)
                self.assertTrue(self.game.board.move_piece(first, (4, 1)))
                self.assertFalse(self.game.board.move_piece(second, (4, 1)))
                if outcome == "destroyed":
                    self.game.remove_piece(first, impact=False)
                else:
                    self.add("P", "black", 4, 1)
                    self.game.update_pieces(1)
                    self.game.board.at(4, 1).alive = False
                self.assertTrue(self.game.board.move_piece(second, (4, 1)))

    def test_castling_respects_both_destination_reservations(self):
        for reserved in ((7, 5), (7, 6)):
            with self.subTest(reserved=reserved):
                self.game.board.pieces = []
                king = self.add("K", "white", 7, 4)
                rook = self.add("R", "white", 7, 7)
                enemy = self.add("R", "black", 5, reserved[1])
                self.assertTrue(self.game.board.move_piece(enemy, reserved))
                self.assertFalse(self.game.board.move_piece(king, (7, 6)))
                self.assertFalse(king.is_moving or rook.is_moving)
                self.assertFalse(king.has_moved or rook.has_moved)

    def test_knight_reserves_landing_square_during_jump(self):
        knight = self.add("N", "black", 2, 3)
        rook = self.add("R", "white", 4, 0)
        self.assertTrue(self.game.board.move_piece(knight, (4, 4)))
        self.game.update_pieces(.1)
        self.assertTrue(knight.is_airborne_knight())
        self.assertFalse(self.game.board.move_piece(rook, (4, 4)))

    def test_collision_with_stationary_ally_does_not_deal_damage(self):
        rook = self.add("R", "white", 7, 0)
        self.assertTrue(self.game.board.move_piece(rook, (7, 1)))
        ally = self.add("P", "white", 7, 1)
        for _ in range(20):
            self.game.update_pieces(.05)
        self.assertFalse(rook.is_moving)
        self.assertEqual((rook.row, rook.col), (7, 0))
        self.assertTrue(rook.alive and ally.alive)
        self.assertEqual(ally.hp, ally.max_hp)

    def test_knight_ignores_intermediate_collision_but_not_landing(self):
        knight = self.add("N", "white", 7, 1)
        self.assertTrue(self.game.board.move_piece(knight, (5, 2)))
        intermediate = self.add("P", "black", 6, 1)
        self.tick(10)
        self.assertTrue(knight.is_moving)
        landing = self.add("P", "black", 5, 2)
        self.tick(50)
        self.assertFalse(knight.is_moving)
        self.assertEqual((knight.row, knight.col), (7, 1))
        self.assertTrue(intermediate.alive and landing.alive)

    def test_pawn_last_hit_advances_diagonally(self):
        pawn = self.add("P", "white", 6, 1)
        target = self.add("P", "black", 5, 2)
        target.hp = 1
        projectile = Projectile(pawn, target)
        projectile.x, projectile.y = target.x, target.y
        self.game.projectiles = [projectile]
        self.game.update_projectiles(.01)
        self.tick(60)
        self.assertEqual((pawn.row, pawn.col), (5, 2))
        self.assertFalse(self.game.move_queue)


class BoardRulesTests(unittest.TestCase):
    def setUp(self):
        self.board = Board()
        self.board.pieces = []

    def add(self, kind, side, row, col):
        piece = Piece(kind, side, row, col)
        self.board.pieces.append(piece)
        return piece

    def test_initial_setup(self):
        board = Board()
        self.assertEqual(len(board.living()), 32)
        for side, back, pawns in (("white", 7, 6), ("black", 0, 1)):
            self.assertEqual("".join(board.at(back, col).kind for col in range(8)), "RNBQKBNR")
            self.assertTrue(all(board.at(pawns, col).kind == "P"
                                and board.at(pawns, col).side == side for col in range(8)))

    def test_legal_moves_for_every_piece(self):
        directions = {
            "R": [(1, 0), (-1, 0), (0, 1), (0, -1)],
            "B": [(1, 1), (1, -1), (-1, 1), (-1, -1)],
        }
        directions["Q"] = directions["R"] + directions["B"]
        for kind in ("R", "B", "Q", "K", "N"):
            with self.subTest(kind=kind):
                self.board.pieces = []
                piece = self.add(kind, "white", 3, 3)
                if kind == "N":
                    offsets = [(2, 1), (2, -1), (-2, 1), (-2, -1),
                               (1, 2), (1, -2), (-1, 2), (-1, -2)]
                    expected = {(3 + dr, 3 + dc) for dr, dc in offsets}
                else:
                    rays = directions["Q"] if kind == "K" else directions[kind]
                    expected = {(3 + dr * n, 3 + dc * n)
                                for dr, dc in rays for n in range(1, 2 if kind == "K" else 8)
                                if 0 <= 3 + dr * n < 8 and 0 <= 3 + dc * n < 8}
                self.assertEqual(set(self.board.legal_moves(piece)), expected)
                piece.is_moving = True
                self.assertEqual(self.board.legal_moves(piece), [])
                piece.is_moving = False
                piece.alive = False
                self.assertEqual(self.board.legal_moves(piece), [])

    def test_pawn_direction_double_step_and_captures(self):
        for side, row, direction in (("white", 6, -1), ("black", 1, 1)):
            with self.subTest(side=side):
                self.board.pieces = []
                pawn = self.add("P", side, row, 3)
                enemy = self.add("P", "black" if side == "white" else "white", row + direction, 2)
                self.add("P", side, row + direction, 4)
                self.assertEqual(set(self.board.legal_moves(pawn)),
                                 {(row + direction, 3), (row + 2 * direction, 3),
                                  (enemy.row, enemy.col)})
                pawn.has_moved = True
                self.assertNotIn((row + 2 * direction, 3), self.board.legal_moves(pawn))
                self.add("R", side, row + direction, 3)
                self.assertNotIn((row + direction, 3), self.board.legal_moves(pawn))

    def test_sliding_pieces_stop_at_first_piece(self):
        rook = self.add("R", "white", 3, 3)
        self.add("P", "white", 3, 5)
        self.add("P", "black", 1, 3)
        moves = set(self.board.legal_moves(rook))
        self.assertIn((3, 4), moves)
        self.assertNotIn((3, 5), moves)
        self.assertNotIn((3, 6), moves)
        self.assertIn((1, 3), moves)
        self.assertNotIn((0, 3), moves)
        self.assertFalse(self.board.move_piece(rook, (3, 6)))

    def test_knight_jumps_over_blockers(self):
        knight = self.add("N", "white", 3, 3)
        self.add("P", "white", 4, 3)
        self.add("P", "white", 4, 4)
        self.assertIn((5, 4), self.board.legal_moves(knight))

    def test_castling_conditions_and_sides(self):
        for side, row, rook_col, king_col, rook_target in (
                ("white", 7, 0, 2, 3), ("white", 7, 7, 6, 5),
                ("black", 0, 0, 2, 3), ("black", 0, 7, 6, 5)):
            with self.subTest(side=side, rook_col=rook_col):
                self.board.pieces = []
                king = self.add("K", side, row, 4)
                rook = self.add("R", side, row, rook_col)
                destination = (row, king_col)
                self.assertIn(destination, self.board.legal_moves(king))
                rook.has_moved = True
                self.assertNotIn(destination, self.board.legal_moves(king))
                rook.has_moved = False
                king.has_moved = True
                self.assertNotIn(destination, self.board.legal_moves(king))
                king.has_moved = False
                blocker = self.add("P", side, row, 3 if rook_col == 0 else 5)
                self.assertNotIn(destination, self.board.legal_moves(king))
                blocker.alive = False
                self.assertTrue(self.board.move_piece(king, destination))
                self.assertEqual(rook.dest, (row, rook_target))
                self.assertTrue(rook.is_moving and king.is_moving)

    def test_castling_rejects_attacked_start_transit_and_destination(self):
        for side, row, enemy_side, enemy_row in (
                ("white", 7, "black", 0), ("black", 0, "white", 7)):
            for rook_col, king_col, columns in (
                    (0, 2, (4, 3, 2)), (7, 6, (4, 5, 6))):
                for column in columns:
                    with self.subTest(side=side, rook_col=rook_col, attacked=column):
                        self.board.pieces = []
                        king = self.add("K", side, row, 4)
                        rook = self.add("R", side, row, rook_col)
                        self.add("R", enemy_side, enemy_row, column)
                        destination = (row, king_col)
                        self.assertNotIn(destination, self.board.legal_moves(king))
                        self.assertFalse(self.board.move_piece(king, destination))
                        self.assertFalse(king.has_moved or rook.has_moved)
                        self.assertFalse(king.is_moving or rook.is_moving)

    def test_castling_detects_each_piece_type_and_empty_pawn_attack(self):
        for kind, location in (("P", (6, 4)), ("N", (5, 4)), ("B", (5, 3)),
                               ("Q", (5, 5)), ("K", (6, 5))):
            with self.subTest(kind=kind):
                self.board.pieces = []
                king = self.add("K", "white", 7, 4)
                self.add("R", "white", 7, 7)
                attacker = self.add(kind, "black", *location)
                aim(attacker, 7, 5)
                self.assertIsNone(self.board.at(7, 5))
                self.assertNotIn((7, 6), self.board.legal_moves(king))

    def test_castling_allows_blocked_attack_and_attacked_rook_square(self):
        king = self.add("K", "white", 7, 4)
        self.add("R", "white", 7, 0)
        self.add("R", "black", 0, 3)
        blocker = self.add("P", "white", 4, 3)
        self.add("R", "black", 0, 1)
        self.assertIn((7, 2), self.board.legal_moves(king))
        blocker.alive = False
        self.assertNotIn((7, 2), self.board.legal_moves(king))

    def test_castling_threats_follow_current_position_of_moving_piece(self):
        king = self.add("K", "white", 7, 4)
        self.add("R", "white", 7, 7)
        enemy = self.add("N", "black", 2, 0)
        enemy.is_moving = True
        enemy.dest = (4, 4)
        enemy.x, enemy.y = cell_center(5, 4)
        self.assertNotIn((7, 6), self.board.legal_moves(king))
        enemy.x, enemy.y = cell_center(2, 0)
        self.assertIn((7, 6), self.board.legal_moves(king))

    def test_castling_requires_rook_to_be_stationary(self):
        king = self.add("K", "white", 7, 4)
        rook = self.add("R", "white", 7, 7)
        rook.is_moving = True
        self.assertNotIn((7, 6), self.board.legal_moves(king))
        self.assertFalse(self.board.move_piece(king, (7, 6)))

    def test_king_cannot_move_to_attacked_squares_for_either_side(self):
        for side in ("white", "black"):
            enemy = "black" if side == "white" else "white"
            pawn_row = 2 if enemy == "black" else 4
            for kind, location in (("R", (0, 5)), ("Q", (0, 5)),
                                   ("B", (1, 3)), ("N", (1, 4)),
                                   ("P", (pawn_row, 4)), ("K", (2, 5))):
                with self.subTest(side=side, attacker=kind):
                    self.board.pieces = []
                    king = self.add("K", side, 4, 4)
                    attacker = self.add(kind, enemy, *location)
                    aim(attacker, 3, 5)
                    self.assertIsNone(self.board.at(3, 5))
                    self.assertNotIn((3, 5), self.board.legal_moves(king))
                    self.assertFalse(self.board.move_piece(king, (3, 5)))

    def test_king_can_move_behind_blocker_but_not_behind_own_origin(self):
        king = self.add("K", "white", 4, 4)
        attacker = self.add("R", "black", 4, 0)
        aim(attacker, 4, 5)
        self.assertNotIn((4, 5), self.board.legal_moves(king))
        blocker = self.add("P", "white", 4, 2)
        self.assertIn((4, 5), self.board.legal_moves(king))
        blocker.alive = False
        self.assertNotIn((4, 5), self.board.legal_moves(king))
        attacker.alive = False
        self.assertIn((4, 5), self.board.legal_moves(king))

    def test_enemy_king_and_moving_knight_threaten_king_destination(self):
        king = self.add("K", "white", 4, 4)
        enemy = self.add("K", "black", 2, 5)
        self.assertNotIn((3, 5), self.board.legal_moves(king))
        enemy.alive = False
        knight = self.add("N", "black", 1, 4)
        aim(knight, 3, 5)
        knight.is_moving = True
        knight.dest = (3, 3)
        knight.x, knight.y = cell_center(1, 4)
        self.assertNotIn((3, 5), self.board.legal_moves(king))
        knight.x, knight.y = cell_center(0, 0)
        self.assertIn((3, 5), self.board.legal_moves(king))


class DirectionalCombatTests(GameTestCase):
    def test_initial_directions_face_enemy_and_center_for_both_sides(self):
        board = Board()
        for side, forward in (("white", -1), ("black", 1)):
            pieces = [piece for piece in board.pieces if piece.side == side]
            for piece in pieces:
                dr, dc = piece.attack_direction
                with self.subTest(side=side, kind=piece.kind, column=piece.col):
                    self.assertEqual(dr * forward > 0, True)
                    if piece.kind in ("P", "B", "N"):
                        self.assertGreater(dc * (3.5 - piece.col), 0)
                    self.assertFalse(piece.manual_attack_direction)

    def test_auto_targeting_is_updated_by_game_loop_for_both_sides(self):
        white = self.add("R", "white", 4, 0)
        black = self.add("R", "black", 4, 7)
        self.game.update(.01)
        self.assertEqual(white.attack_direction, (0, 1))
        self.assertEqual(black.attack_direction, (0, -1))
        self.assertEqual(self.game.board.shot_targets(white), [black])
        self.assertEqual(self.game.board.shot_targets(black), [white])

    def test_auto_chooses_damageable_target_and_keeps_useful_direction(self):
        shooter = self.add("R", "white", 4, 4)
        blocked = self.add("R", "black", 1, 4)
        defender = self.add("R", "black", 1, 3)
        aim(defender, 1, 4)
        target = self.add("P", "black", 4, 7)
        board = self.game.board
        board.update_attack_directions()
        self.assertEqual(shooter.attack_direction, (0, 1))
        self.assertEqual(board.shot_targets(shooter), [target])
        defender.alive = False
        board.update_attack_directions()
        self.assertEqual(shooter.attack_direction, (0, 1))
        target.alive = False
        board.update_attack_directions()
        self.assertEqual(shooter.attack_direction, (-1, 0))
        self.assertEqual(board.shot_targets(shooter), [blocked])

    def test_movement_reorients_at_arrival_and_manual_choice_persists(self):
        for side, row, forward in (("white", 4, -1), ("black", 3, 1)):
            with self.subTest(side=side):
                self.game.board.pieces = []
                bishop = self.add("B", side, row, 2)
                self.assertEqual(bishop.attack_direction, (forward, 1))
                self.assertTrue(self.game.board.move_piece(bishop, (row + 3 * forward, 5)))
                self.assertEqual(bishop.attack_direction, (forward, 1))
                self.game.update_pieces(4)
                self.assertEqual(bishop.attack_direction, (forward, -1))
                aim(bishop, row + 2 * forward, 6)
                self.assertTrue(self.game.board.move_piece(bishop, (row + 2 * forward, 6)))
                self.game.update_pieces(2)
                self.assertEqual(bishop.attack_direction, (-forward, 1))
                self.assertTrue(bishop.manual_attack_direction)

    def test_automatic_direction_can_retarget_after_arrival(self):
        rook = self.add("R", "white", 4, 4)
        enemy = self.add("P", "black", 4, 7)
        self.assertTrue(self.game.board.move_piece(rook, (4, 5)))
        self.game.update(2)
        self.assertEqual((rook.row, rook.col), (4, 5))
        self.assertEqual(rook.attack_direction, (0, 1))
        self.assertEqual(self.game.board.shot_targets(rook), [enemy])

    def test_castling_reorients_both_pieces_on_arrival(self):
        king = self.add("K", "white", 7, 4)
        rook = self.add("R", "white", 7, 7)
        king.attack_direction = (0, 1)
        rook.attack_direction = (0, -1)
        self.assertTrue(self.game.board.move_piece(king, (7, 6)))
        self.game.update_pieces(3)
        self.assertEqual(king.attack_direction, (-1, -1))
        self.assertEqual(rook.attack_direction, (-1, 0))

    def test_drag_sets_direction_in_pause_and_a_restores_automatic(self):
        rook = self.add("R", "white", 4, 4)
        target = self.add("P", "black", 4, 7)
        self.game.paused = True
        start = cell_center(4, 4)
        end = cell_center(6, 4)
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=start))
        pygame.event.post(pygame.event.Event(pygame.MOUSEMOTION, pos=end, rel=(0, 200),
                                             buttons=(0, 0, 1)))
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=3, pos=end))
        self.game.handle_events()
        self.assertTrue(rook.manual_attack_direction)
        self.assertEqual(rook.attack_direction, (1, 0))
        self.game.board.update_attack_directions()
        self.assertEqual(rook.attack_direction, (1, 0))
        self.assertEqual(self.game.board.shot_targets(rook), [])
        self.assertIs(self.game.selected, rook)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a))
        with patch("pygame.mouse.get_pos", return_value=(0, 0)):
            self.game.handle_events()
        self.assertFalse(rook.manual_attack_direction)
        self.assertEqual(self.game.board.shot_targets(rook), [target])
        self.assertTrue(self.game.paused)

    def test_right_click_cancels_without_changing_orientation(self):
        rook = self.add("R", "white", 4, 4)
        self.game.selected = rook
        direction = rook.attack_direction
        position = cell_center(4, 4)
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=position))
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=3, pos=position))
        self.game.handle_events()
        self.assertIsNone(self.game.selected)
        self.assertEqual(rook.attack_direction, direction)
        self.assertFalse(rook.manual_attack_direction)

    def test_direction_applies_to_armor_forecast_and_king_threats(self):
        king = self.add("K", "white", 7, 4)
        defender = self.add("R", "white", 4, 2)
        target = self.add("R", "white", 4, 4)
        shooter = self.add("R", "black", 0, 4)
        aim(shooter, 4, 4)
        aim(defender, 4, 4)
        self.assertEqual(self.game.board.armor(target), 13)
        self.assertEqual(self.game.board.incoming_damage_rate(target), 0)
        aim(defender, 3, 2)
        self.assertEqual(self.game.board.armor(target), 0)
        self.assertEqual(self.game.board.incoming_damage_rate(target), 13)
        target.alive = False
        self.assertNotIn((6, 4), self.game.board.legal_moves(king))
        aim(shooter, 0, 5)
        self.assertIn((6, 4), self.game.board.legal_moves(king))

    def test_pinner_must_face_pinned_piece(self):
        self.add("K", "white", 7, 4)
        defender = self.add("R", "white", 5, 4)
        target = self.add("R", "white", 5, 6)
        pinner = self.add("R", "black", 0, 4)
        aim(defender, 5, 6)
        aim(pinner, 5, 4)
        self.assertNotIn(defender, self.game.board.defenders(target))
        aim(pinner, 0, 5)
        self.assertIn(defender, self.game.board.defenders(target))

    def test_pawn_and_knight_drag_snap_to_legal_attack_offsets(self):
        for kind, destination in (("P", (3, 5)), ("N", (2, 5))):
            with self.subTest(kind=kind):
                self.game.board.pieces = []
                piece = self.add(kind, "white", 4, 4)
                start = cell_center(4, 4)
                end = cell_center(*destination)
                pygame.event.clear()
                pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=start))
                pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=3, pos=end))
                self.game.handle_events()
                self.assertEqual(piece.attack_direction,
                                 (destination[0] - 4, destination[1] - 4))
                self.assertTrue(piece.manual_attack_direction)

    def test_promotion_remaps_direction_to_new_piece(self):
        pawn = self.add("P", "white", 0, 4)
        aim(pawn, -1, 5)
        self.game.promote_pawn(pawn, "N")
        self.assertIn(pawn.attack_direction, ((-2, 1), (-1, 2)))
        self.assertTrue(pawn.manual_attack_direction)


class CombatTests(GameTestCase):
    def test_absolute_pins_limit_defense_to_pin_line_for_both_sides(self):
        for side in ("white", "black"):
            for diagonal, pinner_kind in ((False, "R"), (False, "Q"),
                                          (True, "B"), (True, "Q")):
                with self.subTest(side=side, diagonal=diagonal, pinner=pinner_kind):
                    self.game.board.pieces = []
                    enemy = "black" if side == "white" else "white"
                    self.add("K", side, 7, 7 if diagonal else 4)
                    defender = self.add("Q", side, 5, 5 if diagonal else 4)
                    pinner = self.add(pinner_kind, enemy, 0, 0 if diagonal else 4)
                    target = self.add("R", side, 5, 6 if diagonal else 6)
                    aim(pinner, 5, 5 if diagonal else 4)
                    aim(defender, 5, 6)
                    self.assertNotIn(defender, self.game.board.defenders(target))
                    target.x, target.y = cell_center(4, 4)
                    aim(defender, 4, 4)
                    self.assertIn(defender, self.game.board.defenders(target))
                    pinner.alive = False
                    target.x, target.y = cell_center(5, 6)
                    aim(defender, 5, 6)
                    self.assertIn(defender, self.game.board.defenders(target))

    def test_absolute_pin_uses_current_positions_and_respects_blockers(self):
        king = self.add("K", "white", 7, 4)
        defender = self.add("N", "white", 5, 4)
        target = self.add("R", "white", 3, 5)
        pinner = self.add("R", "black", 0, 4)
        aim(defender, 3, 5)
        aim(pinner, 5, 4)
        self.assertNotIn(defender, self.game.board.defenders(target))
        pinner.x, pinner.y = cell_center(0, 3)
        self.assertIn(defender, self.game.board.defenders(target))
        pinner.x, pinner.y = cell_center(0, 4)
        blocker = self.add("P", "black", 3, 4)
        self.assertIn(defender, self.game.board.defenders(target))
        blocker.alive = False
        self.assertNotIn(defender, self.game.board.defenders(target))
        king.x, king.y = cell_center(7, 3)
        self.assertIn(defender, self.game.board.defenders(target))

    def test_jumping_knight_does_not_block_pin_from_moving_slider(self):
        self.add("K", "white", 7, 4)
        defender = self.add("R", "white", 5, 4)
        target = self.add("R", "white", 5, 6)
        pinner = self.add("Q", "black", 0, 4)
        aim(defender, 5, 6)
        aim(pinner, 5, 4)
        pinner.is_moving = True
        pinner.dest = (0, 5)
        knight = self.add("N", "black", 3, 4)
        self.assertIn(defender, self.game.board.defenders(target))
        knight.is_moving = True
        knight.dest = (5, 5)
        knight.x += 1
        self.assertTrue(knight.is_airborne_knight())
        self.assertNotIn(defender, self.game.board.defenders(target))

    def test_relative_pin_and_wrong_slider_do_not_limit_defense(self):
        queen = self.add("Q", "white", 7, 4)
        defender = self.add("R", "white", 5, 4)
        target = self.add("R", "white", 5, 6)
        pinner = self.add("R", "black", 0, 4)
        aim(defender, 5, 6)
        aim(pinner, 5, 4)
        self.assertIn(defender, self.game.board.defenders(target))
        queen.alive = False
        self.add("K", "white", 7, 4)
        pinner.kind = "B"
        self.assertIn(defender, self.game.board.defenders(target))

    def test_pinned_defender_affects_impact_forecast_and_display(self):
        self.add("K", "white", 7, 4)
        defender = self.add("R", "white", 5, 4)
        target = self.add("R", "white", 5, 6)
        self.add("R", "black", 0, 4)
        shooter = self.add("Q", "black", 4, 7)
        aim(defender, 5, 6)
        aim(self.game.board.at(0, 4), 5, 4)
        aim(shooter, 5, 6)
        board = self.game.board
        self.assertEqual(board.armor(target), 0)
        self.assertEqual(board.incoming_damage_rate(target), 13)
        aim(defender, 4, 4)
        aim(shooter, 4, 4)
        self.assertEqual(board.damage_rate_at(target, (4, 4)), 0)
        aim(defender, 5, 6)
        aim(shooter, 5, 6)
        self.assertEqual((target.x, target.y), cell_center(5, 6))
        self.assertIn("Armadura: 0  |  Defensores: 0",
                      self.game.piece_info_lines(target))
        shot = Projectile(shooter, target)
        shot.x, shot.y = target.x, target.y
        self.game.projectiles = [shot]
        self.game.update_projectiles(.01)
        self.assertEqual(target.hp, target.max_hp - 13)
        blocker = self.add("P", "white", 3, 4)
        self.assertIn(defender, board.defenders(target))
        self.assertEqual(board.incoming_damage_rate(target), 0)
        shot = Projectile(shooter, target)
        shot.x, shot.y = target.x, target.y
        self.game.projectiles = [shot]
        self.game.update_projectiles(.01)
        self.assertEqual(target.hp, target.max_hp - 13)
        blocker.alive = False
        self.assertEqual(board.armor(target), 0)

    def test_defender_provides_13_armor_against_each_hit(self):
        shooter = self.add("R", "black", 0, 0)
        target = self.add("R", "white", 4, 4)
        defender = self.add("R", "white", 4, 2)
        aim(defender, 4, 4)
        self.assertEqual(self.game.board.armor(target), 13)
        for _ in range(2):
            shot = Projectile(shooter, target)
            shot.x, shot.y = target.x, target.y
            self.game.projectiles = [shot]
            self.game.update_projectiles(.01)
            self.assertEqual(target.hp, target.max_hp)
        second = self.add("B", "white", 2, 2)
        aim(second, 4, 4)
        self.assertEqual(self.game.board.armor(target), 26)
        defender.alive = False
        self.assertEqual(self.game.board.armor(target), 13)
        second.alive = False
        shot = Projectile(shooter, target)
        shot.x, shot.y = target.x, target.y
        self.game.projectiles = [shot]
        self.game.update_projectiles(.01)
        self.assertEqual(target.hp, target.max_hp - 13)

    def test_defenders_follow_attack_geometry_and_line_of_sight(self):
        target = self.add("Q", "white", 4, 4)
        rook = self.add("R", "white", 4, 0)
        bishop = self.add("B", "white", 1, 1)
        knight = self.add("N", "white", 2, 3)
        pawn = self.add("P", "white", 5, 5)
        king = self.add("K", "white", 3, 4)
        self.add("P", "white", 3, 3)
        for defender in (rook, bishop, knight, pawn, king):
            aim(defender, 4, 4)
        self.assertCountEqual(self.game.board.defenders(target), [rook, knight, pawn, king])
        self.game.board.at(3, 3).alive = False
        self.assertIn(bishop, self.game.board.defenders(target))
        self.game.board.at(3, 4).is_moving = True
        self.assertNotIn(king, self.game.board.defenders(target))

    def test_defender_pawns_use_side_direction_and_physical_positions(self):
        for side, row in (("white", 5), ("black", 3)):
            with self.subTest(side=side):
                self.game.board.pieces = []
                target = self.add("R", side, 4, 4)
                pawn = self.add("P", side, row, 3)
                aim(pawn, 4, 4)
                wrong = self.add("P", side, 8 - row, 5)
                self.assertEqual(self.game.board.defenders(target), [pawn])
                pawn.x, pawn.y = cell_center(row, 2)
                self.assertNotIn(pawn, self.game.board.defenders(target))
                self.assertNotIn(wrong, self.game.board.defenders(target))

    def test_armor_obeys_piece_values_for_both_sides(self):
        for side in ("white", "black"):
            for attacker in KINDS:
                for target_kind in ("Q", "R", "B", "N", "P"):
                    with self.subTest(side=side, attacker=attacker, target=target_kind):
                        self.game.board.pieces = []
                        self.game.projectiles = []
                        shooter = self.add(attacker, side, 0, 0)
                        target_side = "black" if side == "white" else "white"
                        target = self.add(target_kind, target_side, 4, 4)
                        rook = self.add("R", target_side, 4, 2)
                        bishop = self.add("B", target_side, 2, 2)
                        aim(rook, 4, 4)
                        aim(bishop, 4, 4)
                        self.assertEqual(len(self.game.board.defenders(target)), 2)
                        shot = Projectile(shooter, target)
                        shot.x, shot.y = target.x, target.y
                        self.game.projectiles = [shot]
                        self.game.update_projectiles(.01)
                        expected_damage = (shooter.damage if PIECE_VALUES[attacker]
                                           < PIECE_VALUES[target_kind] else 0)
                        self.assertEqual(target.hp, target.max_hp - expected_damage)

    def test_defenses_are_evaluated_at_impact_and_projectile_keeps_firing_value(self):
        shooter = self.add("P", "black", 6, 0)
        target = self.add("R", "white", 4, 4)
        defender = self.add("R", "white", 4, 2)
        aim(defender, 4, 4)
        shot = Projectile(shooter, target)
        shooter.row = 7
        self.game.promote_pawn(shooter, "Q")
        shot.x, shot.y = target.x, target.y
        self.game.projectiles = [shot]
        self.game.update_projectiles(.01)
        self.assertEqual(target.hp, target.max_hp - shot.damage)
        shot = Projectile(shooter, target)
        defender.alive = False
        shot.x, shot.y = target.x, target.y
        self.game.projectiles = [shot]
        before = target.hp
        self.game.update_projectiles(.01)
        self.assertEqual(target.hp, before - shooter.damage)

    def test_bishop_bypasses_queen_armor(self):
        shooter = self.add("B", "black", 0, 0)
        target = self.add("Q", "white", 4, 4)
        defender = self.add("R", "white", 4, 2)
        aim(defender, 4, 4)
        shot = Projectile(shooter, target)
        shot.x, shot.y = target.x, target.y
        self.game.projectiles = [shot]
        self.game.update_projectiles(.01)
        self.assertEqual(target.hp, target.max_hp - shooter.damage)

    def test_king_never_damages_defended_pieces(self):
        for side in ("white", "black"):
            for kind in ("P", "N", "B", "R", "Q"):
                with self.subTest(side=side, target=kind):
                    self.game.board.pieces = []
                    king = self.add("K", side, 0, 0)
                    enemy_side = "black" if side == "white" else "white"
                    target = self.add(kind, enemy_side, 4, 4)
                    defender = self.add("R", enemy_side, 4, 2)
                    aim(defender, 4, 4)
                    shot = Projectile(king, target)
                    shot.damage = 100
                    shot.x, shot.y = target.x, target.y
                    self.game.projectiles = [shot]
                    self.game.update_projectiles(.01)
                    self.assertEqual(target.hp, target.max_hp)
                    defender.alive = False
                    shot = Projectile(king, target)
                    shot.x, shot.y = target.x, target.y
                    self.game.projectiles = [shot]
                    self.game.update_projectiles(.01)
                    self.assertEqual(target.hp, target.max_hp - king.damage)

    def test_king_has_no_defenders_or_armor_but_can_defend_allies(self):
        for side in ("white", "black"):
            with self.subTest(side=side):
                self.game.board.pieces = []
                self.game.king_alert = None
                self.game.paused = False
                king = self.add("K", side, 4, 4)
                ally = self.add("R", side, 4, 3)
                aim(king, 4, 3)
                shooter = self.add("Q", "black" if side == "white" else "white", 0, 0)
                self.assertEqual(self.game.board.defenders(king), [])
                self.assertEqual(self.game.board.armor(king), 0)
                self.assertIn(king, self.game.board.defenders(ally))
                shot = Projectile(shooter, king)
                shot.x, shot.y = king.x, king.y
                self.game.projectiles = [shot]
                self.game.update_projectiles(.01)
                self.assertEqual(king.hp, king.max_hp - shooter.damage)
                self.assertEqual(self.game.paused, side == "white")
                response = (self.game.king_alert if side == "white"
                            else self.game.black_king_response)
                self.assertIs(response["king"], king)

    def test_knight_in_flight_cannot_be_defended_or_block_defense(self):
        target = self.add("R", "white", 4, 4)
        defender = self.add("R", "white", 4, 0)
        aim(defender, 4, 4)
        knight = self.add("N", "white", 4, 2)
        self.assertNotIn(defender, self.game.board.defenders(target))
        self.assertTrue(self.game.board.move_piece(knight, (2, 3)))
        self.game.update_pieces(.1)
        self.assertIn(defender, self.game.board.defenders(target))
        self.assertEqual(self.game.board.defenders(knight), [])

    def test_selected_piece_shows_armor_and_defender_line(self):
        target = self.add("R", "white", 4, 4)
        defender = self.add("R", "white", 4, 2)
        aim(defender, 4, 4)
        self.game.selected = target
        texts = []
        with patch.object(self.game, "draw_fitted_text",
                          side_effect=lambda text, *args: texts.append(text)):
            self.game.draw_panel()
        self.assertTrue(any("ARM 13" in text and "Valor 5" in text for text in texts))
        with patch("pygame.draw.line") as lines:
            self.game.draw_board()
        self.assertTrue(any(call.args[1] == (76, 169, 255)
                            and call.args[2] == (defender.x, defender.y)
                            and call.args[3] == (target.x, target.y)
                            for call in lines.call_args_list))

    def test_capture_and_king_destruction_sounds(self):
        shooter = self.add("R", "white", 4, 0)
        target = self.add("P", "black", 4, 2)
        with patch.object(self.game, "play_sound") as play:
            projectile = Projectile(shooter, target)
            projectile.x, projectile.y = target.x, target.y
            self.game.projectiles = [projectile]
            self.game.update_projectiles(.01)
            play.assert_called_once_with("hit")
            play.reset_mock()
            target.hp = 1
            projectile = Projectile(shooter, target)
            projectile.x, projectile.y = target.x, target.y
            self.game.projectiles = [projectile]
            self.game.update_projectiles(.01)
            self.assertEqual([call.args for call in play.call_args_list],
                             [("hit",), ("capture",)])
            play.reset_mock()
            king = self.add("K", "black", 3, 3)
            king.hp = 1
            projectile = Projectile(shooter, king)
            projectile.x, projectile.y = king.x, king.y
            self.game.projectiles = [projectile]
            self.game.update_projectiles(.01)
            self.assertEqual([call.args for call in play.call_args_list],
                             [("hit",), ("checkmate",)])
            self.assertEqual(play.call_count, 2)

    def test_hit_sound_on_armored_impact_but_not_for_projectile_in_flight(self):
        shooter = self.add("R", "black", 0, 0)
        target = self.add("R", "white", 4, 4)
        defender = self.add("R", "white", 4, 2)
        aim(defender, 4, 4)
        projectile = Projectile(shooter, target)
        self.game.projectiles = [projectile]
        with patch.object(self.game, "play_sound") as play:
            self.game.update_projectiles(.01)
            play.assert_not_called()
            projectile.x, projectile.y = target.x, target.y
            self.game.update_projectiles(.01)
            play.assert_called_once_with("hit")
        self.assertEqual(target.hp, target.max_hp)

    def test_arrow_sound_loads(self):
        self.assertIn("hit", self.game.sounds)

    def test_audio_loading_failure_is_reported_and_checkmate_falls_back(self):
        capture = Mock()
        def load(path):
            if path.endswith("capture.mp3"):
                return capture
            raise pygame.error("invalid sound")

        with patch("pygame.mixer.get_init", return_value=(44100, -16, 2)):
            with patch("pygame.mixer.Sound", side_effect=load):
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    sounds = self.game.load_sounds()
        self.assertEqual(len(caught), 3)
        self.assertTrue(any("Checkmate.mp3" in str(w.message) for w in caught))
        self.assertTrue(any("arrow.mp3" in str(w.message) for w in caught))
        self.game.sounds = sounds
        self.game.play_sound("checkmate")
        capture.play.assert_called_once_with()
        self.game.play_sound("move")
        self.assertEqual(capture.play.call_count, 1)

    def test_audio_device_failure_is_reported(self):
        with patch("pygame.mixer.get_init", return_value=None):
            with self.assertWarnsRegex(RuntimeWarning, "Audio indisponivel"):
                self.assertEqual(self.game.load_sounds(), {})

    def hit_king(self, king, damage=None):
        shooter = self.add("R", "black" if king.side == "white" else "white", 2, 7)
        projectile = Projectile(shooter, king)
        if damage is not None:
            projectile.damage = damage
        projectile.x, projectile.y = king.x, king.y
        self.game.projectiles.append(projectile)
        self.game.update_projectiles(.01)

    def test_white_king_hit_pauses_preserves_orders_and_allows_resume(self):
        king = self.add("K", "white", 4, 4)
        active = self.add("R", "white", 7, 0)
        pending = self.add("P", "white", 6, 6)
        additional = self.add("P", "white", 6, 7)
        self.order(active, (7, 2))
        self.order(pending, (5, 6))
        queued = list(self.game.move_queue)
        active_order = self.game.active_white_order
        self.game.queue_drag = {"dragging": False}
        self.game.board_drag = {"piece": pending}
        self.game.queue_offset = 2
        queue_drag, board_drag = self.game.queue_drag, self.game.board_drag
        self.hit_king(king)
        self.assertTrue(self.game.paused)
        self.assertTrue(active.is_moving)
        self.assertEqual(self.game.move_queue, queued)
        self.assertIs(self.game.active_white_order, active_order)
        self.assertIs(self.game.queue_drag, queue_drag)
        self.assertIs(self.game.board_drag, board_drag)
        self.assertEqual(self.game.queue_offset, 2)
        self.game.queue_drag = None
        self.game.board_drag = None
        self.game.enqueue_player_move(additional, (5, 7))
        self.assertEqual(self.game.move_queue[:len(queued)], queued)
        self.assertEqual(self.game.move_queue[-1][:2], (additional, (5, 7)))
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
        self.game.handle_events()
        self.assertFalse(self.game.paused)
        self.assertIsNone(self.game.king_alert)
        self.tick(100)
        self.assertEqual((active.row, active.col), (7, 2))
        self.assertEqual((pending.row, pending.col), (5, 6))
        self.assertEqual((additional.row, additional.col), (5, 7))

    def test_each_pending_king_hit_pauses_and_records_damage_pause(self):
        king = self.add("K", "white", 4, 4)
        shooter = self.add("R", "black", 4, 0)
        shots = [Projectile(shooter, king), Projectile(shooter, king)]
        for shot in shots:
            shot.x, shot.y = king.x, king.y
        self.game.projectiles = shots[:]
        with patch("chess_rt.time.monotonic", side_effect=[100, 101, 104, 105, 109, 110]):
            self.game.start_match()
            self.game.update_projectiles(.01)
            self.assertTrue(self.game.paused)
            self.assertEqual(king.hp, king.max_hp - shooter.damage)
            self.assertEqual(self.game.projectiles, [shots[1]])
            pygame.event.clear()
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
            self.game.handle_events()
            self.game.update_projectiles(.01)
            self.assertTrue(self.game.paused)
            self.assertEqual(king.hp, king.max_hp - 2 * shooter.damage)
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
            self.game.handle_events()
            self.game.save_match_metrics("abandoned", "quit")
        record = json.loads(self.log_path.read_text(encoding="utf-8"))
        self.assertEqual(record["pauses"], [
            {"reason": "king_damage", "seconds": 3},
            {"reason": "king_damage", "seconds": 4},
        ])

    def test_black_king_hit_prepares_escape_and_clears_only_black_orders(self):
        king = self.add("K", "black", 4, 4)
        pawn = self.add("P", "black", 1, 3)
        white = self.add("P", "white", 6, 4)
        self.game.move_queue = [(white, (5, 4), False)]
        self.game.black_move_queue = [(pawn, (2, 3), False)]
        self.hit_king(king)
        self.assertFalse(self.game.paused)
        self.assertEqual(self.game.black_king_response["phase"], "ready_escape")
        self.assertEqual(len(self.game.black_move_queue), 1)
        self.assertIs(self.game.black_move_queue[0][0], king)
        self.assertEqual(len(self.game.move_queue), 1)
        self.tick(45)
        self.assertFalse(self.game.paused)
        self.assertIsNone(self.game.black_king_response)
        self.assertNotEqual((king.row, king.col), (4, 4))

    def test_blocked_king_can_move_ally_without_second_pause(self):
        king = self.add("K", "white", 7, 0)
        rook = self.add("R", "white", 6, 0)
        self.add("P", "white", 6, 1)
        self.add("P", "white", 7, 1)
        self.hit_king(king)
        self.assertEqual(self.game.escape_moves(king), [])
        self.game.enqueue_player_move(rook, (5, 0))
        self.game.paused = False
        self.tick(30)
        self.assertFalse(self.game.paused)
        self.assertIn((6, 0), self.game.escape_moves(king))

    def test_no_escape_or_ally_clearance_allows_risky_resume(self):
        king = self.add("K", "white", 7, 0)
        for square in ((6, 0), (6, 1), (7, 1)):
            self.add("P", "black", *square)
        self.hit_king(king)
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
        self.game.handle_events()
        self.assertFalse(self.game.paused)
        self.assertIsNone(self.game.king_alert)

    def test_projectiles_freeze_after_hit_and_resume_pursuit(self):
        king = self.add("K", "white", 4, 4)
        shooter = self.add("R", "black", 4, 0)
        first = Projectile(shooter, king)
        first.x, first.y = king.x, king.y
        second = Projectile(shooter, king)
        self.game.projectiles = [first, second]
        self.game.update_projectiles(.01)
        self.assertEqual(king.hp, king.max_hp - shooter.damage)
        self.assertEqual(self.game.projectiles, [second])
        position = second.x, second.y
        self.game.update(.5)
        self.assertEqual((second.x, second.y), position)
        self.game.enqueue_player_move(king, (3, 4))
        self.game.paused = False
        self.game.update(.1)
        self.assertNotEqual((second.x, second.y), position)

    def test_existing_king_move_continues_after_resuming(self):
        king = self.add("K", "white", 4, 4)
        self.assertTrue(self.game.board.move_piece(king, (3, 4)))
        self.hit_king(king)
        self.assertIs(self.game.king_alert["king"], king)
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
        self.game.handle_events()
        self.tick(30)
        self.assertIsNone(self.game.king_alert)
        self.assertEqual((king.row, king.col), (3, 4))

    def test_black_king_ai_can_open_a_square_when_surrounded(self):
        king = self.add("K", "black", 0, 0)
        rook = self.add("R", "black", 1, 0)
        self.add("P", "black", 1, 1)
        self.add("P", "black", 0, 1)
        self.hit_king(king)
        self.assertEqual(self.game.black_king_response["phase"], "ready_clear")
        self.assertIs(self.game.black_king_response["piece"], rook)
        self.tick(80)
        self.assertFalse(self.game.paused)
        self.assertIsNone(self.game.black_king_response)
        self.assertEqual((king.row, king.col), (1, 0))

    def test_overlapping_king_alerts_preserve_both_responses(self):
        white = self.add("K", "white", 7, 4)
        black = self.add("K", "black", 0, 4)
        self.hit_king(white)
        self.game.enqueue_player_move(white, (6, 4))
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
        self.game.handle_events()
        self.hit_king(black)
        self.assertIsNone(self.game.king_alert)
        self.assertIs(self.game.black_king_response["king"], black)
        self.assertFalse(self.game.paused)
        self.tick(50)
        self.assertIsNone(self.game.king_alert)
        self.assertIsNone(self.game.black_king_response)

    def test_black_king_hit_continues_processing_projectiles(self):
        king = self.add("K", "black", 4, 4)
        target = self.add("P", "black", 6, 3)
        shooter = self.add("R", "white", 2, 0)
        first = Projectile(shooter, king)
        second = Projectile(shooter, target)
        first.x, first.y = king.x, king.y
        second.x, second.y = target.x, target.y
        self.game.projectiles = [first, second]
        self.game.update_projectiles(.01)
        self.assertFalse(self.game.paused)
        self.assertEqual(target.hp, target.max_hp - shooter.damage)
        self.assertEqual(self.game.projectiles, [])

    def test_black_king_hit_preserves_white_alert_and_existing_pause(self):
        white = self.add("K", "white", 7, 4)
        black = self.add("K", "black", 0, 4)
        self.hit_king(white)
        alert = self.game.king_alert
        self.hit_king(black)
        self.assertTrue(self.game.paused)
        self.assertIs(self.game.king_alert, alert)
        self.assertIs(self.game.black_king_response["king"], black)

    def test_black_king_hit_does_not_override_promotion_pause(self):
        king = self.add("K", "black", 0, 0)
        pawn = self.add("P", "white", 1, 4)
        self.assertTrue(self.game.board.move_piece(pawn, (0, 4)))
        self.game.update_pieces(1)
        self.hit_king(king)
        self.assertTrue(self.game.paused)
        self.assertEqual(self.game.promotion_queue, [pawn])
        self.game.choose_promotion("Q")
        self.assertFalse(self.game.paused)
        self.assertIs(self.game.black_king_response["king"], king)

    def test_black_king_hit_preserves_manual_pause(self):
        king = self.add("K", "black", 4, 4)
        self.game.paused = True
        self.hit_king(king)
        self.assertTrue(self.game.paused)
        self.assertIs(self.game.black_king_response["king"], king)

    def test_projectiles_hit_both_kings_before_white_pause(self):
        black = self.add("K", "black", 0, 4)
        white = self.add("K", "white", 7, 4)
        white_shooter = self.add("R", "white", 6, 0)
        black_shooter = self.add("R", "black", 1, 0)
        black_hit = Projectile(white_shooter, black)
        white_hit = Projectile(black_shooter, white)
        black_hit.x, black_hit.y = black.x, black.y
        white_hit.x, white_hit.y = white.x, white.y
        self.game.projectiles = [black_hit, white_hit]
        self.game.update_projectiles(.01)
        self.assertTrue(self.game.paused)
        self.assertIs(self.game.king_alert["king"], white)
        self.assertIs(self.game.black_king_response["king"], black)
        self.assertEqual(self.game.projectiles, [])

    def test_black_king_in_unsafe_motion_replans_without_pause(self):
        king = self.add("K", "black", 4, 4)
        self.assertTrue(self.game.board.move_piece(king, (3, 4)))
        with patch.object(self.game, "square_threats", return_value=1):
            self.hit_king(king)
            self.assertEqual(self.game.black_king_response["phase"], "ready_clear")
            self.tick(18)
            self.assertFalse(self.game.paused)
            self.assertEqual(self.game.black_king_response["phase"], "ready_escape")
            self.tick(25)
        self.assertFalse(self.game.paused)
        self.assertIsNone(self.game.black_king_response)
        self.assertNotEqual((king.row, king.col), (3, 4))

    def test_projectiles_stop_after_king_dies(self):
        king = self.add("K", "black", 4, 4)
        target = self.add("P", "black", 6, 3)
        shooter = self.add("R", "white", 2, 0)
        king.hp = 1
        first = Projectile(shooter, king)
        second = Projectile(shooter, target)
        first.x, first.y = king.x, king.y
        second.x, second.y = target.x, target.y
        self.game.projectiles = [first, second]
        self.game.update_projectiles(.01)
        self.assertEqual(self.game.winner, "white")
        self.assertEqual(target.hp, target.max_hp)
        self.assertEqual(self.game.projectiles, [second])

    def test_black_king_without_escape_does_not_pause_and_retries(self):
        king = self.add("K", "black", 0, 0)
        blockers = [self.add("P", "white", *square)
                    for square in ((0, 1), (1, 0), (1, 1))]
        aim(blockers[1], 0, 1)
        self.hit_king(king)
        self.assertEqual(self.game.black_king_response["phase"], "choose")
        self.tick(5)
        self.assertFalse(self.game.paused)
        blockers[0].alive = False
        self.tick(5)
        self.assertEqual((king.row, king.col), (0, 0))
        self.assertFalse(king.is_moving)
        blockers[1].alive = False
        self.tick(50)
        self.assertFalse(self.game.paused)
        self.assertIn((king.row, king.col), ((0, 1), (1, 0)))

    def test_space_resumes_without_preparing_escape(self):
        king = self.add("K", "white", 4, 4)
        self.hit_king(king)
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
        self.game.handle_events()
        self.assertFalse(self.game.paused)
        self.assertEqual((king.row, king.col), (4, 4))
        self.assertIsNone(self.game.king_alert)

    def test_piece_stats(self):
        for kind in KINDS:
            piece = Piece(kind, "white", 0, 0)
            self.assertEqual((piece.max_hp, piece.damage, piece.projectile_speed,
                              piece.fire_rate), (100, 13, 400, 1.0))
            self.assertEqual(piece.speed, 120)
        self.assertEqual(PIECE_VALUES, {"P": 1, "N": 3, "B": 3, "R": 5, "Q": 9, "K": 9999})

    def test_fires_only_in_selected_direction_for_each_piece(self):
        offsets = {
            "R": [(0, 3), (0, -3), (3, 0), (-3, 0)],
            "B": [(3, 3), (3, -3), (-3, 3), (-3, -3)],
            "Q": [(0, 3), (0, -3), (3, 0), (-3, 0),
                  (3, 3), (3, -3), (-3, 3), (-3, -3)],
            "N": [(2, 1), (2, -1), (-2, 1), (-2, -1),
                  (1, 2), (1, -2), (-1, 2), (-1, -2)],
            "K": [(0, 1), (0, -1), (1, 0), (-1, 0),
                  (1, 1), (1, -1), (-1, 1), (-1, -1)],
            "P": [(-1, -1), (-1, 1)],
        }
        for kind, directions in offsets.items():
            with self.subTest(kind=kind):
                self.game.board.pieces = []
                self.game.projectiles = []
                shooter = self.add(kind, "white", 3, 3)
                shooter.cooldown = 0
                targets = [self.add("P", "black", 3 + dr, 3 + dc) for dr, dc in directions]
                for target in targets:
                    aim(shooter, target.row, target.col)
                    shooter.cooldown = 0
                    self.game.projectiles = []
                    self.game.fire_weapons()
                    self.assertEqual([p.target for p in self.game.projectiles], [target])
                    self.assertEqual(shooter.cooldown, shooter.fire_rate)
                    self.game.fire_weapons()
                    self.assertEqual(len(self.game.projectiles), 1)

    def test_sliders_block_shots_and_knight_ignores_obstacles(self):
        for kind, step in (("R", (0, 1)), ("B", (1, 1)), ("Q", (1, 1))):
            with self.subTest(kind=kind):
                self.game.board.pieces = []
                shooter = self.add(kind, "white", 3, 3)
                dr, dc = step
                aim(shooter, 3 + dr, 3 + dc)
                near = self.add("P", "black", 3 + dr, 3 + dc)
                far = self.add("P", "black", 3 + 2 * dr, 3 + 2 * dc)
                self.assertEqual(self.game.board.shot_targets(shooter), [near])
                near.side = "white"
                self.assertEqual(self.game.board.shot_targets(shooter), [])
                near.alive = False
                self.assertEqual(self.game.board.shot_targets(shooter), [far])
        self.game.board.pieces = []
        knight = self.add("N", "white", 3, 3)
        self.add("P", "white", 4, 3)
        target = self.add("P", "black", 5, 4)
        aim(knight, 5, 4)
        self.assertEqual(self.game.board.shot_targets(knight), [target])

    def test_black_pawn_shoots_forward_not_backward(self):
        pawn = self.add("P", "black", 3, 3)
        forward = self.add("P", "white", 4, 2)
        aim(pawn, 4, 2)
        self.add("P", "white", 2, 2)
        self.assertEqual(self.game.board.shot_targets(pawn), [forward])

    def test_target_leaves_and_reenters_attack_square_during_move(self):
        shooter = self.add("R", "white", 4, 0)
        target = self.add("P", "black", 4, 3)
        aim(shooter, 4, 3)
        shooter.cooldown = 0
        self.game.fire_weapons()
        self.assertEqual(len(self.game.projectiles), 1)
        first_shot = self.game.projectiles[0]
        self.assertTrue(self.game.board.move_piece(target, (5, 3)))
        self.game.update_pieces(.42)
        self.assertEqual((target.row, target.col), (4, 3))
        shooter.cooldown = 0
        self.game.fire_weapons()
        self.assertEqual(self.game.projectiles, [first_shot])
        self.game.update_projectiles(2)
        self.assertEqual(target.hp, target.max_hp - shooter.damage)
        target.x, target.y = cell_center(4, 3)
        self.game.fire_weapons()
        self.assertEqual(len(self.game.projectiles), 1)
        self.assertIs(self.game.projectiles[0].target, target)

    def test_target_enters_range_before_reaching_next_center(self):
        shooter = self.add("P", "white", 4, 3)
        target = self.add("P", "black", 2, 4)
        aim(shooter, 3, 4)
        shooter.cooldown = 0
        self.assertTrue(self.game.board.move_piece(target, (3, 4)))
        self.game.update_pieces(.42)
        self.assertEqual((target.row, target.col), (2, 4))
        self.game.fire_weapons()
        self.assertEqual(len(self.game.projectiles), 1)
        self.assertIs(self.game.projectiles[0].target, target)

    def test_moving_blocker_changes_line_of_sight_at_square_boundary(self):
        shooter = self.add("R", "white", 4, 0)
        target = self.add("P", "black", 4, 4)
        aim(shooter, 4, 4)
        blocker = self.add("R", "white", 3, 2)
        self.assertTrue(self.game.board.move_piece(blocker, (4, 2)))
        self.assertIn(target, self.game.board.shot_targets(shooter))
        self.game.update_pieces(.42)
        self.assertEqual((blocker.row, blocker.col), (3, 2))
        self.assertNotIn(target, self.game.board.shot_targets(shooter))

    def test_jumping_knight_cannot_be_targeted_or_block_shots_between_endpoints(self):
        for side in ("white", "black"):
            with self.subTest(side=side):
                self.game.board.pieces = []
                shooter = self.add("R", "white", 4, 0)
                aim(shooter, 4, 5)
                knight = self.add("N", side, 4, 2)
                target = self.add("P", "black", 4, 5)
                self.assertTrue(self.game.board.move_piece(knight, (2, 3)))
                self.assertFalse(knight.is_airborne_knight())
                self.assertEqual(self.game.board.shot_targets(shooter),
                                 [knight] if side == "black" else [])
                self.game.update_pieces(.1)
                self.assertTrue(knight.is_airborne_knight())
                self.assertEqual(self.game.board.shot_targets(shooter), [target])
                self.game.update_pieces(3)
                self.assertFalse(knight.is_airborne_knight())
                self.assertEqual((knight.row, knight.col), (2, 3))

    def test_projectile_waits_for_knight_to_land_before_dealing_damage(self):
        for victim_side in ("white", "black"):
            with self.subTest(victim_side=victim_side):
                self.game.board.pieces = []
                self.game.projectiles = []
                shooter_side = "black" if victim_side == "white" else "white"
                shooter = self.add("R", shooter_side, 4, 0)
                knight = self.add("N", victim_side, 4, 2)
                projectile = Projectile(shooter, knight)
                self.game.projectiles = [projectile]
                self.assertTrue(self.game.board.move_piece(knight, (2, 3)))
                self.game.update_pieces(.1)
                self.game.update_projectiles(3)
                self.assertEqual(knight.hp, knight.max_hp)
                self.assertEqual(self.game.projectiles, [projectile])
                self.assertAlmostEqual(projectile.x, knight.x)
                self.assertAlmostEqual(projectile.y, knight.y)
                self.game.update_pieces(3)
                self.game.update_projectiles(1)
                self.assertEqual(knight.hp, knight.max_hp - shooter.damage)
                self.assertFalse(self.game.projectiles)

    def test_knight_can_be_hit_at_jump_endpoints(self):
        for endpoint in ("start", "end"):
            with self.subTest(endpoint=endpoint):
                self.game.board.pieces = []
                shooter = self.add("R", "white", 4, 0)
                aim(shooter, 4, 2)
                knight = self.add("N", "black", 4, 2)
                self.assertTrue(self.game.board.move_piece(knight, (2, 3)))
                if endpoint == "end":
                    knight.x, knight.y = cell_center(*knight.dest)
                projectile = Projectile(shooter, knight)
                projectile.x, projectile.y = knight.x, knight.y
                self.game.projectiles = [projectile]
                if endpoint == "end":
                    shooter = self.add("R", "white", 2, 0)
                    aim(shooter, 2, 3)
                self.assertIn(knight, self.game.board.shot_targets(shooter))
                self.game.update_projectiles(.01)
                self.assertEqual(knight.hp, knight.max_hp - shooter.damage)
                self.assertFalse(self.game.projectiles)

    def test_moving_does_not_fire_but_cooldown_and_projectile_continue(self):
        shooter = self.add("R", "white", 7, 0)
        target = self.add("P", "black", 7, 3)
        shooter.cooldown = .5
        self.game.board.move_piece(shooter, (6, 0))
        projectile = Projectile(shooter, target)
        self.game.projectiles = [projectile]
        self.game.update_pieces(.1)
        self.game.update_projectiles(.1)
        self.assertAlmostEqual(shooter.cooldown, .4)
        self.assertGreater(projectile.x, cell_center(7, 0)[0])
        shooter.cooldown = 0
        self.game.fire_weapons()
        self.assertEqual(self.game.projectiles, [projectile])
        shooter.is_moving = False
        aim(shooter, 7, 3)
        self.game.fire_weapons()
        self.assertEqual(len(self.game.projectiles), 2)

    def test_damage_projectile_disappears_and_last_hit_creates_order(self):
        shooter = self.add("R", "white", 7, 0)
        target = self.add("P", "black", 7, 3)
        projectile = Projectile(shooter, target)
        projectile.x, projectile.y = target.x, target.y
        self.game.projectiles = [projectile]
        self.game.update_projectiles(.01)
        self.assertEqual(target.hp, target.max_hp - shooter.damage)
        self.assertFalse(self.game.projectiles)
        self.assertTrue(target.alive)
        target.hp = shooter.damage
        projectile = Projectile(shooter, target)
        projectile.x, projectile.y = target.x, target.y
        self.game.projectiles = [projectile]
        self.game.update_projectiles(.01)
        self.assertFalse(target.alive)
        self.assertEqual(self.game.move_queue, [(shooter, (7, 3), True)])
        self.assertTrue(self.game.particles)

    def test_projectile_vanishes_if_target_already_dead(self):
        shooter = self.add("R", "white", 7, 0)
        target = self.add("P", "black", 7, 3)
        self.game.projectiles = [Projectile(shooter, target)]
        target.alive = False
        self.game.update_projectiles(.1)
        self.assertFalse(self.game.projectiles)
        self.assertFalse(self.game.move_queue)

    def test_dead_attacker_does_not_receive_advance(self):
        shooter = self.add("R", "white", 7, 0)
        target = self.add("P", "black", 7, 3)
        projectile = Projectile(shooter, target)
        projectile.x, projectile.y = target.x, target.y
        target.hp = 1
        shooter.alive = False
        self.game.projectiles = [projectile]
        self.game.update_projectiles(.01)
        self.assertFalse(target.alive)
        self.assertFalse(self.game.move_queue)

    def test_king_destruction_ends_game(self):
        for victim_side, winner in (("white", "black"), ("black", "white")):
            with self.subTest(victim_side=victim_side):
                self.game.board.pieces = []
                self.game.winner = None
                shooter = self.add("R", winner, 3, 0)
                king = self.add("K", victim_side, 3, 3)
                king.hp = 1
                projectile = Projectile(shooter, king)
                projectile.x, projectile.y = king.x, king.y
                self.game.projectiles = [projectile]
                self.game.update_projectiles(.01)
                self.assertEqual(self.game.winner, winner)
                self.assertIsNone(self.game.selected)

    def test_last_hit_by_black_creates_black_order(self):
        shooter = self.add("R", "black", 0, 0)
        target = self.add("P", "white", 0, 3)
        target.hp = 1
        projectile = Projectile(shooter, target)
        projectile.x, projectile.y = target.x, target.y
        self.game.projectiles = [projectile]
        self.game.update_projectiles(.01)
        self.assertEqual(self.game.black_move_queue, [(shooter, (0, 3), True)])
        self.tick(80)
        self.assertEqual((shooter.row, shooter.col), (0, 3))


class InterfaceAndTimeTests(GameTestCase):
    def test_drag_uses_initial_square_even_without_mouse_motion_event(self):
        rook = self.add("R", "white", 7, 0)
        other = self.add("P", "white", 6, 4)
        self.add("P", "white", 7, 2)
        self.game.selected = other
        start = (BOARD_X + 3, BOARD_Y + 7 * CELL + 3)
        end = cell_center(7, 2)
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=start))
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=end))
        self.assertTrue(self.game.handle_events())
        self.assertEqual(self.game.move_queue, [(rook, (7, 2), False)])
        self.assertIsNone(self.game.selected)

    def test_small_click_within_origin_square_still_selects_piece(self):
        rook = self.add("R", "white", 7, 0)
        start = (BOARD_X + 4, BOARD_Y + 7 * CELL + 4)
        end = (start[0] + 1, start[1] + 1)
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=start))
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=end))
        self.game.handle_events()
        self.assertIs(self.game.selected, rook)
        self.assertFalse(self.game.move_queue)

    def test_drag_onto_ally_queues_move_and_resumes_after_it_leaves(self):
        rook = self.add("R", "white", 7, 0)
        ally = self.add("P", "white", 7, 2)
        self.game.paused = True
        start, end = cell_center(7, 0), cell_center(7, 2)
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=start))
        pygame.event.post(pygame.event.Event(pygame.MOUSEMOTION, pos=end, rel=(200, 0),
                                             buttons=(1, 0, 0)))
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=end))
        self.game.handle_events()
        self.assertEqual(self.game.move_queue, [(rook, (7, 2), False)])
        self.assertTrue(rook.is_moving)
        self.assertIsNone(self.game.selected)
        self.game.paused = False
        self.tick(40)
        self.assertEqual((rook.row, rook.col), (7, 1))
        self.assertFalse(rook.is_moving)
        ally.row, ally.col = 6, 2
        ally.x, ally.y = cell_center(6, 2)
        self.tick(40)
        self.assertEqual((rook.row, rook.col), (7, 2))
        self.assertFalse(self.game.move_queue)

    def test_click_changes_selection_and_drag_outside_does_not_order(self):
        first = self.add("R", "white", 7, 0)
        second = self.add("R", "white", 7, 2)
        pygame.event.clear()
        for piece in (first, second):
            position = cell_center(piece.row, piece.col)
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position))
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=position))
        self.game.handle_events()
        self.assertIs(self.game.selected, second)
        self.assertFalse(self.game.move_queue)
        start = cell_center(7, 0)
        end = (0, 0)
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=start))
        pygame.event.post(pygame.event.Event(pygame.MOUSEMOTION, pos=end, rel=(-1, -1), buttons=(1, 0, 0)))
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=end))
        self.game.handle_events()
        self.assertFalse(self.game.move_queue)
        self.assertIn("fora", self.game.message)

    def test_log_records_completed_moves_and_kill_with_game_time(self):
        rook = self.add("R", "white", 7, 0)
        victim = self.add("P", "black", 7, 3)
        self.order(rook, (7, 2))
        self.tick(45)
        self.assertEqual(len(self.game.game_log), 2)
        self.assertIn("Torre branca: a1 -> b1", self.game.game_log[0])
        self.assertIn("Torre branca: b1 -> c1", self.game.game_log[1])
        self.game.elapsed = 65
        victim.hp = 1
        projectile = Projectile(rook, victim)
        projectile.x, projectile.y = victim.x, victim.y
        self.game.projectiles = [projectile]
        self.game.update_projectiles(.01)
        self.assertEqual(self.game.game_log[-1],
                         "[01:05] Torre branca abateu Peao preta em d1")

    def test_castling_logs_both_pieces(self):
        king = self.add("K", "white", 7, 4)
        rook = self.add("R", "white", 7, 7)
        self.order(king, (7, 6))
        self.tick(60)
        self.assertTrue(any("Rei branca: e1 -> g1" in event for event in self.game.game_log))
        self.assertTrue(any("Torre branca: h1 -> f1" in event for event in self.game.game_log))

    def test_log_overlay_navigation_and_reset(self):
        for i in range(40):
            self.game.log_event(f"Evento {i}")
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_l))
        self.game.handle_events()
        self.assertTrue(self.game.log_open)
        self.game.draw()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_PAGEUP))
        self.game.handle_events()
        self.assertEqual(self.game.log_scroll, 16)
        self.game.log_event("Novo evento")
        self.assertEqual(self.game.log_scroll, 17)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        self.assertTrue(self.game.handle_events())
        self.assertFalse(self.game.log_open)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
        self.game.handle_events()
        self.assertEqual(self.game.game_log, [])
        self.assertFalse(self.game.log_open)

    def test_log_preview_and_clickable_history_after_game_over(self):
        for i in range(8):
            self.game.log_event(f"Evento {i}")
        drawn = []
        with patch.object(self.game, "draw_fitted_text",
                          side_effect=lambda text, *args: drawn.append(text)):
            self.game.draw_panel()
        self.assertEqual(drawn[:LOG_PREVIEW_ROWS], self.game.game_log[-LOG_PREVIEW_ROWS:])
        self.game.winner = "white"
        self.game.draw()
        self.click_panel(LOG_BUTTON_RECT.center)
        self.assertTrue(self.game.log_open)
        self.click_panel(LOG_CLOSE_RECT.center)
        self.assertFalse(self.game.log_open)

    def test_mouse_wheel_scrolls_queue_without_opening_history(self):
        pawn = self.add("P", "white", 6, 4)
        self.game.move_queue = [(pawn, (row, 0), False) for row in range(8)]
        pygame.event.clear()
        with patch("pygame.mouse.get_pos", return_value=(PANEL_X + 25, QUEUE_FIRST_Y + 5)):
            pygame.event.post(pygame.event.Event(pygame.MOUSEWHEEL, y=-1, x=0))
            self.game.handle_events()
        self.assertEqual(self.game.queue_offset, 1)
        self.assertFalse(self.game.log_open)

    def test_initial_pause_and_space_toggle(self):
        game = Game()
        self.assertTrue(game.paused)
        game.start_match()
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
        self.assertTrue(game.handle_events())
        self.assertFalse(game.paused)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
        game.handle_events()
        self.assertTrue(game.paused)

    def test_paused_simulation_freezes_movement_cooldown_shots_and_ai(self):
        shooter = self.add("R", "white", 7, 0)
        target = self.add("P", "black", 7, 4)
        self.order(shooter, (6, 0))
        projectile = Projectile(shooter, target)
        self.game.projectiles = [projectile]
        shooter.cooldown = .5
        self.game.ai_timer = .5
        self.game.paused = True
        state = (shooter.x, shooter.y, projectile.x, projectile.y)
        self.tick(10)
        self.assertEqual((shooter.x, shooter.y, projectile.x, projectile.y), state)
        self.assertEqual(shooter.cooldown, .5)
        self.assertEqual(self.game.ai_timer, .5)
        self.assertEqual(self.game.elapsed, 0)
        self.game.paused = False
        self.tick()
        self.assertNotEqual((shooter.x, shooter.y), state[:2])

    def test_delta_time_gives_same_movement_and_cooldown(self):
        piece = self.add("R", "white", 7, 0)
        piece.cooldown = 2
        self.game.board.move_piece(piece, (7, 1))
        self.game.update_pieces(.4)
        first = (piece.x, piece.y, piece.cooldown)
        piece.x, piece.y = cell_center(7, 0)
        piece.cooldown = 2
        for _ in range(4):
            self.game.update_pieces(.1)
        self.assertAlmostEqual(piece.x, first[0])
        self.assertAlmostEqual(piece.y, first[1])
        self.assertAlmostEqual(piece.cooldown, first[2])

    def test_impossible_order_is_rejected_and_other_move_proceeds(self):
        rook = self.add("R", "white", 7, 0)
        pawn = self.add("P", "white", 6, 4)
        self.order(rook, (5, 1))
        self.assertFalse(self.game.move_queue)
        self.assertIn("invalido", self.game.message)
        self.order(pawn, (5, 4))
        self.tick(10)
        self.assertFalse(rook.is_moving)
        self.assertTrue(pawn.is_moving)
        self.assertEqual(self.game.move_queue, [(pawn, (5, 4), False)])

    def test_dead_piece_order_is_discarded(self):
        rook = self.add("R", "white", 7, 0)
        pawn = self.add("P", "white", 6, 4)
        self.game.move_queue = [(rook, (5, 1), False), (pawn, (5, 4), False)]
        rook.alive = False
        self.game.start_next_queued_move()
        self.assertTrue(pawn.is_moving)
        self.assertEqual(len(self.game.move_queue), 1)

    def test_active_order_number_and_queue_cancellation(self):
        rook = self.add("R", "white", 7, 0)
        pawn = self.add("P", "white", 6, 4)
        self.order(rook, (7, 3))
        self.order(pawn, (5, 4))
        markers = []
        with patch.object(self.game, "draw_order_marker", side_effect=lambda pos, n: markers.append((pos, n))):
            self.game.draw_move_queue()
        self.assertEqual(markers, [(cell_center(7, 3), 1), (cell_center(5, 4), 2)])
        self.click_panel((PANEL_X + 25, QUEUE_FIRST_Y + 5))
        self.assertEqual(len(self.game.move_queue), 2)
        self.click_panel((PANEL_X + 25, QUEUE_FIRST_Y + QUEUE_ROW_HEIGHT + 5))
        self.assertEqual(len(self.game.move_queue), 1)
        self.assertTrue(rook.is_moving)

    def test_queue_pagination_and_cancellation(self):
        pawn = self.add("P", "white", 6, 4)
        self.game.move_queue = [(pawn, (row, 0), False) for row in range(8)]
        self.click_panel((WIDTH - 70, QUEUE_NAV_Y + 5))
        self.assertEqual(self.game.queue_offset, 2)
        self.click_panel((PANEL_X + 25, QUEUE_FIRST_Y + 5 * QUEUE_ROW_HEIGHT + 5))
        self.assertEqual(len(self.game.move_queue), 7)
        self.assertNotIn((pawn, (7, 0), False), self.game.move_queue)

    def test_drag_reorders_pending_but_not_active_move(self):
        rook = self.add("R", "white", 7, 0)
        pawn = self.add("P", "white", 6, 4)
        self.order(rook, (7, 3))
        first = (pawn, (5, 4), False)
        second = (pawn, (4, 4), False)
        third = (pawn, (3, 4), False)
        self.game.move_queue.extend([first, second, third])
        x = PANEL_X + 25
        self.game.paused = True
        self.drag_panel((x, QUEUE_FIRST_Y + QUEUE_ROW_HEIGHT + 5),
                        (x, QUEUE_FIRST_Y + 3 * QUEUE_ROW_HEIGHT + 5))
        self.assertEqual(self.game.move_queue[1:], [second, third, first])
        self.assertTrue(rook.is_moving)
        markers = []
        with patch.object(self.game, "draw_order_marker", side_effect=lambda pos, n: markers.append((pos, n))):
            self.game.draw_move_queue()
        self.assertEqual([number for _, number in markers], [1, 2, 3, 4])
        self.drag_panel((x, QUEUE_FIRST_Y + 3 * QUEUE_ROW_HEIGHT + 5),
                        (x, QUEUE_FIRST_Y + QUEUE_ROW_HEIGHT + 5))
        self.assertEqual(self.game.move_queue[1:], [first, second, third])
        self.drag_panel((x, QUEUE_FIRST_Y + QUEUE_ROW_HEIGHT + 5),
                        (x, QUEUE_FIRST_Y + 5))
        self.assertEqual(self.game.move_queue[1:], [first, second, third])

    def test_drag_across_pages_while_paused(self):
        pawn = self.add("P", "white", 6, 4)
        orders = [(pawn, (row, 0), False) for row in range(8)]
        self.game.move_queue = orders[:]
        self.game.paused = True
        start = (PANEL_X + 25, QUEUE_FIRST_Y + 5)
        self.game.handle_queue_press(start)
        self.game.handle_queue_motion((PANEL_X + 25, QUEUE_NAV_Y - 2))
        self.game.update(.01)
        self.game.update(.3)
        self.assertEqual(self.game.queue_offset, 2)
        target = (PANEL_X + 25, QUEUE_FIRST_Y + 5 * QUEUE_ROW_HEIGHT + 5)
        self.game.handle_queue_motion(target)
        self.game.handle_queue_release(target)
        self.assertEqual(self.game.move_queue, orders[1:] + orders[:1])

    def test_dragging_blocks_queue_start_and_outside_drop_keeps_order(self):
        pawn = self.add("P", "white", 6, 4)
        order = (pawn, (5, 4), False)
        self.game.move_queue = [order]
        start = (PANEL_X + 25, QUEUE_FIRST_Y + 5)
        self.game.handle_queue_press(start)
        self.tick(2)
        self.assertFalse(pawn.is_moving)
        self.game.handle_queue_motion((PANEL_X - 20, QUEUE_FIRST_Y + 40))
        self.game.handle_queue_release((PANEL_X - 20, QUEUE_FIRST_Y + 40))
        self.assertEqual(self.game.move_queue, [order])
        self.tick()
        self.assertTrue(pawn.is_moving)

    def test_ai_waits_for_timer_and_starts_legal_move(self):
        self.add("P", "white", 6, 4)
        black = self.add("P", "black", 1, 4)
        self.game.ai_timer = .15
        self.tick(2)
        self.assertFalse(black.is_moving)
        self.tick()
        self.assertTrue(black.is_moving)
        self.assertTrue(1.5 <= self.game.ai_timer <= 2.5)

    def test_draw_and_game_over_overlay(self):
        self.add("K", "white", 7, 4)
        self.game.draw()
        self.game.winner = "white"
        self.game.draw()
        self.game.winner = "black"
        self.game.draw()

    def test_projectile_colors_and_panel_legend_match_each_piece_type(self):
        self.assertEqual(set(PROJECTILE_COLORS), set(KINDS))
        self.assertEqual(len(set(PROJECTILE_COLORS.values())), len(KINDS))
        target = self.add("K", "black", 0, 0)
        for side in ("white", "black"):
            for kind in KINDS:
                with self.subTest(side=side, kind=kind):
                    shooter = self.add(kind, side, 7, 0)
                    shot = Projectile(shooter, target)
                    shot.x, shot.y = 100, 100
                    shot.trail = [(80, 100)]
                    self.game.projectiles = [shot]
                    self.game.screen.fill((0, 0, 0))
                    self.game.draw_effects()
                    color = PROJECTILE_COLORS[kind]
                    self.assertEqual(self.game.screen.get_at((100, 100))[:3], color)
                    self.assertEqual(self.game.screen.get_at((80, 100))[:3],
                                     tuple(int(channel * 0.65) for channel in color))
        self.game.draw_panel()
        for index, kind in enumerate(KINDS):
            position = (PANEL_X + 20 + (index % 3) * 106, 129 + (index // 3) * 20)
            self.assertEqual(self.game.screen.get_at(position)[:3], PROJECTILE_COLORS[kind])

    def test_chess_images_cover_all_pieces_colors_and_damage_flash(self):
        images = self.game.piece_images
        self.assertEqual(len(images), 24)
        for side in ("white", "black"):
            for kind in ("K", "Q", "R", "B", "N", "P"):
                with self.subTest(side=side, kind=kind):
                    image = images[(side, kind, False)]
                    flash = images[(side, kind, True)]
                    self.assertGreater(image.get_bounding_rect().width, 0)
                    self.assertLessEqual(image.get_width(), 54)
                    self.assertLessEqual(image.get_height(), 56)
                    self.assertNotEqual(pygame.image.tobytes(image, "RGBA"),
                                        pygame.image.tobytes(flash, "RGBA"))
            silhouettes = {pygame.image.tobytes(images[(side, kind, False)], "RGBA")
                           for kind in ("K", "Q", "R", "B", "N", "P")}
            self.assertEqual(len(silhouettes), 6)

    def test_pieces_draw_without_circular_backdrop_and_keep_collision_radius(self):
        background = (120, 140, 160)
        for side in ("white", "black"):
            for kind in KINDS:
                with self.subTest(side=side, kind=kind):
                    piece = Piece(kind, side, 4, 4)
                    self.game.screen.fill(background)
                    with patch("pygame.draw.circle") as draw_circle:
                        self.game.draw_piece(piece)
                    draw_circle.assert_not_called()
                    x, y = round(piece.x), round(piece.y)
                    self.assertEqual(self.game.screen.get_at((x + 30, y))[:3], background)
                    self.assertEqual(piece.radius, 24.0)

    def test_board_uses_lichess_brown_colors(self):
        self.game.draw_board()
        self.assertEqual(LIGHT_SQUARE, (240, 217, 181))
        self.assertEqual(DARK_SQUARE, (181, 136, 99))
        for row, col, color in ((0, 0, LIGHT_SQUARE), (0, 1, DARK_SQUARE)):
            self.assertEqual(self.game.screen.get_at(cell_center(row, col))[:3], color)

    def test_white_and_black_pieces_share_geometry_and_swap_colors(self):
        light, dark = (234, 237, 243), (42, 48, 62)
        for kind in KINDS:
            for flashing in (False, True):
                with self.subTest(kind=kind, flashing=flashing):
                    white = self.game.piece_images[("white", kind, flashing)]
                    black = self.game.piece_images[("black", kind, flashing)]
                    self.assertEqual(white.get_size(), black.get_size())
                    self.assertEqual(pygame.image.tobytes(white, "RGBA")[3::4],
                                     pygame.image.tobytes(black, "RGBA")[3::4])
                    if not flashing:
                        for x in range(white.get_width()):
                            for y in range(white.get_height()):
                                white_pixel = white.get_at((x, y))
                                if white_pixel.a == 255:
                                    black_pixel = black.get_at((x, y))
                                    for channel in range(3):
                                        self.assertAlmostEqual(
                                            white_pixel[channel] + black_pixel[channel],
                                            light[channel] + dark[channel], delta=10)


if __name__ == "__main__":
    unittest.main()
