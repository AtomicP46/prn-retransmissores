"""Reconstroi o percurso de uma leitura a partir dos logs de todos os nos.

  python src/rastrear.py logs/T2 --sequencia 5
"""
import argparse
import csv
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("--sequencia", type=int, required=True)
    ap.add_argument("--origem", default="S")
    a = ap.parse_args()
    # No Windows o relogio tem resolucao de ~15 ms, entao eventos de nos diferentes podem ter o MESMO horario.
    # Para desempatar, ordenamos por (horario, profundidade do no no caminho, ordem das linhas no proprio log).
    profundidade = {"S": 0, "R1": 1, "R3": 1, "R2": 2, "R4": 2, "C": 3}
    ev = []
    for arq in Path(a.pasta).glob("*.log"):
        with open(arq, newline="", encoding="utf-8") as f:
            for n, e in enumerate(csv.DictReader(f)):
                if e["sequencia"] == str(a.sequencia) and e["origem"] == a.origem:
                    e["_chave"] = (e["horario"], profundidade.get(e["no"], 9), n)
                    ev.append(e)
    ev.sort(key=lambda e: e["_chave"])
    print(f"Leitura {a.origem}/{a.sequencia} em {a.pasta}: {len(ev)} eventos\n")
    print(f"{'horario':<28}{'no':<5}{'acao':<20}{'remetente':<11}{'proximo':<9}{'ttl':<5}detalhe")
    for e in ev:
        print(f"{e['horario']:<28}{e['no']:<5}{e['acao']:<20}{e['remetente']:<11}{e['proximo_no']:<9}{e['ttl']:<5}{e['detalhe']}")


if __name__ == "__main__":
    main()
