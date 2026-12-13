"""テストで使う小さな道具（手元だけのサーバー・結果の記録）"""
import os, http.server, threading, functools
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kyuppo_kit_pw  # キュッポ工房キットの読みこみを手元のファイルで返す（KYUPPO_KIT=off で読めない状態）
kyuppo_kit_pw.install()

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


# 手に入れた玉の知らせ（ためしてみる）は 見たことにする（自動操作が止まらないように）
BALLS_SEEN = "try{localStorage.setItem('meiro.balls',JSON.stringify({seen:{iron:true,rubber:true,ice:true}}))}catch(e){}"


async def pick_ball(pg, ball="wood"):
    """面を押したあと 玉えらびが出ていたら 玉を選ぶ（使える玉が1つなら 出ない）"""
    for _ in range(5):  # 知らせは 続けて出ることがある（もう一度見る のあと）
        if not await pg.is_visible("#ovNewBall"):
            break
        await pg.click("#btnNbLater")
    if await pg.is_visible("#ovBall"):
        await pg.click(f"[data-ball='{ball}']")
