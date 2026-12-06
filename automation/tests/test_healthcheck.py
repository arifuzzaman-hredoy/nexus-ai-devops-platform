"""HTTP health check tests."""

from __future__ import annotations

import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from nexus_automation.healthcheck import check_endpoint


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"status":"ok"}')

    def log_message(self, *args):  # noqa: D102
        return


def _serve():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def test_healthcheck_success():
    server, thread = _serve()
    try:
        port = server.server_address[1]
        result = check_endpoint(f"http://127.0.0.1:{port}/health", timeout=2, retries=0)
        assert result["ok"] is True
        assert result["status"] == 200
        assert result["attempts"] == 1
        assert result["error"] is None
        assert "ok" in result["body_preview"]
    finally:
        server.shutdown()
        thread.join(timeout=5)


def test_healthcheck_failure_returns_structured_error():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    result = check_endpoint(f"http://127.0.0.1:{port}/health", timeout=0.3, retries=0)
    assert result["ok"] is False
    assert result["status"] is None
    assert result["error"]


def test_healthcheck_retries_are_counted():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    result = check_endpoint(f"http://127.0.0.1:{port}/health", timeout=0.2, retries=1, backoff=0)
    assert result["attempts"] == 2
