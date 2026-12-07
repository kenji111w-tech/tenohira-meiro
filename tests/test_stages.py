"""手のひら迷路 全部の面を 自動操作でクリアできるかの確かめ（Playwright / Python）
使い方:  python3 tests/test_stages.py   （結果の表を /tmp/meiro-shots/stages.tsv にも書く）
やること:
  1. 面の地図から 道すじを さがす（点数の穴を全部とって・スイッチを押して・ゴールへ。いちばん短い順）
     - 4方向に1マスずつ。落とし穴は通れない（まっすぐの助走のあと 1つだけ ジャンプで越えてよい）
     - 一方通行の床は 矢印の先の側から入れない・上では矢印の向きにだけ進む。扉はスイッチの後だけ通れる
  2. その道すじの曲がり角を 目じるしにして、玉の位置と速さを見て傾ける（人が見て傾けるのと同じ。
     ジャンプは 穴の手前でタップ）。物理は 本物の step(1/120) をそのまま回す
  3. 面ごとに：クリアできたか・落ちた回数・★3（点数の穴 全部）・自動クリア時間・目標タイム（仮置き＝自動×1.6）
確かめること:
  A1 全部の面が クリアできる（落ちずに・点数の穴も全部）
  A2 目標タイム（stages.js）が 自動クリア時間 ×1.4〜2.0 の間（仮置き）
  A3 面の地図の きまり（形・文字・S と G が1つ・まわりが壁）
  A4 面えらびが 30面でも 320/390/430 幅で はみ出さない・最後の面まで押せる
  A5 新しい床（一方通行・スイッチ扉）の動き
  全体 ページのエラー 0
"""
import asyncio, os, sys, json, heapq, itertools
from playwright.async_api import async_playwright
from common import serve, ok, results, SHOTS, ROOT

URL = serve() + "/index.html"
ARROWS = {'>': (1, 0), '<': (-1, 0), '^': (0, -1), 'v': (0, 1)}
LEGAL = set("#.SGOabcKD><^v")


def load_stages(pg_stages):
    return pg_stages


def plan(m):
    """道すじ（マスの列）と ジャンプの印を返す"""
    R, C = len(m), len(m[0])
    at = lambda c, r: m[r][c] if 0 <= r < R and 0 <= c < C else '#'
    holes = [(c, r) for r in range(R) for c in range(C) if m[r][c] in 'abc']
    sw = [(c, r) for r in range(R) for c in range(C) if m[r][c] == 'K']
    start = next((c, r) for r in range(R) for c in range(C) if m[r][c] == 'S')
    goal = next((c, r) for r in range(R) for c in range(C) if m[r][c] == 'G')
    full = (1 << len(holes)) - 1

    def floor_ok(c, r, door):
        ch = at(c, r)
        if ch in '#O': return False
        if ch == 'D' and not door: return False
        return True

    def moves(c, r, door):
        ch = at(c, r)
        dirs = [ARROWS[ch]] if ch in ARROWS else [(1, 0), (-1, 0), (0, 1), (0, -1)]
        for dx, dy in dirs:
            nc, nr = c + dx, r + dy
            nch = at(nc, nr)
            if floor_ok(nc, nr, door):
                if nch in ARROWS and ARROWS[nch] == (-dx, -dy): pass  # 矢印の先の側から入れない
                elif nch == 'G' or True:
                    yield (nc, nr), 1, None
            # ジャンプ：今のマス（助走）→ ふみきりのマス → 穴を1つ越えて 着地
            ach, pch = at(c + dx, r + dy), at(c + 2 * dx, r + 2 * dy)
            if pch == 'O' and ach not in ARROWS and floor_ok(c + dx, r + dy, door) and (ch not in ARROWS or ARROWS[ch] == (dx, dy)):
                bc, br = c + 3 * dx, r + 3 * dy
                if floor_ok(bc, br, door) and at(bc, br) not in ARROWS and not (ach in ARROWS and ARROWS[ach] == (-dx, -dy)):
                    yield (bc, br), 4, ('jump', (c, r), (c + dx, r + dy))

    def upd(pos, mask, door):
        if pos in holes: mask |= 1 << holes.index(pos)
        if pos in sw: door = True
        return mask, door

    m0, d0 = upd(start, 0, False)
    st0 = (start, m0, d0)
    dist = {st0: 0}; prev = {}
    pq = [(0, start, m0, d0)]
    end = None
    while pq:
        d, pos, mask, door = heapq.heappop(pq)
        if dist.get((pos, mask, door), 1e9) < d: continue
        if pos == goal:
            if mask == full: end = (pos, mask, door); break
            continue
        for npos, cost, tag in moves(*pos, door):
            nm, nd = upd(npos, mask, door)
            if tag:  # 助走のマス・ふみきりのマスも通る
                nm, nd = upd(tag[1], nm, nd); nm, nd = upd(tag[2], nm, nd)
            key = (npos, nm, nd)
            if d + cost < dist.get(key, 1e9):
                dist[key] = d + cost; prev[key] = ((pos, mask, door), tag)
                heapq.heappush(pq, (d + cost, npos, nm, nd))
    if not end: return None
    path = []
    k = end
    while k in prev:
        pk, tag = prev[k]
        path.append((k[0], tag)); k = pk
    path.append((start, None)); path.reverse()
    return {"path": path, "holes": holes, "sw": sw}


