# Manual de regras

## Objetivo e ritmo da partida

O jogador controla as **brancas**; o computador controla as **pretas**. Cada lado começa com as 16 peças nas posições tradicionais, em um tabuleiro de 8 × 8 casas. Destrua o rei preto para vencer; se o rei branco for destruído, a partida termina em derrota.

Grande maioria das regras seguem o xadrez tradicional, como os movimentos das peças, a promoção, o roque e a restrição de mover o rei para casas ameaçadas. Há diferenças importantes: a partida ocorre em tempo real com pausa, os ataques são feitos por projéteis e a vitória depende de destruir o rei; os detalhes e exceções estão descritos neste manual.

A partida começa **pausada**. Pressione **Espaço** para alternar entre pausa tática e tempo real. Na pausa você pode selecionar peças e preparar ordens; movimentos, projéteis, recargas e decisões da IA não avançam. Não há turnos alternados entre os dois lados: quando o jogo está em execução, brancas e pretas podem agir ao mesmo tempo.

### Cartas de magia

Antes da partida, escolha até **três** cartas diferentes no menu e clique em **INICIAR** ou pressione **Enter**. Também é possível jogar sem escolher nenhuma. Cada carta escolhida pode ser usada uma vez; **R** reinicia a partida e volta ao menu de escolha.

Durante a partida, clique na carta no painel ou use **F1–F3** e depois clique no alvo. Para cancelar a escolha sem gastar a carta, pressione **Esc** ou clique com o botão direito. Cartas podem ser usadas durante a pausa: o efeito é aplicado imediatamente, mas os deslocamentos e a duração só avançam com o jogo em execução. A carta só é consumida após escolher um alvo e, no caso de Desvio, um destino válido.

| Carta | Efeito inicial |
|---|---|
| Desvio | Escolha uma peça preta parada que não seja o rei e uma casa livre, não reservada e legal para essa peça. Ela começa o deslocamento normal; suas ordens pendentes são removidas. Não pode interromper movimentos em curso nem a peça que executa a resposta ao ataque ao rei preto. |
| Escudo | Uma peça branca recebe 50% menos dano por 5 segundos. A redução é aplicada após a armadura, inclusive contra tiros que a ignoram. |
| Aceleração | Uma peça branca se move a 1,5 vez sua velocidade normal por 5 segundos. |
| Silêncio | Uma peça preta não dispara por 5 segundos; projéteis já lançados continuam normalmente. |

As casas possíveis do Desvio aparecem em azul. Efeitos ativos aparecem como pontos coloridos junto à peça e na ficha ao passar o mouse; promoção remove os efeitos da peça promovida. Os efeitos terminam após sua duração em tempo de jogo e não retomam uma partida pausada.

As cartas são configuradas em `assets/spells.csv`, carregado ao iniciar o programa. As colunas são `id`, `name`, `description`, `duration` (segundos de jogo) e `power`: no Escudo, fração de dano reduzida entre 0 e 1; na Aceleração, multiplicador de velocidade positivo; no Silêncio, 1; no Desvio, duração e potência 0. Os quatro identificadores são obrigatórios e seus efeitos são implementados no código. Um arquivo ausente ou inválido impede o início e informa o erro.

### Rei atingido e fuga

Quando o rei branco sobrevive a um disparo, o jogo pausa, exibe um alerta e limpa as ordens pendentes das brancas. Deslocamentos já iniciados continuam após a retomada. O jogador deve escolher uma casa livre e disponível para o rei branco e pressionar **Espaço**. Se o rei já estiver em movimento para uma casa sem linha de tiro inimiga, esse movimento conta como fuga; caso contrário, ele termina antes de se pedir outra resposta.

Quando o rei preto sobrevive a um disparo, o jogo **não pausa**. As ordens pendentes das pretas são limpas e a IA prepara sua fuga automaticamente, priorizando casas com menos linhas de tiro inimigas. Se necessário, ela tenta primeiro liberar uma casa com outra peça; se nenhuma opção estiver disponível, continua tentando enquanto a partida prossegue.

Se não houver casa disponível para o rei branco, é possível mover uma peça aliada adjacente para fora de sua vizinhança, abrindo espaço. A partida pausa novamente após esse deslocamento para exigir a fuga. Caso não haja fuga nem peça que possa liberar espaço, ou haja movimentos aliados em andamento, é possível retomar com **Espaço**; se não houver alternativa, a partida continua sob risco. Projéteis já disparados continuam perseguindo seus alvos, inclusive o rei: uma fuga não garante segurança. Não há xeque-mate automático; a derrota ocorre quando o HP do rei chega a zero.

