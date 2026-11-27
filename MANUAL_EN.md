# Rules Manual

## Quick start

You play **White** against the computer. Most movement rules follow chess, but there are no turns: pieces fight in real time. Win by reducing the black king's HP to zero; protect your own king.

1. In the pre-game menu, keep the default position, optionally choose up to three spell cards, and click **INICIAR** or press **Enter**.
2. The game starts paused. **Left-click** a white piece and then a destination, or drag the piece to its destination. Press **Space** to start; press it again whenever you want to pause and plan.
3. Stationary pieces automatically fire in the direction shown by their arrow. **Right-drag** a white piece to change that direction; press **A** while hovering over it or while it is selected to return to automatic targeting. Moving pieces cannot fire.
4. Pieces lose HP from projectiles rather than being captured by moving onto them. Allied defenders can reduce damage. Hover over a piece or a selected piece's valid destination to see estimated incoming damage.
5. If your king takes damage, the game pauses without clearing orders. Adjust your plan if you wish, then press **Space** to continue. Use selected spell cards from the panel or with **F1–F3**.

The remaining sections explain movement, defenses, spell cards, and other rules in detail.

## Objective and pace of play

The player controls **White**; the computer controls **Black**. By default, each side starts with the traditional 16 pieces on an 8 × 8 board; the starting position can be changed in the pre-game menu. Destroy the black king to win; if the white king is destroyed, the game ends in defeat.

Most rules follow traditional chess, including piece movement, promotion, castling, and the restriction on moving the king to threatened squares. There are important differences: the game runs in real time with pause, attacks use projectiles, and victory depends on destroying the king. Details and exceptions are described in this manual.

The game starts **paused**. Press **Space** to toggle between tactical pause and real time. While paused, you can select pieces and prepare orders; movement, projectiles, cooldowns, and AI decisions do not advance. The sides do not take alternating turns: White and Black can act simultaneously while the game is running.

### Starting position (FEN)

The pre-game menu contains a FEN field prefilled with the standard starting position. Click it to edit; use **Ctrl+A** to select all, **Ctrl+V** to paste, and the arrow, Home, End, Backspace, and Delete keys to edit. Click **INICIAR** or press **Enter** to start. An invalid FEN displays an error and leaves the menu open. Restarting restores the default FEN.

Enter all six standard FEN fields: piece placement, active side, castling rights, en passant square, halfmove clock, and fullmove number. The position must contain exactly one king per side, eight valid ranks, no pawns on the first or last rank, and castling rights consistent with kings and rooks on their original squares. This validates the format and these constraints, not whether the position is reachable in traditional chess.

Castling rights are applied. A pawn on its starting rank is treated as unmoved; elsewhere it is treated as having moved, since FEN does not encode pawn movement history. The active side and move counters do not affect this simultaneous real-time game, and en passant is not implemented. Both sides start with full HP, normal cooldowns, and initial attack directions. Match metrics record the starting FEN.

### Spell cards

Before the game, choose up to **three** different cards from the menu and click **INICIAR** or press **Enter**. You can also play without selecting any. Each selected card can be used once; **R** restarts the game and returns to the selection menu.

During the game, click a card in the panel or use **F1–F3**, then click the target. To cancel targeting without spending the card, press **Esc** or right-click. Cards can be used while paused: the effect is applied immediately, but movement and duration only advance while the game is running. A card is consumed only after a target and, for Diversion, a valid destination are chosen.

| Card | Initial effect |
|---|---|
| Diversion (Desvio) | Choose a stationary black piece other than the king and a free, unreserved square that is legal for that piece. It starts moving normally; its pending orders are removed. It cannot interrupt moves in progress or the piece carrying out the response to an attack on the black king. |
| Shield (Escudo) | A white piece takes 50% less damage for 5 seconds. The reduction is applied after armor, including against shots that ignore armor. |
| Haste (Aceleracao) | A white piece moves at 1.5 times its normal speed for 5 seconds. |
| Silence (Silencio) | A black piece cannot fire for 5 seconds; projectiles already fired continue normally. |

