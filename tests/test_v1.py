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
  V7 ひとこと：「素の面」「いちばん速い 玉」が ない・タイトルは ver 1.2（12/23 面の見直し その2）
  （12/11 午後 横向きで 画面いっぱい）V3 は 横向きで 盤を 90° 回して 横長に（全部の面。回さないときより 大きい・ひとことが 盤に かさならない）
  V8 横向き（画面 0・90・270°）で 入力の 向き：傾き・なぞる・矢印キー・ジャンプで 玉が 画面の上で その向きへ 動く。水平器も 画面の 向き
  V9 横向き（90・270°）×全100面：かいても エラーなし・文字は 画面の上で まっすぐ・盤の 上（ゴール側）が 本体の 上の 側（90°＝左・270°＝右）
  V10 横向きのまま 反対の 横向きへ（90°↔270°）回る → 盤が 回り、ひとやすみ → 基準の とり直し
  （12/11 夕 オーナー「回ったときに ひとやすみを 出さない」）V6・V10 は ひとやすみを 出さず、その場で 玉を 止め・タイムを 止め
      「そのまま 持っていてね」で 約1秒 基準を とり直して 自動で 再開。V6b 落ちている途中は もどるときに。V6c 止めている間に 回ったら つづけるときに。V6d なぞる操作は 玉を 止めるだけ
  V11 ひとことの 方向の ことば（案B）：横向き（90°・270°）では 盤の 向きに 合わせて 入れかえ（全部の面の 一覧と 合う・方向で ない 語は そのまま）。縦は そのまま。回ると 入れなおす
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
  const lay = __meiro.lay(), wr = r('stageWrap'), fw = lay.ts * 0.6;
  // 画面の上での 盤（わくを のぞく）。横向きでは 盤を 90° 回して かく（lay.board は 画面の 座標）
  const board = { l: wr.left + lay.board.l, t: wr.top + lay.board.t, r: wr.left + lay.board.l + lay.board.w, b: wr.top + lay.board.t + lay.board.h };
  const chk = (n, b) => { if (b.left < -0.5 || b.top < -0.5 || b.right > W + 0.5 || b.bottom > H + 0.5) out.push([n, Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)]); };
  ['btnRetry', 'btnPause', 'hudTime', 'hudScore', 'playHint', 'stageWrap'].forEach((id) => chk(id, r(id)));
  const frame = { left: board.l - fw, top: board.t - fw, right: board.r + fw, bottom: board.b + fw };
  chk('board', frame);
  // わくが 入れ物（stageWrap）から はみ出さない
  if (frame.left < wr.left - 0.5 || frame.top < wr.top - 0.5 || frame.right > wr.right + 0.5 || frame.bottom > wr.bottom + 0.5) out.push(['盤が 入れ物の外', frame, [wr.left, wr.top, wr.right, wr.bottom]]);
  // ひとことが 盤に かさならない
  const hn = document.getElementById('playHint'), hr = hn.getBoundingClientRect();
  const hintOn = getComputedStyle(hn).display !== 'none' && hr.width > 0;
  if (hintOn && hr.left < frame.right - 0.5 && hr.right > frame.left + 0.5 && hr.top < frame.bottom - 0.5 && hr.bottom > frame.top + 0.5) out.push(['ひとことが 盤に かさなる', [hr.left, hr.top, hr.right, hr.bottom]]);
  if (hintOn && hn.scrollHeight > hn.clientHeight + 1) out.push(['ひとことが 切れる', hn.scrollHeight, hn.clientHeight]);
  const hud = document.querySelector('.hud').getBoundingClientRect();
  const fill = Math.max((frame.right - frame.left) / wr.width, (frame.bottom - frame.top) / wr.height);
  // ひとことが ないときの いちばん大きい マス（盤を 回した向きで）
  const nx = lay.rot ? lay.rows : lay.cols, ny = lay.rot ? lay.cols : lay.rows;
  const tsMax = Math.floor(Math.min(wr.width / (nx + 1.3), wr.height / (ny + 1.3)));
  const tsOld = Math.floor(Math.min(wr.width / (lay.cols + 1.3), wr.height / (lay.rows + 1.3)));   // 回さないときの マス
  return { land: document.documentElement.classList.contains('land'), rot: lay.rot, out, ts: lay.ts, tsMax, tsOld, fill: +fill.toFixed(3), wrapH: Math.round(wr.height),
    wide: lay.board.w > lay.board.h, hint: hintOn ? hn.dataset.at || 'top' : 'none',
    hudLeft: hud.right <= frame.left + 0.5 && hud.height > hud.width, hudTop: hud.bottom <= board.t, hud: [hud.left, hud.right], board: [board.l, board.r],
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


# ひとことの 入れかえ（案B）：面の番号（玉を ためす 場所は 'p:iron' など）→ （縦, 90°, 270°）。方向の ことばが ある 面だけ（入れかわらない 面も 入れて 確かめる）
HINT_ALL = r"""
() => { const f = __meiro.hintDir, out = [];
  MEIRO_STAGES.forEach((s) => { const t = s.name + '　' + s.hint; out.push({ no: String(s.no), r0: f(t, 0), r90: f(t, 1), r270: f(t, -1) }); });
  MEIRO_BALLS.forEach((b) => { if (b.practice) { const t = b.practice.name + '　' + b.practice.hint; out.push({ no: 'p:' + b.id, r0: f(t, 0), r90: f(t, 1), r270: f(t, -1) }); } });
  return out; }
"""
HINT_EXP = {
    "5": ("ほそい橋　橋の上は まっすぐ。ゆっくりでいいよ", "ほそい橋　橋の上は まっすぐ。ゆっくりでいいよ", "ほそい橋　橋の上は まっすぐ。ゆっくりでいいよ"),
    "6": ("はやめに 止まる　長い廊下は はやくなる。穴の手前で 早めに 反対へ かたむけよう", "はやめに 止まる　長い廊下は はやくなる。穴の手前で 早めに 反対へ かたむけよう", "はやめに 止まる　長い廊下は はやくなる。穴の手前で 早めに 反対へ かたむけよう"),
    "8": ("まわり道　ゴールの穴は 上から。穴の間を そっと", "まわり道　ゴールの穴は 左から。穴の間を そっと", "まわり道　ゴールの穴は 右から。穴の間を そっと"),
    "16": ("とおくのスイッチ　スイッチは 右上の奥。行き止まりの前で 反対に かたむけよう", "とおくのスイッチ　スイッチは 左上の奥。行き止まりの前で 反対に かたむけよう", "とおくのスイッチ　スイッチは 右下の奥。行き止まりの前で 反対に かたむけよう"),
    "17": ("まわりこむ　スイッチを押したら 矢印の道で 上へ", "まわりこむ　スイッチを押したら 矢印の道で 左へ", "まわりこむ　スイッチを押したら 矢印の道で 右へ"),
    "21": ("くだりの矢印　矢印の上で 上へ かたむけて ゆっくり。おりたら 穴の手前で 止まろう", "くだりの矢印　矢印の上で 左へ かたむけて ゆっくり。おりたら 穴の手前で 止まろう", "くだりの矢印　矢印の上で 右へ かたむけて ゆっくり。おりたら 穴の手前で 止まろう"),
    "25": ("矢印の迷路　どの矢印に乗る？ 矢印の上では 反対に かたむけて ゆっくり。おされても 横へぬけられる", "矢印の迷路　どの矢印に乗る？ 矢印の上では 反対に かたむけて ゆっくり。おされても 横へぬけられる", "矢印の迷路　どの矢印に乗る？ 矢印の上では 反対に かたむけて ゆっくり。おされても 横へぬけられる"),
    "26": ("スイッチは 下　矢印で 下のスイッチへ。もどりは 右の道", "スイッチは 右　矢印で 右のスイッチへ。もどりは 上の道", "スイッチは 左　矢印で 左のスイッチへ。もどりは 下の道"),
    "27": ("橋の上の ジャンプ　ほそい橋の まん中で ジャンプ", "橋の上の ジャンプ　ほそい橋の まん中で ジャンプ", "橋の上の ジャンプ　ほそい橋の まん中で ジャンプ"),
    "28": ("とおまわりの扉　下のスイッチ → 矢印 → 扉 → ゴール", "とおまわりの扉　右のスイッチ → 矢印 → 扉 → ゴール", "とおまわりの扉　左のスイッチ → 矢印 → 扉 → ゴール"),
    "37": ("鉄の道・木の道　左は 矢印（木の玉は 押される）、右は 磁石（鉄球は 引かれる）。玉で 道を えらぼう", "鉄の道・木の道　下は 矢印（木の玉は 押される）、上は 磁石（鉄球は 引かれる）。玉で 道を えらぼう", "鉄の道・木の道　上は 矢印（木の玉は 押される）、下は 磁石（鉄球は 引かれる）。玉で 道を えらぼう"),
    "43": ("矢印の 柱　矢印の 柱は 左の穴へ 押す（鉄球むき）。ほかの玉は 穴の あいだの 細道を ジグザグに", "矢印の 柱　矢印の 柱は 下の穴へ 押す（鉄球むき）。ほかの玉は 穴の あいだの 細道を ジグザグに", "矢印の 柱　矢印の 柱は 上の穴へ 押す（鉄球むき）。ほかの玉は 穴の あいだの 細道を ジグザグに"),
    "46": ("乗りつぎ　動く床を 2つ 乗りつごう。上の 矢印は 穴へ 押す", "乗りつぎ　動く床を 2つ 乗りつごう。左の 矢印は 穴へ 押す", "乗りつぎ　動く床を 2つ 乗りつごう。右の 矢印は 穴へ 押す"),
    "48": ("磁石と ピストン　左は ピストン（タイミングが だいじ）、右は 磁石と 羽根と 穴（鉄球は 引かれる）", "磁石と ピストン　下は ピストン（タイミングが だいじ）、上は 磁石と 羽根と 穴（鉄球は 引かれる）", "磁石と ピストン　上は ピストン（タイミングが だいじ）、下は 磁石と 羽根と 穴（鉄球は 引かれる）"),
    "54": ("すべる床の 穴　矢印に 押されて すべる床へ。上で 止まって 左へ", "すべる床の 穴　矢印に 押されて すべる床へ。左で 止まって 下へ", "すべる床の 穴　矢印に 押されて すべる床へ。右で 止まって 上へ"),
    "56": ("氷と 磁石　工場の 磁石が 氷の上に。鉄球は 引かれるよ", "氷と 磁石　工場の 磁石が 氷の上に。鉄球は 引かれるよ", "氷と 磁石　工場の 磁石が 氷の上に。鉄球は 引かれるよ"),
    "59": ("矢印の 橋　左は 矢印の橋（押されにくい 玉で）、右は すべる床の ジグザグ。玉で 道を えらぼう", "矢印の 橋　下は 矢印の橋（押されにくい 玉で）、上は すべる床の ジグザグ。玉で 道を えらぼう", "矢印の 橋　上は 矢印の橋（押されにくい 玉で）、下は すべる床の ジグザグ。玉で 道を えらぼう"),
    "67": ("バネで 氷の上へ　バネで とんで すべる床に 着地。すぐ 止まれる 玉は？", "バネで 氷の上へ　バネで とんで すべる床に 着地。すぐ 止まれる 玉は？", "バネで 氷の上へ　バネで とんで すべる床に 着地。すぐ 止まれる 玉は？"),
    "72": ("ワープの先は 橋　ワープは 2つ。左は 矢印の橋（鉄球むき）、右は 穴の道。100点は 橋の 手前", "ワープの先は 橋　ワープは 2つ。下は 矢印の橋（鉄球むき）、上は 穴の道。100点は 橋の 手前", "ワープの先は 橋　ワープは 2つ。上は 矢印の橋（鉄球むき）、下は 穴の道。100点は 橋の 手前"),
    "75": ("流れ星　まっすぐ 走って 穴4つを 大ジャンプ（氷の玉）。ほかの玉は 右はしの 開閉床の橋で", "流れ星　まっすぐ 走って 穴4つを 大ジャンプ（氷の玉）。ほかの玉は 上はしの 開閉床の橋で", "流れ星　まっすぐ 走って 穴4つを 大ジャンプ（氷の玉）。ほかの玉は 下はしの 開閉床の橋で"),
    "81": ("重力が 変わる床　むらさきの 床の上では かたむきが 反対に なる（穴は ないよ）", "重力が 変わる床　むらさきの 床の上では かたむきが 反対に なる（穴は ないよ）", "重力が 変わる床　むらさきの 床の上では かたむきが 反対に なる（穴は ないよ）"),
    "93": ("鉄の 回廊　下へ 押す 矢印の 帯を よこぎって、ぐるっと 回りこむ。ピストンの 前に 10点", "鉄の 回廊　右へ 押す 矢印の 帯を よこぎって、ぐるっと 回りこむ。ピストンの 前に 10点", "鉄の 回廊　左へ 押す 矢印の 帯を よこぎって、ぐるっと 回りこむ。ピストンの 前に 10点"),
    "97": ("暗やみの 地下　暗やみの めいろ。はじめの 2秒で 道を おぼえよう。行き止まりに 点数", "暗やみの 地下　暗やみの めいろ。はじめの 2秒で 道を おぼえよう。行き止まりに 点数", "暗やみの 地下　暗やみの めいろ。はじめの 2秒で 道を おぼえよう。行き止まりに 点数"),
    "100": ("王の間　左は 風の道（重い玉）、右は 氷と 磁石の道（軽い玉）。スイッチ → 扉 → ゴール。さいごの 面！", "王の間　下は 風の道（重い玉）、上は 氷と 磁石の道（軽い玉）。スイッチ → 扉 → ゴール。さいごの 面！", "王の間　上は 風の道（重い玉）、下は 氷と 磁石の道（軽い玉）。スイッチ → 扉 → ゴール。さいごの 面！"),
    "p:iron": ("ためしてみよう：鉄球　矢印の床を よこぎって 上へ。鉄球なら 押されにくい", "ためしてみよう：鉄球　矢印の床を よこぎって 左へ。鉄球なら 押されにくい", "ためしてみよう：鉄球　矢印の床を よこぎって 右へ。鉄球なら 押されにくい"),
    "p:rubber": ("ためしてみよう：ゴムの玉　右の壁に ぶつけて はね返り、左上の ゴールへ", "ためしてみよう：ゴムの玉　上の壁に ぶつけて はね返り、左下の ゴールへ", "ためしてみよう：ゴムの玉　下の壁に ぶつけて はね返り、右上の ゴールへ"),
}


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
        ok("V7 ひとことに「素の面」「いちばん速い 玉」がない・タイトルは ver 1.2", not hints and ver.strip() == "ver 1.2", (hints, ver))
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
                for no in (range(1, 101) if land else (1, 20, 46, 100)):   # 横向きは 全部の面
                    await pg.evaluate(f"__meiro.startStage({no - 1}, 'wood')"); await pg.wait_for_timeout(50 if no in (1, 20, 46, 100) else 0)
                    m = await pg.evaluate(MEASURE)
                    key = f"案{look} {w}×{h} {no}面"
                    tgt = bad3 if land else bad4
                    if m["land"] != land: tgt.append((key, "land", m["land"]))
                    if m["out"]: tgt.append((key, "はみ出し", m["out"]))
                    if land and not m["hudLeft"]: tgt.append((key, "帯が 左に ない", m["hud"], m["board"]))
                    if not land and not m["hudTop"]: tgt.append((key, "帯が 上に ない"))
                    if m["fill"] < 0.9 and m["ts"] < 0.85 * m["tsMax"]: tgt.append((key, "盤が 小さい", m["fill"], m["ts"], m["tsMax"]))
                    if land and (m["rot"] == 0 or not m["wide"] or (m["ts"] < 1.25 * m["tsOld"] and m["ts"] < m["tsMax"])): tgt.append((key, "横向きで 盤が 回って 大きく なって いない", m["rot"], m["ts"], m["tsOld"]))
                    if not land and m["rot"] != 0: tgt.append((key, "縦向きで 盤が 回った"))
                    if land and m["hint"] == "none": tgt.append((key, "ひとことが 出ない"))
                    if land and m["wrapH"] < 0.85 * h: tgt.append((key, "盤の 高さが 足りない", m["wrapH"]))
                    if m["rotate"]: tgt.append((key, "遊ぶ画面で 案内が 出た"))
                    info[key] = (m["ts"], m["tsOld"], m["hint"]) if land else m["ts"]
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
        print("   マスの大きさ（案1。横は〔回した, 回さない, ひとことの 場所〕）:", {k: v for k, v in info.items() if k.startswith("案1") and k.split()[-1] in ("1面", "20面", "46面", "100面")}, flush=True)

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
        await pg.evaluate("__pose(5,40)")                                      # 傾けすぎて 自動回転 → 横で 持ちなおす（前の 基準とは 大きく ちがう）
        await pg.set_viewport_size({"width": 844, "height": 390}); await pg.wait_for_timeout(150)
        st1 = await pg.evaluate(STATE)
        await pg.wait_for_timeout(500); st2 = await pg.evaluate(STATE)
        await pg.wait_for_function("__meiro.G.phase==='play'", timeout=3000)
        await pg.wait_for_timeout(600); st4 = await pg.evaluate(STATE)
        await pg.screenshot(path=os.path.join(SHOTS, "v1-land-rotated.png"))
        good = (st0["sp"] > 0.1 and not st1["paused"] and not st1["ov"] and st1["phase"] == "ready" and st1["sp"] == 0 and "そのまま" in st1["toast"]
                and st2["phase"] == "ready" and st2["t"] == st1["t"] and abs(st2["x"] - st1["x"]) + abs(st2["y"] - st1["y"]) < 1e-6
                and st4["phase"] == "play" and not st4["paused"] and st4["t"] > st1["t"] and st4["sp"] < 0.05 and abs(st4["x"] - st1["x"]) + abs(st4["y"] - st1["y"]) < 0.02)
        ok("V6 ゲーム中に 画面が 回る → ひとやすみは 出ない・その場で 玉が 止まり（速さ 0）タイムも 止まる →「そのまま持っていてね」で 基準を とり直す → 自動で 再開（新しい持ち方で 玉は 止まったまま）", good and not errs, (st0, st1, st2, st4, errs[:2]))
        # 落ちている 途中に 回った → もどるときに 基準を とる（ひとやすみは 出ない）
        await pg.evaluate("(()=>{const G=__meiro.G; G.phase='fall'; G.fallAt={x:G.x,y:G.y}; G.anim=0;})()")
        await pg.evaluate("__pose(25,-5)")
        await pg.set_viewport_size({"width": 390, "height": 844}); await pg.wait_for_timeout(200)
        p1 = await pg.evaluate(STATE)
        await pg.wait_for_function("__meiro.G.phase==='ready'", timeout=2000); p2 = await pg.evaluate(STATE)
        await pg.wait_for_function("__meiro.G.phase==='play'", timeout=3000); await pg.wait_for_timeout(500)
        p3 = await pg.evaluate(STATE)
        ok("V6b 落ちている途中に 回る → ひとやすみは 出ず 落ちる → もどるときに 基準を とり直す（玉は スタートで 止まったまま）", p1["phase"] == "fall" and not p1["paused"] and not p1["ov"] and "そのまま" in p2["toast"] and p3["sp"] < 0.05 and not errs, (p1, p2, p3, errs[:2]))
        # 止めている（ひとやすみ）ときに 回った → つづけるときに 基準を とる
        await pg.click("#btnPause"); await pg.wait_for_timeout(100)
        await pg.evaluate("__pose(10,20)")
        await pg.set_viewport_size({"width": 844, "height": 390}); await pg.wait_for_timeout(200)
        c1 = await pg.evaluate(STATE)
        await pg.click("#btnResume"); await pg.wait_for_timeout(150); c2 = await pg.evaluate(STATE)
        await pg.wait_for_function("__meiro.G.phase==='play'", timeout=3000); await pg.wait_for_timeout(500)
        c3 = await pg.evaluate(STATE)
        ok("V6c 止めている間に 回る → ひとやすみの まま → つづけると 基準を とり直してから 再開", c1["paused"] and c1["ov"] and c2["phase"] == "ready" and "そのまま" in c2["toast"] and c3["sp"] < 0.05 and not errs, (c1, c2, c3, errs[:2]))
        # なぞる操作：とり直す ものは ない → 玉を 止めるだけ（ひとやすみは 出ない）
        await pg.evaluate("__meiro.settings.ctl='drag'; (()=>{const G=__meiro.G; G.vx=1.5; G.vy=0;})()")
        await pg.set_viewport_size({"width": 390, "height": 844}); await pg.wait_for_timeout(200)
        d1 = await pg.evaluate(STATE)
        ok("V6d なぞる操作で 回る → ひとやすみは 出ない・玉は 止まる・そのまま 遊べる", d1["phase"] == "play" and not d1["paused"] and not d1["ov"] and d1["sp"] < 0.05 and not errs, (d1, errs[:2]))
        allerrs += errs
        await ctx.close()

        # V8 横向きで 入力の 向き（画面の上で 右・左・下・上へ）
        OPEN = "(()=>{const M=__meiro; MEIRO_STAGES.push({no:99,name:'ひろば',hint:'',target:9,map:['G......','.......','.......','.......','.......','...S...','.......','.......','.......','.......','.......']}); M.startStage(MEIRO_STAGES.length-1,'wood'); MEIRO_STAGES.pop();})()"
        RESET = "(()=>{const G=__meiro.G; G.x=3.5; G.y=5.5; G.vx=G.vy=0; G.air=0; G.z=0; G.phase='play'; G.paused=false;})()"
        # 玉の 動き（盤の 座標）を 画面の 向きに して 向きの ずれを はかる
        MOVED = "((p)=>{const G=__meiro.G,m=__meiro.lay().m,dx=G.x-p[0],dy=G.y-p[1],X=m[0]*dx+m[2]*dy,Y=m[1]*dx+m[3]*dy,l=Math.hypot(X,Y);return l<0.05?[0,0,0]:[X/l,Y/l,+l.toFixed(2)];})"
        DIRS = {"右": (1, 0), "左": (-1, 0), "下（手前）": (0, 1), "上（奥）": (0, -1)}
        import math
        bad8, info8 = [], {}
        for ang in (90, 270, 0):
            ctx = await br.new_context(viewport={"width": 844, "height": 390}, has_touch=True, is_mobile=True)
            await ctx.add_init_script(NO_TUT + ";" + BALLS_SEEN + ";" + SENSOR + f";Object.defineProperty(screen.orientation,'angle',{{get:()=>{ang},configurable:true}})")
            pg = await ctx.new_page(); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(URL)
            await pg.evaluate("__pose(30,0); __meiro.settings.ctl='tilt'"); await pg.evaluate(OPEN)
            await pg.wait_for_function("__meiro.G.phase==='play'", timeout=4000)
            rot = await pg.evaluate("__meiro.lay().rot")
            if rot != (-1 if ang == 270 else 1): bad8.append((ang, "盤の 回し方", rot))
            c, sn = round(math.cos(math.radians(ang))), round(math.sin(math.radians(ang)))
            for name, (sx, sy) in DIRS.items():
                # 傾き：画面の 上で (sx, sy) の 側を 12° 下げる → 本体の 軸（gamma・beta）に もどして にせの センサーへ
                gx, db = (sx * c - sy * sn) * 12, (sx * sn + sy * c) * 12
                await pg.evaluate(RESET); p0 = await pg.evaluate("[__meiro.G.x,__meiro.G.y]")
                await pg.evaluate(f"__pose({30 + db},{gx})"); await pg.wait_for_timeout(400)
                mv = await pg.evaluate(MOVED + f"({p0})")
                lv = await pg.evaluate("(()=>{const o=__meiro.orient.offset();return [o.x,o.y];})()")   # 水平器と 同じ 値（画面の 向き）
                await pg.evaluate("__pose(30,0)"); await pg.wait_for_timeout(80)
                info8[f"{ang}° 傾き {name}"] = mv
                if mv[0] * sx + mv[1] * sy < 0.95: bad8.append((ang, "傾き", name, mv))
                if lv[0] * sx + lv[1] * sy < 11: bad8.append((ang, "水平器", name, lv))
            await pg.evaluate("__meiro.settings.ctl='drag'")
            box = await pg.evaluate("(()=>{const r=document.getElementById('stageWrap').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2];})()")
            for name, (sx, sy) in DIRS.items():
                # なぞる
                await pg.evaluate(RESET); p0 = await pg.evaluate("[__meiro.G.x,__meiro.G.y]")
                await pg.mouse.move(box[0], box[1]); await pg.mouse.down()
                await pg.mouse.move(box[0] + sx * 60, box[1] + sy * 60, steps=4); await pg.wait_for_timeout(350)
                mv = await pg.evaluate(MOVED + f"({p0})"); await pg.mouse.up()
                if mv[0] * sx + mv[1] * sy < 0.95: bad8.append((ang, "なぞる", name, mv))
                # 矢印キー
                key = {"右": "ArrowRight", "左": "ArrowLeft", "下（手前）": "ArrowDown", "上（奥）": "ArrowUp"}[name]
                await pg.evaluate(RESET); p0 = await pg.evaluate("[__meiro.G.x,__meiro.G.y]")
                await pg.keyboard.down(key); await pg.wait_for_timeout(450); mv = await pg.evaluate(MOVED + f"({p0})"); await pg.keyboard.up(key)
                if mv[0] * sx + mv[1] * sy < 0.95: bad8.append((ang, "キー", name, mv))
                # ジャンプ（止まっているときは かたむけた 向きへ とぶ）
                await pg.evaluate(RESET); await pg.keyboard.down(key); await pg.wait_for_timeout(60)
                p0 = await pg.evaluate("[__meiro.G.x,__meiro.G.y]"); await pg.keyboard.press(" ")
                air = await pg.evaluate("__meiro.G.air>0"); await pg.wait_for_timeout(300)
                mv = await pg.evaluate(MOVED + f"({p0})"); await pg.keyboard.up(key)
                if not air or mv[0] * sx + mv[1] * sy < 0.95: bad8.append((ang, "ジャンプ", name, air, mv))
            if errs: bad8.append((ang, errs[:2]))
            allerrs += errs
            await ctx.close()
        ok("V8 横向き（画面 90・270・0°）：傾き・なぞる・矢印キー・ジャンプで 玉は 画面の上の その向きへ・水平器も 画面の 向き", not bad8, bad8[:6])
        print("   傾きで 動いた 向き（画面）:", {k: v for k, v in info8.items() if k.startswith("90")}, flush=True)

        # V9 横向き×全100面：かいても エラーなし・文字は まっすぐ・盤の 上（ゴール側）は 本体の 上の 側
        SPY = r"""(()=>{window.__txt={n:0,bad:[]};const f=CanvasRenderingContext2D.prototype.fillText;
          CanvasRenderingContext2D.prototype.fillText=function(t,x,y,...a){const m=this.getTransform();window.__txt.n++;
            if(Math.abs(m.b)>1e-6||Math.abs(m.c)>1e-6||m.a<=0||m.d<=0) window.__txt.bad.push(String(t));return f.call(this,t,x,y,...a);};})()"""
        bad9, n9 = [], 0
        for ang in (90, 270):
            for look in ("1", "3"):
                ctx = await br.new_context(viewport={"width": 844, "height": 390}, has_touch=True)
                await ctx.add_init_script(NO_TUT + ";" + BALLS_SEEN + ";" + CLEARED + f";Object.defineProperty(screen.orientation,'angle',{{get:()=>{ang},configurable:true}});" + SPY)
                pg = await ctx.new_page(); errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
                await pg.goto(URL + "?look=" + look); await pg.evaluate("__meiro.settings.ctl='drag'")
                for no in range(1, 101):
                    r = await pg.evaluate(f"""(async()=>{{const M=__meiro,G=M.G; M.startStage({no - 1},'wood'); G.tutPending=null; G.phase='play'; G.paused=false;
                      G.time=10; G.bubbleT=1; window.__txt.bad=[];
                      for(let k=0;k<3;k++) await new Promise((res)=>requestAnimationFrame(res));
                      const l=M.lay(), m=l.m, sx=(x,y)=>m[0]*x+m[2]*y+m[4];
                      // 盤の 上の はし と 下の はし（盤の 座標）→ 画面の 横の 位置
                      const top=sx(l.ox+l.cols*l.ts/2,l.oy), bot=sx(l.ox+l.cols*l.ts/2,l.oy+l.rows*l.ts);
                      const gx=sx(l.ox+G.goal.x*l.ts,l.oy+G.goal.y*l.ts), stx=sx(l.ox+G.start.x*l.ts,l.oy+G.start.y*l.ts);
                      return {{rot:l.rot, topLeft: top<bot, goalLeft: gx<stx, txt:[...new Set(window.__txt.bad)], drawn: window.__txt.n}};}})()""")
                    n9 += 1
                    want_left = ang == 90
                    if r["rot"] != (1 if ang == 90 else -1) or r["topLeft"] != want_left: bad9.append((ang, look, no, "向き", r))
                    if r["txt"]: bad9.append((ang, look, no, "文字が 回っている", r["txt"]))
                if errs: bad9.append((ang, look, errs[:2]))
                allerrs += errs
                await ctx.close()
        ok(f"V9 横向き（90・270°）×全100面×案1・3（{n9}回）：エラーなし・文字は 画面の上で まっすぐ・盤の 上（ゴール側）は 90°＝左／270°＝右", not bad9, bad9[:5])

        # V10 横向きのまま 反対の 横向きへ（90°→270°）
        ctx = await br.new_context(viewport={"width": 844, "height": 390}, has_touch=True, is_mobile=True)
        await ctx.add_init_script(NO_TUT + ";" + BALLS_SEEN + ";" + SENSOR + ";window.__ang=90;Object.defineProperty(screen.orientation,'angle',{get:()=>window.__ang,configurable:true})")
        pg = await ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(URL)
        await pg.evaluate("__pose(20,0); __meiro.settings.ctl='tilt'; __meiro.startStage(0,'wood')")
        await pg.wait_for_function("__meiro.G.phase==='play'", timeout=4000)
        r0 = await pg.evaluate("__meiro.lay().rot")
        h0 = await pg.evaluate("document.getElementById('playHint').textContent")
        await pg.evaluate("window.__ang=270; window.dispatchEvent(new Event('orientationchange'))"); await pg.wait_for_timeout(400)
        s1 = await pg.evaluate(STATE); r1 = await pg.evaluate("__meiro.lay().rot")
        await pg.wait_for_function("__meiro.G.phase==='play'", timeout=3000); s2 = await pg.evaluate(STATE)
        await pg.evaluate("window.__ang=90; window.dispatchEvent(new Event('orientationchange'))"); await pg.wait_for_timeout(400)
        s3 = await pg.evaluate(STATE); r3 = await pg.evaluate("__meiro.lay().rot")
        ok("V10 横向きのまま 反対へ（90°→270°→90°）回る → 盤も 回る・ひとやすみは 出ず その場で 基準を とり直して 自動で 再開", r0 == 1 and r1 == -1 and r3 == 1
           and not s1["paused"] and not s1["ov"] and s1["phase"] == "ready" and "そのまま" in s1["toast"] and s1["sp"] == 0
           and s2["phase"] == "play" and not s2["ov"] and not s3["ov"] and s3["phase"] == "ready" and not errs, (r0, r1, r3, s1, s2, s3, errs[:2]))
        # V11 ひとことの 方向の ことば：90°（ゴール側が 左）・270°（右）で 入れかえる。縦は そのまま
        hl = await pg.evaluate(HINT_ALL)
        bad11 = []
        for no, (t0, e90, e270) in HINT_EXP.items():
            got = next((x for x in hl if x["no"] == no), None)
            if not got or got["r0"] != t0 or got["r90"] != e90 or got["r270"] != e270: bad11.append((no, got))
        changed = sorted(x["no"] for x in hl if x["r90"] != x["r0"] or x["r270"] != x["r0"])
        if changed != sorted(k for k, v in HINT_EXP.items() if v[1] != v[0]): bad11.append(("入れかわる面が 一覧と ちがう", changed))
        word = await pg.evaluate("(()=>{const f=__meiro.hintDir;return [f('坂を 上る。上の段は 左右に ゆれる。風下の 右上へ。以上',1), f('上下に 動く 右の 壁',-1), f('上の 矢印',0)];})()")
        if word != ["坂を 上る。上の段は 上下に ゆれる。風下の 左上へ。以上", "左右に 動く 下の 壁", "上の 矢印"]: bad11.append(("ことば", word))
        # 画面で：46面 90° →「左の 矢印」・270° →「右の 矢印」・縦 →「上の 矢印」
        dom = []
        await pg.evaluate("__meiro.startStage(45,'wood')"); await pg.wait_for_timeout(150)
        dom.append(await pg.evaluate("document.getElementById('playHint').textContent"))
        await pg.evaluate("window.__ang=270; window.dispatchEvent(new Event('orientationchange'))"); await pg.wait_for_timeout(400)
        dom.append(await pg.evaluate("document.getElementById('playHint').textContent"))
        await pg.evaluate("window.__ang=0"); await pg.set_viewport_size({"width": 390, "height": 844}); await pg.wait_for_timeout(400)
        dom.append(await pg.evaluate("document.getElementById('playHint').textContent"))
        if not ("左の 矢印" in dom[0] and "右の 矢印" in dom[1] and "上の 矢印" in dom[2]): bad11.append(("46面", dom))
        ok(f"V11 ひとことの 方向の ことば：横向き 90°・270° で 盤の 向きに 入れかえ（方向らしい 字の ある {len(HINT_EXP) - 2}面＋玉を ためす 2つ・方向で ない 語は そのまま・縦は そのまま・回ると 入れなおす）", not bad11 and not errs, (bad11[:5], errs[:2]))
        # 写真：入れかえ後の ひとこと（46面・画面 90°）
        await pg.set_viewport_size({"width": 844, "height": 390}); await pg.evaluate("window.__ang=90; window.dispatchEvent(new Event('orientationchange'))")
        await pg.evaluate("__meiro.startStage(45,'wood')"); await pg.wait_for_function("__meiro.G.phase==='play'", timeout=3000); await pg.wait_for_timeout(700)
        await pg.screenshot(path=os.path.join(SHOTS, "v12-land-s46-844x390.png"))
        allerrs += errs
        await ctx.close()

        ok("ページのエラー 0", not allerrs, allerrs[:5])
        await br.close()
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


asyncio.run(main())
