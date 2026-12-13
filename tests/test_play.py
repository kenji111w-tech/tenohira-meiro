"""手のひら迷路 試作の確かめ（Playwright / Python）
使い方:  python3 tests/test_play.py   （repo のどこから実行してもよい。外部への通信なし）
確かめること:
  T1 なぞる操作（マウスのドラッグ）で 1面をクリアできる・★と最高点が保存される
  T2 落とし穴に落ちると 面の最初に戻る（タイム・点も最初から）
  T3 タップでジャンプして 穴の列を越えられる（3面）
  T4 ブレーキはない（長押し・Shift で何も起きない）／Space でジャンプ
  T5 320/390/430 幅で どの画面もはみ出さない
  T6 固定の刻み：同じ入力なら 刻みの回数だけで同じ結果
  T7 2面（とまって まがる）もなぞる操作でクリアできる
  T8 3面もジャンプ3回でクリアできる
  全体 ページのエラー 0
"""
import asyncio, os, sys, json
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kyuppo_kit_pw  # キュッポ工房キットの読みこみを手元のファイルで返す（KYUPPO_KIT=off で読めない状態）
kyuppo_kit_pw.install()
NO_TUT = "try{localStorage.setItem('meiro.tut',JSON.stringify({move:true,jump:true,hints:99}));localStorage.setItem('meiro.balls',JSON.stringify({seen:{iron:true,rubber:true,ice:true}}))}catch(e){}"  # 操作の説明は見たことにする（自動操作が止まらないように）

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _serve():
    """音楽のファイルを fetch で読むので 手元だけの小さなサーバーで開く（127.0.0.1・外部への通信なし）"""
    import http.server, threading, functools
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    h = functools.partial(Quiet, directory=ROOT)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


SRV = _serve()
URL = f"http://127.0.0.1:{SRV.server_address[1]}/index.html"
SHOTS = os.environ.get("MEIRO_SHOTS", "/tmp/meiro-shots")
os.makedirs(SHOTS, exist_ok=True)
results = []


def ok(name, cond, info=""):
    results.append((name, bool(cond), info))
    print(("OK " if cond else "NG ") + name + (("  " + str(info)) if info else ""))


async def board_origin(pg):
    """キャンバスの中で ドラッグを始める点（画面のどこでもよいので 盤の下のほう）"""
    r = await pg.evaluate("(()=>{const b=document.getElementById('stageWrap').getBoundingClientRect();return [b.left,b.top,b.width,b.height]})()")
    return r[0] + r[2] / 2, r[1] + r[3] * 0.8


async def drive(pg, waypoints, stop_js, timeout=30.0, jump_at=None):
    """ドラッグで玉を道しるべに沿って動かす（目で見て指を動かすのと同じ）"""
    sx, sy = await board_origin(pg)
    await pg.mouse.move(sx, sy)
    await pg.mouse.down()
    await pg.mouse.move(sx, sy - 20, steps=2)  # なぞる操作にする
    wi = 0
    t0 = asyncio.get_event_loop().time()
    dragging = True
    while asyncio.get_event_loop().time() - t0 < timeout:
        st = await pg.evaluate("(()=>{const G=__meiro.G;return {x:G.x,y:G.y,vx:G.vx,vy:G.vy,ph:G.phase,air:G.air}})()")
        if await pg.evaluate(stop_js):
            break
        if st["ph"] != "play":
            await asyncio.sleep(0.03); continue
        if callable(jump_at): jump_at = [jump_at]
        if jump_at and jump_at[0](st) and dragging:
            # 指をはなして すぐタップ（ジャンプ）してから またなぞる
            await pg.mouse.up(); dragging = False
            await pg.mouse.move(sx, sy); await pg.mouse.down(); await pg.mouse.up()
            jump_at = jump_at[1:]
            await asyncio.sleep(0.6)
            await pg.mouse.move(sx, sy); await pg.mouse.down(); await pg.mouse.move(sx, sy - 20, steps=2)
            dragging = True
            continue
        tx, ty = waypoints[wi]
        dx, dy = tx - st["x"], ty - st["y"]
        if (dx * dx + dy * dy) ** 0.5 < 0.35 and wi < len(waypoints) - 1:
            wi += 1; continue
        kx = max(-1, min(1, 1.2 * dx - 0.9 * st["vx"]))
        ky = max(-1, min(1, 1.2 * dy - 0.9 * st["vy"]))
        await pg.mouse.move(sx + kx * 70, sy + ky * 70)
        await asyncio.sleep(0.02)
    if dragging:
        await pg.mouse.up()


async def open_stage(pg, no, look=1):
    await pg.goto(URL + f"?look={look}")
    await pg.click("#btnStart")
    await pg.click(f"[data-stage='{no}']")
    await pg.wait_for_timeout(300)