def waypoints(m, pl):
    """曲がり角・点数の穴・スイッチ・ジャンプを 目じるしにする"""
    holes, sw = set(pl["holes"]), set(pl["sw"])
    seq = []  # (c, r, kind)
    for pos, tag in pl["path"]:
        if tag and tag[0] == 'jump':
            pc, pr = tag[1]; lc, lr = tag[2]
            if seq and (seq[-1][0], seq[-1][1]) == (pc, pr):
                if seq[-1][2] == 'step': seq[-1] = (pc, pr, 'run')
            else:
                seq.append((pc, pr, 'run'))
            seq.append((lc, lr, 'jump'))
            seq.append((pos[0], pos[1], 'land'))
        else:
            seq.append((pos[0], pos[1], 'hole' if pos in holes else 'sw' if pos in sw else 'step'))
    # まっすぐの途中のマスを はぶく
    out = []
    for i, w in enumerate(seq):
        if w[2] != 'step' or i == 0 or i == len(seq) - 1:
            out.append(w); continue
        a, b = seq[i - 1], seq[i + 1]
        if (w[0] - a[0], w[1] - a[1]) != (b[0] - w[0], b[1] - w[1]):
            out.append(w)
    return [{"x": c + 0.5, "y": r + 0.5, "k": 'arrow' if k == 'step' and m[r][c] in ARROWS else k} for c, r, k in out]


BOT_JS = r"""(([si, wps, maxT]) => {
  const M = __meiro, G = M.G, P = M.P;
  M.startStage(si); G.paused = false;
  let wi = 0, t = 0, falls = 0, jumps = 0;
  const cl = (v) => Math.max(-1, Math.min(1, v));
  while (t < maxT) {
    if (G.phase === 'clear' || G.phase === 'goalin') { M.step(P.DT); t += P.DT; if (G.phase === 'clear') break; continue; }
    if (G.phase === 'fall') { falls++; break; }
    let w = wps[Math.min(wi, wps.length - 1)];
    let tx = w.x, ty = w.y;
    if (w.k === 'jump') { // 穴の手前：着地点へ向かって走り、0.3 マス過ぎたら タップ
      const nx = wps[wi + 1], ux = Math.sign(Math.round(nx.x - w.x)), uy = Math.sign(Math.round(nx.y - w.y));
      tx = nx.x; ty = nx.y;
      const along = (G.x - w.x) * ux + (G.y - w.y) * uy;
      if (along > 0.3 && G.air <= 0) { M.jump(); jumps++; wi++; }
    } else {
      const d = Math.hypot(w.x - G.x, w.y - G.y);
      const R = w.k === 'hole' ? 0.2 : w.k === 'run' ? 0.3 : w.k === 'arrow' ? 0.55 : 0.32; // 矢印の上は押されるので そのマスに入ればよい
      const done = w.k === 'hole' ? G.holes.some((h) => h.taken && Math.abs(h.x - w.x) < 0.01 && Math.abs(h.y - w.y) < 0.01)
        : w.k === 'sw' ? G.doorsOpen : w.k === 'land' ? G.air <= 0 && d < 0.6 : d < R;
      if (done && wi < wps.length - 1) { wi++; continue; }
      if (w.k === 'run') { const nx = wps[wi + 1]; if (nx) { /* 助走：向きを先にそろえる */ } }
    }
    if (G.air <= 0 || true) {
      G.tiltX = cl(1.2 * (tx - G.x) - 0.9 * G.vx);
      G.tiltY = cl(1.2 * (ty - G.y) - 0.9 * G.vy);
    }
    G.brake = false;
    M.step(P.DT); t += P.DT;
  }
  const taken = G.holes.filter((h) => h.taken).length;
  return { clear: G.phase === 'clear', time: +G.time.toFixed(2), falls, jumps, taken, holes: G.holes.length,
    pos: [+G.x.toFixed(2), +G.y.toFixed(2)], wi, nw: wps.length, target: G.stage.target };
})"""


