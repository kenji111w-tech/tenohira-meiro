"""テストで使う小さな道具（手元だけのサーバー・結果の記録）"""
import os, http.server, threading, functools

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get("MEIRO_SHOTS", "/tmp/meiro-shots")
os.makedirs(SHOTS, exist_ok=True)
results = []


def ok(name, cond, info=""):
    results.append((name, bool(cond), info))
    print(("OK " if cond else "NG ") + name + (("  " + str(info)) if info else ""), flush=True)


def serve():
    """音楽を fetch で読むので 127.0.0.1 だけの小さなサーバーで開く（外部への通信なし）。URL の頭を返す"""
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}"
