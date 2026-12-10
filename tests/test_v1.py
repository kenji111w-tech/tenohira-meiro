"""ver 1.0（12/11 朝）の 確かめ（Playwright / Python。外部への通信なし）
使い方:  python3 tests/test_v1.py
確かめること:
  V1 動く床の上で ジャンプ：床の速さを 引きつぐ（全部の 動く床の面で 動いている床から その場で とぶ → 床の上に 着地して 落ちない）
  V2 ワープの出口：全部の ワープに 4方向から 1〜4マス/秒で 入り、出て 0.25秒後から ブレーキ → 出た 0.6秒の間に 穴へ 落ちない
      （磁石・開閉床・矢印の橋は 仕かけとして 対象外。87・100面は 出口の下の 穴を 床に した）
  V3 横向き（568×320〜932×430）の 遊ぶ画面：盤・上の帯（左に たて）・ボタンが 画面に 収まる・盤が 縦向きより 小さすぎない。ひとやすみ・クリア画面も 収まる
  V4 縦向き（320×568〜430×932）は 今まで通り 収まる。案1〜3 で 崩れない
  V5 横向きで ホーム・面えらび・設定・玉えらびを 開くと「スマホを たてに もどしてね」。遊ぶ画面では 出ない
  V6 遊んでいる途中に 画面が 回る（縦↔横）→ ひとやすみ → つづける →「そのまま 持っていてね」で 基準を とり直してから 再開（その間 玉は 動かない）
  V7 ひとこと：「素の面」「いちばん速い 玉」が ない・タイトルは ver 1.0
  全体 ページのエラー 0
"""
import asyncio, os, sys
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import serve, ok, results, BALLS_SEEN, SHOTS

URL = serve() + "/index.html"
NO_TUT = "try{localStorage.setItem('meiro.tut',JSON.stringify({move:true,jump:true,hints:99}))}catch(e){}"
CLEARED = "try{localStorage.setItem('meiro.save',JSON.stringify({stages:Object.fromEntries(Array.from({length:100},(_, i)=>[i+1,{best:1500,stars:7}]))}))}catch(e){}"

PLAT_JUMP = r"""
() => {
  const M = __meiro, G = M.G, P = M.P, bad = [], done = [];
  [30, 50, 60].forEach((n) => { M.save.stages[n] = { best: 1, stars: 1 }; });
  MEIRO_STAGES.forEach((st, si) => {
    if (!st.map.join('').includes('L')) return;
    for (const b of ['wood', 'iron']) {
      M.startStage(si, b); const n = G.plats.length;
      for (let i = 0; i < n; i++) for (const part of [0.25, 0.75]) {   // 行き・帰り
        M.startStage(si, b); G.phase = 'play'; G.paused = false; G.tutPending = null;
        const pl = G.plats[i], tm = pl.n / P.PLAT_V;
        G.time = part < 0.5 ? P.PLAT_WAIT + tm * 0.3 : 2 * P.PLAT_WAIT + tm * 1.3;
        G.plats.forEach((q) => { const a = M.platAt(q, G.time); q.x = a.x; q.y = a.y; });
        G.x = pl.x; G.y = pl.y; G.vx = G.vy = 0; G.tiltX = G.tiltY = 0;
        M.step(P.DT); M.jump();
        if (!(G.air > 0)) { bad.push([st.no, b, i, part, 'とべない']); continue; }
        for (let k = 0; k < 84; k++) M.step(P.DT);   // 0.7秒（とんで 0.5秒で 着地）
        const on = Math.abs(G.x - pl.x) <= 0.5 && Math.abs(G.y - pl.y) <= 0.5;
        if (G.phase !== 'play' || !on) bad.push([st.no, b, i, part, G.phase, +(G.x - pl.x).toFixed(2), +(G.y - pl.y).toFixed(2)]);
        else done.push(st.no);
      }
    }
  });
  return { bad, n: done.length, stages: [...new Set(done)] };
}
"""


