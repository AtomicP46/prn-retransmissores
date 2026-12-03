# Explicação do código e do repositório

Este documento explica **como o código funciona** e **o que cada arquivo e pasta do repositório faz**. Serve de apoio para a
apresentação: todos os integrantes devem saber explicar `src/no.py`. As referências de linha (`no.py:47`) valem para a versão
entregue.

## 1. Visão geral em 1 minuto

- Existe **um único programa**, `src/no.py`. O argumento da linha de comando escolhe o papel: `S`, `R1`, `R2`, `R3`, `R4` ou `C`.
- Cada nó abre **um socket UDP** preso (`bind`) à sua porta fixa e usa esse mesmo socket para receber e para enviar. Por isso o
  remetente de um datagrama é identificável pela porta de origem.
- Quem pode falar com quem é definido por três dicionários no topo do arquivo (a "configuração de vizinhos").
- Todo evento relevante vira **uma linha de CSV** no log do nó. As métricas, a tabela de resultados e o rastreio de uma leitura
  são calculados **só a partir desses logs** (`analisar.py`, `rastrear.py`).
- `run_teste.py` automatiza os testes: abre os processos na ordem certa, provoca a falha e junta tudo em `logs/<teste>/`.

```
 run_teste.py ──abre──► no.py S/R1/R2/R3/R4/C ──escrevem──► logs/<teste>/*.log + leituras_salvas.csv
                                                                  │
                                    analisar.py ◄─────────────────┤──► tabela_resultados.(md|csv), resumo.json
                                    rastrear.py ◄─────────────────┘──► percurso de uma leitura
```

## 2. `src/no.py`, passo a passo

### 2.1 Configuração (linhas 9 a 14)

```python
PORTAS    = {"S": 5000, "R1": 5001, "R2": 5002, "R3": 5003, "R4": 5004, "C": 5005}
PROXIMO   = {"S": ["R1","R3"], "R1": ["R2"], "R2": ["C"], "R3": ["R4"], "R4": ["C"]}
RECEBE_DE = {"R1": ["S"], "R2": ["R1"], "R3": ["S"], "R4": ["R3"], "C": ["R2","R4"]}
```

| Dicionário | Para que serve |
|---|---|
| `PORTAS` | porta UDP fixa de cada nó (envio e recepção) |
| `PROXIMO` | para quem cada nó **pode enviar** (tabela "Envia para" do enunciado) |
| `RECEBE_DE` | de quem cada nó **aceita** pacotes (tabela "Recebe de") |

Mudar a topologia é editar esses três dicionários. Não há descoberta de rotas.

### 2.2 `class Registro` (linhas 17 a 36): o log

Abre o CSV do nó com o cabeçalho `run_id, horario, no, origem, sequencia, remetente, proximo_no, ttl, acao, detalhe`.
`evento(...)` grava uma linha, dá `flush()` imediatamente (assim nada se perde quando um nó é desligado à força) e também
imprime na tela. O `run_id` vem de `--teste` (ou `--run-id`). O horário tem microssegundos.

### 2.3 `quem_enviou(porta)` (linha 39): identificar o remetente

O datagrama recebido traz o IP e a porta de origem. Como cada nó envia pela sua porta fixa, procurar essa porta em `PORTAS`
dá o nome do nó que enviou o salto. Se a porta não for de nenhum nó, devolve `None`.

### 2.4 `validar(dados)` (linhas 47 a 64): o pacote é aceitável?

Devolve `(pacote, None)` se válido ou `(None, motivo)`:

1. Decodifica como JSON. Falhou, ou não é objeto: `erro_formato`.
2. Confere os tipos: `origem` e `destino` texto, `sequencia` e `ttl` inteiros, `temperatura_c` número. `bool` é rejeitado
   de propósito (em Python `True` é um `int`): `erro_formato`.
3. `destino` diferente de `C`: `destino_invalido`.
4. `ttl < 0`: `ttl_negativo`.

O motivo vira o sufixo da ação de descarte (`descarte_erro_formato`, `descarte_destino_invalido`, `descarte_ttl_negativo`).

### 2.5 `enviar(sock, reg, destino, pacote)` (linhas 67 a 77): três eventos distintos

```
envio_tentativa  → antes de chamar sendto
envio_aceito     → sendto retornou sem erro (o socket aceitou; NÃO prova que chegou)
envio_erro       → sendto levantou OSError (continua rodando, só registra)
```

Devolve `True` se o socket aceitou. Essa separação atende ao enunciado: um envio a um nó desligado aparece como
`envio_aceito` no remetente **sem** `recepcao` no destino.

### 2.6 `receber(sock)` (linhas 80 a 86)

`recvfrom` com timeout de 0,5 s (configurado no `main`). Se nada chega, devolve `None` e o laço continua. Isso permite que
o `Ctrl+C` funcione no Windows. `ConnectionResetError` é tratado do mesmo jeito (veja 2.9).

