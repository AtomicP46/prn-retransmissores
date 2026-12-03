import argparse
import csv
import json
import socket
import time
from datetime import datetime
from pathlib import Path

HOST = "127.0.0.1"
PORTAS = {"S": 5000, "R1": 5001, "R2": 5002, "R3": 5003, "R4": 5004, "C": 5005}
PROXIMO = {"S": ["R1", "R3"], "R1": ["R2"], "R2": ["C"], "R3": ["R4"], "R4": ["C"]}
RECEBE_DE = {"R1": ["S"], "R2": ["R1"], "R3": ["S"], "R4": ["R3"], "C": ["R2", "R4"]}

CABECALHO = ["run_id", "horario", "no", "origem", "sequencia", "remetente", "proximo_no", "ttl", "acao", "detalhe"]


class Registro:
    """Grava cada evento em um arquivo CSV (uma linha por evento) e também mostra na tela."""

    def __init__(self, caminho, run_id, no):
        self.run_id, self.no = run_id, no
        self.arquivo = open(caminho, "w", newline="", encoding="utf-8")
        self.csv = csv.writer(self.arquivo)
        self.csv.writerow(CABECALHO)
        self.arquivo.flush()

    def evento(self, acao, origem="", sequencia="", remetente="", proximo="", ttl="", detalhe=""):
        horario = datetime.now().isoformat(timespec="microseconds")
        linha = [self.run_id, horario, self.no, origem, sequencia, remetente, proximo, ttl, acao, detalhe]
        self.csv.writerow(linha)
        self.arquivo.flush()                      # grava na hora, para não perder nada se o nó for desligado
        print(f"{horario[11:23]} | {self.no} | seq={sequencia} | de={remetente} | para={proximo} | "
              f"ttl={ttl} | {acao} | {detalhe}", flush=True)

    def fechar(self):
        self.arquivo.close()


def quem_enviou(porta):
    """Descobre o nó pela porta de origem do datagrama."""
    for nome, p in PORTAS.items():
        if p == porta:
            return nome
    return None


