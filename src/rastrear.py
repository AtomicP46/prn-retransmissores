"""Reconstrói o percurso de uma leitura a partir dos logs de todos os nós.

  python src/rastrear.py logs/T2 --sequencia 5

Os horários do Windows têm resolução de ~15 ms, então eventos de nós diferentes podem
empatar. O desempate usa a posição do nó no caminho (S, R1/R3, R2/R4, C) e a ordem
das linhas dentro de cada log.
"""
import argparse
import csv
from pathlib import Path

PROFUNDIDADE = {"S": 0, "R1": 1, "R3": 1, "R2": 2, "R4": 2, "C": 3}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("--sequencia", type=int, required=True)
    ap.add_argument("--origem", default="S")
    a = ap.parse_args()
    ev = []
    for arq in sorted(Path(a.pasta).glob("*.log")):
        with open(arq, newline="", encoding="utf-8") as f:
            for i, e in enumerate(csv.DictReader(f)):
                if e["sequencia"] == str(a.sequencia) and e["origem"] == a.origem:
                    e["_ordem"] = (e["horario"], PROFUNDIDADE.get(e["no"], 9), i)
                    ev.append(e)
    ev.sort(key=lambda e: e["_ordem"])
    print(f"Leitura {a.origem}/{a.sequencia} em {a.pasta}: {len(ev)} eventos\n")
    print(f"{'horario':<28}{'no':<5}{'acao':<20}{'remetente':<11}{'proximo':<9}{'ttl':<5}detalhe")
    for e in ev:
        print(f"{e['horario']:<28}{e['no']:<5}{e['acao']:<20}{e['remetente']:<11}{e['proximo_no']:<9}{e['ttl']:<5}{e['detalhe']}")


if __name__ == "__main__":
    main()
