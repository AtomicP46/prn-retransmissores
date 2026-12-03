# Rede por pacotes PRN com retransmissão

Redes Móveis · Engenharia de Software · IFG Câmpus Inhumas · 2026/2 · Prof. Rogério Sousa e Silva
Atividade prática de Packet Radio Networks · Entrega e apresentação: 03/12/2026

| Integrantes |
|---|
| Pedro Henrique Portela de Sousa |
| <!-- ADICIONAR OS DEMAIS INTEGRANTES --> |

**Repositório:** https://github.com/AtomicP46/prn-retransmissores
**Relatório técnico:** [`docs/Relatorio_PRN_Retransmissores.pdf`](docs/Relatorio_PRN_Retransmissores.pdf)
**Explicação do código e do repositório:** [`docs/EXPLICACAO_CODIGO.md`](docs/EXPLICACAO_CODIGO.md)

---

## 1. O que é

Um sensor **S** gera uma leitura de temperatura fictícia a cada 2 s e a entrega a um coletor **C** por **dois caminhos
independentes de três saltos**, cada um com dois retransmissores:

```
            ┌──► R1 ──► R2 ──┐
   S ───────┤                ├──────► C
            └──► R3 ──► R4 ──┘
```

O sistema controla duplicatas, limita os saltos com TTL, valida os pacotes e mostra o efeito de falhas. Tudo roda em Python,
com sockets UDP, em seis processos no mesmo computador (`127.0.0.1`), uma porta fixa por nó. **Um único programa
([`src/no.py`](src/no.py)) cumpre os seis papéis.**

## 2. Início rápido

Requisito: Python 3.9 ou superior (testado com 3.12, Windows/PowerShell). Não há dependências externas
(ver [`requirements.txt`](requirements.txt)). As portas UDP 5000 a 5005 precisam estar livres.

```powershell
git clone https://github.com/AtomicP46/prn-retransmissores.git
cd prn-retransmissores
python src/run_teste.py todos        # roda T1 a T7 (cerca de 5 min) e grava em logs/
python src/analisar.py --todos       # calcula as métricas e grava resultados/tabela_resultados.(md|csv)
python src/rastrear.py logs/T2 --sequencia 5   # percurso da leitura 5 do T2, nó a nó
```

Linux/macOS: use `python3` e, se quiser isolar, `python3 -m venv .venv && source .venv/bin/activate`.
No Windows o ambiente virtual é opcional: `python -m venv .venv` e `.\.venv\Scripts\Activate.ps1`.

## 3. Topologia, portas e vizinhos

| Nó | Porta UDP | Aceita pacotes de | Envia para | Responsabilidade |
|---|---|---|---|---|
| S  | 5000 | — | R1 e R3 | gera a leitura e envia uma cópia por caminho (TTL 2) |
| R1 | 5001 | S | R2 | encaminha a primeira cópia válida |
| R2 | 5002 | R1 | C | entrega a cópia do caminho superior |
| R3 | 5003 | S | R4 | encaminha a primeira cópia válida |
| R4 | 5004 | R3 | C | entrega a cópia do caminho inferior |
| C  | 5005 | R2 e R4 | — | salva cada leitura uma vez e registra duplicatas |

A configuração dos vizinhos fica no topo de [`src/no.py`](src/no.py), nos dicionários `PORTAS`, `PROXIMO` (para quem cada nó
envia) e `RECEBE_DE` (de quem cada nó aceita). Cada nó envia e recebe pela **mesma porta fixa**, e o remetente de cada salto é
identificado pela porta de origem do datagrama.

## 4. Pacote (JSON)

```json
{"origem": "S", "destino": "C", "sequencia": 42, "ttl": 2, "temperatura_c": 27.4}
```

| Campo | Tipo | Significado |
|---|---|---|
| `origem` | texto | quem gerou a leitura (`S`) |
| `destino` | texto | coletor (`C`) |
| `sequencia` | inteiro ≥ 1 | numera as leituras da execução |
| `ttl` | inteiro ≥ 0 | saltos restantes: 3 antes do primeiro envio; o sensor envia cada cópia com 2 |
| `temperatura_c` | número | valor fictício (`20 + 0,3 × sequência`), igual nas duas cópias |

