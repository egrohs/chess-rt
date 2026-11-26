# Xadrez Tático em Tempo Real

Um jogo de xadrez para um jogador, com pausa tática, movimentos contínuos e combate automático à distância. Você controla as peças brancas contra as pretas, controladas pelo computador. A partida começa pausada; vence quem destruir o rei adversário.

## Instalação e execução

É necessário ter Python 3, `pygame-ce` e uma fonte de sistema com símbolos de xadrez, como Segoe UI Symbol, DejaVu Sans ou Symbola. As imagens das peças são geradas a partir desses símbolos. Os efeitos sonoros ficam em `assets/sfx`, junto ao jogo.

```powershell
python -m pip install pygame-ce
python chess_rt.py
```

O código do jogo está em `chess_rt.py`; os atributos das peças são carregados de `assets/piece_stats.csv` ao iniciar. Para jogar, selecione uma peça branca com o botão esquerdo, escolha uma casa e pressione **Espaço** para iniciar o tempo real. Os tiros têm cores distintas por tipo de peça, identificadas na legenda do painel.

Antes da partida, escolha até três cartas de magia, cada uma com um uso. Desvio move uma peça inimiga para uma casa legal; Escudo, Aceleração e Silêncio aplicam efeitos temporários. Use as cartas pelo painel ou por **F1–F3**, inclusive durante a pausa. Seus parâmetros ficam em `assets/spells.csv`; consulte o manual para regras e alvos.

Quando o rei branco sofre dano, o jogo pausa e limpa as ordens pendentes das brancas. Prepare sua fuga ou libere uma casa, se ele estiver cercado, e pressione **Espaço**. O dano ao rei preto não pausa o jogo; a IA prepara sua resposta automaticamente.

Reis só iniciam movimentos para casas não ameaçadas; uma ordem aguardará se seu destino passar a estar sob ataque antes da execução. Ameaças novas não interrompem movimentos em curso, e projéteis já disparados continuam perigosos.

Cada peça aliada parada em posição de ataque concede 13 pontos de armadura; projéteis de atacantes de valor menor que o alvo ignoram essa proteção. O rei não recebe armadura, mas pode defender outras peças; seu valor é 9999 e seus ataques nunca causam dano a peças defendidas. As peças têm os mesmos atributos de combate, mas conservam os valores de xadrez: peão 1, cavalo e bispo 3, torre 5 e rainha 9. Selecione uma peça para ver sua armadura e seus defensores em azul.

Quando um peão branco chega à última fileira, escolha sua promoção no menu; a partida retoma após a escolha. A IA promove seus peões a rainha. A promoção restaura o HP e deixa o disparo pronto, mas não cancela projéteis em voo.

| Controle | Ação |
|---|---|
| Passar o mouse sobre uma peça | Consultar atributos e efeitos atuais |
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

Os arquivos `move.mp3`, `arrow.mp3`, `capture.mp3` e `Checkmate.mp3` são usados respectivamente ao chegar ao destino de uma ordem de movimento, atingir uma peça, abater uma peça e terminar a partida. Impactos bloqueados pela armadura também reproduzem o som. Se algum arquivo ou dispositivo de áudio estiver indisponível, o jogo continua e exibe um aviso no console; se o som de fim de partida não puder ser carregado, usa o de captura.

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


Como tratar o enpassant, e o mate??? hoje não trata.

Map editor com fen import.

Tema fantasia com personagens de longo ranged.

Colocar sons.

Comprar upgs com puzzles chess. Upgs são no pré jogo, se equipando pro combate.

Abates dão moedas? Pra que seria?

multiplayer.

Balanceamento: iniciar com mesmo Hp, move e short speed igual pra todas peças.

1. Evitar impasses na disputa por casas. Hoje a primeira peça reserva o destino, mas a outra pode esperar indefinidamente depois que a casa é ocupada. 
Uma regra de recuo ou desvio após alguns segundos daria mais fluidez.
2. Revisar o avanço automático após abate. A prioridade torna o último golpe recompensador, mas pode levar uma peça para uma posição perigosa e 
invalidar ordens planejadas. Poder cancelar esse avanço — como já é possível na fila — é importante; uma opção para desativá-lo por peça também daria 
mais controle.
3. Diferenciar melhor os papéis das peças. Por exemplo, torres poderiam ter mais alcance e recarga lenta; cavalos, mobilidade e dano de emboscada;
peões, menos dano individual, mas eficiência em conjunto. Isso tornaria a escolha da peça tão importante quanto a posição.