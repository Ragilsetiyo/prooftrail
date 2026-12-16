#!/usr/bin/env python3
"""Local RPC bridge for ProofTrail deploy from this VM.

Why this exists (verified 15 Dec 2026 from this VM):
- Egress goes through an HTTP proxy (env https_proxy). curl/urllib honour
  it: GET https://rpc.latest.testnets.gno.land/status works (network
  onyx-1). Direct TLS without the proxy fails ("first record does not
  look like a TLS handshake").
- gnokey's Go RPC client ignores the proxy env, so
  `gnokey query -remote https://rpc.latest.testnets.gno.land:443 ...`
  fails with that TLS error.
- POST to the RPC host through the proxy also fails from this VM, while
  GET works. Tendermint RPC exposes every method as GET too
  (/abci_query?path=...&data=0x..., /broadcast_tx_commit?tx=0x...).

So this bridge listens on 127.0.0.1, accepts gnokey's POST JSON-RPC,
translates the methods gnokey needs into upstream GET requests (via
urllib, which honours the proxy env), and returns the JSON-RPC result.
No credentials are stored or printed; urllib reads the proxy from the
environment itself. Loopback only; stop with Ctrl-C.

Usage:
    python3 rpc_bridge.py [port]          # default 26657
    gnokey query -remote http://127.0.0.1:26657 auth/accounts/<g1...>
    # deploy: -remote http://127.0.0.1:26657 (see SUBMISSION.md / deploy.sh)
"""
import base64
import http.server
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

UPSTREAM = "https://rpc.latest.testnets.gno.land"


def _bytes_hex(value):
    """JSON-RPC bytes arrive base64 (tm2) or 0x-hex; GET wants 0x-hex."""
    if not value:
        return "0x"
    if isinstance(value, str) and value.startswith("0x"):
        return value
    return "0x" + base64.b64decode(value).hex()


def translate(method, params):
    """Return upstream GET path for a JSON-RPC method, or None."""
    p = params or {}
    if method == "abci_query":
        q = {"path": json.dumps(p.get("path", "")),
             "data": _bytes_hex(p.get("data")),
             "height": str(p.get("height", "0")),
             "prove": "true" if p.get("prove") else "false"}
        return "/abci_query?" + urllib.parse.urlencode(q)
    if method in ("broadcast_tx_commit", "broadcast_tx_sync",
                  "broadcast_tx_async"):
        q = {"tx": _bytes_hex(p.get("tx"))}
        return "/" + method + "?" + urllib.parse.urlencode(q)
    if method in ("status", "abci_info", "health", "net_info",
                  "consensus_state", "validators", "block", "tx",
                  "block_results", "genesis"):
        q = {}
        for k, v in p.items():
            q[k] = json.dumps(v) if isinstance(v, str) else str(v)
        return "/" + method + ("?" + urllib.parse.urlencode(q) if q else "")
    return None


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, code, data):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _upstream_get(self, path):
        req = urllib.request.Request(UPSTREAM + path, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def do_GET(self):
        try:
            code, data = self._upstream_get(self.path)
        except Exception as e:
            code, data = 502, json.dumps(
                {"error": "bridge upstream error: " + type(e).__name__
                 }).encode()
        self._send(code, data)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            rpc = json.loads(body or b"{}")
            path = translate(rpc.get("method", ""), rpc.get("params"))
            if path is None:
                self._send(200, json.dumps({
                    "jsonrpc": "2.0", "id": rpc.get("id", ""),
                    "error": {"code": -32601,
                              "message": "bridge: unsupported method "
                                         + str(rpc.get("method"))}}).encode())
                return
            code, data = self._upstream_get(path)
            # Upstream GET returns the same JSON-RPC envelope; only the
            # id differs (empty). Patch it to what gnokey sent.
            try:
                env = json.loads(data)
                env["id"] = rpc.get("id", "")
                data = json.dumps(env).encode()
            except Exception:
                pass
            self._send(code, data)
        except Exception as e:
            self._send(502, json.dumps(
                {"error": "bridge error: " + type(e).__name__}).encode())

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 26657
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print("rpc_bridge: http://127.0.0.1:%d -> %s (POST->GET)"
          % (port, UPSTREAM), flush=True)
    server.serve_forever()
