"""Length-prefixed TCP RPC marshaling stub (client) and skeleton (server)."""

from __future__ import annotations

import json
import socket
import struct
import threading
import time
from typing import Any, Callable

HEADER_FMT = "!I"  # 4-byte unsigned big-endian payload length
HEADER_SIZE = struct.calcsize(HEADER_FMT)
MAX_FRAME_BYTES = 64 * 1024


def marshal_frame(payload: dict[str, Any]) -> bytes:
    body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    if len(body) > MAX_FRAME_BYTES:
        raise ValueError(f"Frame exceeds {MAX_FRAME_BYTES} bytes")
    return struct.pack(HEADER_FMT, len(body)) + body


def recv_exact(conn: socket.socket, n: int) -> bytes:
    chunks: list[bytes] = []
    remaining = n
    while remaining > 0:
        chunk = conn.recv(remaining)
        if not chunk:
            raise ConnectionError("Unexpected EOF while reading RPC frame")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def unmarshal_frame(conn: socket.socket) -> tuple[dict[str, Any], int]:
    header = recv_exact(conn, HEADER_SIZE)
    (length,) = struct.unpack(HEADER_FMT, header)
    if length > MAX_FRAME_BYTES:
        raise ValueError(f"Incoming frame {length} exceeds max {MAX_FRAME_BYTES}")
    body = recv_exact(conn, length)
    return json.loads(body.decode("utf-8")), HEADER_SIZE + length


class RPCServer:
    """Server-side RPC skeleton: accepts TCP frames, dispatches procedures, marshals responses."""

    def __init__(self, host: str = "127.0.0.1", port: int = 0) -> None:
        self.host = host
        self.port = port
        self._procedures: dict[str, Callable[..., Any]] = {}
        self._sock: socket.socket | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def register(self, name: str, fn: Callable[..., Any]) -> None:
        self._procedures[name] = fn

    def start(self) -> int:
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((self.host, self.port))
        self._sock.listen(16)
        self._sock.settimeout(0.2)
        self.port = self._sock.getsockname()[1]
        self._thread = threading.Thread(target=self._serve_loop, daemon=True)
        self._thread.start()
        return self.port

    def _serve_loop(self) -> None:
        assert self._sock is not None
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle_conn, args=(conn,), daemon=True).start()

    def _handle_conn(self, conn: socket.socket) -> None:
        with conn:
            conn.settimeout(5.0)
            try:
                req, _ = unmarshal_frame(conn)
                req_id = req.get("id")
                method = req.get("method")
                params = req.get("params", [])

                if method not in self._procedures:
                    resp = {
                        "id": req_id,
                        "ok": False,
                        "error": {"code": "METHOD_NOT_FOUND", "message": f"Unknown RPC method: {method}"},
                    }
                elif not isinstance(params, list):
                    resp = {
                        "id": req_id,
                        "ok": False,
                        "error": {"code": "INVALID_ARGS", "message": "params must be a list"},
                    }
                else:
                    try:
                        result = self._procedures[method](*params)
                        resp = {"id": req_id, "ok": True, "result": result}
                    except Exception as exc:  # noqa: BLE001
                        resp = {
                            "id": req_id,
                            "ok": False,
                            "error": {"code": "EXECUTION_ERROR", "message": str(exc)},
                        }
                conn.sendall(marshal_frame(resp))
            except Exception:  # noqa: BLE001
                return

    def stop(self) -> None:
        self._stop.set()
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
        if self._thread:
            self._thread.join(timeout=2.0)


class RPCClientStub:
    """Client-side RPC stub: marshals local calls into binary-framed TCP requests."""

    def __init__(self, host: str, port: int, timeout: float = 3.0) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self._seq = 0

    def call(self, method: str, *params: Any) -> dict[str, Any]:
        self._seq += 1
        req = {"id": self._seq, "method": method, "params": list(params)}
        wire_out = marshal_frame(req)

        t0 = time.perf_counter()
        with socket.create_connection((self.host, self.port), timeout=self.timeout) as sock:
            sock.settimeout(self.timeout)
            sock.sendall(wire_out)
            resp, bytes_in = unmarshal_frame(sock)
        rtt_ms = (time.perf_counter() - t0) * 1000

        return {
            "request": req,
            "response": resp,
            "bytes_sent": len(wire_out),
            "bytes_recv": bytes_in,
            "rtt_ms": round(rtt_ms, 2),
        }

