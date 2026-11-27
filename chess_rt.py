import csv
import json
import math
import random
import sys
import time
import warnings
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import pygame


BOARD_SIZE = 8
CELL = 100
BOARD_X = 24
BOARD_Y = 64
BOARD_PIXELS = BOARD_SIZE * CELL
PANEL_X = BOARD_X + BOARD_PIXELS + 24
WIDTH = PANEL_X + 360
HEIGHT = BOARD_Y + BOARD_PIXELS + 24
FPS = 60
QUEUE_FIRST_Y = 280
QUEUE_ROW_HEIGHT = 32
QUEUE_ROWS = 6
QUEUE_NAV_Y = QUEUE_FIRST_Y + QUEUE_ROWS * QUEUE_ROW_HEIGHT
LOG_VISIBLE_ROWS = 24
LOG_BUTTON_RECT = pygame.Rect(PANEL_X + 204, 512, 120, 27)
LOG_CLOSE_RECT = pygame.Rect(BOARD_X + BOARD_PIXELS - 121, BOARD_Y + 59, 52, 29)
LOG_PREVIEW_ROWS = 5
PROMOTION_KINDS = ("Q", "R", "B", "N")
PROMOTION_BOXES = tuple(pygame.Rect(BOARD_X + 135 + index * 135,
                                   BOARD_Y + 350, 120, 110)
                        for index in range(4))
SPELL_MENU_ROWS = tuple(pygame.Rect(BOARD_X + 140, BOARD_Y + 210 + index * 75, 520, 66)
                        for index in range(4))
AUTO_ADVANCE_RECT = pygame.Rect(BOARD_X + 140, BOARD_Y + 505, 520, 26)
FEN_INPUT_RECT = pygame.Rect(BOARD_X + 140, BOARD_Y + 555, 520, 30)
SPELL_START_RECT = pygame.Rect(BOARD_X + 300, BOARD_Y + 625, 200, 45)
DEFAULT_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
SPELL_CARD_RECTS = tuple(pygame.Rect(PANEL_X + 12 + index * 106, 690, 101, 25)
                         for index in range(3))
ASSETS_DIR = Path(__file__).resolve().parent / "assets"
MATCH_LOG_PATH = Path(__file__).resolve().parent / "logs" / "matches.jsonl"
SFX_DIR = ASSETS_DIR / "sfx"
SFX_FILES = {"move": "move.mp3", "capture": "capture.mp3", "hit": "arrow.mp3",
             "checkmate": "Checkmate.mp3"}

BG = (20, 23, 31)
PANEL = (29, 34, 45)
LIGHT_SQUARE = (240, 217, 181)
DARK_SQUARE = (181, 136, 99)
WHITE = (244, 241, 230)
BLACK = (39, 43, 53)
GOLD = (246, 198, 83)
BLUE = (76, 169, 255)
RED = (239, 91, 91)
GREEN = (111, 213, 147)