Possible Diversion squares are shown in blue. Active effects appear as colored dots beside the piece and in its hover tooltip; promotion removes the promoted piece's effects. Effects expire after their duration in game time and do not resume a paused game.

Cards are configured in `assets/spells.csv`, loaded when the program starts. The columns are `id`, `name`, `description`, `duration` (game seconds), and `power`: for Shield, the fraction of damage reduced, between 0 and 1; for Haste, a positive speed multiplier; for Silence, 1; for Diversion, duration and power are both 0. All four IDs are required and their effects are implemented in code. A missing or invalid file prevents startup and reports the error.

### King hit

When the white king takes damage and survives a shot, the game pauses and displays an alert, preserving the order queue and moves already underway. The player can change or add orders normally, but need not move the king or take any action: **Space** resumes the game. Each subsequent damaging hit pauses the game again.

When the black king survives a shot, the game **does not pause**. Black's pending orders are cleared and the AI automatically prepares an escape, prioritizing squares with fewer enemy lines of fire. If necessary, it first tries to free a square with another piece; if no option is available, it keeps trying while the game continues.

Projectiles already fired continue pursuing their targets, including the king: an escape does not guarantee safety. There is no automatic checkmate; defeat occurs when the king's HP reaches zero.

## Controls and interface

| Control | Action |
|---|---|
| Hover over a piece | Show its current attributes and effects, including for black pieces |
| Left-click a stationary white piece | Select the piece |
| Left-click a square | Set the selected piece's destination |
| Left-click another white piece | Change the selection |
| Drag from anywhere in a stationary white piece's square | Set a destination, even if occupied by an ally |
| Right-click | Deselect or cancel spell targeting |
| Right-drag a white piece | Manually choose its attack and defense direction |
| A over or with a selected white piece | Restore automatic attack direction |
| Click an order in the panel | Cancel the pending move |
| Drag an order in the panel | Reorder pending moves |
| Mouse wheel over the queue or `[<]` / `[>]` buttons | Navigate pending orders |
| Space | Pause or resume |
| L | Open or close the move and kill log |
| **VER TUDO [L]** button in the panel | Open the complete log |
| R | Restart, including after victory or defeat |
| Esc | Exit |
| Promotion: click or keys 1–4 | Choose queen, rook, bishop, or knight |

Pieces use traditional chess figures: ♔/♚ king, ♕/♛ queen, ♖/♜ rook, ♗/♝ bishop, ♘/♞ knight, and ♙/♟ pawn. Hover over any piece to see its HP, damage, value, armor, defenders, cooldown, speeds, direction mode, and active effects without changing the selection or pausing the game. Each piece has an arrow showing its active direction: blue for automatic and gold for manual. Selecting a piece highlights currently legal squares, and red lines indicate enemies in its line of fire. The colored bar beneath each piece shows HP; the blue bar shows shot cooldown. The panel shows the game state, time, piece counts, and move order.

The tooltip also shows estimated incoming damage per second at the piece's current position. With a white piece selected or being dragged, point to a legal, empty, unreserved square to see the estimate on arrival. It sums net damage per cooldown from enemies that are currently stationary and able to fire, accounting for line of sight, defenders, values, armor, Shield, and Silence. This is an approximate sustained rate, not a prediction of the next impact: it excludes projectiles already in flight, position changes, remaining cooldowns, effect expiration, and dangers along the path.

Recent events appear in the side panel. Press **L** or click **VER TUDO [L]** to see the complete log. It records each completed movement and kill, with game time, sides, and squares; a long move appears in stages, and castling records both king and rook. Use the arrow keys, Page Up/Down, or the mouse wheel to navigate, and **L**, **Esc**, or **[X]** to close. Opening the log does not pause the game; Space remains available. The log is cleared on restart and is not saved to a file.