LAND = [(568, 320), (667, 375), (740, 360), (844, 390), (932, 430)]
PORT = [(320, 568), (375, 667), (390, 844), (430, 932)]
# 遊ぶ画面の はかり：はみ出し・帯の位置・盤の 大きさ（盤の入れ物に 対して 片方が いっぱいか）
MEASURE = r"""
() => {
  const W = innerWidth, H = innerHeight, out = [], r = (id) => document.getElementById(id).getBoundingClientRect();
  const lay = __meiro.lay(), wr = r('stageWrap');
  const board = { l: wr.left + lay.ox, t: wr.top + lay.oy, r: wr.left + lay.ox + lay.cols * lay.ts, b: wr.top + lay.oy + lay.rows * lay.ts };
  const chk = (n, b) => { if (b.left < -0.5 || b.top < -0.5 || b.right > W + 0.5 || b.bottom > H + 0.5) out.push([n, Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)]); };
  ['btnRetry', 'btnPause', 'hudTime', 'hudScore', 'playHint', 'stageWrap'].forEach((id) => chk(id, r(id)));
  chk('board', { left: board.l - lay.ts * 0.6, top: board.t - lay.ts * 0.6, right: board.r + lay.ts * 0.6, bottom: board.b + lay.ts * 0.6 });
  const hud = document.querySelector('.hud').getBoundingClientRect();
  const fill = Math.max((lay.cols + 1.3) * lay.ts / lay.w, (lay.rows + 1.3) * lay.ts / lay.h);
  return { land: document.documentElement.classList.contains('land'), out, ts: lay.ts, fill: +fill.toFixed(3), wrapH: Math.round(wr.height),
    hudLeft: hud.right <= board.l - 2 && hud.height > hud.width, hudTop: hud.bottom <= board.t, hud: [hud.left, hud.right], board: [board.l, board.r],
    rotate: !document.getElementById('ovRotate').hidden };
}
"""
# 重ね画面の カードが 画面に 収まり（スクロールなし）、ボタンが 全部 見える
CARD = r"""
(sel) => {
  const W = innerWidth, H = innerHeight, c = document.querySelector(sel + ' .card'), b = c.getBoundingClientRect(), bad = [];
  if (b.left < 0 || b.top < 0 || b.right > W || b.bottom > H) bad.push(['card', b.left, b.top, b.right, b.bottom]);
  if (c.scrollHeight > c.clientHeight + 1) bad.push(['scroll', c.scrollHeight, c.clientHeight]);
  c.querySelectorAll('button').forEach((x) => { if (x.hidden) return; const q = x.getBoundingClientRect(); if (q.top < b.top || q.bottom > b.bottom + 0.5 || q.height < 36) bad.push([x.id, q.top, q.bottom, q.height]); });
  return bad.length ? bad : null;
}
"""
# にせの 傾きセンサー（60回/秒）。__pose(beta, gamma) で 持ち方を かえる
SENSOR = "try{DeviceOrientationEvent.requestPermission=undefined}catch(e){};window.__p={b:20,g:0};window.__pose=(b,g)=>{__p.b=b;__p.g=g;};setInterval(()=>{const e=new Event('deviceorientation');e.beta=__p.b;e.gamma=__p.g;e.alpha=0;window.dispatchEvent(e);},16);"
STATE = "(()=>{const G=__meiro.G;return {phase:G.phase,paused:G.paused,x:G.x,y:G.y,t:+G.time.toFixed(3),sp:+Math.hypot(G.vx,G.vy).toFixed(3),ov:!document.getElementById('ovPause').hidden,toast:document.getElementById('toast').hidden?'':document.getElementById('toast').textContent};})()"


