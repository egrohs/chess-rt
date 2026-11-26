# Xadrez Tático em Tempo Real

Um jogo de xadrez para um jogador, com pausa tática, movimentos contínuos e combate automático à distância. Você controla as peças brancas contra as pretas, controladas pelo computador. A partida começa pausada; vence quem destruir o rei adversário.

## Instalação e execução

É necessário ter Python 3, `pygame-ce` e uma fonte de sistema com símbolos de xadrez, como Segoe UI Symbol, DejaVu Sans ou Symbola. As imagens das peças são geradas a partir desses símbolos; não há arquivos externos de imagens ou áudio.

```powershell
python -m pip install pygame-ce
python chess_rt.py
```

O jogo está inteiramente no arquivo `chess_rt.py`. Para jogar, selecione uma peça branca com o botão esquerdo, escolha uma casa e pressione **Espaço** para iniciar o tempo real. Os tiros têm cores distintas por tipo de peça, identificadas na legenda do painel.

Quando um rei sofre dano, o jogo pausa e limpa as ordens pendentes do lado atingido. Prepare a fuga do rei ou libere uma casa, se ele estiver cercado; a IA prepara a resposta das pretas. Pressione **Espaço** para continuar. Os detalhes e exceções estão no manual.

| Controle | Ação |
|---|---|
| Espaço | Pausar ou retomar |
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

## Testes

Com `pygame-ce` instalado, execute a suíte automatizada sem abrir uma janela:

```powershell
python -m unittest -v test_chess_rt
```
## TODO
as peças devem ter valores entre 1 e 9 conforme no chess.
peças defendidas por outras ganham 1 de armor (por defesa), absorvendo 1 de dano por armor...
porem se o atacante tiver um valor menor que o alvo, ele causa dano normal ignorando o armor...

como tratar o promoção, enpassant, xeque e o mate??? hoje não trata, e roque tb não avalia xeque.