A separate metrics log is saved locally to `logs/matches.jsonl`, one JSON line per started game, when it ends, is restarted, or is abandoned. It includes the outcome, end reason, game and wall-clock duration, clicks by button, pause count and average and maximum duration, shots, hits, actual damage dealt, completed movement steps, promotions, cards used, settings, and deaths with piece type and cause. Pauses include the initial pause and automatic pauses; their durations use wall-clock time. Clicks are counted after starting the match until it ends; scrolling does not count as a click. The file is not sent over the network; if it cannot be saved, the game warns in the console. An abrupt interruption may prevent the record from being written.

Sound effects accompany arrival at a move order's destination, projectile impacts (including when armor cancels the damage), kills, and the end of the game. Moves made in several stages do not play the sound on intermediate squares; if the order is canceled while the piece is moving, the sound plays when the current movement ends. During castling, each piece plays the sound on arrival. On a fatal impact, the impact sound accompanies the kill or end-of-game sound. If an audio file or device is unavailable, the game continues and reports the problem in the console; the end-of-game sound falls back to the capture sound if its own file is unavailable.

## Movement and queue

Pieces move continuously across the board to the center of the destination square. A dashed line shows the current path. While paused, movement is prepared and starts advancing when play resumes.

Movement is based on chess:

| Piece | Movement |
|---|---|
| Rook | Any distance horizontally or vertically |
| Bishop | Any distance diagonally |
| Queen | Any distance horizontally, vertically, or diagonally |
| Knight | In an L: two squares in one direction and one perpendicular; jumps over pieces on the path |
| King | One square in any direction, plus castling |
| Pawn | One empty square forward; on its first move, it can advance two empty squares. It can designate a forward diagonal occupied by an enemy |

The king can only start a move to a square that is not under enemy attack. The check uses current physical positions and active attack directions, including the pawn's selected empty diagonal and attacks by moving pieces. Pending orders are rechecked on execution and wait if the destination is threatened; a threat appearing after the move starts does not interrupt it. Projectiles already fired are not considered by this check and can still hit the king.

Rooks, bishops, and queens do not pass through other pieces; they can advance to the last free square before a blocker and wait. A square occupied by an enemy can be designated as a destination according to the piece's capture pattern, but collision **does not capture or deal damage**: it blocks movement.

### White orders

Only one white move is executed at a time, except for the king and rook during castling. While a piece moves, you can select another stationary piece and add a destination to the queue. The current move appears as number **1**, and subsequent orders are numbered on the board and panel.

You can queue a temporarily blocked order, but it must follow the piece's movement pattern from its predicted position after its earlier orders. Invalid moves are rejected both by clicking and dragging. If a change to the queue makes an order incompatible with the piece's actual position, it is discarded when its turn arrives. Automatic advances after kills continue looking for routes requiring multiple moves.

If the movement direction is valid, the piece advances through free squares until blocked; it waits at the last square reached and resumes when the path is clear. A knight waits if its landing square is occupied, because its jump has no intermediate squares.

When an order cannot advance, the game looks for the next executable order. After each movement, the search starts again at the beginning of the priority queue so earlier orders can resume as soon as possible. Later orders for the same piece do not overtake one of its blocked orders. If a piece is destroyed, its orders are discarded. Clicking a square occupied by another white piece changes the selection to that piece; to order movement to that square, drag the original piece and drop it on the occupied square.

In the queue, **AGUARDA** (“waiting”) highlights an order that cannot start its next movement, for example because a square is occupied or reserved. The counter shows how many game seconds it has been continuously blocked; it stops during pause and resets when the blockage ends. Later orders for the same piece wait their turn without being identified as blocked.

To cancel a pending order, click its line in the side panel, marked **[X]**. This also works while paused and for automatic advances that have not yet started or are waiting for a clear path. Use **[<]** and **[>]** to access other orders when the list is long. A movement already underway is not canceled; the remaining orders are renumbered automatically.

To change the sequence, drag a pending line and drop it on another queue line. The dragged order moves to the destination position; the current movement cannot be reordered. Automatic advances after kills take priority over manual orders and can be reordered among themselves, but not after a manual order. The queue does not start a new order while a line is being dragged. To move an order between pages, drag it to the top or bottom edge of the list to navigate and drop it on the desired page.