## Comandos e interface

| Controle | Ação |
|---|---|
| Passar o mouse sobre uma peça | Mostra atributos e efeitos atuais, inclusive das peças pretas |
| Clique esquerdo numa peça branca parada | Seleciona a peça |
| Clique esquerdo numa casa | Define o destino da peça selecionada |
| Clique esquerdo em outra peça branca | Troca a seleção |
| Arrastar a partir de qualquer ponto da casa de uma peça branca parada | Define o destino, mesmo se ocupado por uma aliada |
| Clique direito | Desseleciona |
| Clique em uma ordem no painel | Cancela o movimento pendente |
| Arrastar uma ordem no painel | Reordena os movimentos pendentes |
| Roda do mouse sobre a fila ou botões `[<]` / `[>]` | Navega pelas ordens pendentes |
| Espaço | Pausa ou retoma a partida |
| L | Abre ou fecha o histórico de movimentos e abates |
| Botão **VER TUDO [L]** no painel | Abre o histórico completo |
| R | Reinicia, inclusive após vitória ou derrota |
| Esc | Sai do jogo |
| Promoção: clique ou teclas 1–4 | Escolhe rainha, torre, bispo ou cavalo |

As peças são representadas pelas figuras tradicionais de xadrez: ♔/♚ rei, ♕/♛ rainha, ♖/♜ torre, ♗/♝ bispo, ♘/♞ cavalo e ♙/♟ peão. Passe o mouse sobre qualquer peça para consultar HP, dano, valor, armadura, defensores, recarga, velocidades e efeitos ativos, sem alterar a seleção ou pausar a partida. Ao selecionar uma peça, as casas atualmente legais ficam destacadas e linhas vermelhas indicam inimigos em suas linhas de tiro. A barra de cor sob cada peça mostra seu HP; a barra azul mostra a recarga do disparo. O painel indica o estado da partida, o tempo, a quantidade de peças e a ordem dos movimentos.

A ficha também mostra o dano recebido estimado por segundo na posição atual. Com uma peça branca selecionada ou sendo arrastada, aponte para uma casa legal, livre e não reservada para ver a estimativa ao chegar. O cálculo soma o dano líquido por recarga dos inimigos atualmente parados e capazes de atirar, considerando linhas de visão, defensores, valores, armadura, Escudo e Silêncio. É uma taxa aproximada, não uma previsão do instante do próximo impacto: não inclui projéteis em voo, mudanças de posição, recargas restantes, expiração de efeitos nem perigos durante o trajeto.

Os eventos mais recentes aparecem no painel lateral. Pressione **L** ou clique em **VER TUDO [L]** para consultar o histórico completo. Ele registra cada deslocamento concluído e cada abate, com o tempo de jogo, os lados e as casas; um movimento longo aparece em etapas, e o roque registra rei e torre. Use as setas, Page Up/Down ou a roda do mouse para navegar e **L**, **Esc** ou **[X]** para fechar. Abrir o histórico não pausa o jogo; Espaço continua disponível. O histórico é limpo ao reiniciar e não é salvo em arquivo.

Um registro separado de métricas é salvo localmente em `logs/matches.jsonl`, uma linha JSON por partida iniciada, quando ela termina, é reiniciada ou abandonada. Inclui resultado, motivo do encerramento, duração em tempo de jogo e tempo real, cliques por botão, número e duração média e máxima das pausas, tiros, impactos, dano efetivamente causado, etapas de movimento, promoções, cartas usadas, configurações e abates com tipo da peça e causa. Pausas incluem a pausa inicial e as automáticas; suas durações usam tempo real. Cliques são contados após iniciar a partida e até seu encerramento; rolagem não conta como clique. O arquivo não é enviado pela rede; se não puder ser salvo, o jogo avisa no console. Uma interrupção abrupta pode impedir o registro.

Efeitos sonoros acompanham a chegada ao destino de uma ordem de movimento, impactos de projéteis (inclusive quando a armadura anula o dano), abates e o fim da partida. Movimentos realizados em várias etapas não emitem o som nas casas intermediárias; se a ordem for cancelada enquanto a peça se move, o som toca ao terminar o deslocamento em curso. No roque, cada peça emite o som ao chegar. Em um impacto fatal, o som de impacto acompanha o de abate ou de fim da partida. Se um arquivo ou o dispositivo de áudio estiver indisponível, o jogo continua e informa o problema no console; o fim de partida usa o som de captura caso seu próprio arquivo não esteja disponível.