A leitura é identificada por `(origem, sequencia)`. O TTL recebido é 2 em R1/R3, 1 em R2/R4 e 0 em C (C aceita TTL 0).

## 5. Como cada nó se comporta

- **S:** gera a leitura, registra `leitura_gerada` e envia duas cópias independentes (R1 e R3), mesmo que algum retransmissor
  esteja desligado.
- **R1 a R4:** verificam remetente, formato, tipos, destino e TTL. Descartam o que for inválido, repetido ou com TTL 0. Se o
  pacote é válido e novo, enviam ao próximo nó com TTL − 1. Registram separadamente `envio_tentativa`, `envio_aceito` e
  `envio_erro`, e só marcam o identificador como encaminhado **depois que o socket aceita** o envio.
- **C:** valida tudo, salva a primeira cópia de cada leitura em CSV (com horário e último retransmissor) e registra as demais
  como `duplicata`.
- Sem ACK, sem retransmissão automática e sem descoberta de rotas (vizinhos fixos, como pede o enunciado).

## 6. Estrutura do repositório

```
prn-retransmissores/
├── README.md                 este arquivo
├── requirements.txt          dependências (nenhuma além da biblioteca padrão) e versões
├── src/
│   ├── no.py                 programa único dos 6 papéis; contém a configuração de portas e vizinhos
│   ├── run_teste.py          orquestrador: executa T1 a T7 automaticamente (abre nós, aplica falhas)
│   ├── analisar.py           lê os logs, calcula as métricas e gera a tabela de resultados
│   └── rastrear.py           reconstrói o percurso de uma leitura a partir dos logs
├── logs/                     logs dos testes oficiais, um diretório por teste (T1 a T7)
├── logs_x3/                  conjunto complementar com o triplo de leituras
├── resultados/               tabela de resultados oficial (.md e .csv)
├── resultados_x3/            tabela do conjunto complementar
└── docs/
    ├── Relatorio_PRN_Retransmissores.(docx|pdf)   relatório técnico
    ├── EXPLICACAO_CODIGO.md                       explicação detalhada do código e dos arquivos
    ├── REQUISITOS_PRN.md                          resumo do enunciado
    └── evidencias/                                registros do desenvolvimento
```

Detalhes de cada arquivo e do fluxo do código: [`docs/EXPLICACAO_CODIGO.md`](docs/EXPLICACAO_CODIGO.md).

## 7. Reproduzir os testes

### 7.1 Automático (um comando)

```powershell
python src/run_teste.py todos            # T1 a T7
python src/run_teste.py T4               # um teste só
python src/run_teste.py todos --fator 3 --logs-dir logs_x3     # conjunto com o triplo de leituras (~12 min)
python src/analisar.py --todos                                     # tabela dos testes oficiais
python src/analisar.py --todos --logs-dir logs_x3 --saida resultados_x3
```

Cada teste apaga a pasta `logs/<teste>/` anterior, sobe os receptores antes do sensor, aplica a falha na pausa (nos testes
T3 a T5), espera 6 s pelos pacotes pendentes e encerra todos os processos. O `run_id` de cada execução é o nome do teste.

### 7.2 Manual (um terminal por nó, para demonstrar ao vivo)

Abra um terminal por nó, na raiz do projeto, **receptores primeiro e sensor por último**:

| Teste | Nós | Comando do sensor |
|---|---|---|
| T1 | C, R2, R1, S | `python src/no.py S --teste T1 --leituras 10` |
| T2 | C, R2, R4, R1, R3, S | `python src/no.py S --teste T2 --leituras 10` |
| T3 | os 6 | `python src/no.py S --teste T3 --leituras 20 --pausa-apos 10` |
| T4 | os 6 | `python src/no.py S --teste T4 --leituras 20 --pausa-apos 10` |
| T5 | os 6 | `python src/no.py S --teste T5 --leituras 20 --pausa-apos 10` |
| T6 | os 6 | `python src/no.py S --teste T6 --leituras 10 --ttl-inicial 2` |
| T7 | C, R2, R1, S | `python src/no.py S --teste T7 --modo duplicata` |