### Castling

The king can move two squares toward the original rook, which moves simultaneously to the other side of the king. Kingside or queenside castling is possible if neither the king nor the corresponding rook has moved, both are stationary, and the squares between them are empty. The king's starting square, the square it passes through, and its destination must not be attacked by enemy pieces. A square crossed only by the rook may be attacked. During castling, king and rook do not block each other.

Threats are checked when castling starts, using the pieces' current physical positions and active attack directions, including empty pawn diagonals in the selected direction. Moving enemy pieces also count as threats; projectiles in flight are not considered. Because the game is in real time, a new threat can arise after castling begins.

### Pawn promotion

When a white pawn reaches the center of the last rank, the game pauses and presents a menu to choose a queen, rook, bishop, or knight. The choice resumes the game unless a king-damage alert is still active; in that case, press **Space** to resume. If more than one white pawn arrives at the same time, choose for each before resuming. The AI automatically promotes its pawns to queens.

The promoted piece receives its new type's combat attributes, recovers all HP, and has its shot ready; the damage flash is also cleared. Promotion does not cancel projectiles in flight: they retain their original targets, damage, and colors. The piece still counts as having moved. Promotion is recorded in the log; pending orders for the piece remain subject to the new type's movement validation.

### Collisions

When the centers of two pieces, allied or opposing, occupy the same square, moving pieces are stopped and returned to the center of their recorded square. Paths passing close together in different squares do not cause collisions. Blocking does not reduce HP or destroy pieces. The knight ignores collisions during its jump but can be blocked on landing.

When moves try to reach the same square, the first to start reserves it; the others wait until it becomes free, without repeating the animation. If several attempts occur in the same update, the order in which the game starts them applies. The reservation ends when the movement completes or is interrupted, or if the piece is destroyed. A piece that reaches the square continues to occupy it normally.

## Ranged combat

**Stationary** pieces fire automatically when their cooldown ends and enemies are in attacking positions. Each piece's current square is determined by the physical position of its center, including during movement. When a target leaves a valid square or its line of sight is blocked, it stops receiving new shots; if it returns to a valid position, it can be attacked again. A moving piece does not fire; projectiles already launched continue toward their target even if it leaves the valid position. Cooldown continues to advance during movement.

Each piece uses exactly one attack direction at a time, chosen from its legal attack patterns. Initial directions favor the center and the enemy's side of the board. After each completed movement step, automatic pieces reset their direction based on their new position using the same preference. They then keep their current direction if it has a target they can damage; otherwise, they choose the first direction with a target that can take damage after armor and effects. If none exists, they keep their direction and can still shoot an enemy there even if the damage is zero. Both sides use this behavior.

Right-drag a white piece toward the desired direction, including while paused or moving; the nearest direction allowed for its type is selected. This manual direction persists across moves and is not changed by automatic targeting. Press **A** while hovering over the piece or while it is selected to restore automatic targeting. Pawns choose one of their two forward diagonals; knights choose one of their eight L-shaped offsets. Promotion maps the previous direction to the closest direction available to the new piece. A future multidirectional attack tactic is not yet available.

A knight can only be hit or block lines of fire at the start and end of its jump. During the journey, it cannot be targeted and does not block shots; projectiles already launched continue pursuing it but only deal damage when it reaches an endpoint of the jump.

Each volley fires only along the active direction. Projectiles and their trails have colors based on the firing piece type, the same for White and Black. The legend also appears in the combat panel.

| Piece | Shot color | Firing positions |
|---|---|---|
| Rook | Orange | Horizontal and vertical |
| Bishop | Green | Diagonal |
| Queen | Purple | Horizontal, vertical, and diagonal |
| Knight | Cyan-blue | L-shaped squares, ignoring intermediate obstacles |
| King | Yellow | The eight adjacent squares |
| Pawn | Pink | The two squares immediately forward diagonally |

