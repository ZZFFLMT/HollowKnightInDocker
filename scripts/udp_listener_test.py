#!/usr/bin/env python3
import json
import os
import socket
import time

HOST = os.getenv("HKRL_UDP_HOST", "127.0.0.1")
PORT = int(os.getenv("HKRL_UDP_PORT", "28115"))

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((HOST, PORT))
print(f"[UDP] listening on {HOST}:{PORT}", flush=True)

try:
    while True:
        data, addr = sock.recvfrom(65535)
        timestamp = time.ctime()
        print(f"[{timestamp}] from {addr[0]}:{addr[1]} {len(data)}B", flush=True)
        try:
            print(json.dumps(json.loads(data.decode("utf-8")), ensure_ascii=False), flush=True)
        except Exception:
            print(data.decode("utf-8", errors="replace"), flush=True)
finally:
    sock.close()