## Movimento e fila

As peças percorrem o tabuleiro continuamente até o centro da casa de destino. Uma linha tracejada mostra o trajeto em andamento. Na pausa, o movimento fica preparado e começa a avançar ao retomar a partida.

Os movimentos são baseados no xadrez:

| Peça | Movimento |
|---|---|
| Torre | Qualquer distância na horizontal ou vertical |
| Bispo | Qualquer distância na diagonal |
| Rainha | Qualquer distância na horizontal, vertical ou diagonal |
| Cavalo | Em L: duas casas numa direção e uma na perpendicular; salta sobre peças no trajeto |
| Rei | Uma casa em qualquer direção, além do roque |
| Peão | Uma casa para a frente vazia; no primeiro movimento, pode avançar duas casas vazias. Pode indicar a diagonal frontal ocupada por um inimigo |

O rei só pode iniciar um movimento para uma casa que não esteja sob ataque adversário. A verificação usa as posições físicas atuais e as linhas de ataque, inclusive diagonais vazias de peões e ataques de peças em movimento. Ordens pendentes são reavaliadas ao executar e aguardam se o destino estiver ameaçado; uma ameaça que surgir depois do início não interrompe o movimento. Projéteis já disparados não são considerados nessa avaliação e ainda podem atingir o rei.

Torre, bispo e rainha não atravessam outras peças; podem avançar até a última casa livre antes do bloqueio e aguardar. Uma casa ocupada por uma peça adversária pode ser indicada como destino conforme o padrão de captura da peça, mas a colisão **não captura nem causa dano**: ela bloqueia o movimento.

### Ordens das brancas

Apenas um movimento branco é executado por vez, exceto rei e torre durante um roque. Enquanto uma peça se move, você pode selecionar outra peça parada e adicionar um destino à fila. O movimento em curso aparece com o número **1**, e as ordens seguintes são numeradas no tabuleiro e no painel.

É possível enfileirar uma ordem temporariamente bloqueada, mas ela deve seguir o padrão de movimento da peça a partir da posição prevista após suas ordens anteriores. Movimentos incompatíveis são rejeitados tanto por clique quanto por arraste. Caso uma mudança na fila torne uma ordem incompatível com a posição real da peça, ela é descartada ao chegar sua vez. Avanços automáticos após abates continuam buscando rotas com múltiplos movimentos.

Se a direção do movimento for válida, a peça avança pelas casas livres até encontrar um bloqueio; aguarda na última casa alcançada e retoma quando o caminho for liberado. Um cavalo espera se a casa de chegada estiver ocupada, pois seu salto não tem casas intermediárias.

Quando uma ordem não consegue avançar, o jogo procura a próxima ordem executável. Após cada deslocamento, a busca recomeça no início da fila de prioridade, para que ordens anteriores retomem assim que possível. Ordens posteriores da mesma peça não ultrapassam uma ordem bloqueada dessa peça. Se a peça for destruída, suas ordens são descartadas. Ao clicar numa casa ocupada por outra peça branca, a seleção muda para essa peça; para ordenar um movimento até ela, arraste a peça de origem e solte-a sobre a casa ocupada.

Na fila, **AGUARDA** destaca uma ordem que não consegue iniciar seu próximo deslocamento, por exemplo devido a uma casa ocupada ou reservada. O contador mostra há quantos segundos de jogo ela está continuamente bloqueada; ele para durante a pausa e reinicia quando o bloqueio termina. Ordens posteriores da mesma peça aguardam sua vez sem serem identificadas como bloqueadas.

Para cancelar uma ordem pendente, clique na linha correspondente no painel lateral, identificada por **[X]**. Isso também funciona durante a pausa e para avanços automáticos que ainda não começaram ou estão aguardando um caminho livre. Use os botões **[<]** e **[>]** para acessar as demais ordens quando a lista for longa. Um deslocamento já em curso não é cancelado; as ordens restantes são renumeradas automaticamente.

Para mudar a sequência, arraste uma linha pendente e solte sobre outra linha da fila. A ordem arrastada passa a ocupar a posição de destino; o movimento em curso não pode ser reordenado. Avanços automáticos por abate têm prioridade sobre ordens manuais e podem ser reordenados entre si, mas não depois de uma ordem manual. A fila não inicia uma nova ordem enquanto uma linha está sendo arrastada. Para mover uma ordem entre páginas, arraste-a até a borda superior ou inferior da lista para navegar e solte-a na página desejada.

