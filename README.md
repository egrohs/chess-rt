# Xadrez Tático em Tempo Real

Um jogo de xadrez para um jogador, com pausa tática, movimentos contínuos e combate automático à distância. Você controla as peças brancas contra as pretas, controladas pelo computador. A partida começa pausada; vence quem destruir o rei adversário.

## Instalação e execução

É necessário ter Python 3 e `pygame-ce` instalados. Não há arquivos externos de imagens ou áudio.

```powershell
python -m pip install pygame-ce
python chess_rt.py
```

O jogo está inteiramente no arquivo `chess_rt.py`. Para jogar, selecione uma peça branca com o botão esquerdo, escolha uma casa e pressione **Espaço** para iniciar o tempo real.

| Controle | Ação |
|---|---|
| Espaço | Pausar ou retomar |
| Clique esquerdo | Selecionar peça ou indicar destino |
| Clique direito | Desselecionar |
| Clique em uma ordem no painel | Cancelar movimento pendente |
| R | Reiniciar a partida |
| Esc | Sair |

Consulte o [manual de regras](MANUAL.md) para detalhes sobre movimentos, fila, combate e diferenças em relação ao xadrez tradicional.