For rooks, bishops, and queens, the first piece encountered blocks the line: if it is an enemy, it can be targeted; if it is an ally, it prevents firing in that direction. A projectile follows its target after being fired. On impact, it reduces HP by the attacker's damage. If the target is destroyed before impact, the projectile disappears.

### Defense and armor

A stationary piece defends allies only along its active attack direction, following the same line-of-sight and blocking rules as shots. **The king is the only piece that cannot be defended and never receives armor**, but it can defend its allies while stationary. Pawns defend only on their selected forward diagonal; knights ignore obstacles. Moving pieces do not defend, just as they do not fire; a knight in mid-jump cannot be defended or block lines. Squares are determined by current physical positions, and defense is recalculated at impact.

An absolutely pinned piece—one between its king and an enemy rook, bishop, or queen facing it that would otherwise attack the king—provides armor only to allies on the line between the king and the pinning piece. This models whether it could capture on that square without exposing its king; the pin does not prevent it from firing or moving in this game. Relative pins against other pieces do not affect armor. Moving pieces can block or create pins according to their current positions, and a knight in mid-jump does not block the line.

Each defender grants **13 armor**, reducing the damage of **each** incoming projectile to a minimum of zero. Armor is not consumed. When the attacker has a lower value than the target, its projectile ignores all armor and deals normal damage; for example, a bishop damages a defended queen.

When a piece is selected, the panel shows its value and armor, and blue lines show its defenders. One defender cancels the damage of each 13-point projectile whose attacker has equal or greater value; additional defenders grant 13 more armor each. An impact that deals zero damage does not trigger the king-damage pause.

Initial attributes are loaded from `assets/piece_stats.csv` when the game starts. With the supplied file, all pieces have the same combat attributes and speed, but retain their own movement and attack patterns:

| HP | Damage per projectile | Projectile speed | Cooldown | Movement speed |
|---:|---:|---:|---:|---:|
| 100 | 13 | 400 pixels/s | 1 s | 120 pixels/s |

For armor comparisons, the values are pawn **1**, knight and bishop **3**, rook **5**, and queen **9**. The king has no conventional material value in chess; in this game, its value is **9999**, it never receives armor, and its projectiles never damage defended pieces, regardless of projectile damage.

The CSV has one row per type: `K` (king), `Q` (queen), `R` (rook), `B` (bishop), `N` (knight), and `P` (pawn). The columns are `hp`, `damage`, `projectile_speed` (pixels/s), `cooldown` (seconds), `movement_speed` (pixels/s), and `value`. HP must be a positive integer; damage and value must be non-negative integers; speeds and cooldown must be positive finite numbers. Changes are loaded on program restart and also apply to promotion. Movement, attacks, and special effects remain defined by the game rules; armor per defender remains 13. A missing or invalid file prevents startup and reports the error.

### Advance after the final hit

In the pre-game menu, **Avanco automatico apos abate (ambos)** (automatic advance after a kill, both sides) is enabled by default. Click it or press **A** to toggle it; the setting applies to White and the AI throughout the game. Restarting enables it again.

When a projectile reduces a piece's HP to zero, it is destroyed. If the firing piece is still alive and the game has not ended, it receives an automatic order to advance to the square where the target was destroyed. This order has priority over manual orders for both White and Black; advances after kills wait in the order they were created.

When the option is disabled, the kill happens normally, but neither side receives an automatic advance order.

The advance does not interrupt movement in progress and occurs at normal speed, without teleportation, using the piece's movements; it may require multiple movements. A pawn can enter the defeated target's empty square diagonally. If there is no route or the square is occupied, the order continues waiting while other pieces can execute available orders. A manual order for the same piece may be discarded if the priority advance changes its origin and makes the order incompatible.

## Opponent and differences from traditional chess

The AI periodically evaluates moves during game time, seeking to approach and find firing positions. The pause when the king takes damage is not a traditional check or checkmate test; the victory condition is destruction of the king through damage. *En passant* capture is not implemented.