Os outros nós seguem o modelo `python src/no.py R1 --teste T3`. Em T3, T4 e T5 o sensor mostra `SENSOR PAUSADO` após a leitura
10: espere uns 3 s, feche com `Ctrl+C` o(s) nó(s) do teste (R1 no T3; R2 no T4; R2 e R4 no T5) e aperte ENTER no terminal do
sensor. Ao final, espere pelo menos 5 s antes de encerrar os receptores.

### 7.3 Parâmetros de `no.py`

| Opção | Padrão | Função |
|---|---|---|
| `no` (posicional) | — | `S`, `R1`, `R2`, `R3`, `R4` ou `C` |
| `--teste` | `manual` | nome do teste; define a pasta `logs/<teste>` |
| `--run-id` | nome do teste | identificador da execução (aparece nos logs e nomes de arquivo) |
| `--logs-dir` | `logs` | pasta raiz dos logs |
| `--leituras` | 10 | quantidade de leituras do sensor |
| `--intervalo` | 2.0 | segundos entre leituras |
| `--ttl-inicial` | 3 | TTL antes do primeiro envio (T6 usa 2) |
| `--pausa-apos` | 0 | pausa o sensor depois desta leitura (T3 a T5) |
| `--modo` | `normal` | `duplicata` = T7 (duas cópias idênticas só a R1) |

## 8. Testes

| Teste | Nós | Ação | Evidência esperada |
|---|---|---|---|
| T1 Um caminho | S, R1, R2, C | caminho superior (o sensor ainda envia a R3, desligado) | entrega pelos três saltos |
| T2 Dois caminhos | os 6 | — | C salva uma leitura por identificador e registra a outra cópia como duplicata |
| T3 Falha de R1 | os 6 | desliga R1 após a leitura 10 | novas leituras chegam por R3 → R4 |
| T4 Falha de R2 | os 6 | desliga R2 após a leitura 10 | R1 tenta enviar a R2; R3 → R4 mantém as entregas |
| T5 Dois caminhos interrompidos | os 6 | desliga R2 e R4 após a leitura 10 | leituras 11 a 20 não chegam a C |
| T6 TTL insuficiente | os 6 | TTL inicial 2 | R2 e R4 recebem TTL 0 e descartam antes de C |
| T7 Pacote repetido | S, R1, R2, C | duas cópias idênticas a R1 | R1 encaminha uma e descarta a repetição |

## 9. Logs e arquivos gerados

Em `logs/<teste>/`:

| Arquivo | Conteúdo |
|---|---|
| `<teste>_<nó>.log` | CSV de cada nó: `run_id, horario, no, origem, sequencia, remetente, proximo_no, ttl, acao, detalhe` |
| `<teste>_ORQ.log` | eventos do orquestrador (`teste_iniciado`, `no_desligado`, `interrupcao_confirmada`, `teste_finalizado`) |
| `<teste>_leituras_salvas.csv` | leituras salvas por C: `run_id, origem, sequencia, temperatura_c, ttl_recebido, ultimo_retransmissor, horario` |
| `resumo.json` | métricas calculadas por `analisar.py` |

**Ações:** `leitura_gerada`, `envio_tentativa`, `envio_aceito`, `envio_erro`, `recepcao`, `entrega_unica`, `duplicata` (em C),
`descarte_duplicata` (nos retransmissores), `descarte_ttl`, `descarte_ttl_negativo`, `descarte_erro_formato`,
`descarte_destino_invalido`, `descarte_remetente`, além de `sensor_pausado`, `sensor_retomado`, `no_iniciado`, `no_encerrado`.

`envio_aceito` só indica que o socket aceitou o datagrama. A chegada ao próximo nó é confirmada pela `recepcao` no log do
receptor; o `analisar.py` lista a diferença em "envios aceitos sem recepção confirmada" (por exemplo, `S->R3` no T1).

**Taxa de entrega** = 100 × leituras únicas entregues ÷ leituras geradas.

## 10. Resultados

### Testes oficiais (10 leituras em T1/T2/T6; 20 em T3/T4/T5)

