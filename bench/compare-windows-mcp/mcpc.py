import subprocess, json, os, time, threading, queue
HERE_ = os.path.dirname(os.path.abspath(__file__))
# Paths to the two servers; override with EYRA_EXE and WINDOWS_MCP_EXE
EYRA = [os.environ.get("EYRA_EXE", "eyra.exe"), "--no-log", "--confirm", "off", "mcp"]
WMCP = [os.environ.get("WINDOWS_MCP_EXE", "windows-mcp.exe"), "serve"]
def img_tokens(b64):
    import base64, io
    from PIL import Image
    w, h = Image.open(io.BytesIO(base64.b64decode(b64))).size
    return -(-w * h // 750)
class Mcp:
    def __init__(self, cmd):
        env = dict(os.environ, ANONYMIZED_TELEMETRY="false", PYTHONIOENCODING="utf-8")
        self.t0 = time.perf_counter()
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
        self.q = queue.Queue(); self.i = 0
        threading.Thread(target=self._rd, daemon=True).start()
        self.init = self.req("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "bench", "version": "1"}}, 60)
        self.start_s = time.perf_counter() - self.t0
        self._w({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.reset()
    def reset(self): self.calls = 0; self.chars = 0; self.img = 0; self.tool_s = 0.0
    def _rd(self):
        for l in self.p.stdout:
            try: self.q.put(json.loads(l))
            except Exception: pass
        self.q.put(None)
    def _w(self, o): self.p.stdin.write((json.dumps(o) + "\n").encode()); self.p.stdin.flush()
    def req(self, m, p, timeout=30):
        self.i += 1; self._w({"jsonrpc": "2.0", "id": self.i, "method": m, "params": p})
        end = time.time() + timeout
        while True:
            r = self.q.get(timeout=max(0.1, end - time.time()))
            if r is None: raise RuntimeError("server exited")
            if r.get("id") == self.i and "method" not in r: return r
    def tool(self, name, timeout=30, **a):
        t = time.perf_counter(); r = self.req("tools/call", {"name": name, "arguments": a}, timeout)
        self.tool_s += time.perf_counter() - t; self.calls += 1
        if "error" in r: raise RuntimeError(str(r["error"])[:300])
        c = r["result"]["content"]; txt = "\n".join(x.get("text", "") for x in c if x["type"] == "text")
        self.chars += len(txt); self.img += sum(img_tokens(x["data"]) for x in c if x["type"] == "image")
        if r["result"].get("isError"): raise RuntimeError("tool error: " + txt[:300])
        return txt
    def close(self):
        try: self.p.stdin.close(); self.p.wait(5)
        except Exception: self.p.kill()
