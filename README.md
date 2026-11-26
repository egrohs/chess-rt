# Real-Time Tactical Chess

A single-player chess game with tactical pause, continuous movement, and automatic ranged combat. You control the white pieces against the computer-controlled black pieces. The game begins paused; whoever destroys the opposing king wins.

## Installation and running

Python 3, `pygame-ce`, and a system font with chess symbols, such as Segoe UI Symbol, DejaVu Sans, or Symbola, are required. Piece images are generated from these symbols. Sound effects are stored in `assets/sfx` alongside the game.

```powershell
python -m pip install pygame-ce
python chess_rt.py
```

The game code is in `chess_rt.py`; piece attributes are loaded from `assets/piece_stats.csv` at startup. To play, select a white piece with the left mouse button, choose a square, and press **Space** to start real-time play. Projectiles have distinct colors for each piece type, identified in the panel legend.

Before the game, choose up to three spell cards, each with one use. Diversion moves an enemy piece to a legal square; Shield, Haste, and Silence apply temporary effects. Use cards through the panel or **F1–F3**, including while paused. Their parameters are in `assets/spells.csv`; see the manual for rules and targets.

When the white king takes damage, the game pauses and clears White's pending orders. Prepare an escape or free a square if the king is surrounded, then press **Space**. Damage to the black king does not pause the game; the AI automatically prepares its response.

Kings only start moves to unattacked squares; an order waits if its destination comes under attack before execution. New threats do not interrupt moves already in progress, and projectiles already fired remain dangerous.

Each stationary allied piece in an attacking position grants 13 armor; projectiles from attackers of lower value than the target ignore this protection. The king receives no armor but can defend other pieces; its value is 9999, and its attacks never damage defended pieces. Pieces have the same combat attributes but retain their chess values: pawn 1, knight and bishop 3, rook 5, and queen 9. Select a piece to see its armor and its defenders in blue.

When a white pawn reaches the last rank, choose its promotion in the menu; play resumes after the choice. The AI promotes its pawns to queens. Promotion restores HP and readies the piece's shot, but does not cancel projectiles in flight.

| Control | Action |
|---|---|
| Hover over a piece | View its current attributes and effects |
| Space | Pause or resume |
| Promotion: click or 1–4 | Choose queen, rook, bishop, or knight |
| L | Open or close the game log |
| **VER TUDO [L]** in the panel | Open the complete log |
| Left click | Select a piece or choose a destination |
| Drag from a white piece's square | Choose a destination, including a square occupied by an ally |
| Right click | Clear selection |
| Click an order in the panel | Cancel a pending move |
| Drag an order in the panel | Reorder pending moves |
| Mouse wheel over the queue or `[<]` / `[>]` | Navigate the queue |
| R | Restart the game |
| Esc | Exit |

See the [English rules manual](MANUAL_EN.md) or the [Portuguese rules manual](MANUAL.md) for details on movement, the queue, combat, and differences from traditional chess.

The panel shows recent events; the complete log is available during and after the game. It is kept in memory and cleared on restart.

Orders that cannot advance appear as **AGUARDA** (“waiting”), with their blocked time in game seconds. They remain in the queue until they can advance or are canceled.

The files `move.mp3`, `arrow.mp3`, `capture.mp3`, and `Checkmate.mp3` are used respectively when a piece reaches the destination of a move order, a projectile hits a piece, a piece is defeated, and the game ends. Impacts blocked by armor also play a sound. If an audio file or device is unavailable, the game continues and displays a warning in the console; if the end-of-game sound cannot be loaded, the capture sound is used.

## Tests

With `pygame-ce` installed, run the automated suite without opening a window:

```powershell
python -m unittest -v test_chess_rt
```

## Goods

Not attacking while moving creates a great dilemma!

Instant movement on capture may not be good because it ignores damage along the path.

## Steam tags

Singleplayer
Bullet hell
2D
Real time with pause
Strategy
Tactical combat
Chess
Roguelike?
Indie
Action?
Puzzle
Free to play
Fantasy
Combat?

## TODO

How should en passant and checkmate be handled? Neither is currently implemented.

Map editor with FEN import.

Fantasy theme with ranged characters.

Add sounds.

Buy upgrades with chess puzzles. Upgrades are equipped before the game for combat.

Do kills grant coins? What would they be used for?

Multiplayer.

Balancing: start with the same HP, movement speed, and shot speed for all pieces.

1. Avoid deadlocks when competing for squares. Currently the first piece reserves the destination, but the other can wait indefinitely after the square is occupied. A retreat or diversion rule after a few seconds could improve flow.
2. Review automatic advance after a kill. Priority makes the last hit rewarding, but can lead a piece into a dangerous position and invalidate planned orders. Being able to cancel the advance—as already possible in the queue—is important; an option to disable it per piece would provide more control.
3. Differentiate the roles of pieces more clearly. For example, rooks could have greater range and slower reloads; knights, mobility and ambush damage; pawns, less individual damage but greater efficiency together. This would make piece choice as important as positioning.