| Teste | Descrição | Geradas | Únicas | Duplicatas | Taxa (%) | Envios S | R1 | R2 | R3 | R4 | Total | Descartes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 | Um caminho | 10 | 10 | 0 | 100,0 | 20 | 10 | 10 | 0 | 0 | 40 | — |
| T2 | Dois caminhos | 10 | 10 | 10 | 100,0 | 20 | 10 | 10 | 10 | 10 | 60 | — |
| T3 | Falha de R1 | 20 | 20 | 10 | 100,0 | 40 | 10 | 10 | 20 | 20 | 100 | — |
| T4 | Falha de R2 | 20 | 20 | 10 | 100,0 | 40 | 20 | 10 | 20 | 20 | 110 | — |
| T5 | Dois caminhos interrompidos | 20 | 10 | 10 | 50,0 | 40 | 20 | 10 | 20 | 10 | 100 | — |
| T6 | TTL insuficiente | 10 | 0 | 0 | 0,0 | 20 | 10 | 0 | 10 | 0 | 40 | ttl@R2=10; ttl@R4=10 |
| T7 | Pacote repetido | 1 | 1 | 0 | 100,0 | 2 | 1 | 1 | 0 | 0 | 4 | duplicata@R1=1 |

**Conferência do T2** (esperado no enunciado × obtido): 10 únicas × 10 · 10 duplicatas × 10 · 40 encaminhamentos × 40 ·
20 envios do sensor × 20 · 60 envios no total × 60. Todos coincidem.

**Interpretação resumida**
- T1: o sensor também envia a R3 (desligado): 10 envios aceitos pelo socket sem nenhuma recepção correspondente.
- T3: sem R1, as leituras 11 a 20 chegam só por R4 (sem duplicata); o total de duplicatas cai para 10.
- T4: R1 continua recebendo e aceitando envios para R2 (10 envios sem recepção), por isso R1 envia 20 e o total é 110.
- T5: sem R2 e R4, as leituras 11 a 20 se perdem: taxa de 50 %. O sensor continua enviando e a rede não descobre rota nova.
- T6: com TTL inicial 2, R2 e R4 recebem TTL 0 e descartam por limite de saltos: nada chega a C.
- T7: R1 encaminha uma cópia e descarta a repetição; C entrega uma leitura.

Tráfego extra dos dois caminhos: 60 envios no T2 contra 40 do caminho único (T1 também conta os 10 envios do sensor a R3),
ou seja, o dobro de saltos úteis por leitura (6 em vez de 3) em troca de tolerância a falha única.

### Conjunto complementar (triplo de leituras; pausa após a leitura 30 em T3 a T5)

Em [`resultados_x3/tabela_resultados.md`](resultados_x3/tabela_resultados.md). Todos os contadores triplicam (T2: 30 únicas,
30 duplicatas, 120 encaminhamentos, 60 envios do sensor, 180 no total) e as taxas se mantêm. O sistema é determinístico e a
emulação não perde pacotes por si só, então repetir com mais leituras confirma o comportamento, sem acrescentar variabilidade
estatística.

## 11. Limitações da emulação

- Os seis nós rodam no mesmo computador, em `127.0.0.1`: não há alcance de rádio, colisão, atenuação nem perda real.
- Falhas são emuladas encerrando processos. Um envio UDP aceito não comprova chegada; o `envio_erro` não ocorreu nos testes.
- Sem ACK nem retransmissão automática. Vizinhos fixos, sem descoberta de rotas.
- A deduplicação fica na memória do processo e se perde se o nó reiniciar.
- O relógio do Windows tem resolução de ~15 ms; eventos de nós diferentes podem ter o mesmo horário (o `rastrear.py` desempata
  pela posição do nó no caminho e pela ordem das linhas).
- Temperatura determinística (`20 + 0,3 × sequência`); não há sorteio nem sementes aleatórias.

## 12. Evidências do desenvolvimento

O sistema foi construído nas etapas sugeridas: (1) envio entre dois processos; (2) caminho S → R1 → R2 → C com logs;
(3) segundo caminho e deduplicação; (4) TTL, validação e descartes; (5) execução de T1 a T7. O histórico de commits e os
registros em `docs/evidencias/` documentam essa evolução; os logs de todos os testes estão em `logs/` e `logs_x3/`.