async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch()
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
        await pg.goto(URL)
        await pg.evaluate("localStorage.clear()")
        stages = await pg.evaluate("MEIRO_STAGES")
        await pg.evaluate("__meiro.settings.ctl='drag'")

        # A3 地図のきまり
        bad = []
        for i, st in enumerate(stages):
            m = st["map"]
            if st["no"] != i + 1: bad.append(f"{i+1}: no")
            if len({len(r) for r in m}) != 1: bad.append(f"{st['no']}: 幅がそろっていない")
            s = "".join(m)
            if set(s) - LEGAL: bad.append(f"{st['no']}: 知らない文字 {set(s) - LEGAL}")
            if s.count('S') != 1 or s.count('G') != 1: bad.append(f"{st['no']}: S/G")
            if ('K' in s) != ('D' in s): bad.append(f"{st['no']}: スイッチと扉は組で")
            if not (st.get("name") and st.get("hint") and st.get("target")): bad.append(f"{st['no']}: 名前・ひとこと・目標")
        ok(f"A3 面の地図のきまり（{len(stages)}面）", not bad and len(stages) >= 30, bad[:6])

        # A1 自動クリア
        rows = []
        fails = []
        for i, st in enumerate(stages):
            pl = plan(st["map"])
            if not pl:
                fails.append(f"{st['no']}: 道すじなし"); rows.append((st["no"], st["name"], None, None, st["target"])); continue
            wps = waypoints(st["map"], pl)
            r = await pg.evaluate(BOT_JS, [i, wps, 180])
            good = r["clear"] and r["falls"] == 0 and r["taken"] == r["holes"]
            if not good: fails.append(f"{st['no']}: {r}")
            rows.append((st["no"], st["name"], r["time"] if good else None, r, st["target"]))
            print(f"  {st['no']:2d} {st['name']}: {'クリア' if good else 'だめ'} {r['time']}秒 目標{st['target']} ジャンプ{r['jumps']} 穴{r['taken']}/{r['holes']}" + ("" if good else f"  {r}"), flush=True)
        ok("A1 全部の面を 自動操作でクリア（落ちずに・点数の穴 全部）", not fails, fails[:5])
        with open(os.path.join(SHOTS, "stages.tsv"), "w") as f:
            f.write("面\t名前\t自動クリア秒\t×1.6\t目標\n")
            for no, nm, t, r, tg in rows:
                f.write(f"{no}\t{nm}\t{t}\t{round(t * 1.6) if t else ''}\t{tg}\n")
        off = [(no, t, tg) for no, nm, t, r, tg in rows if t and not (1.4 <= tg / t <= 2.0)]
        ok("A2 目標タイム ＝ 自動クリア ×1.4〜2.0（仮置き）", not off, off[:6])

        # A5 一方通行・スイッチ扉（作った小さな面で）
        a5 = await pg.evaluate(r"""(()=>{const M=__meiro,G=M.G,P=M.P;const out={};
          const run=(map,tx,ty,sec)=>{MEIRO_STAGES.push({no:99,name:'t',hint:'',target:9,map});M.startStage(MEIRO_STAGES.length-1);
            for(let i=0;i<sec*120;i++){G.tiltX=tx;G.tiltY=ty;M.step(P.DT);} MEIRO_STAGES.pop(); return {x:G.x,y:G.y,open:G.doorsOpen,ph:G.phase};};
          // 矢印の向き（上）には通れる
          out.up=run(['#####','#.G.#','#...#','##^##','##.##','##S##'],0,-1,1.5);
          // 矢印の先の側（上）から 下へは 入れない
          out.down=run(['#####','#.S.#','#...#','##^##','##.##','##G##'],0,1,2.0);
          // 矢印の上では 傾けても 押しもどされる（下向きの床で 上へ傾けても 下へ進む）
          out.push=run(['#####','#.G.#','##.##','##v##','##v##','##v##','##S##'],0,-0.3,1.5);
          // 扉はスイッチまで閉まっている・スイッチで開く
          out.door=run(['#####','#.G.#','##D##','##.##','##S##'],0,-1,1.5);
          out.sw=run(['######','#.G..#','##D#.#','##.#.#','##S.K#'],0,0,0.01);
          return out})()""")
        ok("A5 一方通行：矢印の向きには通れる", a5["up"]["ph"] in ("goalin", "clear"), a5["up"])
        ok("A5 一方通行：矢印の先の側からは入れない（ふちで止まる）", a5["down"]["y"] <= 3.0 - 0.32 + 1e-6 and a5["down"]["ph"] == "play", a5["down"])
        ok("A5 一方通行：上では矢印の向きに押される", a5["push"]["y"] > 5.0 or a5["push"]["ph"] != "play", a5["push"])
        ok("A5 スイッチ扉：閉まっている扉は壁", a5["door"]["y"] >= 3.0 + 0.32 - 1e-6 and not a5["door"]["open"], a5["door"])
        sw = await pg.evaluate(r"""(()=>{const M=__meiro,G=M.G,P=M.P;MEIRO_STAGES.push({no:99,name:'t',hint:'',target:9,map:['######','#.G..#','##D#.#','##.#.#','##S.K#']});
          M.startStage(MEIRO_STAGES.length-1);const r=[];G.x=4.5;G.y=4.5;M.step(P.DT);r.push(G.doorsOpen);
          G.x=2.5;G.y=3.5;G.vx=0;G.vy=0;for(let i=0;i<180;i++){G.tiltX=0;G.tiltY=-1;M.step(P.DT);} r.push(G.phase);
          // 落ちる・やり直すと閉まる
          M.startStage(MEIRO_STAGES.length-1); r.push(G.doorsOpen); MEIRO_STAGES.pop(); return r})()""")
        ok("A5 スイッチに乗ると扉が開いて通れる・やり直すと閉まる", sw == [True, "goalin", False] or sw == [True, "clear", False], sw)

        # A4 面えらび 30面
        await pg.evaluate("(()=>{const s={stages:{}};for(let i=1;i<=MEIRO_STAGES.length;i++)s.stages[i]={best:1234,stars:1|((i%4)<<1)};localStorage.setItem('meiro.save',JSON.stringify(s))})()")
        bad = []
        for w, h in ((320, 568), (390, 844), (430, 932)):
            await pg.set_viewport_size({"width": w, "height": h})
            await pg.goto(URL)
            await pg.click("#btnStart")
            r = await pg.evaluate("""(()=>{const W=innerWidth,out=[];const L=document.getElementById('stageList');
              if(document.documentElement.scrollWidth>W) out.push('scrollW');
              if(L.scrollWidth>L.clientWidth+1) out.push('listScrollW');
              L.querySelectorAll('.stage-btn, .stage-btn *').forEach(e=>{const r=e.getBoundingClientRect();if(r.left<-0.5||r.right>W+0.5) out.push(e.className+':'+Math.round(r.left)+','+Math.round(r.right));});
              const bs=[...L.querySelectorAll('.stage-btn')];
              // 文字が切れていない（名前は … で切ってよい）
              bs.forEach(b=>{if(b.scrollWidth>b.clientWidth+1) out.push('btn'+b.dataset.stage+' scrollW');});
              const b0=bs[0].getBoundingClientRect();
              return {out,n:bs.length,h:Math.round(b0.height),w:Math.round(b0.width),cols:new Set(bs.map(b=>Math.round(b.getBoundingClientRect().left))).size}})()""")
            last = f"[data-stage='{len(stages)}']"
            await pg.locator(last).scroll_into_view_if_needed()
            vis = await pg.is_visible(last)
            en = await pg.is_enabled(last)
            await pg.screenshot(path=f"{SHOTS}/a4-select-{w}.png")
            if r["out"] or r["n"] != len(stages) or not (vis and en) or r["h"] < 44: bad.append((w, r, vis, en))
            print(f"  面えらび {w}幅: 列{r['cols']} ボタン {r['w']}×{r['h']}px", flush=True)
            await pg.click(last); await pg.wait_for_timeout(200)
            if await pg.evaluate("__meiro.G.stage.no") != len(stages): bad.append((w, "最後の面が始まらない"))
            await pg.screenshot(path=f"{SHOTS}/a4-play-last-{w}.png")
        ok("A4 面えらび 30面：320/390/430 幅で はみ出さない・最後まで押せる", not bad, bad[:3])

        ok("ページのエラー 0", not errs, errs[:5])
        await br.close()
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


asyncio.run(main())
