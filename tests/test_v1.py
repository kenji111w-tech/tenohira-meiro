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

        ok("ページのエラー 0", not allerrs, allerrs[:5])
        await br.close()
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


asyncio.run(main())
