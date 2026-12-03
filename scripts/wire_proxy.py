#!/usr/bin/env python3
"""Logging CONNECT proxy for wire-level model endpoint proof (ENV-03).

Records the host:port of every tunnel the client opens. It does not decrypt;
endpoint identity plus the response modelUsage is the evidence. Run with
HTTPS_PROXY pointing at this proxy for the client under test.
"""

from __future__ import annotations

import argparse
import json
import select
import socket
import socketserver
import threading
from datetime import UTC, datetime
from pathlib import Path

LOG = Path("evidence/acceptance/wire-proxy.jsonl")
LOCK = threading.Lock()


def log(entry: dict) -> None:
    with LOCK:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")


class Handler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        request = b""
        while b"\r\n\r\n" not in request:
            chunk = self.request.recv(4096)
            if not chunk:
                return
            request += chunk
            if len(request) > 65536:
                return
        line = request.split(b"\r\n", 1)[0].decode("latin-1")
        parts = line.split()
        if len(parts) < 2 or parts[0] != "CONNECT":
            self.request.sendall(b"HTTP/1.1 405 Method Not Allowed\r\n\r\n")
            return
        host, _, port = parts[1].partition(":")
        port = int(port or "443")
        log(
            {
                "timestamp": datetime.now(UTC).isoformat(),
                "host": host,
                "port": port,
            }
        )
        try:
            upstream = socket.create_connection((host, port), timeout=15)
        except OSError:
            self.request.sendall(b"HTTP/1.1 502 Bad Gateway\r\n\r\n")
            return
        self.request.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
        sockets = [self.request, upstream]
        try:
            while True:
                ready, _, _ = select.select(sockets, [], [], 30)
                if not ready:
                    break
                for source in ready:
                    data = source.recv(65536)
                    if not data:
                        return
                    target = upstream if source is self.request else self.request
                    target.sendall(data)
        finally:
            upstream.close()


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=3128)
    args = parser.parse_args()
    LOG.parent.mkdir(parents=True, exist_ok=True)
    if LOG.exists():
        LOG.write_text("", encoding="utf-8")
    with Server(("127.0.0.1", args.port), Handler) as server:
        print(f"wire proxy listening on 127.0.0.1:{args.port}", flush=True)
        server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