async def main():
    allerrs = []
    async with async_playwright() as p:
        br = await p.chromium.launch()
        ctx = await br.new_context(viewport={"width": 390, "height": 844})
        await ctx.add_init_script(NO_TUT + ";" + BALLS_SEEN)
        pg = await ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
        await pg.goto(URL); await pg.evaluate("__meiro.settings.ctl='drag'")

        # V1 動く床で ジャンプ
        r = await pg.evaluate(PLAT_JUMP)
        ok(f"V1 動く床の上で その場ジャンプ → 床に 着地（{r['n']}回・面 {r['stages']}）", not r["bad"] and r["n"] >= 12 and {45, 46, 50} <= set(r["stages"]), r["bad"][:5])

        # V2 ワープの出口
        js = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "warp_scan.js")).read()
        r = await pg.evaluate(js, {"speeds": [1, 2, 3, 4], "react": 0.25, "within": 0.6})
        ok(f"V2 ワープの出口の すぐ先で 落ちない（全部の ワープ・4方向・1〜4マス/秒・玉 全部）", not r, r[:5])

        # V7 ひとこと・タイトル
        hints = await pg.evaluate("MEIRO_STAGES.filter(s=>/素の面|素の 面|いちばん速い 玉/.test(s.hint)).map(s=>s.no)")
        ver = await pg.inner_text(".ver")
        ok("V7 ひとことに「素の面」「いちばん速い 玉」がない・タイトルは ver 1.0", not hints and ver.strip() == "ver 1.0", (hints, ver))
        allerrs += errs
        await ctx.close()

        # V3・V4 横向き／縦向きの レイアウト（案1〜3）
        bad3, bad4, info = [], [], {}
        for look in ("1", "2", "3"):
            for (w, h) in LAND + PORT:
                land = w > h
                ctx = await br.new_context(viewport={"width": w, "height": h}, has_touch=True)
                await ctx.add_init_script(NO_TUT + ";" + BALLS_SEEN + ";" + CLEARED)
                pg = await ctx.new_page(); errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                await pg.goto(URL + "?look=" + look); await pg.evaluate("__meiro.settings.ctl='drag'")
                for no in (1, 20, 46, 100):
                    await pg.evaluate(f"__meiro.startStage({no - 1}, 'wood')"); await pg.wait_for_timeout(50)
                    m = await pg.evaluate(MEASURE)
                    key = f"案{look} {w}×{h} {no}面"
                    tgt = bad3 if land else bad4
                    if m["land"] != land: tgt.append((key, "land", m["land"]))
                    if m["out"]: tgt.append((key, "はみ出し", m["out"]))
                    if land and not m["hudLeft"]: tgt.append((key, "帯が 左に ない", m["hud"], m["board"]))
                    if not land and not m["hudTop"]: tgt.append((key, "帯が 上に ない"))
                    if m["fill"] < 0.9: tgt.append((key, "盤が 小さい", m["fill"]))
                    if land and m["wrapH"] < 0.85 * h: tgt.append((key, "盤の 高さが 足りない", m["wrapH"]))
                    if m["rotate"]: tgt.append((key, "遊ぶ画面で 案内が 出た"))
                    info[key] = m["ts"]
                for ov in ("pause", "clear"):
                    if ov == "pause": await pg.evaluate("__meiro.togglePause(true)")
                    else:
                        await pg.evaluate("__meiro.togglePause(false); __meiro.startStage(98, 'wood'); (()=>{const G=__meiro.G; G.phase='play'; G.x=G.goal.x; G.y=G.goal.y;})()")
                        await pg.wait_for_selector("#ovClear:not([hidden])", timeout=3000)
                    c = await pg.evaluate(CARD, "#ovPause" if ov == "pause" else "#ovClear")
                    if c: (bad3 if land else bad4).append((f"案{look} {w}×{h} {ov}", c))
                if errs: (bad3 if land else bad4).append((f"案{look} {w}×{h}", errs[:2]))
                await ctx.close()
        ok(f"V3 横向き（{', '.join(f'{w}×{h}' for w, h in LAND)}）：盤・帯（左に たて）・ボタン・ひとやすみ・クリアが 収まる（案1〜3）", not bad3, bad3[:4])
        ok(f"V4 縦向き（{', '.join(f'{w}×{h}' for w, h in PORT)}）：今まで通り 収まる（案1〜3）", not bad4, bad4[:4])
        print("   マスの大きさ（案1）:", {k: v for k, v in info.items() if k.startswith("案1")}, flush=True)

        # V5 横向きで ホーム・面えらび・設定・玉えらび → 案内
        ctx = await br.new_context(viewport={"width": 844, "height": 390}, has_touch=True)
        await ctx.add_init_script(NO_TUT + ";" + BALLS_SEEN + ";" + CLEARED)
        pg = await ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(URL); await pg.evaluate("__meiro.settings.ctl='drag'")
        rv = lambda: pg.is_visible("#ovRotate")
        seen = {"ホーム": await rv()}
        await pg.screenshot(path=os.path.join(SHOTS, "v1-land-home.png"))
        await pg.evaluate("document.getElementById('btnStart').click()"); seen["面えらび"] = await rv()
        await pg.evaluate("__meiro.choose(40)"); seen["玉えらび"] = await rv()
        await pg.evaluate("document.querySelector('[data-ball=wood]').click()"); await pg.wait_for_timeout(100); seen["ゲーム中(出ない)"] = not await rv()
        await pg.evaluate("__meiro.togglePause(true)"); seen["ひとやすみ(出ない)"] = not await rv()
        await pg.evaluate("document.getElementById('btnPauseSettings').click()"); seen["設定"] = await rv()
        await pg.set_viewport_size({"width": 390, "height": 844}); await pg.wait_for_timeout(100); seen["縦の 設定(出ない)"] = not await rv()
        await pg.evaluate("document.getElementById('btnSettingsClose').click(); document.getElementById('btnPauseSelect').click()"); seen["縦の 面えらび(出ない)"] = not await rv()
        await pg.set_viewport_size({"width": 844, "height": 390}); await pg.wait_for_timeout(100); seen["横に もどす → 面えらび"] = await rv()
        ok("V5 横向きで ホーム・面えらび・玉えらび・設定 →「スマホを たてに もどしてね」（遊ぶ画面・ひとやすみ・縦では 出ない）", all(seen.values()) and not errs, (seen, errs[:2]))
        allerrs += errs
        await ctx.close()

        # V6 遊んでいる途中に 画面が 回る → ひとやすみ → 基準を とり直してから 再開
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        await ctx.add_init_script(NO_TUT + ";" + BALLS_SEEN + ";" + SENSOR)
        pg = await ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(URL)
        await pg.evaluate("__pose(20,0); __meiro.settings.ctl='tilt'; __meiro.startStage(0,'wood')")
        await pg.wait_for_function("__meiro.G.phase==='play'", timeout=4000)
        await pg.evaluate("__pose(28,0)"); await pg.wait_for_timeout(500)   # 傾けて ころがす
        st0 = await pg.evaluate(STATE)
        await pg.evaluate("__pose(55,30)")                                     # 傾けすぎて 自動回転
        await pg.set_viewport_size({"width": 844, "height": 390}); await pg.wait_for_timeout(300)
        st1 = await pg.evaluate(STATE)
        await pg.wait_for_timeout(400); st1b = await pg.evaluate(STATE)
        await pg.evaluate("__pose(5,40)")                                      # 横で 持ちなおす（前の 基準とは 大きく ちがう）
        await pg.click("#btnResume"); await pg.wait_for_timeout(150)
        st2 = await pg.evaluate(STATE)
        await pg.wait_for_timeout(700); st3 = await pg.evaluate(STATE)
        await pg.wait_for_function("__meiro.G.phase==='play'", timeout=3000)
        await pg.wait_for_timeout(600); st4 = await pg.evaluate(STATE)
        await pg.screenshot(path=os.path.join(SHOTS, "v1-land-rotated.png"))
        good = (st0["sp"] > 0.1 and st1["paused"] and st1["ov"] and st1b["t"] == st1["t"] and st1b["x"] == st1["x"]
                and st2["phase"] == "ready" and "そのまま" in st2["toast"] and st2["sp"] == 0
                and st3["phase"] == "ready" and abs(st3["x"] - st2["x"]) + abs(st3["y"] - st2["y"]) < 1e-6
                and st4["phase"] == "play" and st4["sp"] < 0.05 and abs(st4["x"] - st2["x"]) + abs(st4["y"] - st2["y"]) < 0.02)
        ok("V6 ゲーム中に 画面が 回る → ひとやすみ（止まる）→ つづける →「そのまま持っていてね」で 基準を とり直す（その間 玉は 動かない）→ 新しい持ち方で 玉は 止まったまま", good and not errs, (st0, st1, st2, st3, st4, errs[:2]))
        # 落ちている 途中に 回った → もどるときに 基準を とる
        await pg.evaluate("(()=>{const G=__meiro.G; G.phase='fall'; G.fallAt={x:G.x,y:G.y}; G.anim=0;})()")
        await pg.evaluate("__pose(40,0)")
        await pg.set_viewport_size({"width": 390, "height": 844}); await pg.wait_for_timeout(200)
        p1 = await pg.evaluate(STATE)
        await pg.evaluate("__pose(25,-5)"); await pg.click("#btnResume"); await pg.wait_for_timeout(1100)
        p2 = await pg.evaluate(STATE)
        await pg.wait_for_function("__meiro.G.phase==='play'", timeout=3000); await pg.wait_for_timeout(500)
        p3 = await pg.evaluate(STATE)
        ok("V6b 落ちている途中に 回る → ひとやすみ → もどるときに 基準を とり直す（玉は スタートで 止まったまま）", p1["paused"] and p2["phase"] == "ready" and p3["sp"] < 0.05 and not errs, (p1, p2, p3, errs[:2]))
        allerrs += errs
        await ctx.close()

        ok("ページのエラー 0", not allerrs, allerrs[:5])
        await br.close()
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


asyncio.run(main())
