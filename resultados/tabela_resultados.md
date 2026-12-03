| teste | descricao | geradas | unicas | duplicatas | taxa_entrega_pct | envios_S | envios_R1 | envios_R2 | envios_R3 | envios_R4 | envios_total | descartes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 | Um caminho | 10 | 10 | 0 | 100.0 | 20 | 10 | 10 | 0 | 0 | 40 | - |
| T2 | Dois caminhos | 10 | 10 | 10 | 100.0 | 20 | 10 | 10 | 10 | 10 | 60 | - |
| T3 | Falha de R1 | 20 | 20 | 10 | 100.0 | 40 | 10 | 10 | 20 | 20 | 100 | - |
| T4 | Falha de R2 | 20 | 20 | 10 | 100.0 | 40 | 20 | 10 | 20 | 20 | 110 | - |
| T5 | Dois caminhos interrompidos | 20 | 10 | 10 | 50.0 | 40 | 20 | 10 | 20 | 10 | 100 | - |
| T6 | TTL insuficiente | 10 | 0 | 0 | 0.0 | 20 | 10 | 0 | 10 | 0 | 40 | ttl@R2=10; ttl@R4=10 |
| T7 | Pacote repetido | 1 | 1 | 0 | 100.0 | 2 | 1 | 1 | 0 | 0 | 4 | duplicata@R1=1 |
