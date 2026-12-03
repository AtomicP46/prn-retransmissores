import socket
import json

# 1. cria um socket UDP (AF_INET = IPv4, SOCK_DGRAM = UDP)
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

# 2. prende o socket à porta 5002 deste computador
sock.bind(("127.0.0.1", 5002))
print("Esperando pacote na porta 5002...")

# 3. fica parado até chegar um datagrama
dados, origem = sock.recvfrom(65535)

# 4. dados chega como bytes; converte para texto e depois para dicionário
pacote = json.loads(dados.decode("utf-8"))

print("Bytes recebidos:", dados)
print("Veio de (ip, porta):", origem)
print("Pacote:", pacote)