def validar(dados):
    """Devolve (pacote, None) se válido, ou (None, motivo)."""
    try:
        pacote = json.loads(dados.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None, "erro_formato"
    if not isinstance(pacote, dict):
        return None, "erro_formato"
    tipos = {"origem": str, "destino": str, "sequencia": int, "ttl": int, "temperatura_c": (int, float)}
    for campo, tipo in tipos.items():
        valor = pacote.get(campo)
        if not isinstance(valor, tipo) or isinstance(valor, bool):
            return None, "erro_formato"
    if pacote["destino"] != "C":
        return None, "destino_invalido"
    if pacote["ttl"] < 0:
        return None, "ttl_negativo"
    return pacote, None


def enviar(sock, reg, destino, pacote):
    """Registra tentativa, envio aceito pelo socket ou erro. Devolve True se o socket aceitou."""
    meta = dict(origem=pacote["origem"], sequencia=pacote["sequencia"], proximo=destino, ttl=pacote["ttl"])
    reg.evento("envio_tentativa", **meta)
    try:
        sock.sendto(json.dumps(pacote).encode(), (HOST, PORTAS[destino]))
    except OSError as erro:
        reg.evento("envio_erro", detalhe=str(erro), **meta)
        return False
    reg.evento("envio_aceito", **meta)
    return True


def receber(sock):
    """Espera um datagrama por até 0,5 s. Devolve (dados, porta) ou None se nada chegou."""
    try:
        dados, (ip, porta) = sock.recvfrom(65535)
        return dados, porta
    except (socket.timeout, ConnectionResetError):   # ConnectionResetError: aviso do Windows sobre porta fechada
        return None


def rodar_sensor(sock, reg, args):
    if args.modo == "duplicata":                     # T7: duas cópias idênticas da mesma leitura, só para R1
        reg.evento("leitura_gerada", origem="S", sequencia=1, ttl=args.ttl_inicial, detalhe="temperatura_c=20.3")
        for _ in range(2):
            enviar(sock, reg, "R1", {"origem": "S", "destino": "C", "sequencia": 1,
                                     "ttl": args.ttl_inicial - 1, "temperatura_c": 20.3})
        return
    for seq in range(1, args.leituras + 1):
        temp = round(20 + seq * 0.3, 1)              # temperatura fictícia
        reg.evento("leitura_gerada", origem="S", sequencia=seq, ttl=args.ttl_inicial, detalhe=f"temperatura_c={temp}")
        for destino in PROXIMO["S"]:                 # uma cópia independente por caminho
            pacote = {"origem": "S", "destino": "C", "sequencia": seq,
                      "ttl": args.ttl_inicial - 1, "temperatura_c": temp}
            enviar(sock, reg, destino, pacote)
        if args.pausa_apos and seq == args.pausa_apos:
            reg.evento("sensor_pausado", origem="S", sequencia=seq, detalhe="desligue os nós indicados")
            input(">>> SENSOR PAUSADO. Espere ~3 s, desligue os nós (Ctrl+C nos terminais deles) e aperte ENTER aqui... ")
            reg.evento("sensor_retomado", origem="S", sequencia=seq + 1)
        if seq < args.leituras:
            time.sleep(args.intervalo)


def rodar_retransmissor(sock, reg, no):
    encaminhados = set()
    while True:
        resultado = receber(sock)
        if resultado is None:
            continue
        dados, porta = resultado

        remetente = quem_enviou(porta)
        if remetente not in RECEBE_DE[no]:
            reg.evento("descarte_remetente", remetente=remetente or "", detalhe=f"datagrama da porta {porta}")
            continue

        pacote, motivo = validar(dados)
        if motivo:
            reg.evento("descarte_" + motivo, remetente=remetente, detalhe=dados[:60].decode("utf-8", "replace"))
            continue

        meta = dict(origem=pacote["origem"], sequencia=pacote["sequencia"], remetente=remetente, ttl=pacote["ttl"])
        reg.evento("recepcao", **meta)

        chave = (pacote["origem"], pacote["sequencia"])
        if chave in encaminhados:
            reg.evento("descarte_duplicata", **meta)
            continue
        if pacote["ttl"] == 0:
            reg.evento("descarte_ttl", **meta)
            continue

        pacote["ttl"] = pacote["ttl"] - 1
        if all([enviar(sock, reg, destino, pacote) for destino in PROXIMO[no]]):
            encaminhados.add(chave)                  # só marca depois que o socket aceitou o envio


def rodar_coletor(sock, reg, caminho_csv, run_id):
    vistos = {}                                      # (origem, sequencia) -> nó da primeira cópia
    with open(caminho_csv, "w", newline="", encoding="utf-8") as arq:
        saida = csv.writer(arq)
        saida.writerow(["run_id", "origem", "sequencia", "temperatura_c", "ttl_recebido",
                        "ultimo_retransmissor", "horario"])
        arq.flush()
        while True:
            resultado = receber(sock)
            if resultado is None:
                continue
            dados, porta = resultado

            remetente = quem_enviou(porta)
            if remetente not in RECEBE_DE["C"]:
                reg.evento("descarte_remetente", remetente=remetente or "", detalhe=f"datagrama da porta {porta}")
                continue

            pacote, motivo = validar(dados)
            if motivo:
                reg.evento("descarte_" + motivo, remetente=remetente, detalhe=dados[:60].decode("utf-8", "replace"))
                continue

            meta = dict(origem=pacote["origem"], sequencia=pacote["sequencia"], remetente=remetente, ttl=pacote["ttl"])
            reg.evento("recepcao", **meta)
            chave = (pacote["origem"], pacote["sequencia"])
            if chave in vistos:
                reg.evento("duplicata", detalhe=f"primeira cópia veio de {vistos[chave]}", **meta)
            else:
                vistos[chave] = remetente
                saida.writerow([run_id, pacote["origem"], pacote["sequencia"], pacote["temperatura_c"],
                                pacote["ttl"], remetente, datetime.now().isoformat(timespec="milliseconds")])
                arq.flush()
                reg.evento("entrega_unica", detalhe=f"temperatura_c={pacote['temperatura_c']}", **meta)
            # o coletor aceita TTL 0: não há descarte por TTL aqui


def main():
    ap = argparse.ArgumentParser(description="Nó da rede PRN")
    ap.add_argument("no", choices=list(PORTAS))
    ap.add_argument("--teste", default="manual", help="nome do teste (T1..T7); define a pasta logs/<teste>")
    ap.add_argument("--run-id", help="identificador da execução (padrão: o nome do teste)")
    ap.add_argument("--logs-dir", default="logs")
    ap.add_argument("--leituras", type=int, default=10)
    ap.add_argument("--ttl-inicial", type=int, default=3)
    ap.add_argument("--intervalo", type=float, default=2.0)
    ap.add_argument("--pausa-apos", type=int, default=0, help="pausa o sensor depois desta leitura (T3 a T5)")
    ap.add_argument("--modo", choices=["normal", "duplicata"], default="normal", help="duplicata = T7")
    args = ap.parse_args()

    run_id = args.run_id or args.teste
    pasta = Path(args.logs_dir) / args.teste
    pasta.mkdir(parents=True, exist_ok=True)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((HOST, PORTAS[args.no]))               # porta fixa do nó
    if hasattr(socket, "SIO_UDP_CONNRESET"):         # Windows: não deixar o envio a uma porta fechada quebrar o recvfrom
        sock.ioctl(socket.SIO_UDP_CONNRESET, False)
    sock.settimeout(0.5)                             # acorda a cada 0,5 s; assim o Ctrl+C funciona no Windows

    reg = Registro(pasta / f"{run_id}_{args.no}.log", run_id, args.no)
    reg.evento("no_iniciado", detalhe=f"porta {PORTAS[args.no]}")
    try:
        if args.no == "S":
            rodar_sensor(sock, reg, args)
            reg.evento("sensor_finalizado", origem="S")
        elif args.no == "C":
            rodar_coletor(sock, reg, pasta / f"{run_id}_leituras_salvas.csv", run_id)
        else:
            rodar_retransmissor(sock, reg, args.no)
    except KeyboardInterrupt:
        pass
    finally:
        reg.evento("no_encerrado")
        reg.fechar()
        sock.close()


if __name__ == "__main__":
    main()
