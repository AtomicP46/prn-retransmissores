| teste | descricao | geradas | unicas | duplicatas | taxa_entrega_pct | envios_S | envios_R1 | envios_R2 | envios_R3 | envios_R4 | envios_total | descartes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 | Um caminho | 30 | 30 | 0 | 100.0 | 60 | 30 | 30 | 0 | 0 | 120 | - |
| T2 | Dois caminhos | 30 | 30 | 30 | 100.0 | 60 | 30 | 30 | 30 | 30 | 180 | - |
| T3 | Falha de R1 | 60 | 60 | 30 | 100.0 | 120 | 30 | 30 | 60 | 60 | 300 | - |
| T4 | Falha de R2 | 60 | 60 | 30 | 100.0 | 120 | 60 | 30 | 60 | 60 | 330 | - |
| T5 | Dois caminhos interrompidos | 60 | 30 | 30 | 50.0 | 120 | 60 | 30 | 60 | 30 | 300 | - |
| T6 | TTL insuficiente | 30 | 0 | 0 | 0.0 | 60 | 30 | 0 | 30 | 0 | 120 | ttl@R2=30; ttl@R4=30 |
| T7 | Pacote repetido | 1 | 1 | 0 | 100.0 | 2 | 1 | 1 | 0 | 0 | 4 | duplicata@R1=1 |