### Roque

O rei pode mover-se duas casas em direção à torre original, que se desloca simultaneamente para o outro lado dele. É possível fazer roque curto ou longo se o rei e a torre correspondente ainda não tiverem se movido, estiverem parados e as casas entre eles estiverem vazias. A casa inicial do rei, a casa que ele atravessa e a casa de chegada não podem estar atacadas por peças adversárias. A casa percorrida somente pela torre pode estar atacada. No roque, rei e torre não bloqueiam um ao outro.

As ameaças são verificadas ao iniciar o roque, usando as posições físicas atuais das peças e suas linhas de ataque, inclusive diagonais vazias de peões. Peças adversárias em movimento também contam como ameaça; projéteis em voo não são considerados nessa verificação. Como o jogo é em tempo real, uma nova ameaça pode surgir depois que o roque começa.

### Promoção de peão

Quando um peão branco chega ao centro da última fileira, a partida pausa e apresenta um menu para escolher rainha, torre, bispo ou cavalo. A escolha retoma o jogo, salvo se ainda houver uma resposta obrigatória ao ataque ao rei. Se mais de um peão branco chegar ao mesmo tempo, escolha para cada um antes de retomar. A IA promove seus peões automaticamente a rainha.

A peça promovida recebe os atributos de combate do novo tipo, recupera todo o HP e fica com o disparo pronto; o efeito visual de dano também é removido. A promoção não cancela projéteis em voo: eles mantêm seus alvos, dano e cor originais. A peça continua contando como já movimentada. A promoção é registrada no histórico; ordens pendentes da peça continuam sujeitas à validação de movimento do novo tipo.

### Colisões

Quando os centros de duas peças, aliadas ou adversárias, disputam a mesma casa, as peças em movimento são interrompidas e retornam ao centro de sua casa registrada. A proximidade entre trajetórias em casas diferentes não causa colisão. O bloqueio não reduz HP nem destrói peças. O cavalo ignora colisões durante o salto, mas pode ser bloqueado ao aterrissar.

Quando movimentos tentam chegar à mesma casa, o primeiro a iniciar reserva essa casa; os demais aguardam até ela ficar livre, sem repetir a animação. Se houver várias tentativas no mesmo instante de atualização, vale a ordem em que o jogo as inicia. A reserva termina ao concluir ou interromper o deslocamento, ou se a peça for destruída. Uma peça que chega à casa continua ocupando-a normalmente.

## Combate à distância

Peças **paradas** atiram automaticamente quando sua recarga termina e há inimigos em posições de ataque. A casa atual de cada peça é determinada pela posição física de seu centro, inclusive durante o movimento. Quando um alvo sai de uma casa válida ou sua linha de visão é bloqueada, deixa de receber novos disparos; se voltar a uma posição válida, poderá ser atacado novamente. Uma peça em movimento não dispara; projéteis já lançados continuam em direção ao alvo mesmo que ele deixe a posição válida. A recarga continua avançando durante o movimento.

O cavalo só pode ser atingido ou bloquear linhas de tiro no início e no fim do salto. Durante o trajeto, ele não é alvo e não bloqueia tiros; projéteis já lançados continuam perseguindo-o, mas só causam dano quando ele chegar a uma das extremidades do salto.

Cada salva atinge todos os alvos disponíveis nas direções permitidas:

Os projéteis e seus rastros têm cores conforme o tipo da peça que disparou, iguais para brancas e pretas. A legenda também aparece no painel de combate.

| Peça | Cor do tiro | Posições de tiro |
|---|---|---|
| Torre | Laranja | Horizontais e verticais |
| Bispo | Verde | Diagonais |
| Rainha | Roxo | Horizontais, verticais e diagonais |
| Cavalo | Azul-ciano | Casas em L, ignorando obstáculos intermediários |
| Rei | Amarelo | As oito casas adjacentes |
| Peão | Rosa | As duas casas diagonais imediatamente à frente |

Nas linhas de torre, bispo e rainha, a primeira peça encontrada bloqueia a linha: se for inimiga, pode ser alvo; se for aliada, impede o disparo naquela direção. O projétil segue seu alvo depois de disparado. Ao atingir, reduz o HP pelo dano da peça atacante. Se o alvo for destruído antes do impacto, o projétil desaparece.

