import socket
import json

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("127.0.0.1", 5001))   # porta FIXA do emissor

pacote = {"origem": "S", "destino": "C", "sequencia": 1, "ttl": 2, "temperatura_c": 27.4}

# converte dicionário -> texto JSON -> bytes e envia para a porta 5002
sock.sendto(json.dumps(pacote).encode("utf-8"), ("127.0.0.1", 5002))
print("Enviei:", pacote)
