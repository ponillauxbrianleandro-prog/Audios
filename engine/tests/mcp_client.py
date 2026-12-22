"""Cliente MCP mínimo por stdio: habla JSON-RPC con un servidor MCP para pruebas funcionales reales."""
from __future__ import annotations

import json
import os
import subprocess
import threading

from kengine.env import stop_group


class McpClient:
    def __init__(self, cmd: list[str], env: dict | None = None, cwd: str | None = None):
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, bufsize=1, env={**os.environ, **(env or {})}, cwd=cwd, start_new_session=True)
        self._id = 0
        self.stderr: list[str] = []
        threading.Thread(target=lambda: [self.stderr.append(l) for l in self.p.stderr], daemon=True).start()

    def request(self, method: str, params: dict | None = None, timeout: float = 120.0):
        self._id += 1
        msg = {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params or {}}
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()
        result: list = []

        def reader():
            while True:
                line = self.p.stdout.readline()
                if not line:
                    return
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if obj.get("id") == self._id:
                    result.append(obj)
                    return

        t = threading.Thread(target=reader, daemon=True)
        t.start()
        t.join(timeout)
        if not result:
            raise TimeoutError(f"MCP sin respuesta a {method} en {timeout}s")
        if "error" in result[0]:
            raise RuntimeError(f"MCP error en {method}: {result[0]['error']}")
        return result[0]["result"]

    def notify(self, method: str, params: dict | None = None):
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method, "params": params or {}}) + "\n")
        self.p.stdin.flush()

    def initialize(self):
        r = self.request("initialize", {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "kengine-test", "version": "0.1"}})
        self.notify("notifications/initialized")
        return r

    def tools(self):
        return self.request("tools/list")["tools"]

    def call(self, name: str, args: dict | None = None, timeout: float = 180.0):
        return self.request("tools/call", {"name": name, "arguments": args or {}}, timeout=timeout)

    def close(self, wait: float = 8.0):
        """Cierra el servidor con gracia (al cerrarse su entrada se despide solo) y, si no se va en `wait` s, detiene todo su grupo de procesos: con `terminate()`
        solo moría el envoltorio (xvfb-run) y el servidor Xvfb quedaba huérfano."""
        try:
            self.p.stdin.close()
        except Exception:
            pass
        try:
            self.p.wait(timeout=wait)
        except subprocess.TimeoutExpired:
            pass
        stop_group(self.p)
