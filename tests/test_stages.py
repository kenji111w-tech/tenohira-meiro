"""手のひら迷路 全部の面を 自動操作でクリアできるかの確かめ（Playwright / Python）
使い方:  python3 tests/test_stages.py   （結果の表を /tmp/meiro-shots/stages.tsv にも書く）
やること:
  1. 面の地図から 道すじを さがす（点数の穴を全部とって・スイッチを押して・ゴールへ。いちばん短い順）
     - 4方向に1マスずつ。落とし穴は通れない（まっすぐの助走のあと 1つだけ ジャンプで越えてよい）
     - 一方通行の床は 矢印の先の側から入れない・上では矢印の向きに進む（横へは 逆らって ぬけてよい・うしろへは もどれない）。扉はスイッチの後だけ通れる
  2. その道すじの曲がり角を 目じるしにして、玉の位置と速さを見て傾ける（人が見て傾けるのと同じ。
     ジャンプは 穴の手前でタップ）。物理は 本物の step(1/120) をそのまま回す
  3. 面ごとに：クリアできたか・落ちた回数・★3（点数の穴 全部）・自動クリア時間・目標タイム（仮置き＝自動×1.6）
確かめること:
  A1 全部の面が クリアできる（落ちずに・点数の穴も全部）
  A2 目標タイム（stages.js）が 自動クリア時間 ×1.4〜2.0 の間（仮置き）
  A3 面の地図の きまり（形・文字・S と G が1つ・まわりが壁）
  A4 面えらびが 30面でも 320/390/430 幅で はみ出さない・最後の面まで押せる
  A5 新しい床（一方通行・スイッチ扉）の動き
  A6 21・25面：反対に傾けないと 矢印の出口の先の穴へ／まちがいの矢印でもどる／おされる矢印から 横へ ぬけられる
  全体 ページのエラー 0
"""
import asyncio, os, sys, json, heapq, itertools
from playwright.async_api import async_playwright
NO_TUT = "try{localStorage.setItem('meiro.tut',JSON.stringify({move:true,jump:true,hints:99}));localStorage.setItem('meiro.balls',JSON.stringify({seen:{iron:true,rubber:true,ice:true}}))}catch(e){}"  # 操作の説明は見たことにする（自動操作が止まらないように）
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
        dirs = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        for dx, dy in dirs:
            # 矢印の上では 矢印の向きに進む。横へは 傾けて ぬけられる（おされるのに逆らうので 手間 3）。うしろへは もどれない
            step = 1
            if ch in ARROWS:
                if (dx, dy) == ARROWS[ch]: step = 1
                elif (dx, dy) == (-ARROWS[ch][0], -ARROWS[ch][1]): continue
                else: step = 3
            nc, nr = c + dx, r + dy
            nch = at(nc, nr)
            if floor_ok(nc, nr, door):
                if nch in ARROWS and ARROWS[nch] == (-dx, -dy): pass  # 矢印の先の側から入れない
                else:
                    yield (nc, nr), step, None
            if ch in ARROWS and (dx, dy) != ARROWS[ch]: continue  # 矢印の上から 横へは ジャンプしない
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
  const AR = { '>': [1, 0], '<': [-1, 0], '^': [0, -1], 'v': [0, 1] };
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
    // 矢印の上では おされる分を 反対に傾けて 打ち消す（人も 押されると感じたら 逆に傾ける）
    const row = G.stage.map[Math.floor(G.y)] || '', ar = AR[row[Math.floor(G.x)]] || [0, 0];
    const ff = G.air <= 0 ? P.ONEWAY_ACC / P.ACC : 0;
    G.tiltX = cl(1.2 * (tx - G.x) - 0.9 * G.vx - ar[0] * ff);
    G.tiltY = cl(1.2 * (ty - G.y) - 0.9 * G.vy - ar[1] * ff);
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
        await ctx.add_init_script(NO_TUT)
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

        # A6 ブレーキなしで「反対に傾けて止まる」面（21・25面）が ねらいどおりか（なぞる操作の最大＝傾きの大きさ1 で確かめる）
        a6 = await pg.evaluate(r"""(()=>{const M=__meiro,G=M.G,P=M.P,out={};
          const idx=(no)=>MEIRO_STAGES.findIndex(s=>s.name&&s.no===no);
          const run=(no,x,y,vx,vy,ctl,sec)=>{M.startStage(idx(no));G.phase='play';G.paused=false;G.x=x;G.y=y;G.vx=vx;G.vy=vy;
            for(let i=0;i<sec*120;i++){const t=ctl(G);G.tiltX=t[0];G.tiltY=t[1];M.step(P.DT);if(G.phase==='fall')return {fell:true,x:+G.x.toFixed(2),y:+G.y.toFixed(2)};}
            return {fell:false,x:+G.x.toFixed(2),y:+G.y.toFixed(2)};};
          const n=(a,b)=>{const l=Math.hypot(a,b);return [a/l,b/l]};
          const pd=(G,x,y)=>{let a=1.2*(x-G.x)-0.9*G.vx,b=1.2*(y-G.y)-0.9*G.vy;const l=Math.hypot(a,b);return l>1?[a/l,b/l]:[a,b]};
          // 25面 右の矢印（上へ4マス）：逆らわずに乗る → おりてから止まろうとしても 先の穴へ／矢印の上で下へ傾ける → 出口で止まれる
          out.ride25=run(25,5.5,10.5,0,-2,(G)=>G.y>6?[0,-0.3]:pd(G,5.5,5.5),4);
          out.slow25=run(25,5.5,10.5,0,-2,(G)=>G.y>9.9?[0,-1]:G.y>6?[0,1]:pd(G,5.5,4.5),5);
          // 25面 左の矢印（まちがい）：落ちずに スタート近く（下の部屋）へ もどされる
          out.wrong25=run(25,1.5,10.5,0,-2,(G)=>G.y>9.9?[0,-1]:[0,0],5);
          // 25面 左へおす矢印から 上へぬける：上だけ → 穴／上＋右（逆らう）→ ぬける
          out.up25=run(25,4.7,5.5,0,0,()=>[0,-1],3);
          out.esc25=run(25,4.7,5.5,0,0,()=>n(0.6,-0.8),2);
          // 21面 下の矢印（3マス）：逆らわない → 先の穴／上へ傾ける → 出口で止まれる
          out.ride21=run(21,5.5,2.2,0,0.5,(G)=>G.y<6?[0,0.3]:pd(G,5.5,5.5),4);
          out.slow21=run(21,5.5,2.2,0,0.5,(G)=>G.y<5.6?[0,-0.6]:pd(G,5.5,5.5),6);
          return out})()""")
        ok("A6 25面：矢印に逆らわないと 出口の先の穴へ・逆らうと 出口で止まれる", a6["ride25"]["fell"] and not a6["slow25"]["fell"] and a6["slow25"]["y"] < 5.0, (a6["ride25"], a6["slow25"]))
        ok("A6 25面：まちがいの矢印は 落ちずに スタート近くへ もどる", not a6["wrong25"]["fell"] and a6["wrong25"]["y"] > 9.9, a6["wrong25"])
        ok("A6 25面：おされる矢印から 横へ ぬけるには 逆らう（傾きの大きさ1で ぬけられる）", a6["up25"]["fell"] and not a6["esc25"]["fell"] and a6["esc25"]["y"] < 4.5, (a6["up25"], a6["esc25"]))
        ok("A6 21面：下りの矢印で 逆らわないと 穴・逆らうと 出口で止まれる", a6["ride21"]["fell"] and not a6["slow21"]["fell"] and 5.0 < a6["slow21"]["y"] < 6.5, (a6["ride21"], a6["slow21"]))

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
            if await pg.is_visible("#ovBall"): await pg.click("[data-ball='wood']"); await pg.wait_for_timeout(200)  # 30面までクリア済み＝玉えらびが出る
            if await pg.evaluate("__meiro.G.stage.no") != len(stages): bad.append((w, "最後の面が始まらない"))
            await pg.screenshot(path=f"{SHOTS}/a4-play-last-{w}.png")
        ok("A4 面えらび 30面：320/390/430 幅で はみ出さない・最後まで押せる", not bad, bad[:3])

        ok("ページのエラー 0", not errs, errs[:5])
        await br.close()
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


asyncio.run(main())