KINDS = ("K", "Q", "R", "B", "N", "P")
KIND_NAMES = {
    "K": "Rei",
    "Q": "Rainha",
    "R": "Torre",
    "B": "Bispo",
    "N": "Cavalo",
    "P": "Peao",
}
PROJECTILE_COLORS = {
    "K": (255, 226, 85),
    "Q": (195, 115, 255),
    "R": (255, 155, 65),
    "B": (100, 230, 120),
    "N": (75, 210, 255),
    "P": (255, 105, 135),
}
CHESS_SYMBOLS = {
    "white": {"K": "♔", "Q": "♕", "R": "♖", "B": "♗", "N": "♘", "P": "♙"},
    "black": {"K": "♚", "Q": "♛", "R": "♜", "B": "♝", "N": "♞", "P": "♟"},
}
def load_piece_stats(path):
    fields = ("kind", "hp", "damage", "projectile_speed", "cooldown",
              "movement_speed", "value")
    stats, speeds, values = {}, {}, {}
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != list(fields):
            raise ValueError(f"{path}: cabecalho invalido; esperado: {', '.join(fields)}")
        for row in reader:
            kind = row["kind"]
            if kind not in KINDS or kind in stats:
                raise ValueError(f"{path}:{reader.line_num}: tipo desconhecido ou duplicado: {kind!r}")
            try:
                hp = int(row["hp"])
                damage = int(row["damage"])
                projectile_speed = float(row["projectile_speed"])
                cooldown = float(row["cooldown"])
                movement_speed = float(row["movement_speed"])
                value = int(row["value"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{path}:{reader.line_num}: atributo numerico invalido") from exc
            if (None in row or hp <= 0 or damage < 0 or value < 0
                    or not all(math.isfinite(number) and number > 0
                               for number in (projectile_speed, cooldown, movement_speed))):
                raise ValueError(f"{path}:{reader.line_num}: atributos fora dos limites permitidos")
            stats[kind] = (hp, damage, projectile_speed, cooldown)
            speeds[kind] = movement_speed
            values[kind] = value
    missing = set(KINDS) - stats.keys()
    if missing:
        raise ValueError(f"{path}: tipos ausentes: {', '.join(sorted(missing))}")
    return stats, speeds, values


PIECE_STATS, PIECE_SPEEDS, PIECE_VALUES = load_piece_stats(ASSETS_DIR / "piece_stats.csv")


def load_spells(path):
    fields = ["id", "name", "description", "duration", "power"]
    required = {"diversion", "shield", "haste", "silence"}
    spells = {}
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != fields:
            raise ValueError(f"{path}: cabecalho invalido; esperado: {', '.join(fields)}")
        for row in reader:
            spell_id = row["id"]
            if (None in row or spell_id not in required or spell_id in spells
                    or not row["name"] or not row["description"]
                    or not row["name"].strip() or not row["description"].strip()):
                raise ValueError(f"{path}:{reader.line_num}: magia invalida ou duplicada")
            try:
                duration = float(row["duration"])
                power = float(row["power"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{path}:{reader.line_num}: parametro numerico invalido") from exc
            valid = math.isfinite(duration) and math.isfinite(power)
            if spell_id == "diversion":
                valid = valid and duration == 0 and power == 0
            elif spell_id == "shield":
                valid = valid and duration > 0 and 0 <= power <= 1
            elif spell_id == "haste":
                valid = valid and duration > 0 and power > 0
            else:
                valid = valid and duration > 0 and power == 1
            if not valid:
                raise ValueError(f"{path}:{reader.line_num}: parametros fora dos limites")
            spells[spell_id] = {"name": row["name"], "description": row["description"],
                                "duration": duration, "power": power}
    if set(spells) != required:
        raise ValueError(f"{path}: magias ausentes: {', '.join(sorted(required - set(spells)))}")
    return spells


SPELLS = load_spells(ASSETS_DIR / "spells.csv")
ARMOR_PER_DEFENDER = 13
DIRECTIONS = {
    "R": ((1, 0), (-1, 0), (0, 1), (0, -1)),
    "B": ((1, 1), (1, -1), (-1, 1), (-1, -1)),
    "Q": ((1, 0), (-1, 0), (0, 1), (0, -1),
          (1, 1), (1, -1), (-1, 1), (-1, -1)),
    "K": ((1, 0), (-1, 0), (0, 1), (0, -1),
          (1, 1), (1, -1), (-1, 1), (-1, -1)),
}
KNIGHT_STEPS = ((2, 1), (2, -1), (-2, 1), (-2, -1),
                (1, 2), (1, -2), (-1, 2), (-1, -2))


def cell_center(row, col):
    return BOARD_X + col * CELL + CELL / 2, BOARD_Y + row * CELL + CELL / 2


def in_bounds(row, col):
    return 0 <= row < BOARD_SIZE and 0 <= col < BOARD_SIZE


def attack_directions(kind, side):
    if kind == "N":
        return KNIGHT_STEPS
    if kind == "P":
        forward = -1 if side == "white" else 1
        return ((forward, -1), (forward, 1))
    return DIRECTIONS[kind]


def closest_direction(kind, side, dr, dc):
    if dr == 0 and dc == 0:
        return None
    return max(attack_directions(kind, side),
               key=lambda direction: (dr * direction[0] + dc * direction[1])
               / math.hypot(*direction))


def initial_attack_direction(kind, side, col):
    forward = -1 if side == "white" else 1
    toward_center = (BOARD_SIZE - 1) / 2 - col
    return closest_direction(kind, side, forward, toward_center / (BOARD_SIZE / 2))


class Piece:
    def __init__(self, kind, side, row, col):
        self.kind = kind
        self.side = side
        self.row = row
        self.col = col
        self.x, self.y = cell_center(row, col)
        self.dest = None
        self.is_moving = False
        self.speed = PIECE_SPEEDS[kind]
        self.radius = 24.0
        self.max_hp, self.damage, self.projectile_speed, self.fire_rate = PIECE_STATS[kind]
        self.hp = float(self.max_hp)
        self.cooldown = random.uniform(0.2, 0.8)
        self.alive = True
        self.flash = 0.0
        self.has_moved = False
        self.landed_this_frame = False
        self.move_group = None
        self.automatic_move = False
        self.sound_order = None
        self.effects = {}
        self.attack_direction = initial_attack_direction(kind, side, col)
        self.manual_attack_direction = False

    def is_airborne_knight(self):
        if self.kind != "N" or not self.is_moving or self.dest is None:
            return False
        position = (self.x, self.y)
        return position != cell_center(self.row, self.col) and position != cell_center(*self.dest)


class Projectile:
    def __init__(self, owner, target):
        self.owner = owner
        self.target = target
        self.x, self.y = owner.x, owner.y
        self.speed = owner.projectile_speed
        self.damage = owner.damage
        self.owner_kind = owner.kind
        self.trail = []
        self.alive = True


class Particle:
    def __init__(self, x, y, color, velocity_x=None, velocity_y=None, life=None, radius=None):
        angle = random.uniform(0, math.tau)
        speed = random.uniform(45, 190)
        self.x, self.y = x, y
        self.vx = velocity_x if velocity_x is not None else math.cos(angle) * speed
        self.vy = velocity_y if velocity_y is not None else math.sin(angle) * speed
        self.life = life if life is not None else random.uniform(0.25, 0.65)
        self.max_life = self.life
        self.radius = radius if radius is not None else random.randint(2, 5)
        self.color = color


class Board:
    def __init__(self):
        self.pieces = []
        self.reset()

    def reset(self):
        self.pieces = []
        back_rank = "RNBQKBNR"
        for col, kind in enumerate(back_rank):
            self.pieces.append(Piece(kind, "black", 0, col))
            self.pieces.append(Piece("P", "black", 1, col))
            self.pieces.append(Piece("P", "white", 6, col))
            self.pieces.append(Piece(kind, "white", 7, col))

    def load_fen(self, fen):
        fields = fen.split()
        if len(fields) != 6:
            raise ValueError("A FEN deve conter seis campos.")
        placement, active, castling, en_passant, halfmove, fullmove = fields
        ranks = placement.split("/")
        if len(ranks) != 8:
            raise ValueError("A FEN deve conter oito fileiras.")
        pieces = []
        squares = {}
        for row, rank in enumerate(ranks):
            col = 0
            previous_digit = False
            for char in rank:
                if char in "12345678":
                    if previous_digit:
                        raise ValueError("Casas vazias consecutivas devem ser um numero.")
                    col += int(char)
                    previous_digit = True
                elif char in "prnbqkPRNBQK":
                    if col >= BOARD_SIZE:
                        raise ValueError("Cada fileira deve ter oito casas.")
                    kind = char.upper()
                    side = "white" if char.isupper() else "black"
                    if kind == "P" and row in (0, 7):
                        raise ValueError("Peao nao pode estar na primeira ou ultima fileira.")
                    piece = Piece(kind, side, row, col)
                    if kind == "P":
                        piece.has_moved = row != (6 if side == "white" else 1)
                    elif kind in ("K", "R"):
                        piece.has_moved = True
                    pieces.append(piece)
                    squares[(row, col)] = piece
                    col += 1
                    previous_digit = False
                else:
                    raise ValueError("Caractere invalido no tabuleiro da FEN.")
            if col != BOARD_SIZE:
                raise ValueError("Cada fileira deve ter oito casas.")
        if any(sum(p.kind == "K" and p.side == side for p in pieces) != 1
               for side in ("white", "black")):
            raise ValueError("A posicao deve conter um rei de cada lado.")
        if active not in ("w", "b"):
            raise ValueError("Lado ativo da FEN deve ser w ou b.")
        if (castling != "-" and
                (not castling or any(c not in "KQkq" for c in castling)
                 or len(set(castling)) != len(castling))):
            raise ValueError("Direitos de roque invalidos.")
        for flag, side, row, rook_col in (("K", "white", 7, 7), ("Q", "white", 7, 0),
                                          ("k", "black", 0, 7), ("q", "black", 0, 0)):
            if flag not in castling:
                continue
            king, rook = squares.get((row, 4)), squares.get((row, rook_col))
            if (king is None or king.kind != "K" or king.side != side
                    or rook is None or rook.kind != "R" or rook.side != side):
                raise ValueError("Direito de roque exige rei e torre nas casas iniciais.")
            king.has_moved = False
            rook.has_moved = False
        if en_passant != "-":
            expected_rank = "6" if active == "w" else "3"
            if (len(en_passant) != 2 or en_passant[0] not in "abcdefgh"
                    or en_passant[1] != expected_rank):
                raise ValueError("Casa de en passant invalida.")
        if (not halfmove.isascii() or not halfmove.isdigit()
                or not fullmove.isascii() or not fullmove.isdigit()
                or int(fullmove) < 1):
            raise ValueError("Contadores da FEN invalidos.")
        self.pieces = sorted(pieces, key=lambda piece: (piece.col, piece.row))

    def living(self):
        return [piece for piece in self.pieces if piece.alive]

    def at(self, row, col, ignore=None):
        for piece in self.pieces:
            if piece.alive and piece is not ignore and piece.row == row and piece.col == col:
                return piece
        return None

    def valid_move_pattern(self, piece, origin, destination, has_moved):
        if not in_bounds(*origin) or not in_bounds(*destination):
            return False
        dr, dc = destination[0] - origin[0], destination[1] - origin[1]
        if dr == 0 and dc == 0:
            return False
        straight = (dr == 0) != (dc == 0)
        diagonal = abs(dr) == abs(dc)
        if piece.kind == "R":
            return straight
        if piece.kind == "B":
            return diagonal
        if piece.kind == "Q":
            return straight or diagonal
        if piece.kind == "N":
            return (dr, dc) in KNIGHT_STEPS
        if piece.kind == "K":
            home_row = 7 if piece.side == "white" else 0
            return (max(abs(dr), abs(dc)) == 1
                    or (not has_moved and origin == (home_row, 4)
                        and dr == 0 and abs(dc) == 2))
        if piece.kind == "P":
            direction = -1 if piece.side == "white" else 1
            return ((dr == direction and abs(dc) <= 1)
                    or (dr == 2 * direction and dc == 0 and not has_moved))
        return False

    def legal_moves(self, piece, origin=None, capture_destination=None, allow_castling=True):
        if not piece.alive or piece.is_moving:
            return []
        row, col = origin if origin is not None else (piece.row, piece.col)
        moves = []
        attacked = (self.attacked_squares(piece.side, ignore=piece)
                    if piece.kind == "K" else None)

        def append_if_clear(r, c):
            if not in_bounds(r, c):
                return False
            occupant = self.at(r, c, piece)
            if occupant is None:
                if attacked is None or (r, c) not in attacked:
                    moves.append((r, c))
                return True
            if occupant.side != piece.side:
                if attacked is None or (r, c) not in attacked:
                    moves.append((r, c))
            return False

        if piece.kind in DIRECTIONS:
            limit = 1 if piece.kind == "K" else BOARD_SIZE
            for dr, dc in DIRECTIONS[piece.kind]:
                for step in range(1, limit + 1):
                    if not append_if_clear(row + dr * step, col + dc * step):
                        break
            if allow_castling and piece.kind == "K" and not piece.has_moved and col == 4:
                home_row = 7 if piece.side == "white" else 0
                if row == home_row:
                    for rook_col, king_col, empty_cols in (
                            (7, 6, (5, 6)), (0, 2, (1, 2, 3))):
                        rook = self.at(home_row, rook_col)
                        if (rook is not None and rook.kind == "R" and rook.side == piece.side
                                and not rook.has_moved and not rook.is_moving
                                and all(self.at(home_row, c) is None for c in empty_cols)):
                            if all((home_row, c) not in attacked
                                   for c in (4, (4 + king_col) // 2, king_col)):
                                moves.append((home_row, king_col))
        elif piece.kind == "N":
            for dr, dc in KNIGHT_STEPS:
                append_if_clear(row + dr, col + dc)
        elif piece.kind == "P":
            direction = -1 if piece.side == "white" else 1
            one = row + direction
            if in_bounds(one, col) and self.at(one, col, piece) is None:
                moves.append((one, col))
                two = row + direction * 2
                if (not piece.has_moved and (row, col) == (piece.row, piece.col)
                        and in_bounds(two, col) and self.at(two, col, piece) is None):
                    moves.append((two, col))
            for dc in (-1, 1):
                r, c = row + direction, col + dc
                target = self.at(r, c, piece) if in_bounds(r, c) else None
                if (in_bounds(r, c) and
                        ((target is not None and target.side != piece.side)
                         or (target is None and (r, c) == capture_destination))):
                    moves.append((r, c))
        return moves

    def move_piece(self, piece, destination, capture_destination=None):
        if not self.can_start_move(piece, destination, capture_destination):
            return False
        rook = self.castling_rook_for(piece, destination)
        if rook is not None:
            rook_destination = (piece.row, 5 if destination[1] == 6 else 3)
            rook.dest = rook_destination
            rook.is_moving = True
            rook.has_moved = True
            group = [piece, rook]
            piece.move_group = group
            rook.move_group = group
        piece.dest = destination
        piece.is_moving = True
        piece.has_moved = True
        return True

    def can_start_move(self, piece, destination, capture_destination=None):
        if destination not in self.legal_moves(piece, capture_destination=capture_destination):
            return False
        destinations = {destination}
        rook = self.castling_rook_for(piece, destination)
        if rook is not None:
            destinations.add((piece.row, 5 if destination[1] == 6 else 3))
        return not any(other is not piece and other.is_moving and other.dest in destinations
                       for other in self.living())

    def progress_step(self, piece, destination, automatic=False, pawn_capture=False):
        """Return the next square on the intended move, or None while blocked."""
        if not piece.alive or piece.is_moving or not in_bounds(*destination):
            return None
        row, col = piece.row, piece.col
        dr, dc = destination[0] - row, destination[1] - col
        if dr == 0 and dc == 0:
            return None
        if piece.kind in ("R", "B", "Q"):
            straight = (dr == 0) != (dc == 0)
            diagonal = abs(dr) == abs(dc)
            if ((piece.kind == "R" and straight)
                    or (piece.kind == "B" and diagonal)
                    or (piece.kind == "Q" and (straight or diagonal))):
                step = (row + (1 if dr > 0 else -1 if dr < 0 else 0),
                        col + (1 if dc > 0 else -1 if dc < 0 else 0))
                return step if self.at(*step, ignore=piece) is None else None
        elif piece.kind == "P":
            direction = -1 if piece.side == "white" else 1
            if dc == 0 and (dr == direction or (dr == 2 * direction and not piece.has_moved)):
                step = (row + direction, col)
                return step if self.at(*step, ignore=piece) is None else None
            if (pawn_capture and dr == direction and abs(dc) == 1
                    and self.at(*destination, ignore=piece) is None):
                return destination
        elif destination in self.legal_moves(piece):
            if piece.kind == "K" and abs(dc) == 2:
                return destination
            return destination if self.at(*destination, ignore=piece) is None else None
        if automatic:
            return self.capture_advance_step(piece, destination)
        return None

    def capture_advance_step(self, piece, destination):
        """Find a legal, currently unoccupied route to a defeated enemy's square."""
        origin = (piece.row, piece.col)
        if origin == destination or self.at(*destination, ignore=piece) is not None:
            return None
        queue = deque([(origin, None)])
        visited = {origin}
        while queue:
            square, first_step = queue.popleft()
            for step in self.legal_moves(piece, origin=square,
                                         capture_destination=destination,
                                         allow_castling=False):
                if step in visited or self.at(*step, ignore=piece) is not None:
                    continue
                initial_step = first_step if first_step is not None else step
                if step == destination:
                    return initial_step
                visited.add(step)
                queue.append((step, initial_step))
        return None

    def castling_rook_for(self, piece, destination):
        if piece.kind != "K" or destination[0] != piece.row or destination[1] not in (2, 6):
            return None
        home_row = 7 if piece.side == "white" else 0
        if piece.row != home_row or piece.col != 4:
            return None
        rook_col = 7 if destination[1] == 6 else 0
        rook = self.at(home_row, rook_col)
        if (rook is None or rook.kind != "R" or rook.side != piece.side
                or rook.has_moved or rook.is_moving):
            return None
        return rook

    def attack_squares(self, shooter, ignore=None, direction=None):
        """Return attacked squares, including empty pawn diagonals and blockers."""
        if not shooter.alive:
            return []
        row = int((shooter.y - BOARD_Y) // CELL)
        col = int((shooter.x - BOARD_X) // CELL)
        occupied = set()
        for piece in self.living():
            if piece is shooter or piece is ignore or piece.is_airborne_knight():
                continue
            square = (int((piece.y - BOARD_Y) // CELL),
                      int((piece.x - BOARD_X) // CELL))
            occupied.add(square)
        squares = []
        direction = shooter.attack_direction if direction is None else direction
        if shooter.kind in DIRECTIONS:
            limit = 1 if shooter.kind == "K" else BOARD_SIZE
            for dr, dc in (direction,):
                for step in range(1, limit + 1):
                    r, c = row + dr * step, col + dc * step
                    if not in_bounds(r, c):
                        break
                    squares.append((r, c))
                    if (r, c) in occupied:
                        break
        elif shooter.kind == "N":
            for dr, dc in (direction,):
                square = (row + dr, col + dc)
                if in_bounds(*square):
                    squares.append(square)
        elif shooter.kind == "P":
            dr, dc = direction
            square = (row + dr, col + dc)
            if in_bounds(*square):
                squares.append(square)
        return squares

    def attacked_squares(self, friendly_side, ignore=None):
        return {square for enemy in self.living() if enemy.side != friendly_side
                for square in self.attack_squares(enemy, ignore=ignore)}

    def attack_line_pieces(self, shooter, direction=None):
        """Return pieces on attack squares; sliders stop at the first blocker."""
        occupied = {}
        for piece in self.living():
            if piece is shooter or piece.is_airborne_knight():
                continue
            square = (int((piece.y - BOARD_Y) // CELL),
                      int((piece.x - BOARD_X) // CELL))
            occupied.setdefault(square, []).append(piece)
        targets = []
        for square in self.attack_squares(shooter, direction=direction):
            targets.extend(occupied.get(square, []))
        return targets

    def shot_targets(self, shooter):
        return [piece for piece in self.attack_line_pieces(shooter) if piece.side != shooter.side]

    def update_attack_directions(self):
        for piece in self.living():
            if piece.is_moving or piece.manual_attack_direction:
                continue
            directions = (piece.attack_direction,) + tuple(
                direction for direction in attack_directions(piece.kind, piece.side)
                if direction != piece.attack_direction)
            for direction in directions:
                previous = piece.attack_direction
                piece.attack_direction = direction
                targets = (target for target in self.attack_line_pieces(piece, direction)
                           if target.side != piece.side)
                if any(self.projectile_damage(piece.kind, piece.damage, target) > 0
                       for target in targets):
                    break
                piece.attack_direction = previous

    def absolute_pins(self, side):
        pieces = self.living()
        king = next((piece for piece in pieces
                     if piece.side == side and piece.kind == "K"), None)
        if king is None:
            return {}
        occupied = {}
        for piece in pieces:
            if piece is king or piece.is_airborne_knight():
                continue
            square = (int((piece.y - BOARD_Y) // CELL),
                      int((piece.x - BOARD_X) // CELL))
            occupied.setdefault(square, []).append(piece)
        row = int((king.y - BOARD_Y) // CELL)
        col = int((king.x - BOARD_X) // CELL)
        pins = {}
        for dr, dc in DIRECTIONS["Q"]:
            candidate = None
            ray = []
            # Only the first ally followed by an opposing slider is absolutely pinned.
            for step in range(1, BOARD_SIZE):
                square = (row + dr * step, col + dc * step)
                if not in_bounds(*square):
                    break
                ray.append(square)
                occupants = occupied.get(square, [])
                if not occupants:
                    continue
                if candidate is None and len(occupants) == 1 and occupants[0].side == side:
                    candidate = occupants[0]
                    continue
                sliders = ("Q", "B") if dr and dc else ("Q", "R")
                if (candidate is not None
                        and any(piece.side != side and piece.kind in sliders
                                and piece.attack_direction == (-dr, -dc)
                                for piece in occupants)):
                    pins[candidate] = frozenset(ray)
                break
        return pins

    def defenders(self, target):
        if not target.alive or target.kind == "K" or target.is_airborne_knight():
            return []
        pins = self.absolute_pins(target.side)
        square = (int((target.y - BOARD_Y) // CELL),
                  int((target.x - BOARD_X) // CELL))
        return [piece for piece in self.living()
                if piece is not target and piece.side == target.side
                and not piece.is_moving and target in self.attack_line_pieces(piece)
                and (piece not in pins or square in pins[piece])]

    def armor(self, target):
        return len(self.defenders(target)) * ARMOR_PER_DEFENDER

    def projectile_damage(self, owner_kind, damage, target, armor=None):
        if armor is None:
            armor = self.armor(target)
        if owner_kind == "K" and armor > 0:
            damage = 0
        elif PIECE_VALUES[owner_kind] >= PIECE_VALUES[target.kind]:
            damage = max(0, damage - armor)
        if "shield" in target.effects:
            damage *= 1 - target.effects["shield"][1]
        return damage

    def incoming_damage_rate(self, target):
        armor = self.armor(target)
        total = 0.0
        for enemy in self.living():
            if (enemy.side == target.side or enemy.is_moving
                    or "silence" in enemy.effects or target not in self.shot_targets(enemy)):
                continue
            total += self.projectile_damage(enemy.kind, enemy.damage, target, armor) / enemy.fire_rate
        return total

    def damage_rate_at(self, piece, destination):
        old = (piece.row, piece.col, piece.x, piece.y, piece.is_moving,
               piece.attack_direction)
        rook = self.castling_rook_for(piece, destination)
        rook_old = None
        try:
            piece.row, piece.col = destination
            piece.x, piece.y = cell_center(*destination)
            piece.is_moving = False
            if not piece.manual_attack_direction:
                piece.attack_direction = initial_attack_direction(piece.kind, piece.side, piece.col)
            if rook is not None:
                rook_old = rook.row, rook.col, rook.x, rook.y, rook.attack_direction
                rook.col = 5 if destination[1] == 6 else 3
                rook.x, rook.y = cell_center(rook.row, rook.col)
                if not rook.manual_attack_direction:
                    rook.attack_direction = initial_attack_direction(rook.kind, rook.side, rook.col)
            return self.incoming_damage_rate(piece)
        finally:
            (piece.row, piece.col, piece.x, piece.y, piece.is_moving,
             piece.attack_direction) = old
            if rook_old is not None:
                rook.row, rook.col, rook.x, rook.y, rook.attack_direction = rook_old


class MatchMetrics:
    def __init__(self, spells, auto_advance, paused):
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.start_time = time.monotonic()
        self.pause_started = self.start_time if paused else None
        self.pause_reason = "initial" if paused else None
        self.pauses = []
        self.spells = list(spells)
        self.auto_advance = auto_advance
        self.clicks = {"left": 0, "middle": 0, "right": 0, "other": 0}
        self.shots = {"white": 0, "black": 0}
        self.hits = {"white": 0, "black": 0}
        self.damage = {"white": 0.0, "black": 0.0}
        self.moves = {"white": 0, "black": 0}
        self.promotions = {"white": 0, "black": 0}
        self.spells_used = {}
        self.deaths = []
        self.saved = False
        self.final_record = None

    def pause_change(self, paused, reason):
        now = time.monotonic()
        if paused and self.pause_started is None:
            self.pause_started, self.pause_reason = now, reason
        elif not paused and self.pause_started is not None:
            self.pauses.append({"reason": self.pause_reason,
                                "seconds": max(0.0, now - self.pause_started)})
            self.pause_started, self.pause_reason = None, None

    def snapshot(self, game, result, end_reason):
        now = time.monotonic()
        pauses = list(self.pauses)
        if self.pause_started is not None:
            pauses.append({"reason": self.pause_reason,
                           "seconds": max(0.0, now - self.pause_started)})
        durations = [pause["seconds"] for pause in pauses]
        return {
            "schema_version": 1,
            "started_at_utc": self.started_at,
            "ended_at_utc": datetime.now(timezone.utc).isoformat(),
            "result": result,
            "end_reason": end_reason,
            "game_seconds": game.elapsed,
            "wall_seconds": max(0.0, now - self.start_time),
            "clicks": self.clicks,
            "pause_count": len(pauses),
            "pause_average_seconds": sum(durations) / len(durations) if durations else 0,
            "pause_max_seconds": max(durations, default=0),
            "pauses": pauses,
            "shots_fired": self.shots,
            "projectile_hits": self.hits,
            "damage_dealt": self.damage,
            "completed_move_steps": self.moves,
            "promotions": self.promotions,
            "selected_spells": self.spells,
            "spells_used": self.spells_used,
            "auto_advance_enabled": self.auto_advance,
            "initial_fen": game.initial_fen,
            "deaths": self.deaths,
            "surviving_pieces": {side: sum(p.side == side for p in game.board.living())
                                 for side in ("white", "black")},
            "piece_stats": {kind: {"hp": PIECE_STATS[kind][0],
                                   "damage": PIECE_STATS[kind][1],
                                   "projectile_speed": PIECE_STATS[kind][2],
                                   "cooldown": PIECE_STATS[kind][3],
                                   "movement_speed": PIECE_SPEEDS[kind],
                                   "value": PIECE_VALUES[kind]} for kind in KINDS},
            "spell_config": SPELLS,
        }


class Game:
    @property
    def paused(self):
        return self._paused

    @paused.setter
    def paused(self, value):
        self.set_paused(value, "manual")

    def set_paused(self, value, reason):
        metrics = getattr(self, "metrics", None)
        if metrics is not None and not metrics.saved and value != self._paused:
            metrics.pause_change(value, reason)
        self._paused = value
        if not value:
            self.king_alert = None

    def __init__(self):
        self.metrics = None
        self._paused = True
        pygame.init()
        pygame.display.set_caption("Xadrez Tatico RTwP")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("segoeui,arial", 18)
        self.small_font = pygame.font.SysFont("segoeui,arial", 13)
        self.large_font = pygame.font.SysFont("segoeui,arial", 34, bold=True)
        self.sounds = self.load_sounds()
        self.piece_images = self.create_piece_images()
        self.board = Board()
        self.paused = True
        self.selected = None
        self.move_queue = []
        self.blocked_orders = {}
        self.active_white_order = None
        self.queue_offset = 0
        self.queue_drag = None
        self.queue_scroll_timer = 0.0
        self.board_drag = None
        self.attack_drag = None
        self.black_move_queue = []
        self.projectiles = []
        self.particles = []
        self.ai_timer = random.uniform(1.5, 2.5)
        self.winner = None
        self.king_alert = None
        self.black_king_response = None
        self.promotion_queue = []
        self.elapsed = 0.0
        self.game_log = []
        self.log_open = False
        self.log_scroll = 0
        self.message = "Selecione uma peca branca e escolha uma casa."
        self.message_timer = 5.0
        self.spell_setup = True
        self.fen_text = DEFAULT_FEN
        self.initial_fen = DEFAULT_FEN
        self.fen_cursor = len(self.fen_text)
        self.fen_focused = False
        self.fen_select_all = False
        self.fen_error = ""
        self.auto_advance_enabled = True
        self.selected_spells = []
        self.spell_charges = {}
        self.spell_targeting = None
        self.spell_target = None

    @staticmethod
    def load_sounds():
        sounds = {}
        if pygame.mixer.get_init() is None:
            warnings.warn("Audio indisponivel: nao foi possivel inicializar o mixer.", RuntimeWarning)
            return sounds
        for event, filename in SFX_FILES.items():
            path = SFX_DIR / filename
            try:
                sounds[event] = pygame.mixer.Sound(str(path))
            except (pygame.error, OSError) as exc:
                warnings.warn(f"Som indisponivel ({path}): {exc}", RuntimeWarning)
        return sounds

    def play_sound(self, event):
        sound = self.sounds.get(event)
        if sound is None and event == "checkmate":
            sound = self.sounds.get("capture")
        if sound is not None:
            try:
                sound.play()
            except pygame.error as exc:
                warnings.warn(f"Falha ao reproduzir som ({event}): {exc}", RuntimeWarning)

    def create_piece_images(self):
        symbols = "".join(CHESS_SYMBOLS["black"][kind] for kind in KINDS)
        font = None
        for name in ("segoeuisymbol", "dejavusans", "freeserif", "symbola",
                     "notosanssymbols2"):
            path = pygame.font.match_font(name)
            if path:
                candidate = pygame.font.Font(path, 70)
                if all(metric is not None for metric in candidate.metrics(symbols)):
                    font = candidate
                    break
        if font is None:
            raise RuntimeError("Nenhuma fonte com simbolos de xadrez encontrada. "
                               "Instale Segoe UI Symbol, DejaVu Sans ou Symbola.")
        images = {}
        for side in ("white", "black"):
            color = (234, 237, 243) if side == "white" else (42, 48, 62)
            outline = (42, 48, 62) if side == "white" else (234, 237, 243)
            for kind in KINDS:
                for flashing in (False, True):
                    glyph_color = GOLD if flashing else color
                    rendered = font.render(CHESS_SYMBOLS["black"][kind], True, glyph_color)
                    bounds = rendered.get_bounding_rect()
                    if not bounds.width or not bounds.height:
                        raise RuntimeError(f"Simbolo de xadrez indisponivel: {side} {kind}")
                    image = rendered.subsurface(bounds).copy()
                    scale = min(52 / bounds.width, 54 / bounds.height)
                    glyph = pygame.transform.smoothscale(
                        image, (max(1, round(bounds.width * scale)),
                                max(1, round(bounds.height * scale))))
                    mask = pygame.mask.from_surface(glyph)
                    silhouette = mask.to_surface(setcolor=outline, unsetcolor=(0, 0, 0, 0))
                    image = pygame.Surface((glyph.get_width() + 2, glyph.get_height() + 2),
                                           pygame.SRCALPHA)
                    for dx, dy in ((0, 0), (1, 0), (2, 0), (0, 1),
                                   (2, 1), (0, 2), (1, 2), (2, 2)):
                        image.blit(silhouette, (dx, dy))
                    image.blit(glyph, (1, 1))
                    images[(side, kind, flashing)] = image
        return images

    def set_message(self, message):
        self.message = message
        self.message_timer = 3.5

    def toggle_spell_setup(self, spell_id):
        if spell_id in self.selected_spells:
            self.selected_spells.remove(spell_id)
        elif len(self.selected_spells) < 3:
            self.selected_spells.append(spell_id)
        else:
            self.set_message("Escolha no maximo tres magias.")

    def insert_fen_text(self, text):
        if self.fen_select_all:
            candidate = text
            cursor = len(text)
        else:
            candidate = self.fen_text[:self.fen_cursor] + text + self.fen_text[self.fen_cursor:]
            cursor = self.fen_cursor + len(text)
        if len(candidate) > 256:
            self.fen_error = "FEN muito longa (maximo 256 caracteres)."
            return
        self.fen_text = candidate
        self.fen_cursor = cursor
        self.fen_select_all = False
        self.fen_error = ""

    def fen_text_offset(self):
        caret_width = self.small_font.size(self.fen_text[:self.fen_cursor])[0]
        return max(0, caret_width - FEN_INPUT_RECT.width + 16) if self.fen_focused else 0

    def handle_fen_key(self, event):
        mod = getattr(event, "mod", 0)
        if mod & pygame.KMOD_CTRL:
            if event.key == pygame.K_a:
                self.fen_select_all = True
                self.fen_cursor = len(self.fen_text)
            elif event.key == pygame.K_v:
                try:
                    self.insert_fen_text(" ".join(pygame.scrap.get_text().splitlines()))
                except pygame.error as exc:
                    self.fen_error = f"Falha ao colar: {exc}"
            return
        if event.key in (pygame.K_BACKSPACE, pygame.K_DELETE):
            if self.fen_select_all:
                self.fen_text = ""
                self.fen_cursor = 0
            elif event.key == pygame.K_BACKSPACE and self.fen_cursor:
                self.fen_text = (self.fen_text[:self.fen_cursor - 1]
                                 + self.fen_text[self.fen_cursor:])
                self.fen_cursor -= 1
            elif event.key == pygame.K_DELETE and self.fen_cursor < len(self.fen_text):
                self.fen_text = (self.fen_text[:self.fen_cursor]
                                 + self.fen_text[self.fen_cursor + 1:])
            self.fen_select_all = False
            self.fen_error = ""
        elif event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_HOME, pygame.K_END):
            if event.key == pygame.K_HOME:
                self.fen_cursor = 0
            elif event.key == pygame.K_END:
                self.fen_cursor = len(self.fen_text)
            else:
                self.fen_cursor = max(0, min(len(self.fen_text), self.fen_cursor
                                             + (-1 if event.key == pygame.K_LEFT else 1)))
            self.fen_select_all = False
        elif getattr(event, "unicode", "").isprintable():
            self.insert_fen_text(event.unicode)

    def start_match(self):
        if self.spell_setup:
            try:
                self.board.load_fen(self.fen_text)
            except ValueError as exc:
                self.fen_error = str(exc)
                self.fen_focused = True
                return
            self.initial_fen = " ".join(self.fen_text.split())
            self.fen_error = ""
        self.spell_setup = False
        self.spell_charges = {spell_id: 1 for spell_id in self.selected_spells}
        self.board.update_attack_directions()
        self.metrics = MatchMetrics(self.selected_spells, self.auto_advance_enabled, self.paused)
        self.set_message("Partida preparada. ESPACO para iniciar.")

    def save_match_metrics(self, result, reason):
        if self.metrics is None or self.metrics.saved:
            return
        if self.metrics.final_record is None:
            self.metrics.final_record = json.dumps(self.metrics.snapshot(self, result, reason),
                                                   ensure_ascii=False, allow_nan=False)
        try:
            MATCH_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with MATCH_LOG_PATH.open("a", encoding="utf-8") as file:
                file.write(self.metrics.final_record + "\n")
        except OSError as exc:
            warnings.warn(f"Nao foi possivel salvar metricas ({MATCH_LOG_PATH}): {exc}",
                          RuntimeWarning)
            return
        self.metrics.saved = True

    def select_spell(self, spell_id):
        if self.spell_charges.get(spell_id, 0) <= 0:
            self.set_message("Esta magia ja foi usada.")
            return
        self.spell_targeting = spell_id
        self.spell_target = None
        self.selected = None
        self.board_drag = None
        self.queue_drag = None
        self.set_message(f"{SPELLS[spell_id]['name']}: escolha uma peca.")

    def spell_click(self, position):
        row = int((position[1] - BOARD_Y) // CELL)
        col = int((position[0] - BOARD_X) // CELL)
        if not in_bounds(row, col):
            self.set_message("Escolha uma casa no tabuleiro.")
            return
        spell_id = self.spell_targeting
        if spell_id == "diversion" and self.spell_target is not None:
            piece = self.spell_target
            destination = (row, col)
            if (not piece.alive or piece.is_moving
                    or (self.black_king_response is not None
                        and self.black_king_response["piece"] is piece)):
                self.spell_target = None
                self.set_message("Peca indisponivel. Escolha outra.")
                return
            if (self.board.at(*destination, ignore=piece) is not None
                    or not self.board.move_piece(piece, destination)):
                self.set_message("Escolha um destino legal, livre e nao reservado.")
                return
            self.black_move_queue[:] = [order for order in self.black_move_queue
                                        if order[0] is not piece]
            self.finish_spell(spell_id, piece)
            return
        piece = next((p for p in reversed(self.board.living())
                      if (int((p.y - BOARD_Y) // CELL), int((p.x - BOARD_X) // CELL))
                      == (row, col)), None)
        side = "white" if spell_id in ("shield", "haste") else "black"
        if (piece is None or piece.side != side
                or (spell_id == "diversion" and (piece.kind == "K" or piece.is_moving))
                or (spell_id == "diversion" and self.black_king_response is not None
                    and self.black_king_response["piece"] is piece)):
            self.set_message("Alvo invalido para esta magia.")
            return
        if spell_id == "diversion":
            self.spell_target = piece
            self.set_message("Desvio: escolha um destino legal e livre.")
        else:
            spec = SPELLS[spell_id]
            piece.effects[spell_id] = (spec["duration"], spec["power"])
            self.finish_spell(spell_id, piece)

    def finish_spell(self, spell_id, piece):
        if self.metrics is not None and not self.metrics.saved:
            self.metrics.spells_used[spell_id] = self.metrics.spells_used.get(spell_id, 0) + 1
        self.spell_charges[spell_id] -= 1
        self.spell_targeting = None
        self.spell_target = None
        self.log_event(f"Magia {SPELLS[spell_id]['name']} em {self.describe_piece(piece)}")
        self.set_message(f"{SPELLS[spell_id]['name']} ativada.")

    def update_spell_effects(self, dt):
        for piece in self.board.living():
            for name, (remaining, power) in list(piece.effects.items()):
                remaining -= dt
                if remaining <= 0:
                    del piece.effects[name]
                else:
                    piece.effects[name] = (remaining, power)

    def promote_pawn(self, piece, kind):
        if (not piece.alive or piece.kind != "P" or kind not in PROMOTION_KINDS
                or piece.row != (0 if piece.side == "white" else 7)):
            raise ValueError("Promocao invalida.")
        piece.kind = kind
        piece.attack_direction = closest_direction(kind, piece.side, *piece.attack_direction)
        piece.max_hp, piece.damage, piece.projectile_speed, piece.fire_rate = PIECE_STATS[kind]
        piece.speed = PIECE_SPEEDS[kind]
        piece.hp = float(piece.max_hp)
        piece.cooldown = 0.0
        piece.flash = 0.0
        piece.effects.clear()
        if self.metrics is not None and not self.metrics.saved:
            self.metrics.promotions[piece.side] += 1
        side = "branco" if piece.side == "white" else "preto"
        self.log_event(f"Peao {side} "
                       f"promovido a {KIND_NAMES[kind]} em {self.square_name(piece.row, piece.col)}")

    def choose_promotion(self, kind):
        if not self.promotion_queue or kind not in PROMOTION_KINDS:
            return
        piece = self.promotion_queue.pop(0)
        self.promote_pawn(piece, kind)
        if not self.promotion_queue:
            self.paused = self.king_alert is not None
        self.set_message(f"Peao promovido a {KIND_NAMES[kind]}.")

    def log_event(self, message):
        timestamp = f"{int(self.elapsed // 60):02}:{int(self.elapsed % 60):02}"
        self.game_log.append(f"[{timestamp}] {message}")
        if self.log_scroll:
            self.log_scroll += 1

    def enqueue_capture_advance(self, piece, destination):
        queue = self.move_queue if piece.side == "white" else self.black_move_queue
        index = 0
        while index < len(queue) and (queue[index][2] is True
                                       or queue[index] is self.active_white_order):
            index += 1
        queue.insert(index, (piece, destination, True))
        if piece.side == "white":
            self.set_message("Abate: avanco prioritario adicionado a fila.")

    def escape_moves(self, king):
        return [destination for destination in self.board.legal_moves(king)
                if self.board.at(*destination, ignore=king) is None
                and self.board.can_start_move(king, destination)]

    def clearing_moves(self, king):
        moves = []
        for piece in self.board.living():
            if (piece.side != king.side or piece is king or piece.is_moving
                    or max(abs(piece.row - king.row), abs(piece.col - king.col)) != 1):
                continue
            for destination in self.board.legal_moves(piece):
                if (max(abs(destination[0] - king.row), abs(destination[1] - king.col)) > 1
                        and self.board.at(*destination, ignore=piece) is None
                        and self.board.can_start_move(piece, destination)):
                    moves.append((piece, destination))
        return moves

    def square_threats(self, king, destination):
        old = king.row, king.col, king.x, king.y
        king.row, king.col = destination
        king.x, king.y = cell_center(*destination)
        try:
            return sum(king in self.board.shot_targets(enemy)
                       for enemy in self.board.living() if enemy.side != king.side)
        finally:
            king.row, king.col, king.x, king.y = old

    def alert_king_damage(self, king):
        if king.side == "black":
            self.black_move_queue.clear()
            self.black_king_response = {"king": king, "phase": "choose",
                                        "piece": None, "destination": None}
            self.log_event(f"{self.describe_piece(king)} sofreu dano: IA busca fuga.")
            if king.is_moving:
                safe = king.dest is not None and self.square_threats(king, king.dest) == 0
                self.black_king_response.update(
                    phase="ready_escape" if safe else "ready_clear",
                    piece=king, destination=king.dest)
            else:
                self.prepare_black_king_response()
            return
        self.set_paused(True, "king_damage")
        self.king_alert = {"king": king}
        self.log_event(f"{self.describe_piece(king)} sofreu dano: pausa tatica.")
        self.set_message("Rei sob ataque! ESPACO para continuar.")

    def prepare_black_king_response(self):
        alert = self.black_king_response
        king = alert["king"]
        moves = self.escape_moves(king)
        if moves:
            destination = min(moves, key=lambda square: self.square_threats(king, square))
            piece, phase = king, "ready_escape"
        else:
            choices = self.clearing_moves(king)
            if not choices:
                return
            piece, destination = choices[0]
            phase = "ready_clear"
        self.black_move_queue.insert(0, (piece, destination, False))
        alert.update(phase=phase, piece=piece, destination=destination)

    def update_black_king_response(self):
        alert = self.black_king_response
        if alert is None:
            return
        king = alert["king"]
        if not king.alive:
            self.black_king_response = None
            return
        if alert["phase"] == "choose":
            self.prepare_black_king_response()
            return
        piece, destination = alert["piece"], alert["destination"]
        if piece.is_moving:
            return
        if (piece.alive and (piece.row, piece.col) == destination
                and alert["phase"] == "ready_escape"):
            self.black_king_response = None
            return
        self.black_move_queue[:] = [order for order in self.black_move_queue
                                    if not (order[0] is piece and order[1] == destination)]
        alert.update(phase="choose", piece=None, destination=None)
        self.prepare_black_king_response()

    @staticmethod
    def describe_piece(piece):
        side = "branca" if piece.side == "white" else "preta"
        return f"{KIND_NAMES[piece.kind]} {side}"

    @staticmethod
    def square_name(row, col):
        return f"{chr(ord('a') + col)}{8 - row}"

    def remove_piece(self, piece, impact=True, cause="other", attacker=None):
        if not piece.alive:
            return
        piece.alive = False
        piece.is_moving = False
        if self.metrics is not None and not self.metrics.saved:
            self.metrics.deaths.append({"side": piece.side, "piece": piece.kind,
                                        "cause": cause, "attacker_side": attacker.owner.side
                                        if attacker else None,
                                        "attacker_piece": attacker.owner_kind if attacker else None,
                                        "game_seconds": self.elapsed})
        if impact:
            color = RED if piece.side == "white" else BLUE
            for _ in range(18):
                self.particles.append(Particle(piece.x, piece.y, color))
            self.particles.append(Particle(piece.x, piece.y, GOLD, life=0.18, radius=18))
        if piece.kind == "K":
            self.winner = "black" if piece.side == "white" else "white"
            self.selected = None
            self.play_sound("checkmate")
            self.save_match_metrics("victory" if self.winner == "white" else "defeat",
                                    "king_destroyed")
        elif impact:
            self.play_sound("capture")

    def kinetic_collisions(self):
        pieces = self.board.living()

        def square(piece):
            return (int((piece.y - BOARD_Y) // CELL),
                    int((piece.x - BOARD_X) // CELL))

        def blocked_mover(piece, piece_square, other, other_square):
            if not piece.is_moving:
                return False
            if piece.kind == "N" and not piece.landed_this_frame:
                return False
            if (other.kind == "N" and other.is_moving and not other.landed_this_frame):
                return False
            return piece_square == other_square

        collisions = set()
        # A move that is rolled back can occupy its original square again.
        # Resolve cascading conflicts before changing any positions.
        while True:
            new_collisions = set()
            for index, first in enumerate(pieces):
                for second in pieces[index + 1:]:
                    if (first.side == second.side and first.move_group is not None
                            and first.move_group is second.move_group):
                        continue
                    first_square = ((first.row, first.col) if first in collisions else square(first))
                    second_square = ((second.row, second.col) if second in collisions else square(second))
                    if first not in collisions and blocked_mover(first, first_square, second, second_square):
                        new_collisions.add(first)
                    if second not in collisions and blocked_mover(second, second_square, first, first_square):
                        new_collisions.add(second)
            new_collisions -= collisions
            if not new_collisions:
                break
            collisions.update(new_collisions)
        for piece in collisions:
            piece.x, piece.y = cell_center(piece.row, piece.col)
            piece.dest = None
            piece.is_moving = False
            piece.automatic_move = False
            piece.sound_order = None

    def update_pieces(self, dt):
        for piece in self.board.living():
            piece.flash = max(0.0, piece.flash - dt)
            piece.cooldown = max(0.0, piece.cooldown - dt)
            piece.landed_this_frame = False
            if not piece.is_moving or piece.dest is None:
                continue
            target_x, target_y = cell_center(*piece.dest)
            dx, dy = target_x - piece.x, target_y - piece.y
            distance = math.hypot(dx, dy)
            travel = piece.speed * piece.effects.get("haste", (0, 1))[1] * dt
            if distance <= travel:
                piece.x, piece.y = target_x, target_y
                piece.landed_this_frame = True
            elif distance:
                piece.x += dx / distance * travel
                piece.y += dy / distance * travel

        self.kinetic_collisions()
        for piece in self.board.living():
            if piece.is_moving and piece.landed_this_frame and piece.dest is not None:
                origin = self.square_name(piece.row, piece.col)
                destination = self.square_name(*piece.dest)
                self.log_event(f"{self.describe_piece(piece)}: {origin} -> {destination}")
                if self.metrics is not None and not self.metrics.saved:
                    self.metrics.moves[piece.side] += 1
                order = piece.sound_order
                queue = self.move_queue if piece.side == "white" else self.black_move_queue
                if (order is None or not any(pending is order for pending in queue)
                        or piece.dest == order[1]):
                    self.play_sound("move")
                piece.sound_order = None
                piece.row, piece.col = piece.dest
                piece.dest = None
                piece.is_moving = False
                piece.automatic_move = False
                if not piece.manual_attack_direction:
                    piece.attack_direction = initial_attack_direction(piece.kind, piece.side,
                                                                       piece.col)
                if piece.kind == "P" and piece.row == (0 if piece.side == "white" else 7):
                    if piece.side == "black":
                        self.promote_pawn(piece, "Q")
                    else:
                        self.promotion_queue.append(piece)
                        self.set_paused(True, "promotion")
                        self.queue_drag = None
                        self.board_drag = None
                        self.attack_drag = None
                        self.log_open = False
            piece.landed_this_frame = False
        groups = {id(piece.move_group): piece.move_group for piece in self.board.living()
                  if piece.move_group is not None}
        for group in groups.values():
            if not any(member.alive and member.is_moving for member in group):
                for member in group:
                    member.move_group = None

    def fire_weapons(self):
        for piece in self.board.living():
            if piece.is_moving or piece.cooldown > 0 or "silence" in piece.effects:
                continue
            targets = self.board.shot_targets(piece)
            if not targets:
                continue
            for target in targets:
                self.projectiles.append(Projectile(piece, target))
                if self.metrics is not None and not self.metrics.saved:
                    self.metrics.shots[piece.side] += 1
            piece.cooldown = piece.fire_rate

    def update_projectiles(self, dt):
        for projectile in self.projectiles:
            if not projectile.alive:
                continue
            target = projectile.target
            if not target.alive:
                projectile.alive = False
                continue
            projectile.trail.append((projectile.x, projectile.y))
            if len(projectile.trail) > 5:
                projectile.trail.pop(0)
            dx, dy = target.x - projectile.x, target.y - projectile.y
            distance = math.hypot(dx, dy)
            travel = projectile.speed * dt
            # A projectile already in flight keeps pursuing a jumping knight,
            # but cannot deal damage until it reaches an endpoint of the jump.
            if target.is_airborne_knight():
                if distance:
                    step = min(travel, distance)
                    projectile.x += dx / distance * step
                    projectile.y += dy / distance * step
                continue
            if distance <= max(travel, target.radius + 3):
                self.play_sound("hit")
                damage = self.board.projectile_damage(projectile.owner_kind,
                                                      projectile.damage, target)
                if self.metrics is not None and not self.metrics.saved:
                    self.metrics.hits[projectile.owner.side] += 1
                    self.metrics.damage[projectile.owner.side] += min(target.hp, damage)
                target.hp -= damage
                target.flash = 0.16
                for _ in range(5):
                    self.particles.append(Particle(target.x, target.y, GOLD))
                projectile.alive = False
                if target.hp <= 0:
                    row = max(0, min(BOARD_SIZE - 1, int((target.y - BOARD_Y) // CELL)))
                    col = max(0, min(BOARD_SIZE - 1, int((target.x - BOARD_X) // CELL)))
                    self.log_event(f"{self.describe_piece(projectile.owner)} abateu "
                                   f"{self.describe_piece(target)} em {self.square_name(row, col)}")
                    self.remove_piece(target, cause="projectile", attacker=projectile)
                    shooter = projectile.owner
                    if shooter.alive and self.winner is None and self.auto_advance_enabled:
                        self.enqueue_capture_advance(shooter, (row, col))
                    if self.winner:
                        break
                elif target.kind == "K" and damage > 0:
                    self.alert_king_damage(target)
                    if target.side == "white":
                        break
            elif distance:
                projectile.x += dx / distance * travel
                projectile.y += dy / distance * travel
        self.projectiles = [shot for shot in self.projectiles if shot.alive]

    def ai_turn(self):
        pending = {piece for piece, _, _ in self.black_move_queue}
        black_pieces = [p for p in self.board.living()
                        if p.side == "black" and not p.is_moving and p not in pending
                        and not (self.black_king_response is not None
                                 and p is self.black_king_response["king"])]
        white_pieces = [p for p in self.board.living() if p.side == "white"]
        if not black_pieces or not white_pieces:
            return
        candidates = []
        for piece in black_pieces:
            for destination in self.board.legal_moves(piece):
                row, col = destination
                target = self.board.at(row, col)
                if target is not None:
                    continue
                x, y = cell_center(row, col)
                closest = min(math.hypot(enemy.x - x, enemy.y - y) for enemy in white_pieces)
                old_distance = min(math.hypot(enemy.x - piece.x, enemy.y - piece.y)
                                   for enemy in white_pieces)
                score = max(-20, min(20, (old_distance - closest) / 18))
                if piece.hp < piece.max_hp * 0.35:
                    score -= 4
                for enemy in white_pieces:
                    if self.can_shoot_from(piece, destination, enemy):
                        score += 24
                score += random.uniform(-4, 4)
                candidates.append((score, piece, destination))
        if candidates:
            _, piece, destination = max(candidates, key=lambda item: item[0])
            self.black_move_queue.append((piece, destination, False))
            self.start_black_capture_moves()

    def can_shoot_from(self, shooter, origin, target):
        row, col = origin
        dr, dc = target.row - row, target.col - col
        if shooter.kind == "N":
            return (dr, dc) in KNIGHT_STEPS
        if shooter.kind == "P":
            direction = 1 if shooter.side == "black" else -1
            return dr == direction and abs(dc) == 1
        if shooter.kind == "K":
            return max(abs(dr), abs(dc)) == 1
        if shooter.kind == "R":
            aligned = dr == 0 or dc == 0
        elif shooter.kind == "B":
            aligned = abs(dr) == abs(dc)
        else:
            aligned = dr == 0 or dc == 0 or abs(dr) == abs(dc)
        if not aligned:
            return False
        steps = max(abs(dr), abs(dc))
        step_r = 0 if dr == 0 else dr // abs(dr)
        step_c = 0 if dc == 0 else dc // abs(dc)
        for step in range(1, steps):
            if self.board.at(row + step_r * step, col + step_c * step, shooter):
                return False
        return True

    def update_particles(self, dt):
        for particle in self.particles:
            particle.life -= dt
            particle.x += particle.vx * dt
            particle.y += particle.vy * dt
            particle.vx *= max(0.0, 1.0 - dt * 2.2)
            particle.vy *= max(0.0, 1.0 - dt * 2.2)
        self.particles = [particle for particle in self.particles if particle.life > 0]

    def update(self, dt):
        remaining = dt
        while remaining > 0:
            if self.paused or self.winner or self.spell_setup:
                self.update_frame(remaining)
                return
            timers = [duration for piece in self.board.living()
                      for duration, _ in piece.effects.values() if duration > 0]
            step = min(remaining, min(timers)) if timers else remaining
            self.update_frame(step)
            remaining -= step
        if dt == 0:
            self.update_frame(0)

    def update_frame(self, dt):
        self.update_particles(dt)
        if self.message_timer > 0:
            self.message_timer -= dt
        if self.queue_drag is not None and self.queue_drag["dragging"]:
            self.queue_scroll_timer -= dt
            x, y = self.queue_drag["position"]
            if (self.queue_scroll_timer <= 0 and PANEL_X + 16 <= x < WIDTH - 28
                    and QUEUE_FIRST_Y - 15 <= y < QUEUE_NAV_Y + 18):
                _, orders, capacity = self.queue_view()
                old_offset = self.queue_offset
                if y < QUEUE_FIRST_Y + 8:
                    self.queue_offset = max(0, self.queue_offset - 1)
                elif y >= QUEUE_NAV_Y - 8:
                    self.queue_offset = min(max(0, len(orders) - capacity),
                                            self.queue_offset + 1)
                if self.queue_offset != old_offset:
                    self.queue_scroll_timer = 0.25
        if self.winner or self.spell_setup:
            return
        if self.paused:
            return
        self.elapsed += dt
        self.update_pieces(dt)
        self.board.update_attack_directions()
        if self.promotion_queue:
            self.update_spell_effects(dt)
            return
        if self.black_king_response is not None:
            self.start_black_capture_moves()
            self.start_next_queued_move()
        else:
            self.start_next_queued_move()
            self.start_black_capture_moves()
        self.update_black_king_response()
        self.refresh_blocked_orders()
        if self.paused:
            self.update_spell_effects(dt)
            return
        self.fire_weapons()
        self.update_projectiles(dt)
        self.update_spell_effects(dt)
        if self.paused or self.winner:
            return
        self.ai_timer -= dt
        if self.ai_timer <= 0 and not self.winner:
            self.ai_turn()
            self.ai_timer = random.uniform(1.5, 2.5)

    def handle_click(self, position):
        x, y = position
        if PANEL_X <= x < WIDTH - 16 and y >= QUEUE_FIRST_Y:
            return
        col = int((x - BOARD_X) // CELL)
        row = int((y - BOARD_Y) // CELL)
        if not in_bounds(row, col):
            self.selected = None
            return
        clicked = self.board.at(row, col)
        if self.selected is not None:
            piece = self.selected
            destination = (row, col)
            legal_now = destination in self.board.legal_moves(piece)

            if clicked is not None and clicked.side == "white" and not legal_now:
                if not clicked.is_moving:
                    self.selected = clicked
                    self.set_message(f"{KIND_NAMES[clicked.kind]} selecionado.")
                return
            self.enqueue_player_move(piece, destination)
            return
        if clicked is not None and clicked.side == "white" and not clicked.is_moving:
            self.selected = clicked
            self.set_message(f"{KIND_NAMES[clicked.kind]} selecionado.")
        else:
            self.selected = None

    def enqueue_player_move(self, piece, destination):
        if not piece.alive or piece.is_moving or not in_bounds(*destination):
            return
        origin = (piece.row, piece.col)
        has_moved = piece.has_moved
        for queued_piece, queued_destination, _ in self.move_queue:
            if queued_piece is piece:
                origin = queued_destination
                has_moved = True
        if origin == destination:
            return
        if not self.board.valid_move_pattern(piece, origin, destination, has_moved):
            self.set_message("Movimento invalido para esta peca.")
            return
        clicked = self.board.at(*destination)
        legal_now = destination in self.board.legal_moves(piece)
        pawn_capture = (piece.kind == "P" and clicked is not None
                        and clicked.side != piece.side and legal_now)
        self.move_queue.append((piece, destination, "capture" if pawn_capture else False))
        if (piece.kind == "K" and destination in self.board.attacked_squares(
                piece.side, ignore=piece)):
            status = "Rei: destino ameacado, ordem aguardando"
        else:
            status = "Ordem aguardando ficar legal" if not legal_now else "Ordem adicionada a fila"
        self.set_message(f"{status} ({len(self.move_queue)}).")
        self.selected = None
        if not any(p.side == "white" and p.is_moving for p in self.board.living()):
            self.start_next_queued_move()

    def start_board_drag(self, position):
        x, y = position
        row, col = int((y - BOARD_Y) // CELL), int((x - BOARD_X) // CELL)
        piece = self.board.at(row, col) if in_bounds(row, col) else None
        if piece is None or piece.side != "white" or piece.is_moving:
            return False
        self.board_drag = {"piece": piece, "start": position, "position": position,
                           "dragging": False}
        return True

    def finish_board_drag(self, position):
        drag = self.board_drag
        self.board_drag = None
        if drag is None:
            return
        start = drag["start"]
        start_square = (int((start[1] - BOARD_Y) // CELL),
                        int((start[0] - BOARD_X) // CELL))
        end_square = (int((position[1] - BOARD_Y) // CELL),
                      int((position[0] - BOARD_X) // CELL))
        if not drag["dragging"] and end_square == start_square:
            self.handle_click(position)
            return
        row, col = end_square
        if not in_bounds(row, col):
            self.set_message("Destino fora do tabuleiro.")
            return
        piece = drag["piece"]
        if not piece.alive or piece.is_moving:
            self.set_message("Peca indisponivel para mover.")
            return
        self.enqueue_player_move(piece, (row, col))

    def queue_view(self):
        active = self.active_white_move()
        orders = self.visible_move_queue(active)
        capacity = QUEUE_ROWS - int(active is not None)
        self.queue_offset = max(0, min(self.queue_offset, max(0, len(orders) - capacity)))
        return active, orders, capacity

    def refresh_blocked_orders(self):
        previous = self.blocked_orders
        current = {}
        seen = set()
        for order in self.move_queue:
            piece, destination, kind = order
            if piece in seen:
                continue
            seen.add(piece)
            if (not piece.alive or piece.is_moving
                    or (piece.row, piece.col) == destination):
                continue
            if (kind is not True and not self.board.valid_move_pattern(
                    piece, (piece.row, piece.col), destination, piece.has_moved)):
                continue
            step = self.board.progress_step(piece, destination, kind is True, kind == "capture")
            capture = destination if kind is True or kind == "capture" else None
            if step is not None and self.board.can_start_move(piece, step, capture):
                continue
            previous_entry = previous.get(id(order))
            since = (previous_entry[1] if previous_entry is not None
                     and previous_entry[0] is order else self.elapsed)
            current[id(order)] = (order, since)
        self.blocked_orders = current

    def blocked_order_seconds(self, order):
        entry = self.blocked_orders.get(id(order))
        if entry is None or entry[0] is not order:
            return None
        return max(0, int(self.elapsed - entry[1]))

    def queue_index_at(self, position):
        x, y = position
        active, orders, _ = self.queue_view()
        if not (PANEL_X + 16 <= x < WIDTH - 28):
            return None
        line = (y - QUEUE_FIRST_Y) // QUEUE_ROW_HEIGHT
        if line < 0 or line >= QUEUE_ROWS or (active is not None and line == 0):
            return None
        visible_index = self.queue_offset + line - int(active is not None)
        if visible_index >= len(orders):
            return None
        order = orders[visible_index]
        return next(i for i, candidate in enumerate(self.move_queue) if candidate is order)

    def handle_queue_press(self, position):
        x, y = position
        _, orders, capacity = self.queue_view()
        if QUEUE_NAV_Y <= y < QUEUE_NAV_Y + 25:
            if PANEL_X + 16 <= x < PANEL_X + 66:
                self.queue_offset = max(0, self.queue_offset - capacity)
            elif WIDTH - 78 <= x < WIDTH - 28:
                self.queue_offset = min(max(0, len(orders) - capacity),
                                        self.queue_offset + capacity)
            return True
        index = self.queue_index_at(position)
        if index is None:
            return (PANEL_X <= x < WIDTH - 16
                    and QUEUE_FIRST_Y <= y < QUEUE_NAV_Y + 25)
        self.queue_drag = {"order": self.move_queue[index], "start": position,
                           "position": position, "dragging": False}
        self.queue_scroll_timer = 0.0
        return True

    def handle_queue_motion(self, position):
        if self.queue_drag is None:
            return
        self.queue_drag["position"] = position
        start = self.queue_drag["start"]
        if math.hypot(position[0] - start[0], position[1] - start[1]) >= 5:
            self.queue_drag["dragging"] = True

    def handle_queue_release(self, position):
        drag = self.queue_drag
        self.queue_drag = None
        if drag is None:
            return
        # Match identity, not equality: identical queued orders are independent.
        source = next((i for i, order in enumerate(self.move_queue)
                       if order is drag["order"]), None)
        if source is None:
            return
        _, orders, _ = self.queue_view()
        if not any(order is drag["order"] for order in orders):
            return
        target = self.queue_index_at(position)
        if target is None:
            return
        if drag["dragging"]:
            target_order = self.move_queue[target]
            if (drag["order"][2] is True) != (target_order[2] is True):
                self.set_message("Avancos por abate tem prioridade.")
                return
            order = self.move_queue.pop(source)
            target = next(i for i, candidate in enumerate(self.move_queue)
                          if candidate is target_order) if target_order is not order else source
            if source < target and target_order is not order:
                target += 1
            self.move_queue.insert(target, order)
            self.set_message("Fila reordenada.")
        elif target == source:
            self.move_queue.pop(source)
            self.set_message("Ordem da fila cancelada.")
        self.queue_view()

    def clear_finished_white_orders(self):
        remaining = []
        for order in self.move_queue:
            piece, destination, _ = order
            if not piece.alive:
                self.set_message("Ordem descartada: peca foi destruida.")
            elif (order is not self.active_white_order or piece.is_moving
                  or (piece.row, piece.col) != destination):
                remaining.append(order)
            else:
                self.active_white_order = None
        self.move_queue[:] = remaining

    def start_next_queued_move(self):
        if self.queue_drag is not None:
            return
        self.clear_finished_white_orders()
        if any(piece.side == "white" and piece.is_moving for piece in self.board.living()):
            return
        self.active_white_order = None
        if not self.move_queue:
            return
        index = 0
        processed = set()
        while index < len(self.move_queue):
            order = self.move_queue[index]
            piece, destination, kind = order
            if piece.is_moving or piece in processed:
                index += 1
                continue
            processed.add(piece)
            if (piece.row, piece.col) == destination:
                self.move_queue.pop(index)
                processed.remove(piece)
                continue
            automatic = kind is True
            if not automatic and not self.board.valid_move_pattern(
                    piece, (piece.row, piece.col), destination, piece.has_moved):
                self.move_queue.pop(index)
                self.set_message("Ordem invalida descartada da fila.")
                processed.remove(piece)
                continue
            pawn_capture = kind == "capture"
            step = self.board.progress_step(piece, destination, automatic, pawn_capture)
            if step is not None and self.board.move_piece(
                    piece, step, capture_destination=destination
                    if automatic or pawn_capture else None):
                piece.automatic_move = automatic
                piece.sound_order = order
                self.active_white_order = order
                return
            index += 1

    def start_black_capture_moves(self):
        processed = set()
        for order in self.black_move_queue[:]:
            piece, destination, automatic = order
            if not piece.alive:
                self.black_move_queue.remove(order)
                continue
            if piece in processed:
                continue
            processed.add(piece)
            if piece.is_moving:
                continue
            if (piece.row, piece.col) == destination:
                self.black_move_queue.remove(order)
                continue
            step = self.board.progress_step(piece, destination, automatic)
            if step is not None and self.board.move_piece(
                    piece, step, capture_destination=destination if automatic else None):
                piece.automatic_move = automatic
                piece.sound_order = order

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.save_match_metrics("abandoned", "quit")
                return False
            if (event.type == pygame.MOUSEBUTTONDOWN and self.metrics is not None
                    and not self.metrics.saved):
                button = {1: "left", 2: "middle", 3: "right"}.get(event.button)
                if button is not None:
                    self.metrics.clicks[button] += 1
                elif event.button not in (4, 5, 6, 7):
                    self.metrics.clicks["other"] += 1
            if self.spell_setup:
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        if self.fen_focused:
                            self.fen_focused = False
                            self.fen_select_all = False
                        else:
                            return False
                        continue
                    if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        self.start_match()
                    elif event.key == pygame.K_TAB:
                        self.fen_focused = not self.fen_focused
                        self.fen_select_all = False
                    elif self.fen_focused:
                        self.handle_fen_key(event)
                    elif event.key == pygame.K_a:
                        self.auto_advance_enabled = not self.auto_advance_enabled
                    elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                        self.toggle_spell_setup(list(SPELLS)[event.key - pygame.K_1])
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if FEN_INPUT_RECT.collidepoint(event.pos):
                        offset = self.fen_text_offset()
                        self.fen_focused = True
                        self.fen_select_all = False
                        relative_x = event.pos[0] - FEN_INPUT_RECT.x - 6 + offset
                        self.fen_cursor = min(
                            range(len(self.fen_text) + 1),
                            key=lambda index: abs(self.small_font.size(
                                self.fen_text[:index])[0] - relative_x))
                    elif SPELL_START_RECT.collidepoint(event.pos):
                        self.fen_focused = False
                        self.start_match()
                    elif AUTO_ADVANCE_RECT.collidepoint(event.pos):
                        self.fen_focused = False
                        self.auto_advance_enabled = not self.auto_advance_enabled
                    else:
                        self.fen_focused = False
                        for spell_id, rect in zip(SPELLS, SPELL_MENU_ROWS):
                            if rect.collidepoint(event.pos):
                                self.toggle_spell_setup(spell_id)
                                break
                continue
            if self.promotion_queue:
                if event.type == pygame.KEYDOWN:
                    keys = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4)
                    if event.key in keys:
                        self.choose_promotion(PROMOTION_KINDS[keys.index(event.key)])
                    elif event.key == pygame.K_ESCAPE:
                        self.save_match_metrics("abandoned", "quit")
                        return False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    for kind, rect in zip(PROMOTION_KINDS, PROMOTION_BOXES):
                        if rect.collidepoint(event.pos):
                            self.choose_promotion(kind)
                            break
                continue
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if self.attack_drag is not None:
                        self.attack_drag = None
                        continue
                    if self.log_open:
                        self.log_open = False
                        continue
                    if self.spell_targeting is not None:
                        self.spell_targeting = None
                        self.spell_target = None
                        self.set_message("Magia cancelada.")
                        continue
                    self.save_match_metrics("abandoned", "quit")
                    return False
                if event.key == pygame.K_l:
                    self.log_open = not self.log_open
                    self.queue_drag = None
                    self.board_drag = None
                    self.attack_drag = None
                    continue
                if event.key == pygame.K_a and not self.log_open and self.winner is None:
                    hovered = self.hovered_piece(pygame.mouse.get_pos())
                    piece = hovered if hovered is not None and hovered.side == "white" else self.selected
                    if piece is not None and piece.alive and piece.side == "white":
                        piece.manual_attack_direction = False
                        self.board.update_attack_directions()
                        self.set_message("Direcao de ataque automatica.")
                    continue
                if self.log_open and event.key in (pygame.K_UP, pygame.K_DOWN,
                                                   pygame.K_PAGEUP, pygame.K_PAGEDOWN):
                    delta = LOG_VISIBLE_ROWS if event.key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN) else 1
                    if event.key in (pygame.K_DOWN, pygame.K_PAGEDOWN):
                        delta = -delta
                    self.log_scroll = max(0, min(max(0, len(self.game_log) - LOG_VISIBLE_ROWS),
                                                 self.log_scroll + delta))
                    continue
                if event.key == pygame.K_SPACE and self.winner is None:
                    self.paused = not self.paused
                if event.key == pygame.K_r:
                    self.save_match_metrics("abandoned", "restart")
                    self.__init__()
                if (not self.log_open and self.winner is None
                        and event.key in (pygame.K_F1, pygame.K_F2, pygame.K_F3)):
                    index = event.key - pygame.K_F1
                    if index < len(self.selected_spells):
                        self.select_spell(self.selected_spells[index])
            if self.log_open and event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP,
                                                pygame.MOUSEMOTION, pygame.MOUSEWHEEL):
                if event.type == pygame.MOUSEWHEEL:
                    self.log_scroll = max(0, min(max(0, len(self.game_log) - LOG_VISIBLE_ROWS),
                                                 self.log_scroll + event.y))
                elif (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                      and LOG_CLOSE_RECT.collidepoint(event.pos)):
                    self.log_open = False
                continue
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 3:
                    self.board_drag = None
                    piece = self.hovered_piece(event.pos)
                    if piece is None:
                        col = int((event.pos[0] - BOARD_X) // CELL)
                        row = int((event.pos[1] - BOARD_Y) // CELL)
                        piece = next((p for p in reversed(self.board.living())
                                      if int((p.y - BOARD_Y) // CELL) == row
                                      and int((p.x - BOARD_X) // CELL) == col), None)
                    if (self.winner is None and self.spell_targeting is None
                            and piece is not None and piece.side == "white"):
                        self.attack_drag = {"piece": piece, "start": event.pos,
                                            "position": event.pos, "dragging": False}
                    else:
                        self.selected = None
                        self.spell_targeting = None
                        self.spell_target = None
                elif event.button == 1 and LOG_BUTTON_RECT.collidepoint(event.pos):
                    self.log_open = True
                    self.queue_drag = None
                    self.board_drag = None
                    self.attack_drag = None
                elif event.button == 1 and self.winner is None:
                    card = next((index for index, rect in enumerate(SPELL_CARD_RECTS)
                                 if rect.collidepoint(event.pos)
                                 and index < len(self.selected_spells)), None)
                    if card is not None:
                        self.select_spell(self.selected_spells[card])
                    elif self.spell_targeting is not None:
                        self.spell_click(event.pos)
                    elif not self.handle_queue_press(event.pos):
                        if not self.start_board_drag(event.pos):
                            self.handle_click(event.pos)
            if event.type == pygame.MOUSEWHEEL:
                x, y = pygame.mouse.get_pos()
                if (PANEL_X <= x < WIDTH - 16
                        and QUEUE_FIRST_Y <= y < QUEUE_NAV_Y + 25):
                    _, orders, capacity = self.queue_view()
                    self.queue_offset = max(0, min(max(0, len(orders) - capacity),
                                                   self.queue_offset - event.y))
            if event.type == pygame.MOUSEMOTION and self.queue_drag is not None:
                self.handle_queue_motion(event.pos)
            if event.type == pygame.MOUSEMOTION and self.board_drag is not None:
                self.board_drag["position"] = event.pos
                start = self.board_drag["start"]
                if math.hypot(event.pos[0] - start[0], event.pos[1] - start[1]) >= 5:
                    self.board_drag["dragging"] = True
            if event.type == pygame.MOUSEMOTION and self.attack_drag is not None:
                self.attack_drag["position"] = event.pos
                start = self.attack_drag["start"]
                if math.hypot(event.pos[0] - start[0], event.pos[1] - start[1]) >= 5:
                    self.attack_drag["dragging"] = True
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.handle_queue_release(event.pos)
                self.finish_board_drag(event.pos)
            if event.type == pygame.MOUSEBUTTONUP and event.button == 3:
                drag = self.attack_drag
                self.attack_drag = None
                if (drag is not None and drag["piece"].alive
                        and math.hypot(event.pos[0] - drag["start"][0],
                                       event.pos[1] - drag["start"][1]) >= 5):
                    piece = drag["piece"]
                    direction = closest_direction(piece.kind, piece.side,
                                                  event.pos[1] - piece.y,
                                                  event.pos[0] - piece.x)
                    if direction is not None:
                        piece.attack_direction = direction
                        piece.manual_attack_direction = True
                        if not piece.is_moving:
                            self.selected = piece
                        self.set_message("Direcao de ataque manual. [A] para automatica.")
                elif drag is not None:
                    self.selected = None
        return True

    def draw_text(self, text, x, y, color=WHITE, font=None):
        image = (font or self.font).render(str(text), True, color)
        self.screen.blit(image, (x, y))

    def draw_fitted_text(self, text, x, y, max_width, color=WHITE, font=None):
        font = font or self.font
        if font.size(text)[0] > max_width:
            while text and font.size(text + "...")[0] > max_width:
                text = text[:-1]
            text += "..."
        self.draw_text(text, x, y, color, font)

    def draw_board(self):
        legal_moves = set(self.board.legal_moves(self.selected)) if self.selected else set()
        spell_moves = set()
        if (self.spell_targeting == "diversion" and self.spell_target is not None
                and self.spell_target.alive and not self.spell_target.is_moving):
            spell_moves = {square for square in self.board.legal_moves(self.spell_target)
                           if self.board.at(*square, ignore=self.spell_target) is None
                           and self.board.can_start_move(self.spell_target, square)}
        for row in range(BOARD_SIZE):
            for col in range(BOARD_SIZE):
                color = LIGHT_SQUARE if (row + col) % 2 == 0 else DARK_SQUARE
                rect = pygame.Rect(BOARD_X + col * CELL, BOARD_Y + row * CELL, CELL, CELL)
                pygame.draw.rect(self.screen, color, rect)
                if (row, col) in legal_moves:
                    pygame.draw.rect(self.screen, (95, 190, 129, 80), rect)
                    pygame.draw.circle(self.screen, (83, 169, 118), rect.center, 9)
                if (row, col) in spell_moves:
                    pygame.draw.circle(self.screen, BLUE, rect.center, 9)

        if self.selected is not None:
            rect = pygame.Rect(BOARD_X + self.selected.col * CELL,
                               BOARD_Y + self.selected.row * CELL, CELL, CELL)
            pygame.draw.rect(self.screen, GOLD, rect, 4)
            for enemy in self.board.shot_targets(self.selected):
                pygame.draw.line(self.screen, (245, 108, 87), (self.selected.x, self.selected.y),
                                 (enemy.x, enemy.y), 2)
            for defender in self.board.defenders(self.selected):
                pygame.draw.line(self.screen, BLUE, (defender.x, defender.y),
                                 (self.selected.x, self.selected.y), 3)
        pygame.draw.rect(self.screen, (185, 190, 196),
                         (BOARD_X, BOARD_Y, BOARD_PIXELS, BOARD_PIXELS), 2)
        for i in range(8):
            self.draw_text(chr(ord("a") + i), BOARD_X + i * CELL + 46,
                           BOARD_Y + BOARD_PIXELS + 2, (170, 179, 191), self.small_font)
            self.draw_text(str(8 - i), BOARD_X - 17, BOARD_Y + i * CELL + 42,
                           (170, 179, 191), self.small_font)

    def draw_piece(self, piece):
        x, y = round(piece.x), round(piece.y)
        image = self.piece_images[(piece.side, piece.kind, piece.flash > 0)]
        self.screen.blit(image, image.get_rect(center=(x, y - 2)))
        dr, dc = piece.attack_direction
        length = math.hypot(dr, dc)
        ux, uy = dc / length, dr / length
        start = (x + ux * 28, y + uy * 28)
        end = (x + ux * 43, y + uy * 43)
        color = GOLD if piece.manual_attack_direction else BLUE
        pygame.draw.line(self.screen, color, start, end, 3)
        pygame.draw.polygon(self.screen, color, [end,
                            (end[0] - ux * 8 - uy * 4, end[1] - uy * 8 + ux * 4),
                            (end[0] - ux * 8 + uy * 4, end[1] - uy * 8 - ux * 4)])
        for index, spell_id in enumerate(piece.effects):
            color = {"shield": BLUE, "haste": GREEN, "silence": RED}[spell_id]
            pygame.draw.circle(self.screen, color, (x - 12 + index * 12, y - 34), 4)
        hp_width = 48
        hp_ratio = max(0.0, piece.hp / piece.max_hp)
        pygame.draw.rect(self.screen, (43, 47, 54), (x - hp_width // 2, y + 33, hp_width, 5))
        hp_color = GREEN if hp_ratio > 0.5 else GOLD if hp_ratio > 0.25 else RED
        pygame.draw.rect(self.screen, hp_color,
                         (x - hp_width // 2, y + 33, int(hp_width * hp_ratio), 5))
        cooldown_ratio = 1.0 - min(1.0, piece.cooldown / piece.fire_rate)
        pygame.draw.rect(self.screen, (43, 47, 54), (x - hp_width // 2, y + 40, hp_width, 3))
        pygame.draw.rect(self.screen, BLUE,
                         (x - hp_width // 2, y + 40, int(hp_width * cooldown_ratio), 3))
        if piece.is_moving and piece.dest:
            tx, ty = cell_center(*piece.dest)
            self.draw_dashed_line((x, y), (tx, ty), (255, 255, 255), 2)

    def hovered_piece(self, position):
        for piece in reversed(self.board.living()):
            image = self.piece_images[(piece.side, piece.kind, piece.flash > 0)]
            rect = image.get_rect(center=(round(piece.x), round(piece.y) - 2))
            if rect.collidepoint(position):
                return piece
        return None

    def piece_info_lines(self, piece):
        defenders = self.board.defenders(piece)
        side = "branca" if piece.side == "white" else "preta"
        lines = [
            f"{KIND_NAMES[piece.kind]} {side}  |  Valor: {PIECE_VALUES[piece.kind]}",
            f"HP: {piece.hp:g} / {piece.max_hp:g}  |  Dano: {piece.damage:g}",
            f"Armadura: {len(defenders) * ARMOR_PER_DEFENDER}  |  Defensores: {len(defenders)}",
            f"Direcao de ataque: {'manual' if piece.manual_attack_direction else 'automatica'}",
            f"Dano recebido estimado: ~{self.board.incoming_damage_rate(piece):g}/s",
            f"Recarga: {max(0, piece.cooldown):.1f} s restante / {piece.fire_rate:g} s",
            f"Velocidade: {piece.speed * piece.effects.get('haste', (0, 1))[1]:g} px/s"
            f"  |  Tiro: {piece.projectile_speed:g} px/s",
        ]
        if piece.is_moving and piece.dest is not None:
            lines.append(f"Em movimento para {self.square_name(*piece.dest)}: nao atira nem defende")
        else:
            lines.append("Estado: parada")
        if piece.kind == "K":
            lines.append("Rei: nao recebe armadura")
            alert = self.king_alert if piece.side == "white" else self.black_king_response
            if alert is not None and alert["king"] is piece:
                lines.append("Sob ataque: pausa tatica" if piece.side == "white"
                             else "Sob ataque: resposta de fuga em andamento")
        elif piece.is_airborne_knight():
            lines.append("Em salto: nao pode ser atingido nem defendido")
        elif defenders:
            lines.append("Atacante de valor menor ignora a armadura")
        for spell_id, (remaining, _) in piece.effects.items():
            lines.append(f"{SPELLS[spell_id]['name']}: {remaining:.1f} s")
        return lines

    def draw_piece_tooltip(self, position):
        if self.spell_setup or self.log_open or self.promotion_queue or self.winner:
            return
        if self.queue_drag is not None and self.queue_drag["dragging"]:
            return
        dragging = self.board_drag is not None and self.board_drag["dragging"]
        selected = (self.board_drag["piece"] if dragging else
                    self.selected if self.spell_targeting is None else None)
        row = int((position[1] - BOARD_Y) // CELL)
        col = int((position[0] - BOARD_X) // CELL)
        destination = (row, col)
        if (selected is not None and selected.alive and not selected.is_moving
                and in_bounds(row, col)
                and destination != (selected.row, selected.col)
                and destination in self.board.legal_moves(selected)
                and self.board.at(row, col, ignore=selected) is None
                and not any(p is not selected
                            and (int((p.y - BOARD_Y) // CELL), int((p.x - BOARD_X) // CELL))
                            == destination for p in self.board.living())
                and self.board.can_start_move(selected, destination)):
            rate = self.board.damage_rate_at(selected, destination)
            lines = [f"Casa {self.square_name(row, col)}: dano estimado",
                     f"Recebera ~{rate:g} de dano/s ao chegar",
                     "Ameacas e efeitos atuais; tiros em voo nao incluidos"]
        else:
            if dragging:
                return
            piece = self.hovered_piece(position)
            if piece is None:
                return
            lines = self.piece_info_lines(piece)
        padding = 10
        line_height = self.small_font.get_linesize() + 3
        width = max(self.small_font.size(line)[0] for line in lines) + padding * 2
        height = len(lines) * line_height + padding * 2
        x, y = position[0] + 16, position[1] + 18
        if x + width > WIDTH:
            x = position[0] - width - 16
        if y + height > HEIGHT:
            y = position[1] - height - 18
        rect = pygame.Rect(max(0, x), max(0, y), width, height)
        pygame.draw.rect(self.screen, PANEL, rect, border_radius=7)
        pygame.draw.rect(self.screen, BLUE, rect, 2, border_radius=7)
        for index, line in enumerate(lines):
            self.draw_text(line, rect.x + padding, rect.y + padding + index * line_height,
                           GOLD if index == 0 else WHITE, self.small_font)

    def draw_move_queue(self):
        active = self.active_white_move()
        queued_orders = self.visible_move_queue(active)
        next_number = 1
        if active is not None:
            piece = active
            start = (piece.x, piece.y)
            self.draw_dashed_line(start, cell_center(*piece.dest), (84, 220, 232), 3)
            self.draw_order_marker(cell_center(*self.active_order_destination(active)), 1)
            next_number = 2

        projected_positions = ({active: self.active_order_destination(active)}
                               if active is not None else {})
        for index, (piece, destination, _) in enumerate(queued_orders, start=next_number):
            if piece not in projected_positions:
                projected_positions[piece] = (piece.row, piece.col)
            origin = projected_positions[piece]
            start = cell_center(*origin)
            end = cell_center(*destination)
            self.draw_dashed_line(start, end, (84, 220, 232), 3)
            self.draw_order_marker(end, index)
            projected_positions[piece] = destination

    def draw_board_drag(self):
        if self.board_drag is None or not self.board_drag["dragging"]:
            return
        piece = self.board_drag["piece"]
        if not piece.alive:
            return
        position = self.board_drag["position"]
        self.draw_dashed_line((piece.x, piece.y), position, GOLD, 2)
        image = self.piece_images[(piece.side, piece.kind, piece.flash > 0)].copy()
        image.set_alpha(180)
        self.screen.blit(image, image.get_rect(center=position))

    def visible_move_queue(self, active):
        if active is not None and self.active_white_order is not None:
            return [order for order in self.move_queue if order is not self.active_white_order]
        return list(self.move_queue)

    def active_order_destination(self, active):
        if self.active_white_order is not None and self.active_white_order[0] is active:
            return self.active_white_order[1]
        return active.dest

    def active_white_move(self):
        moving = [piece for piece in self.board.living()
                  if piece.side == "white" and piece.is_moving and piece.dest is not None]
        if not moving:
            return None
        for piece in moving:
            if piece.kind == "K":
                return piece
        return moving[0]

    def draw_order_marker(self, destination, number):
        marker = (destination[0] + 30, destination[1] - 30)
        pygame.draw.circle(self.screen, (22, 39, 51), marker, 15)
        pygame.draw.circle(self.screen, (84, 220, 232), marker, 15, 2)
        label = self.small_font.render(str(number), True, WHITE)
        self.screen.blit(label, label.get_rect(center=marker))

    def draw_dashed_line(self, start, end, color, width=1):
        dx, dy = end[0] - start[0], end[1] - start[1]
        length = math.hypot(dx, dy)
        if length == 0:
            return
        ux, uy = dx / length, dy / length
        for position in range(0, int(length), 14):
            end_pos = min(position + 7, length)
            pygame.draw.line(self.screen, color,
                             (start[0] + ux * position, start[1] + uy * position),
                             (start[0] + ux * end_pos, start[1] + uy * end_pos), width)

    def draw_panel(self):
        self.refresh_blocked_orders()
        pygame.draw.rect(self.screen, PANEL,
                         (PANEL_X, 24, WIDTH - PANEL_X - 16, HEIGHT - 48), border_radius=12)
        state = ("REI SOB ATAQUE!" if self.king_alert is not None else
                 "PAUSADO  |  TATICO" if self.paused else "EM EXECUCAO")
        state_color = RED if self.king_alert is not None else BLUE if self.paused else GREEN
        self.draw_text(state, PANEL_X + 16, 42, state_color, self.font)
        self.draw_text(f"Tempo: {int(self.elapsed // 60):02}:{int(self.elapsed % 60):02}",
                       PANEL_X + 220, 42, WHITE, self.small_font)
        white_count = sum(p.side == "white" for p in self.board.living())
        black_count = sum(p.side == "black" for p in self.board.living())
        if self.king_alert is not None:
            self.draw_fitted_text("Rei branco atingido: ESPACO para continuar", PANEL_X + 16, 73,
                                  WIDTH - PANEL_X - 32, GOLD, self.small_font)
        elif self.black_king_response is not None:
            self.draw_fitted_text("Rei preto sob ataque: IA busca fuga", PANEL_X + 16, 73,
                                  WIDTH - PANEL_X - 32, GOLD, self.small_font)
        else:
            self.draw_text(f"Brancas: {white_count}     Pretas: {black_count}",
                           PANEL_X + 16, 73, (205, 211, 221), self.small_font)
        self.draw_text("CORES DOS TIROS", PANEL_X + 16, 101, GOLD, self.small_font)
        for index, kind in enumerate(KINDS):
            x = PANEL_X + 20 + (index % 3) * 106
            y = 122 + (index // 3) * 20
            pygame.draw.circle(self.screen, PROJECTILE_COLORS[kind], (x, y + 7), 5)
            self.draw_text(KIND_NAMES[kind], x + 12, y, (205, 211, 221), self.small_font)
        if self.selected is not None:
            piece = self.selected
            self.draw_fitted_text(
                f"{KIND_NAMES[piece.kind]}  HP {int(piece.hp)}/{piece.max_hp}"
                f"  ARM {self.board.armor(piece)}  Valor {PIECE_VALUES[piece.kind]}",
                PANEL_X + 16, 176, WIDTH - PANEL_X - 32, GOLD, self.small_font)
        else:
            self.draw_text("Selecione uma peca branca.", PANEL_X + 16, 176,
                           (160, 170, 185), self.small_font)
        pygame.draw.line(self.screen, (67, 75, 91), (PANEL_X + 16, 205),
                         (WIDTH - 28, 205), 1)
        active_move, queued_orders, capacity = self.queue_view()
        self.draw_text(f"FILA DE MOVIMENTOS  ({len(queued_orders)} pendentes)",
                       PANEL_X + 16, 218, (84, 220, 232), self.font)
        self.draw_text("Arraste para ordenar  |  Clique para cancelar",
                       PANEL_X + 16, 250, (180, 193, 210), self.small_font)
        if active_move is None and not queued_orders:
            self.draw_text("Nenhuma ordem aguardando.", PANEL_X + 16, QUEUE_FIRST_Y + 7,
                           (160, 170, 185), self.small_font)
        else:
            line = 0
            if active_move is not None:
                row, col = self.active_order_destination(active_move)
                square = f"{chr(ord('a') + col)}{8 - row}"
                pygame.draw.rect(self.screen, (39, 68, 77),
                                 (PANEL_X + 12, QUEUE_FIRST_Y, WIDTH - PANEL_X - 40,
                                  QUEUE_ROW_HEIGHT - 2), border_radius=5)
                self.draw_text(f"1. Em curso: {KIND_NAMES[active_move.kind]} -> {square}",
                               PANEL_X + 20, QUEUE_FIRST_Y + 7, (84, 220, 232), self.small_font)
                line = 1
            first_number = 2 if active_move is not None else 1
            for index, (piece, destination, kind) in enumerate(
                    queued_orders[self.queue_offset:self.queue_offset + capacity],
                    start=first_number + self.queue_offset):
                square = f"{chr(ord('a') + destination[1])}{8 - destination[0]}"
                label = "Auto " if kind is True else ""
                dragging = (self.queue_drag is not None
                            and queued_orders[index - first_number] is self.queue_drag["order"])
                y = QUEUE_FIRST_Y + line * QUEUE_ROW_HEIGHT
                pygame.draw.rect(self.screen, (48, 73, 85) if dragging else (38, 44, 56),
                                 (PANEL_X + 12, y, WIDTH - PANEL_X - 40,
                                  QUEUE_ROW_HEIGHT - 2), border_radius=5)
                self.draw_text(f"{index}.  {label}{KIND_NAMES[piece.kind]} -> {square}",
                               PANEL_X + 20, y + 7, (220, 229, 236), self.small_font)
                order = queued_orders[index - first_number]
                seconds = self.blocked_order_seconds(order)
                if seconds is not None:
                    self.draw_text(f"AGUARDA {seconds}s", WIDTH - 165, y + 7,
                                   GOLD, self.small_font)
                self.draw_text("[X]", WIDTH - 61, y + 7, RED, self.small_font)
                line += 1
            if self.queue_drag is not None and self.queue_drag["dragging"]:
                target = self.queue_index_at(self.queue_drag["position"])
                if target is not None:
                    target_order = self.move_queue[target]
                    row = next(i for i, order in enumerate(queued_orders)
                               if order is target_order) - self.queue_offset
                    row += int(active_move is not None)
                    y = QUEUE_FIRST_Y + row * QUEUE_ROW_HEIGHT
                    pygame.draw.line(self.screen, GOLD, (PANEL_X + 12, y),
                                     (WIDTH - 28, y), 2)
            if len(queued_orders) > capacity:
                self.draw_text("[<]", PANEL_X + 16, QUEUE_NAV_Y + 3, WHITE, self.small_font)
                self.draw_text(f"{self.queue_offset + 1}-{min(len(queued_orders), self.queue_offset + capacity)}"
                               f" / {len(queued_orders)}",
                               PANEL_X + 140, QUEUE_NAV_Y + 3, (160, 170, 185), self.small_font)
                self.draw_text("[>]", WIDTH - 78, QUEUE_NAV_Y + 3, WHITE, self.small_font)
        pygame.draw.line(self.screen, (67, 75, 91), (PANEL_X + 16, 503),
                         (WIDTH - 28, 503), 1)
        self.draw_text("HISTORICO", PANEL_X + 16, 516, GOLD, self.font)
        pygame.draw.rect(self.screen, (48, 73, 95), LOG_BUTTON_RECT, border_radius=5)
        self.draw_text("VER TUDO [L]", LOG_BUTTON_RECT.x + 10, LOG_BUTTON_RECT.y + 6,
                       WHITE, self.small_font)
        recent = self.game_log[-LOG_PREVIEW_ROWS:]
        if not recent:
            self.draw_text("Nenhum movimento ou abate.", PANEL_X + 16, 555,
                           (160, 170, 185), self.small_font)
        for index, entry in enumerate(recent):
            y = 552 + index * 27
            pygame.draw.rect(self.screen, (38, 44, 56),
                             (PANEL_X + 12, y, WIDTH - PANEL_X - 40, 24), border_radius=4)
            self.draw_fitted_text(entry, PANEL_X + 18, y + 4, WIDTH - PANEL_X - 54,
                                  (220, 229, 236), self.small_font)
        for index, spell_id in enumerate(self.selected_spells):
            rect = SPELL_CARD_RECTS[index]
            available = self.spell_charges.get(spell_id, 0) > 0
            color = (48, 73, 95) if available else (45, 45, 45)
            pygame.draw.rect(self.screen, color, rect, border_radius=4)
            self.draw_fitted_text(f"F{index + 1} {SPELLS[spell_id]['name']}",
                                  rect.x + 5, rect.y + 5, rect.width - 10,
                                  GOLD if available else (140, 140, 140), self.small_font)
        self.draw_text("ESPACO: pausa  |  R: reiniciar  |  ESC: sair",
                       PANEL_X + 16, 720, (180, 193, 210), self.small_font)
        self.draw_text("Pecas: arraste para mover  |  Direito: limpar selecao",
                       PANEL_X + 16, 742, (180, 193, 210), self.small_font)
        self.draw_text("HP: verde/amarelo/vermelho  |  Recarga: azul",
                       PANEL_X + 16, 764, (180, 193, 210), self.small_font)
        if self.message_timer > 0:
            pygame.draw.rect(self.screen, (39, 46, 59),
                             (PANEL_X + 12, HEIGHT - 77, WIDTH - PANEL_X - 40, 36),
                             border_radius=7)
            self.draw_fitted_text(self.message, PANEL_X + 20, HEIGHT - 66,
                                  WIDTH - PANEL_X - 56, (221, 225, 233), self.small_font)

    def draw_effects(self):
        for projectile in self.projectiles:
            color = PROJECTILE_COLORS[projectile.owner_kind]
            trail_color = tuple(int(channel * 0.65) for channel in color)
            for index, point in enumerate(projectile.trail):
                radius = max(1, 5 - index)
                pygame.draw.circle(self.screen, trail_color, (round(point[0]), round(point[1])), radius)
            position = (round(projectile.x), round(projectile.y))
            pygame.draw.circle(self.screen, BLACK, position, 7)
            pygame.draw.circle(self.screen, color, position, 5)
        for particle in self.particles:
            ratio = max(0.0, particle.life / particle.max_life)
            color = tuple(int(channel * ratio) for channel in particle.color)
            pygame.draw.circle(self.screen, color, (round(particle.x), round(particle.y)),
                               max(1, int(particle.radius * ratio)))

    def draw_overlay(self):
        if self.winner:
            shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            shade.fill((8, 10, 15, 205))
            self.screen.blit(shade, (0, 0))
            title = "VITORIA!" if self.winner == "white" else "DERROTA"
            subtitle = "O rei inimigo foi destruido." if self.winner == "white" else "Seu rei foi destruido."
            text = self.large_font.render(title, True, GOLD if self.winner == "white" else RED)
            self.screen.blit(text, text.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 30)))
            sub = self.font.render(subtitle + "  Pressione R para reiniciar.", True, WHITE)
            self.screen.blit(sub, sub.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 20)))

    def draw_game_log(self):
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((8, 10, 15, 215))
        self.screen.blit(shade, (0, 0))
        rect = pygame.Rect(BOARD_X + 55, BOARD_Y + 45, BOARD_PIXELS - 110, 690)
        pygame.draw.rect(self.screen, PANEL, rect, border_radius=12)
        pygame.draw.rect(self.screen, BLUE, rect, 2, border_radius=12)
        self.draw_text("HISTORICO DA PARTIDA", rect.x + 24, rect.y + 20, GOLD, self.font)
        pygame.draw.rect(self.screen, (48, 73, 95), LOG_CLOSE_RECT, border_radius=5)
        self.draw_text("[X]", LOG_CLOSE_RECT.x + 15, LOG_CLOSE_RECT.y + 7, WHITE, self.small_font)
        self.draw_text("L / ESC: fechar   Setas, Page Up/Down ou roda: navegar",
                       rect.x + 24, rect.y + 50, (180, 193, 210), self.small_font)
        end = max(0, len(self.game_log) - self.log_scroll)
        start = max(0, end - LOG_VISIBLE_ROWS)
        entries = self.game_log[start:end]
        if not entries:
            self.draw_text("Nenhum movimento ou abate registrado.", rect.x + 24, rect.y + 88,
                           (180, 193, 210), self.font)
        for index, entry in enumerate(entries):
            self.draw_text(entry, rect.x + 24, rect.y + 88 + index * 23, WHITE, self.font)
        self.draw_text(f"Eventos {start + 1 if entries else 0}-{end} / {len(self.game_log)}",
                       rect.x + 24, rect.bottom - 35, (180, 193, 210), self.small_font)

    def draw_promotion_menu(self):
        if not self.promotion_queue:
            return
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((8, 10, 15, 205))
        self.screen.blit(shade, (0, 0))
        panel = pygame.Rect(BOARD_X + 112, BOARD_Y + 275, 576, 230)
        pygame.draw.rect(self.screen, PANEL, panel, border_radius=12)
        pygame.draw.rect(self.screen, GOLD, panel, 2, border_radius=12)
        self.draw_text("PROMOCAO DO PEAO", panel.x + 24, panel.y + 20, GOLD, self.font)
        self.draw_text("Escolha uma peca: clique ou pressione 1-4",
                       panel.x + 24, panel.y + 48, WHITE, self.small_font)
        for index, (kind, rect) in enumerate(zip(PROMOTION_KINDS, PROMOTION_BOXES), 1):
            pygame.draw.rect(self.screen, (48, 65, 78), rect, border_radius=7)
            image = self.piece_images[("white", kind, False)]
            self.screen.blit(image, image.get_rect(center=(rect.centerx, rect.y + 38)))
            label = self.small_font.render(f"{index}. {KIND_NAMES[kind]}", True, WHITE)
            self.screen.blit(label, label.get_rect(center=(rect.centerx, rect.bottom - 18)))

    def draw_spell_setup(self):
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((8, 10, 15, 225))
        self.screen.blit(shade, (0, 0))
        rect = pygame.Rect(BOARD_X + 110, BOARD_Y + 120, 580, 590)
        pygame.draw.rect(self.screen, PANEL, rect, border_radius=12)
        pygame.draw.rect(self.screen, BLUE, rect, 2, border_radius=12)
        self.draw_text("PREPARACAO DA PARTIDA", rect.x + 24, rect.y + 20, GOLD, self.font)
        self.draw_text(f"Escolha ate 3 cartas ({len(self.selected_spells)}/3); 1 uso de cada.",
                       rect.x + 24, rect.y + 50, WHITE, self.small_font)
        for index, (spell_id, card) in enumerate(zip(SPELLS, SPELL_MENU_ROWS), 1):
            selected = spell_id in self.selected_spells
            pygame.draw.rect(self.screen, (48, 73, 95) if selected else (38, 44, 56),
                             card, border_radius=6)
            self.draw_fitted_text(f"[{index}] {'[X]' if selected else '[ ]'} {SPELLS[spell_id]['name']}",
                                  card.x + 10, card.y + 8, card.width - 20, GOLD, self.font)
            self.draw_fitted_text(SPELLS[spell_id]["description"], card.x + 10, card.y + 38,
                                  card.width - 20, WHITE, self.small_font)
            spec = SPELLS[spell_id]
            if spell_id == "shield":
                details = f"{spec['power'] * 100:g}%  /  {spec['duration']:g}s"
            elif spell_id == "haste":
                details = f"x{spec['power']:g}  /  {spec['duration']:g}s"
            elif spell_id == "silence":
                details = f"{spec['duration']:g}s"
            else:
                details = ""
            self.draw_text(details, card.right - 105, card.y + 12, BLUE, self.small_font)
        pygame.draw.rect(self.screen, (38, 44, 56), AUTO_ADVANCE_RECT, border_radius=4)
        checked = "X" if self.auto_advance_enabled else " "
        self.draw_text(f"[{checked}] Avanco automatico apos abate (ambos) [A]",
                       AUTO_ADVANCE_RECT.x + 10, AUTO_ADVANCE_RECT.y + 5,
                       WHITE, self.small_font)
        self.draw_text("Posicao inicial (FEN):", FEN_INPUT_RECT.x, FEN_INPUT_RECT.y - 17,
                       WHITE, self.small_font)
        pygame.draw.rect(self.screen, (38, 44, 56), FEN_INPUT_RECT, border_radius=4)
        pygame.draw.rect(self.screen, BLUE if self.fen_focused else (100, 110, 125),
                         FEN_INPUT_RECT, 2, border_radius=4)
        clip = self.screen.get_clip()
        self.screen.set_clip(FEN_INPUT_RECT.inflate(-8, -4))
        caret_width = self.small_font.size(self.fen_text[:self.fen_cursor])[0]
        offset = self.fen_text_offset()
        text_x = FEN_INPUT_RECT.x + 6 - offset
        if self.fen_focused and self.fen_select_all:
            pygame.draw.rect(self.screen, (55, 90, 130),
                             (text_x, FEN_INPUT_RECT.y + 5,
                              self.small_font.size(self.fen_text)[0], 20))
        self.draw_text(self.fen_text, text_x, FEN_INPUT_RECT.y + 7, WHITE, self.small_font)
        if self.fen_focused and not self.fen_select_all:
            pygame.draw.line(self.screen, WHITE,
                             (text_x + caret_width, FEN_INPUT_RECT.y + 5),
                             (text_x + caret_width, FEN_INPUT_RECT.bottom - 5), 1)
        self.screen.set_clip(clip)
        if self.fen_error:
            self.draw_fitted_text(self.fen_error, FEN_INPUT_RECT.x, FEN_INPUT_RECT.bottom + 5,
                                  FEN_INPUT_RECT.width, RED, self.small_font)
        pygame.draw.rect(self.screen, (48, 93, 70), SPELL_START_RECT, border_radius=6)
        self.draw_text("INICIAR [ENTER]", SPELL_START_RECT.x + 30,
                       SPELL_START_RECT.y + 12, WHITE, self.font)

    def draw(self):
        self.screen.fill(BG)
        self.draw_board()
        for piece in self.board.living():
            self.draw_piece(piece)
        if self.attack_drag is not None and self.attack_drag["dragging"]:
            piece = self.attack_drag["piece"]
            pygame.draw.line(self.screen, GOLD, (piece.x, piece.y),
                             self.attack_drag["position"], 3)
        self.draw_move_queue()
        self.draw_board_drag()
        self.draw_effects()
        self.draw_overlay()
        self.draw_panel()
        self.draw_piece_tooltip(pygame.mouse.get_pos())
        if self.log_open:
            self.draw_game_log()
        self.draw_promotion_menu()
        if self.spell_setup:
            self.draw_spell_setup()
        pygame.display.flip()

    def run(self):
        running = True
        while running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            running = self.handle_events()
            if not running:
                break
            self.update(dt)
            self.draw()
        pygame.quit()


def main():
    Game().run()


if __name__ == "__main__":
    main()