### 2.7 `rodar_sensor` (linhas 89 a 108)

Para cada `seq` de 1 até `--leituras`:

1. calcula a temperatura fictícia `20 + 0,3 × seq`;
2. registra `leitura_gerada` (com TTL inicial 3);
3. monta **um pacote novo por caminho**, com `ttl = ttl_inicial − 1` (= 2), e chama `enviar` para R1 e para R3. Os dois pacotes
   têm o mesmo valor de temperatura;
4. se `seq == --pausa-apos`, registra `sensor_pausado` e espera ENTER (`input`) para simular a janela em que o grupo desliga
   os nós; depois registra `sensor_retomado`;
5. dorme `--intervalo` segundos (2 s) entre leituras.

O sensor **sempre envia aos dois caminhos**, mesmo com nós desligados. A continuidade vem do caminho que sobra.

No modo `duplicata` (T7), gera uma única leitura e envia duas cópias idênticas só a R1.

### 2.8 `rodar_retransmissor` (linhas 111 a 142): o coração do trabalho

Laço infinito que, para cada datagrama, aplica **nesta ordem**:

| Passo | Teste | Se falhar |
|---|---|---|
| 1 | remetente está em `RECEBE_DE[no]`? | `descarte_remetente` |
| 2 | `validar(dados)` | `descarte_<motivo>` |
| 3 | registra `recepcao` (é aqui que se confirma que o pacote chegou) | — |
| 4 | `(origem, sequencia)` já está em `encaminhados`? | `descarte_duplicata` |
| 5 | `ttl == 0`? | `descarte_ttl` |
| 6 | `ttl − 1`, `enviar` ao próximo nó; **só se o socket aceitar**, `encaminhados.add(chave)` | `envio_erro` e o id não é marcado |

Pontos para explicar:
- A deduplicação é um `set` de `(origem, sequencia)` por processo, reiniciado a cada execução.
- O id só é marcado como encaminhado **depois** do envio aceito (exigência do enunciado). Assim, se o envio falhar, uma nova
  cópia do mesmo id ainda pode ser encaminhada.
- A duplicata é testada **antes** do TTL, então uma repetição é descartada como duplicata e não como TTL.
- Cada retransmissor tem um único destino em `PROXIMO`; `all([...])` só marca como encaminhado se todos os envios foram aceitos.

### 2.9 `rodar_coletor` (linhas 145 a 179)

Mesmos passos de remetente (`R2` ou `R4`) e validação. Depois de `recepcao`:
- id novo: grava a linha em `<teste>_leituras_salvas.csv` (`run_id, origem, sequencia, temperatura_c, ttl_recebido,
  ultimo_retransmissor, horario`) e registra `entrega_unica`;
- id já visto: registra `duplicata`, indicando de qual nó veio a primeira cópia.

C **aceita TTL 0**: não existe descarte por TTL no coletor. O dicionário `vistos` guarda o nó da primeira cópia, e por isso a
ordem de chegada pode variar entre execuções sem afetar a contagem.

### 2.10 `main` (linhas 182 a 220)

1. `argparse` lê o nó e as opções (`--teste`, `--leituras`, `--ttl-inicial`, `--pausa-apos`, `--modo`, ...).
2. Cria a pasta `logs/<teste>/`.
3. Cria o socket UDP, faz `bind` na porta do nó e define `settimeout(0.5)`.
4. No Windows, desliga `SIO_UDP_CONNRESET`: sem isso, enviar a uma porta fechada (nó desligado) faria o **próximo**
   `recvfrom` do remetente levantar `ConnectionResetError`.
5. Registra `no_iniciado`, executa o papel, e no `finally` registra `no_encerrado` e fecha tudo (inclusive no `Ctrl+C`).

## 3. Os outros arquivos de `src/`

### `run_teste.py`: orquestrador dos testes
- A tabela `TESTES` descreve cada teste: nós, leituras, pausa, nós a desligar, TTL e modo.
- `rodar()` apaga a pasta do teste, abre os receptores (ordem C, R2, R4, R1, R3), espera cada um escrever `no_iniciado` no log
  e só então abre o sensor.
- Nos testes de falha: espera o sensor escrever `sensor_pausado`, aguarda 3 s pelos pacotes em trânsito, chama `terminate()` nos
  nós a desligar, registra `no_desligado` e `interrupcao_confirmada` no `*_ORQ.log` e envia ENTER ao sensor.
- Ao fim, espera 6 s (o enunciado pede ao menos 5 s) e encerra tudo. `--fator 3` triplica as leituras.

