"""Roda os testes T1 a T7 automaticamente: abre os nós (receptores primeiro, sensor por último),
aplica as falhas e grava os logs em logs/<teste>/.

Uso (na pasta raiz do projeto, com o .venv ativo):
  python src/run_teste.py T2
  python src/run_teste.py todos
  python src/run_teste.py todos --fator 3 --logs-dir logs_x3     # triplo de leituras, em outra pasta
"""
import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from no import Registro  # noqa: E402  (reaproveita a classe de log do no.py)

RAIZ = Path(__file__).resolve().parent.parent
TODOS = ["S", "R1", "R2", "R3", "R4", "C"]
ORDEM_RECEPTORES = ["C", "R2", "R4", "R1", "R3"]

TESTES = {
    "T1": dict(nome="Um caminho", nos=["S", "R1", "R2", "C"], leituras=10),
    "T2": dict(nome="Dois caminhos", nos=TODOS, leituras=10),
    "T3": dict(nome="Falha de R1", nos=TODOS, leituras=20, pausa=10, desligar=["R1"]),
    "T4": dict(nome="Falha de R2", nos=TODOS, leituras=20, pausa=10, desligar=["R2"]),
    "T5": dict(nome="Dois caminhos interrompidos", nos=TODOS, leituras=20, pausa=10, desligar=["R2", "R4"]),
    "T6": dict(nome="TTL insuficiente", nos=TODOS, leituras=10, ttl=2),
    "T7": dict(nome="Pacote repetido", nos=["S", "R1", "R2", "C"], leituras=1, modo="duplicata"),
}


def esperar_texto(arquivo, texto, tentativas=100):
    for _ in range(tentativas):
        if arquivo.exists() and texto in arquivo.read_text(encoding="utf-8", errors="replace"):
            return True
        time.sleep(0.1)
    return False


def rodar(teste, args):
    t = dict(TESTES[teste])
    if args.fator != 1 and t.get("modo") != "duplicata":       # T7 continua com 1 leitura repetida
        t["leituras"] *= args.fator
        if "pausa" in t:
            t["pausa"] *= args.fator                            # pausa continua na metade das leituras
    pasta = Path(args.logs_dir) / teste
    if pasta.exists():
        shutil.rmtree(pasta)                         # cada teste começa limpo
    pasta.mkdir(parents=True)
    orq = Registro(pasta / f"{teste}_ORQ.log", teste, "ORQ")
    orq.evento("teste_iniciado", detalhe=f"{t['nome']}; nós={','.join(t['nos'])}; leituras={t['leituras']}")

    base = [sys.executable, "-u", str(RAIZ / "src" / "no.py")]
    comum = ["--teste", teste, "--logs-dir", str(args.logs_dir)]
    procs, erros = {}, {}

    def subir(no, extra=(), stdin=None):
        erros[no] = open(pasta / f"{teste}_{no}.stderr", "w")
        procs[no] = subprocess.Popen(base + [no] + comum + list(extra), cwd=RAIZ, stdin=stdin,
                                     stdout=subprocess.DEVNULL, stderr=erros[no], text=True)

    for no in [n for n in ORDEM_RECEPTORES if n in t["nos"]]:
        subir(no)
    for no in procs:                                 # espera cada receptor avisar que está ouvindo
        esperar_texto(pasta / f"{teste}_{no}.log", "no_iniciado")

    extra = ["--leituras", str(t["leituras"]), "--intervalo", str(args.intervalo)]
    if "ttl" in t:
        extra += ["--ttl-inicial", str(t["ttl"])]
    if "modo" in t:
        extra += ["--modo", t["modo"]]
    if "pausa" in t:
        extra += ["--pausa-apos", str(t["pausa"])]
    subir("S", extra, stdin=subprocess.PIPE)
    orq.evento("sensor_iniciado")

    if "pausa" in t:
        if not esperar_texto(pasta / f"{teste}_S.log", "sensor_pausado", tentativas=int(t["leituras"] * args.intervalo * 10 + 200)):
            orq.evento("erro", detalhe="sensor não pausou")
        else:
            orq.evento("aguardando_transito", detalhe=f"{args.espera_transito}s")
            time.sleep(args.espera_transito)
            for no in t["desligar"]:
                procs[no].terminate()
                procs[no].wait()
                orq.evento("no_desligado", detalhe=no)
            orq.evento("interrupcao_confirmada", detalhe=f"desligados: {','.join(t['desligar'])}; sensor retoma na leitura {t['pausa'] + 1}")
            procs["S"].stdin.write("\n")             # é o "ENTER" que retoma o sensor
            procs["S"].stdin.flush()
    procs["S"].wait()

    orq.evento("aguardando_pendentes", detalhe=f"{args.espera_final}s")
    time.sleep(args.espera_final)
    for no, p in procs.items():
        if p.poll() is None:
            p.terminate()
            p.wait()
    for no, f in erros.items():
        f.close()
        e = pasta / f"{teste}_{no}.stderr"
        if e.stat().st_size == 0:
            e.unlink()
    orq.evento("teste_finalizado")
    orq.fechar()


def main():
    ap = argparse.ArgumentParser(description="Executa os testes T1 a T7.")
    ap.add_argument("teste", help="T1 a T7 ou 'todos'")
    ap.add_argument("--logs-dir", default="logs")
    ap.add_argument("--intervalo", type=float, default=2.0, help="segundos entre leituras (enunciado: 2)")
    ap.add_argument("--espera-final", type=float, default=6.0, help="espera antes de encerrar os receptores (enunciado: >= 5)")
    ap.add_argument("--fator", type=int, default=1, help="multiplica o número de leituras (padrão 1 = enunciado; 3 = o triplo)")
    ap.add_argument("--espera-transito", type=float, default=3.0, help="espera após pausar o sensor, antes de desligar nós")
    args = ap.parse_args()
    nomes = list(TESTES) if args.teste.lower() == "todos" else [args.teste.upper()]
    for n in nomes:
        if n not in TESTES:
            sys.exit(f"Teste desconhecido: {n}. Use T1 a T7 ou todos.")
    for n in nomes:
        print(f"\n===== {n}: {TESTES[n]['nome']} =====", flush=True)
        rodar(n, args)
    print("\nPronto. Agora rode: python src/analisar.py --todos")


if __name__ == "__main__":
    main()
