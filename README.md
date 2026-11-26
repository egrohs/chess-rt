# Xadrez Tático em Tempo Real

Um jogo de xadrez para um jogador, com pausa tática, movimentos contínuos e combate automático à distância. Você controla as peças brancas contra as pretas, controladas pelo computador. A partida começa pausada; vence quem destruir o rei adversário.

## Instalação e execução

É necessário ter Python 3, `pygame-ce` e uma fonte de sistema com símbolos de xadrez, como Segoe UI Symbol, DejaVu Sans ou Symbola. As imagens das peças são geradas a partir desses símbolos. Os efeitos sonoros ficam em `assets/sfx`, junto ao jogo.

```powershell
python -m pip install pygame-ce
python chess_rt.py
```

O jogo está inteiramente no arquivo `chess_rt.py`. Para jogar, selecione uma peça branca com o botão esquerdo, escolha uma casa e pressione **Espaço** para iniciar o tempo real. Os tiros têm cores distintas por tipo de peça, identificadas na legenda do painel.

Quando um rei sofre dano, o jogo pausa e limpa as ordens pendentes do lado atingido. Prepare a fuga do rei ou libere uma casa, se ele estiver cercado; a IA prepara a resposta das pretas. Pressione **Espaço** para continuar. Os detalhes e exceções estão no manual.

Quando um peão branco chega à última fileira, escolha sua promoção no menu; a partida retoma após a escolha. A IA promove seus peões a rainha.

| Controle | Ação |
|---|---|
| Espaço | Pausar ou retomar |
| Promoção: clique ou 1–4 | Escolher rainha, torre, bispo ou cavalo |
| L | Abrir ou fechar o histórico da partida |
| VER TUDO [L] no painel | Abrir o histórico completo |
| Clique esquerdo | Selecionar peça ou indicar destino |
| Arrastar a partir da casa de uma peça branca | Definir destino, inclusive uma casa ocupada por aliada |
| Clique direito | Desselecionar |
| Clique em uma ordem no painel | Cancelar movimento pendente |
| Arrastar uma ordem no painel | Reordenar movimentos pendentes |
| Roda do mouse sobre a fila ou `[<]` / `[>]` | Navegar pela fila |
| R | Reiniciar a partida |
| Esc | Sair |

Consulte o [manual de regras](MANUAL.md) para detalhes sobre movimentos, fila, combate e diferenças em relação ao xadrez tradicional.

O painel mostra os eventos recentes; o histórico completo fica disponível durante e após a partida. Ele é mantido em memória e apagado ao reiniciar.

Ordens que não conseguem avançar aparecem como **AGUARDA**, com o tempo de bloqueio em segundos de jogo. Elas continuam na fila até poderem avançar ou serem canceladas.

Os arquivos `Move.ogg`, `Capture.ogg` e `Checkmate.ogg` são usados respectivamente ao concluir um deslocamento, abater uma peça e terminar a partida. Se algum arquivo ou dispositivo de áudio estiver indisponível, o jogo continua e exibe um aviso no console; se o som de fim de partida não puder ser carregado, usa o de captura. O `Checkmate.ogg` fornecido atualmente não é um áudio válido e precisa ser substituído para reproduzir um efeito próprio.

## Testes

Com `pygame-ce` instalado, execute a suíte automatizada sem abrir uma janela:

```powershell
python -m unittest -v test_chess_rt
```
## Goods
Mover não ataca cria um ótimo dilema!

Move instantâneo na captura pode não ser bom pq ignora o dano durante o Path.

## Steam tags
Singleplayer
Bullet hell
2d
Real time with pause
Strategy
Tático combat
Chess
Roguelike?
Indie
Action?
Puzzle
Free tô play
Fantasy
Combat?

## TODO
As peças devem ter valores entre 1 e 9 conforme no chess. Peças defendidas por outras ganham 1 de armor (por defesa), absorvendo 1 de dano por armor...
porem se o atacante tiver um valor menor que o alvo, ele causa dano normal ignorando o armor...

Como tratar o promoção, enpassant, e o mate??? hoje não trata, e roque tb não avalia xeque.

Map editor com fen import.

Tema fantasia com personagens de longo ranged.

Colocar sons.

Comprar upgs com puzzles chess. Upgs são no pré jogo, se equipando pro combate.

Abates dão moedas? Pra que seria?

multiplayer.

Balanceamento: iniciar com mesmo Hp, move e short speed igual pra todas peças.

Oq daria pra melhorar nas regras desse jogo?
Eu priorizaria melhorias que aumentem as decisões táticas sem tornar o jogo difícil de acompanhar:
1. Evitar impasses na disputa por casas. Hoje a primeira peça reserva o destino, mas a outra pode esperar indefinidamente depois que a casa é ocupada. Uma regra de recuo ou desvio após alguns segundos daria mais fluidez.
2. Revisar o avanço automático após abate. A prioridade torna o último golpe recompensador, mas pode levar uma peça para uma posição perigosa e invalidar ordens planejadas. Poder cancelar esse avanço — como já é possível na fila — é importante; uma opção para desativá-lo por peça também daria mais controle.
3. Diferenciar melhor os papéis das peças. Por exemplo, torres poderiam ter mais alcance e recarga lenta; cavalos, mobilidade e dano de emboscada; peões, menos dano individual, mas eficiência em conjunto. Isso tornaria a escolha da peça tão importante quanto a posição.
4. Dar uma chance de reação ao rei. Como não há xeque, ele pode receber dano sem o aviso típico do xadrez. Um alerta visual e sonoro opcional quando estiver sob ataque ajudaria sem interromper o tempo real.
5. Definir promoção de peão. Ao chegar à última fileira, o peão poderia virar rainha automaticamente ou permitir escolha durante a pausa. Isso adicionaria um objetivo estratégico claro.

Eu começaria pelo impasse entre peças e pelo alerta ao rei: melhoram a leitura e o ritmo sem mudar profundamente o combate.