### `analisar.py`: métricas
Lê todos os `*.log` de uma pasta de teste e conta eventos por (nó, ação): leituras geradas, únicas entregues, duplicatas em C,
envios aceitos por nó, descartes por motivo e "envios aceitos sem recepção confirmada" (compara `envio_aceito` do remetente com
`recepcao` do destinatário). Calcula a taxa `100 × únicas ÷ geradas`. Com `--todos`, grava `tabela_resultados.(md|csv)` e um
`resumo.json` por teste. Para o T2, confere os valores esperados (10, 10, 40, 20, 60).

### `rastrear.py`: reconstruir o percurso de uma leitura
Junta os eventos de todos os nós para uma `(origem, sequencia)` e os ordena. Como o relógio do Windows tem resolução de ~15 ms,
o empate é desfeito pela posição do nó (S, R1/R3, R2/R4, C) e pela ordem das linhas.
Exemplo: `python src/rastrear.py logs/T2 --sequencia 5`.

## 4. Mapa do repositório

| Caminho | O que é |
|---|---|
| `README.md` | visão geral, topologia, comandos completos, resultados, limitações |
| `requirements.txt` | dependências e versões (nenhuma externa; Python 3.9 ou superior, testado em 3.12) |
| `src/no.py` | o sistema: os 6 papéis, configuração de portas e vizinhos |
| `src/run_teste.py` | executa T1 a T7 sem abrir terminais manualmente |
| `src/analisar.py` | contabiliza os logs e gera a tabela de resultados |
| `src/rastrear.py` | percurso de uma leitura, nó a nó |
| `logs/T1 … T7/` | logs oficiais: `<teste>_<nó>.log` (6 nós), `<teste>_ORQ.log`, `<teste>_leituras_salvas.csv`, `resumo.json` |
| `logs_x3/` | mesma estrutura, com o triplo de leituras |
| `resultados/`, `resultados_x3/` | `tabela_resultados.md` e `.csv` |
| `docs/Relatorio_PRN_Retransmissores.*` | relatório técnico (até 5 páginas) |
| `docs/REQUISITOS_PRN.md` | resumo do enunciado |
| `docs/EXPLICACAO_CODIGO.md` | este documento |
| `docs/evidencias/` | registros do desenvolvimento (prints e logs das etapas) |

## 5. Como ler um log

Exemplo (leitura 5 do T2, resumido):

```
S   leitura_gerada      ttl=3
S   envio_aceito  → R1  ttl=2        S   envio_aceito  → R3  ttl=2
R1  recepcao  de S      ttl=2        R3  recepcao  de S      ttl=2
R1  envio_aceito  → R2  ttl=1        R3  envio_aceito  → R4  ttl=1
R2  recepcao  de R1     ttl=1        R4  recepcao  de R3     ttl=1
R2  envio_aceito  → C   ttl=0        R4  envio_aceito  → C   ttl=0
C   recepcao  de R2     ttl=0   →  entrega_unica
C   recepcao  de R4     ttl=0   →  duplicata
```

Regra de leitura: **`envio_aceito` no remetente sem `recepcao` no destinatário = pacote enviado a um nó que não estava
ouvindo.** É assim que se enxerga o nó desligado (T3, T4, T5).

## 6. Perguntas que o professor pode fazer (e onde está a resposta)

| Pergunta | Resposta curta | Onde mostrar |
|---|---|---|
| Como o salto entre retransmissores chega a C? | R1 reenvia a R2 (TTL 2 → 1) e R2 envia a C (TTL 1 → 0). C aceita TTL 0. | `rodar_retransmissor`, `rastrear.py logs/T2 --sequencia 5` |
| Por que uma falha isolada preserva a entrega? | O sensor envia por dois caminhos de nós distintos; o que sobra continua entregando. | T3 e T4: 20 de 20 |
| Quais falhas param os dois caminhos? | Uma em cada caminho (R1 ou R2, e R3 ou R4), ou o próprio S ou C. | T5: 50 % |
| Quanto tráfego extra? | 6 saltos por leitura em vez de 3: no T2, 60 envios contra 30 de um caminho útil. | tabela do T2 |
| Por que o id só é marcado após o envio aceito? | Se o envio falhar, uma cópia futura do mesmo id ainda pode ser encaminhada. | `no.py:141-142` |
| Por que duplicata antes de TTL? | Uma repetição deve ser descartada como duplicata, e não confundida com fim de saltos. | `no.py:133-138` |
| O que `envio_aceito` prova? | Só que o socket aceitou o datagrama. A chegada é confirmada pela `recepcao` do destino. | log do T4 |
| Por que C aceita TTL 0? | TTL 0 é o valor esperado no último salto; é o destino final. | `no.py:179` |
| Por que o T6 não entrega nada? | TTL inicial 2: R1/R3 recebem 1, R2/R4 recebem 0 e descartam por limite de saltos. | log do T6 |
| UDP perde pacotes? Por que não há retransmissão? | O enunciado não exige ACK nem repetição; a redundância de caminhos é o mecanismo de tolerância. | seção de limitações |