async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch()
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        await ctx.add_init_script(NO_TUT)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
        await pg.goto(URL)
        await pg.evaluate("localStorage.clear()")

        # T1 1面をなぞる操作でクリア
        await open_stage(pg, 1)
        await pg.evaluate("__meiro.settings.ctl='drag'")
        wp = [(2.5, 11.5), (2.5, 5.5), (2.5, 2.2), (3.5, 0.5)]
        await drive(pg, wp, "__meiro.G.phase==='clear'", timeout=40)
        await pg.wait_for_timeout(800)
        clear_vis = await pg.is_visible("#ovClear")
        g = await pg.evaluate("(()=>{const G=__meiro.G;return {t:G.time,pts:G.pts,falls:G.falls}})()")
        saved = await pg.evaluate("JSON.parse(localStorage.getItem('meiro.save'))")
        await pg.screenshot(path=f"{SHOTS}/t1-clear.png")
        ok("T1 なぞる操作で1面クリア", clear_vis, g)
        s1 = (saved or {}).get("stages", {}).get("1", {})
        ok("T1 ★と最高点を保存", s1.get("best", 0) >= 1000 and s1.get("stars", 0) & 1, s1)
        ok("T1 点数の穴を全部とって★3", s1.get("stars") == 7, s1)
        # 保存が面えらびに出る・2面がひらく
        await pg.click("#btnClearSelect")
        txt = await pg.inner_text("[data-stage='1']")
        open2 = await pg.is_enabled("[data-stage='2']")
        ok("T1 面えらびに最高点・2面がひらく", str(s1.get("best")) in txt and open2, txt.replace("\n", " "))

        # T2 落ちると最初に戻る（まっすぐ上へ → 3.5,3.5 の落とし穴）
        await open_stage(pg, 1)
        await drive(pg, [(3.5, 9.5), (3.5, 3.5)], "__meiro.G.falls>0", timeout=20)
        await pg.wait_for_timeout(100)
        g = await pg.evaluate("(()=>{const G=__meiro.G;return {ph:G.phase,x:G.x,y:G.y,t:G.time,pts:G.pts,falls:G.falls}})()")
        ok("T2 落ちると面の最初に戻る", g["falls"] == 1 and g["ph"] == "play" and abs(g["y"] - 13.5) < 0.3 and g["t"] < 0.5 and g["pts"] == 0, g)

        # T3 3面：タップでジャンプして穴の列を越える（2面のクリアを保存したことにして3面をひらく）
        await pg.evaluate("(()=>{const s=JSON.parse(localStorage.getItem('meiro.save'));s.stages['2']={best:1000,stars:1};localStorage.setItem('meiro.save',JSON.stringify(s))})()")
        await open_stage(pg, 3)
        await drive(pg, [(3.5, 9.6), (3.5, 7.0)], "__meiro.G.y<7.3&&__meiro.G.air<=0||__meiro.G.falls>0", timeout=20,
                    jump_at=lambda s: s["y"] < 9.25 and s["vy"] < -1.2)
        g = await pg.evaluate("(()=>{const G=__meiro.G;return {ph:G.phase,y:G.y,falls:G.falls,pts:G.pts}})()")
        await pg.screenshot(path=f"{SHOTS}/t3-jump.png")
        ok("T3 ジャンプで穴の列を越える", g["falls"] == 0 and g["y"] < 8.0 and g["ph"] == "play", g)
        # ジャンプしないと落ちる（くらべ）
        await open_stage(pg, 3)
        await drive(pg, [(3.5, 9.6), (3.5, 7.0)], "__meiro.G.falls>0||__meiro.G.y<7.3", timeout=12)
        g2 = await pg.evaluate("__meiro.G.falls")
        ok("T3 ジャンプしないと落ちる", g2 == 1, g2)

        # T7 2面（とまって まがる）もなぞる操作でクリアできる（曲がり角の先の穴の手前で 反対に傾けて止まる）
        await open_stage(pg, 2)
        wp2 = [(1.5, 8.5), (1.5, 3.5), (4.5, 3.5), (4.5, 0.5), (1.5, 0.5)]
        await drive(pg, wp2, "__meiro.G.phase==='clear'", timeout=60)
        await pg.wait_for_timeout(300)
        g = await pg.evaluate("(()=>{const G=__meiro.G;return {ph:G.phase,t:+G.time.toFixed(1),pts:G.pts,falls:G.falls}})()")
        ok("T7 2面もクリアできる", g["ph"] == "clear", g)

        # T8 3面：ジャンプを3回して クリア
        await open_stage(pg, 3)
        wp3 = [(3.5, 9.5), (3.5, 6.7), (3.5, 3.6), (3.5, 0.5)]
        await drive(pg, wp3, "__meiro.G.phase==='clear'||__meiro.G.falls>0", timeout=40,
                    jump_at=[lambda s: s["y"] < 9.25 and s["vy"] < -1.0, lambda s: s["y"] < 6.3 and s["vy"] < -1.0,
                             lambda s: s["y"] < 3.3 and s["vy"] < -1.0])
        await pg.wait_for_timeout(300)
        g = await pg.evaluate("(()=>{const G=__meiro.G;return {ph:G.phase,t:+G.time.toFixed(1),pts:G.pts,falls:G.falls}})()")
        ok("T8 3面もジャンプでクリアできる", g["ph"] == "clear" and g["falls"] == 0, g)

        # T4 ブレーキはない（長押しは何もしない・ジャンプにもならない）・Space ジャンプ・Shift も何もしない
        await open_stage(pg, 1)
        sx, sy = await board_origin(pg)
        await pg.mouse.move(sx, sy); await pg.mouse.down(); await pg.wait_for_timeout(400)
        await pg.mouse.up(); await pg.wait_for_timeout(50)
        b = await pg.evaluate("(()=>{const M=__meiro;return {air:M.G.air,brakeKey:'brake' in M.G,P:'BRAKE' in M.P||'BRAKE_ACC' in M.P}})()")
        ok("T4 長押しでは何も起きない（ブレーキなし・ジャンプにもならない）", b == {"air": 0, "brakeKey": False, "P": False}, b)
        await pg.keyboard.press("Space"); await pg.wait_for_timeout(100)
        a = await pg.evaluate("__meiro.G.air")
        ok("T4 Space でジャンプ", a > 0, a)
        info = await pg.text_content("#ovSettings .info")
        ok("T4 設定の説明に ブレーキが出ない", "ブレーキ" not in info and "Shift" not in info, info)
        await pg.keyboard.down("ArrowUp"); await pg.wait_for_timeout(500); await pg.keyboard.up("ArrowUp")
        vy = await pg.evaluate("__meiro.G.vy")
        ok("T4 矢印キーで傾く", vy < -0.5, vy)

        # T6 固定の刻み：刻みの数が同じなら同じ位置（画面の速さに左右されない）
        det = await pg.evaluate("""(()=>{const M=__meiro,G=M.G;const run=()=>{M.startStage(0);G.paused=true;G.paused=false;
          const out=[];G.tiltX=0.3;G.tiltY=-0.8;for(let i=0;i<240;i++){M.step(M.P.DT);}return [G.x.toFixed(6),G.y.toFixed(6)];};
          const a=run(),b=run();return {a,b,same:a[0]===b[0]&&a[1]===b[1]}})()""")
        ok("T6 固定の刻みで同じ結果", det["same"], det)

        # T5 はみ出し
        for w, h in ((320, 568), (390, 844), (430, 932)):
            await pg.set_viewport_size({"width": w, "height": h})
            await pg.goto(URL)
            bad = []
            async def check(label):
                r = await pg.evaluate("""(()=>{const W=innerWidth,H=innerHeight,out=[];
                  if(document.documentElement.scrollWidth>W) out.push('scrollW');
                  document.querySelectorAll('#app *').forEach(e=>{if(e.offsetParent===null&&getComputedStyle(e).position!=='fixed')return;
                    const r=e.getBoundingClientRect(); if(!r.width||!r.height)return;
                    if(e.closest('.stage-list')&&r.bottom>H) return; // 面えらびは縦にスクロールできる
                    if(r.left<-0.5||r.right>W+0.5||r.top<-0.5||r.bottom>H+0.5) out.push((e.id||e.className||e.tagName)+':'+[r.left,r.top,r.right,r.bottom].map(Math.round));});
                  return out})()""")
                bad.extend([label + " " + x for x in r])
            await check("title")
            await pg.click("#btnStart"); await check("select")
            await pg.click("[data-stage='1']"); await pg.wait_for_timeout(200); await check("play")
            lay = await pg.evaluate("(()=>{const l=__meiro.lay();return {l:l.ox-l.fw,r:l.ox+l.cols*l.ts+l.fw,w:l.w,t:l.oy-l.fw,b:l.oy+l.rows*l.ts+l.fw,h:l.h}})()")
            if lay["l"] < 0 or lay["r"] > lay["w"] or lay["t"] < 0 or lay["b"] > lay["h"]:
                bad.append("board " + json.dumps(lay))
            await pg.screenshot(path=f"{SHOTS}/t5-play-{w}.png")
            await pg.click("#btnPause"); await check("pause")
            await pg.click("#btnPauseSettings"); await check("settings")
            await pg.click("#btnSettingsClose"); await pg.click("#btnResume")
            await pg.evaluate("__meiro.G.x=__meiro.G.goal.x;__meiro.G.y=__meiro.G.goal.y")
            await pg.wait_for_timeout(1300); await check("clear")
            await pg.screenshot(path=f"{SHOTS}/t5-clear-{w}.png")
            ok(f"T5 {w}幅で はみ出しなし", not bad, bad[:5])

        ok("ページのエラー 0", not errs, errs[:5])
        await br.close()
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


asyncio.run(main())
