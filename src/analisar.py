"""Calcula as metricas de cada teste a partir dos logs.

  python src/analisar.py logs/T2           # um teste
  python src/analisar.py --todos           # T1..T7, grava resultados/tabela_resultados.(csv|md)
"""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
NOS = ["S", "R1", "R2", "R3", "R4", "C"]
NOMES = {"T1": "Um caminho", "T2": "Dois caminhos", "T3": "Falha de R1", "T4": "Falha de R2",
         "T5": "Dois caminhos interrompidos", "T6": "TTL insuficiente", "T7": "Pacote repetido"}


def ler_eventos(pasta):
    eventos = []
    for arq in sorted(Path(pasta).glob("*.log")):
        with open(arq, newline="", encoding="utf-8") as f:
            eventos += list(csv.DictReader(f))
    return sorted(eventos, key=lambda e: e["horario"])


def metricas(pasta):
    ev = ler_eventos(pasta)
    if not ev:
        sys.exit(f"Nenhum log encontrado em {pasta}")
    c = Counter((e["no"], e["acao"]) for e in ev)
    geradas = c[("S", "leitura_gerada")]
    unicas = c[("C", "entrega_unica")]
    aceitos = {n: c[(n, "envio_aceito")] for n in NOS}
    pares_env, pares_rec = Counter(), Counter()  # (origem do salto, destino do salto)
    for e in ev:
        if e["acao"] == "envio_aceito":
            pares_env[(e["no"], e["proximo_no"])] += 1
        elif e["acao"] == "recepcao":
            pares_rec[(e["remetente"], e["no"])] += 1
    sem_recepcao = {f"{a}->{b}": n - pares_rec[(a, b)] for (a, b), n in sorted(pares_env.items()) if n - pares_rec[(a, b)] > 0}
    descartes = Counter()
    for e in ev:
        if e["acao"].startswith("descarte_"):
            descartes[f"{e['acao'][9:]}@{e['no']}"] += 1
    return {
        "teste": Path(pasta).name,
        "run_id": ev[0]["run_id"],
        "leituras_geradas": geradas,
        "unicas_entregues": unicas,
        "duplicatas_em_C": c[("C", "duplicata")],
        "taxa_entrega_pct": round(100 * unicas / geradas, 1) if geradas else 0.0,
        "envios_aceitos_por_no": aceitos,
        "envios_aceitos_total": sum(aceitos.values()),
        "envios_tentados_por_no": {n: c[(n, "envio_tentativa")] for n in NOS},
        "erros_de_envio": sum(c[(n, "envio_erro")] for n in NOS),
        "recepcoes_por_no": {n: c[(n, "recepcao")] for n in NOS},
        "encaminhamentos_retransmissores": sum(aceitos[n] for n in ("R1", "R2", "R3", "R4")),
        "descartes_por_motivo": dict(sorted(descartes.items())),
        "envios_aceitos_sem_recepcao_confirmada": sem_recepcao,
    }


def imprimir(m):
    print(f"\n=== {m['teste']} ({m['run_id']}) ===")
    print(f"Leituras geradas: {m['leituras_geradas']} | únicas entregues: {m['unicas_entregues']} | "
          f"duplicatas em C: {m['duplicatas_em_C']} | taxa de entrega: {m['taxa_entrega_pct']}%")
    print("Envios aceitos por nó:", m["envios_aceitos_por_no"], "| total:", m["envios_aceitos_total"])
    print("Recepções por nó:", m["recepcoes_por_no"])
    print("Descartes:", m["descartes_por_motivo"] or "nenhum")
    print("Envios aceitos sem recepção confirmada:", m["envios_aceitos_sem_recepcao_confirmada"] or "nenhum")


def conferir_t2(m):
    k = m["leituras_geradas"] // 10 or 1          # 1 = enunciado (10 leituras); 3 = triplo etc.
    esperado = {"unicas_entregues": 10 * k, "duplicatas_em_C": 10 * k,
                "encaminhamentos_retransmissores": 40 * k, "envios_aceitos_total": 60 * k}
    print(f"Conferência T2 ({m['leituras_geradas']} leituras; esperado → obtido):")
    for k_, v in esperado.items():
        print(f"  {k_}: {v} → {m[k_]} {'OK' if m[k_] == v else 'DIFERENTE'}")
    print(f"  envios do sensor: {20 * k} → {m['envios_aceitos_por_no']['S']} {'OK' if m['envios_aceitos_por_no']['S'] == 20 * k else 'DIFERENTE'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta", nargs="?")
    ap.add_argument("--todos", action="store_true")
    ap.add_argument("--logs-dir", default=str(RAIZ / "logs"))
    ap.add_argument("--saida", default=str(RAIZ / "resultados"))
    args = ap.parse_args()
    if not args.todos:
        if not args.pasta:
            ap.error("informe a pasta do teste ou use --todos")
        m = metricas(args.pasta)
        imprimir(m)
        if m["teste"] == "T2":
            conferir_t2(m)
        return
    linhas = []
    for t in NOMES:
        pasta = Path(args.logs_dir) / t
        if not pasta.exists():
            print(f"(sem logs para {t}, pulando)")
            continue
        m = metricas(pasta)
        imprimir(m)
        if t == "T2":
            conferir_t2(m)
        desc = "; ".join(f"{k}={v}" for k, v in m["descartes_por_motivo"].items()) or "-"
        linhas.append({"teste": t, "descricao": NOMES[t], "geradas": m["leituras_geradas"], "unicas": m["unicas_entregues"],
                       "duplicatas": m["duplicatas_em_C"], "taxa_entrega_pct": m["taxa_entrega_pct"],
                       **{f"envios_{n}": m["envios_aceitos_por_no"][n] for n in NOS if n != "C"},
                       "envios_total": m["envios_aceitos_total"], "descartes": desc})
        (pasta / "resumo.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    if not linhas:
        sys.exit("Nada para consolidar.")
    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)
    cols = list(linhas[0])
    with open(saida / "tabela_resultados.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(linhas)
    md = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    md += ["| " + " | ".join(str(l[c]) for c in cols) + " |" for l in linhas]
    (saida / "tabela_resultados.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nTabela gravada em {saida}/tabela_resultados.(csv|md)")


if __name__ == "__main__":
    main()