### Defesa e armadura

Uma peça parada defende cada aliada situada em uma de suas casas de ataque, seguindo as mesmas regras de linha de visão e bloqueio dos tiros. **O rei é a única peça que não pode ser defendida e nunca recebe armadura**, mas pode defender suas aliadas enquanto estiver parado. Peões defendem somente nas diagonais frontais; cavalos ignoram obstáculos. Peças em movimento não defendem, assim como não atiram; um cavalo durante o salto não pode ser defendido nem bloquear linhas. As casas são determinadas pelas posições físicas atuais, e a defesa é recalculada no instante do impacto.

Cada defensor concede **13 pontos de armadura**, que reduzem o dano de **cada** projétil recebido, até um mínimo de zero. A armadura não é consumida. Quando o atacante tem valor menor que o alvo, seu projétil ignora toda a armadura e causa dano normal; por exemplo, um bispo causa dano a uma rainha defendida.

Ao selecionar uma peça, o painel mostra seu valor e sua armadura, e linhas azuis mostram seus defensores. Um único defensor anula o dano de cada projétil de 13 pontos cujo atacante tenha valor igual ou maior; defensores adicionais concedem mais 13 pontos cada. Um impacto que cause zero de dano não ativa a pausa de rei atingido.

Os atributos iniciais são carregados de `assets/piece_stats.csv` ao iniciar o jogo. Com o arquivo fornecido, todas as peças têm os mesmos atributos de combate e velocidade, mas mantêm seus padrões próprios de movimento e ataque:

| HP | Dano por projétil | Velocidade do projétil | Recarga | Velocidade de movimento |
|---:|---:|---:|---:|---:|
| 100 | 13 | 400 pixels/s | 1 s | 120 pixels/s |

Para a comparação de armadura, os valores são peão **1**, cavalo e bispo **3**, torre **5** e rainha **9**. O rei não tem valor material convencional no xadrez; neste jogo, seu valor é **9999**, ele nunca recebe armadura e seus projéteis nunca causam dano a peças defendidas, independentemente do dano do projétil.

O CSV tem uma linha para cada tipo: `K` (rei), `Q` (rainha), `R` (torre), `B` (bispo), `N` (cavalo) e `P` (peão). As colunas são `hp`, `damage`, `projectile_speed` (pixels/s), `cooldown` (segundos), `movement_speed` (pixels/s) e `value`. HP deve ser inteiro positivo; dano e valor, inteiros não negativos; velocidades e recarga, números positivos e finitos. Alterações são carregadas ao reiniciar o programa e também se aplicam à promoção. Movimento, ataque e efeitos especiais continuam definidos pelas regras do jogo; a armadura por defensor permanece em 13. Um arquivo ausente ou inválido impede o início e informa o erro.

### Avanço após o último golpe

No menu antes da partida, a opção **Avanço automático após abate (ambos)** começa ativada. Clique nela ou pressione **A** para desativá-la ou reativá-la; a configuração vale para as brancas e para a IA durante toda a partida. Ao reiniciar, ela volta a ficar ativada.

Quando um projétil reduz o HP de uma peça a zero, ela é destruída. Se a peça que disparou ainda estiver viva e a partida não tiver terminado, ela recebe uma ordem automática para avançar até a casa onde o alvo foi destruído. Essa ordem tem prioridade sobre ordens manuais, tanto para as brancas quanto para as pretas; avanços por abate aguardam pela ordem em que foram criados.

Com a opção desativada, o abate acontece normalmente, mas nenhuma ordem automática de avanço é criada para qualquer dos lados.

O avanço não interrompe um deslocamento em curso e ocorre com a velocidade normal, sem teleporte, usando movimentos da peça; pode exigir mais de um deslocamento. O peão pode entrar diagonalmente na casa vazia do alvo abatido. Se não houver rota ou a casa estiver ocupada, a ordem continua aguardando, enquanto outras peças podem executar ordens disponíveis. Uma ordem manual da mesma peça pode ser descartada se o avanço prioritário alterar sua origem e torná-la incompatível.

## Adversário e diferenças do xadrez tradicional

A IA avalia movimentos periodicamente durante o tempo de jogo, buscando aproximação e posições de tiro. A pausa por dano ao rei não é uma verificação de xeque ou xeque-mate tradicional; a condição de vitória é a destruição do rei por dano. A captura *en passant* não está implementada.
