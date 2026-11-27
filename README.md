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

The pre-game FEN field defaults to the standard starting position and accepts a complete six-field FEN; click it to edit or paste with **Ctrl+V**. Castling rights are applied, while the active side, en passant square, and move counters do not impose turn-based rules in this real-time game.

Each piece attacks and defends in one active direction. Automatic targeting keeps a useful direction or turns toward a target it can damage; right-drag a white piece to set its direction manually, and press **A** over it or while it is selected to restore automatic targeting. Blue arrows indicate automatic directions and gold arrows indicate manual ones.

The pre-game menu also lets you disable automatic advance after a kill for both sides. It is enabled by default and resets to enabled when restarting.

When the white king takes damage and survives, the game pauses without clearing orders or interrupting moves. Press **Space** to resume, with or without issuing new orders. Each subsequent damaging hit pauses the game again. Damage to the black king does not pause the game; the AI automatically prepares its response.

Kings only start moves to unattacked squares; an order waits if its destination comes under attack before execution. New threats do not interrupt moves already in progress, and projectiles already fired remain dangerous.

Hover over a piece to see its estimated incoming damage per second, or point to a legal destination while selecting or dragging a white piece to estimate damage there. The estimate uses current firing lines, defenses and effects; it excludes projectiles in flight and future changes.

Each stationary allied piece in an attacking position grants 13 armor; a piece absolutely pinned to its king only defends along the pin line. Projectiles from attackers of lower value than the target ignore this protection. The king receives no armor but can defend other pieces; its value is 9999, and its attacks never damage defended pieces. Pieces have the same combat attributes but retain their chess values: pawn 1, knight and bishop 3, rook 5, and queen 9. Select a piece to see its armor and its defenders in blue.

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
| Right click | Clear selection or cancel spell targeting |
| Right-drag a white piece | Set its attack and defense direction |
| A over or with a selected white piece | Restore automatic attack direction |
| Click an order in the panel | Cancel a pending move |
| Drag an order in the panel | Reorder pending moves |
| Mouse wheel over the queue or `[<]` / `[>]` | Navigate the queue |
| R | Restart the game |
| Esc | Exit |

See the [English rules manual](MANUAL_EN.md) or the [Portuguese rules manual](MANUAL.md) for details on movement, the queue, combat, and differences from traditional chess.

The panel shows recent events; the complete log is available during and after the game. It is kept in memory and cleared on restart.

Separate per-match balancing metrics are saved locally to `logs/matches.jsonl` on game end, restart, or exit. They include outcomes, clicks, pause timings, combat, movement, spell use, and configuration; see the manuals for details.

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
Grid-Based Movement
Top-Down Shooter
Board Game
Auto Battler
Difficult?
Replay Value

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

Opção de começar partidas com esquadrões menores (ex: estilo Into the Breach ou cenários assimétricos de 6 a 8 peças por lado e ou tabuleiros menores) torna cada decisão muito mais legível e letal do que o tabuleiro cheio de 32 peças.

Para evitar o camping, uma mecânica de Controle do Centro (gerar energia ou bônus apenas ocupando d4, e4, d5, e5) ou projéteis com alcance limitado para certas peças força os jogadores a avançarem.

Talvez, limitar a frequência de pausa (ex: cooldown curto de 1.5s entre pausas) ou dar comandos de fila (waypoints) incentiva o jogador a planejar sequências de 2 a 3 segundos em vez de pausar a cada frame.

Ataque descoberto: O efeito no jogo: No exato frame em que o Peão sai da linha de visão da Torre, a Torre ganha um Disparo de Emboscada instantâneo (zera o cooldown de tiro na hora + projétil crítico com +50% de velocidade).

Cravada: A peça da frente recebe o status "Cravada": sua velocidade de deslocamento cai pela metade (ou ela não pode sair daquela linha sem sofrer um disparo de oportunidade imediato). Além disso, projéteis que atingem uma peça cravada causam dano residual na peça valiosa logo atrás.

E se invez de atirar em todas as direções, o player pudesse escolher um alvo?
Ataque duplo: Em vez de escolher apenas um alvo e esperar o cooldown para o próximo, a peça executa um Disparo Simultâneo (Multishot), atirando nos dois alvos ao mesmo tempo com a mesma recarga.

A armadura poderia "travar" o jogo levando a posições que ninguem leva dano. Talvez reduzir o dano para um minimo.

Hoje rei em xeque deve mover, mas poderia ter outra opção de bloquear com uma peça, ou até deixar como está levando o dano. Poderia até ser uma config de inicio de jogo...

Em media numa partida de chess, um player executa entre 2-5 taticas principais.
Varias cartas de taticas e estrategias poderiam ser "passivas" para não sobrecarregar o player com decisões. Ex. Cravada (Pin): "Alvos atingidos por uma peça sua que também tenha o Rei ou Dama inimiga atrás na mesma linha perdem 50% da velocidade de movimento por 4s."
Tb iluminar as peças que podem ser alvos da spell sselecionada.

Roguelike, vai liberando novas cartas aos poucos.

No deckbuild pre jogo, pra facilitar, Agrupe por Estilo de Jogo (3 slots com papéis fixos):
Slot 1 (Abertura / Estrutura): Apenas cartas estratégicas passivas (ex: Fianchetto, Controle do Centro, Cadeia de Peões).
Slot 2 (Tática / Golpe): Apenas cartas de intervenção ofensiva (ex: Ataque Descoberto, Garfo, Zugzwang).
Slot 3 (Defesa / Emergência): Apenas cartas de sobrevivência (ex: Escudo, Profilaxia, Fortaleza).