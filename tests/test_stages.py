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
  A1 全部の面が クリアできる（落ちずに・点数の穴も全部）。1〜30面は 木の玉、31面からは 使える玉（木・鉄、51面から 氷、61面から ゴム）の どれか1つで。解けた玉を 全部 記録
      31面からの自動操作は 先読みつき（時間で動く仕かけ：今の進み方で 1.6秒先まで ためして 落ちるなら 1つ前の目じるしで 待つ）
      バネ（のると とぶ → 2マス先に着地）・動く床（はしの となりで 待って のる → 反対の はしで おりる）・重力が変わる床（かたむきを 反対に）にも 対応
      51面からは 氷の玉も（61面から ゴムも）。くずれる床（1回だけ 通れる）・穴2つ以上の ジャンプ（止まらずに 助走。氷の玉は 矢印か 長い助走で 穴4つまで）・
      すべる床（止まれる速さを 見こして 傾ける）にも 対応
      71面からは ワープ（入って ペアから出る）・開閉床（先読みで 待つ）・風（押される分を 打ち消す）にも 対応。
      分かれ道の面（12/23 作り直し：59・72・84・94・100、その2：43・89。90面は 木の玉が 風上へ 行かない）は 玉ごとの ねらいの道で ためす（tools/redesign_v2.py・redesign_v3.py の avoid）
      ジャンプなしでも ためして（解けない玉は ジャンプなしで 解けたら 記録）、ジャンプの近道の 差を stages.tsv に書く（区切りD から 全部の面で）
  A2 目標タイム（stages.js）が 自動クリア時間 ×1.4〜2.0 の間（仮置き）
  A3 面の地図の きまり（形・文字・S と G が1つ・まわりが壁）
  A4 面えらびが 50面でも 320/390/430 幅で はみ出さない・最後の面まで押せる
  A5 新しい床（一方通行・スイッチ扉）の動き
  A7 全部の面で（12/10 区切りD から。前は 71面から）：ジャンプありが ジャンプなしより 20% 以上 速いのは ジャンプが主役の面（stages.js の jumpMain）だけ
  A6 21・25面：反対に傾けないと 矢印の出口の先の穴へ／まちがいの矢印でもどる／おされる矢印から 横へ ぬけられる
  全体 ページのエラー 0
"""
import asyncio, os, sys, json, heapq, itertools
from playwright.async_api import async_playwright
NO_TUT = "try{localStorage.setItem('meiro.tut',JSON.stringify({move:true,jump:true,hints:99}));localStorage.setItem('meiro.balls',JSON.stringify({seen:{iron:true,rubber:true,ice:true}}))}catch(e){}"  # 操作の説明は見たことにする（自動操作が止まらないように）
from common import serve, ok, results, SHOTS, ROOT

URL = serve() + "/index.html"
# 分かれ道の面で「この玉は この道」（道すじ探しは 風・磁石の ない 短い道を 選ぶので、玉の ねらいの道を 教える。tools/redesign_v2.py の avoid）
sys.path.insert(0, os.path.join(ROOT, "tools"))
from redesign_v2 import R as _REDO
from redesign_v3 import R as _REDO3   # 12/23 その2（ver 1.2）：43・89面
ROUTE = {c["no"]: c["avoid"] for c in _REDO + _REDO3 if c.get("avoid")}
ARROWS = {'>': (1, 0), '<': (-1, 0), '^': (0, -1), 'v': (0, 1)}
LEGAL = set("#.SGOabcKD><^v") | set("MNF+P~JLCR=1234") | set("WXYZTtB")   # 31面から：磁石・羽根・ピストン・すべる床・バネ・動く床・くずれる床・重力が変わる床・三角バンパー／71面から：ワープ・開閉床・送風機


def ball_try(no):
    """その面で ためす玉（その時点で 使える玉）：31〜50面 木・鉄／51〜60面 ＋氷／61面から ＋ゴム"""
    return ["wood", "iron"] + (["ice"] if no > 50 else []) + (["rubber"] if no > 60 else [])


def plan(m, ball="wood", strict_arrow=False, ice_world=False, nojump=False):
    """道すじ（マスの列）と ジャンプ・バネ・動く床の印を返す。
    ball＝'iron' のときは 引く磁石（M）の 1.9 マス以内を 通らない（くっつくから）。
    strict_arrow：木の玉は 矢印の上を 横へ 長く 進むのが にがて（31面から。手間 8）
    ice_world（51面から）：くずれる床（C）は 1回だけ 通れる（通ったら 穴）・ジャンプで 穴を 2つまで こえる（助走2マス）。
      氷の玉は まっすぐの助走（6マス）が あれば 穴4つまで（速さ 9.5）。三角バンパー（1〜4）は 壁として よける
    nojump：ジャンプしない（バネは 使う）。71面から ジャンプの近道が 大きく 得に なっていないかを 比べる"""
    R, C = len(m), len(m[0])
    at = lambda c, r: m[r][c] if 0 <= r < R and 0 <= c < C else '#'
    holes = [(c, r) for r in range(R) for c in range(C) if m[r][c] in 'abc']
    sw = [(c, r) for r in range(R) for c in range(C) if m[r][c] == 'K']
    start = next((c, r) for r in range(R) for c in range(C) if m[r][c] == 'S')
    goal = next((c, r) for r in range(R) for c in range(C) if m[r][c] == 'G')
    mags = [(c, r) for r in range(R) for c in range(C) if m[r][c] == 'M']
    crs = [(c, r) for r in range(R) for c in range(C) if m[r][c] == 'C'] if ice_world else []
    full = (1 << len(holes)) - 1
    # 動く床：L から = を たどる。はし E0（L）・E1
    plats = []
    for r in range(R):
        for c in range(C):
            if m[r][c] != 'L': continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if at(c + dx, r + dy) == '=':
                    n = 0
                    while at(c + dx * (n + 1), r + dy * (n + 1)) == '=': n += 1
                    plats.append({"e": [(c, r), (c + dx * n, r + dy * n)], "d": (dx, dy), "n": n})
                    break
    plats.sort(key=lambda q: (q["e"][0][1], q["e"][0][0]))   # game.js と同じ順（上の行から）

    def floor_ok(c, r, door, cm=0):
        ch = at(c, r)
        if ch in '#OPB=LJ1234': return False
        if ch == 'C' and crs and cm >> crs.index((c, r)) & 1: return False   # 通った くずれる床は 穴
        if ch == 'D' and not door: return False
        if ball == "iron" and any((c - a) ** 2 + (r - b) ** 2 < 1.9 ** 2 for a, b in mags): return False
        return True

    def moves(c, r, door, cm=0):
        ch = at(c, r)
        dirs = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        for dx, dy in dirs:
            # 矢印の上では 矢印の向きに進む。横へは 傾けて ぬけられる（おされるのに逆らうので 手間 3）。うしろへは もどれない
            step = 1
            if ch in ARROWS:
                if (dx, dy) == ARROWS[ch]: step = 1
                elif (dx, dy) == (-ARROWS[ch][0], -ARROWS[ch][1]): continue
                else: step = 8 if strict_arrow else 3
            nc, nr = c + dx, r + dy
            nch = at(nc, nr)
            # ワープ（71面から）：入ると ペアの穴へ（そこから 先へ進む）
            if nch in 'WXYZ' and floor_ok(nc, nr, door, cm):
                if nch in ARROWS: continue
                pair = next(((c2, r2) for r2 in range(R) for c2 in range(C) if m[r2][c2] == nch and (c2, r2) != (nc, nr)), None)
                if pair: yield pair, step + 1, ('warp', (nc, nr), pair)
                continue
            # バネ床：のると とぶ → 2マス先に 着地（まん中は 穴でもよい）。バネの上では 曲がらない
            if nch == 'J':
                mc, mr, lc, lr = c + 2 * dx, r + 2 * dy, c + 3 * dx, r + 3 * dy
                if (ch not in ARROWS or (dx, dy) != (-ARROWS[ch][0], -ARROWS[ch][1])) and at(mc, mr) not in '#PB' and floor_ok(lc, lr, door, cm) and at(lc, lr) not in ARROWS:
                    yield (lc, lr), 4, ('spring', (nc, nr), (mc, mr))
                continue
            if floor_ok(nc, nr, door, cm):
                if nch in ARROWS and ARROWS[nch] == (-dx, -dy): pass  # 矢印の先の側から入れない
                else:
                    yield (nc, nr), step, None
            if ch in ARROWS and (dx, dy) != ARROWS[ch]: continue  # 矢印の上から 横へは ジャンプしない
            # ジャンプ：今のマス（助走）→ ふみきりのマス → 穴を1つ越えて 着地
            ach, pch = at(c + dx, r + dy), at(c + 2 * dx, r + 2 * dy)
            if not nojump and pch == 'O' and ach not in ARROWS and floor_ok(c + dx, r + dy, door, cm) and (ch not in ARROWS or ARROWS[ch] == (dx, dy)):
                k = 1
                while ice_world and at(c + (2 + k) * dx, r + (2 + k) * dy) == 'O': k += 1
                run = 0   # まっすぐの助走（今のマスの うしろ）
                n = 0   # 同じ向きの矢印は 押してくれるので 2マス分
                while floor_ok(c - (n + 1) * dx, r - (n + 1) * dy, door, cm) and ARROWS.get(at(c - (n + 1) * dx, r - (n + 1) * dy), (dx, dy)) == (dx, dy):
                    n += 1; run += 2 if at(c - n * dx, r - n * dy) in ARROWS else 1
                big = k >= 2   # 穴2つ以上：止まらずに 助走（穴2つは 助走2マス・3つ以上は 6マス）
                if k <= (4 if ball == "ice" else 2) and run >= (0 if k == 1 else 2 if k == 2 else 6):
                    bc, br = c + (2 + k) * dx, r + (2 + k) * dy
                    if floor_ok(bc, br, door, cm) and at(bc, br) not in ARROWS and not (ach in ARROWS and ARROWS[ach] == (-dx, -dy)):
                        yield (bc, br), 3 + k, ('jump', (c, r), (c + dx, r + dy), big)
        # 動く床：はしの となりの床 → 床にのって 反対の はし → となりの床
        for pi, pl in enumerate(plats):
            for k in (0, 1):
                ec, er = pl["e"][k]
                if abs(ec - c) + abs(er - r) != 1: continue
                oc, orr = pl["e"][1 - k]
                for dx, dy in dirs:
                    bc, br = oc + dx, orr + dy
                    if at(bc, br) in '=L' or not floor_ok(bc, br, door, cm): continue
                    yield (bc, br), 4 + pl["n"] * 2, ('plat', pi, k, (ec, er), (oc, orr))

    def upd(pos, mask, door, cm):
        if pos in holes: mask |= 1 << holes.index(pos)
        if pos in sw: door = True
        if pos in crs: cm |= 1 << crs.index(pos)
        return mask, door, cm

    m0, d0, c0 = upd(start, 0, False, 0)
    dist = {(start, m0, d0, c0): 0}; prev = {}
    pq = [(0, start, m0, d0, c0)]
    end = None
    while pq:
        d, pos, mask, door, cm = heapq.heappop(pq)
        if dist.get((pos, mask, door, cm), 1e9) < d: continue
        if pos == goal:
            if mask == full: end = (pos, mask, door, cm); break
            continue
        for npos, cost, tag in moves(*pos, door, cm):
            nm, nd, nc = upd(npos, mask, door, cm)
            if tag and tag[0] == 'jump':  # 助走のマス・ふみきりのマスも通る
                nm, nd, nc = upd(tag[1], nm, nd, nc); nm, nd, nc = upd(tag[2], nm, nd, nc)
            key = (npos, nm, nd, nc)
            if d + cost < dist.get(key, 1e9):
                dist[key] = d + cost; prev[key] = ((pos, mask, door, cm), tag)
                heapq.heappush(pq, (d + cost, npos, nm, nd, nc))
    if not end: return None
    path = []
    k = end
    while k in prev:
        pk, tag = prev[k]
        path.append((k[0], tag)); k = pk
    path.append((start, None)); path.reverse()
    return {"path": path, "holes": holes, "sw": sw}


def waypoints(m, pl):
    """曲がり角・点数の穴・スイッチ・ジャンプ・バネ・動く床を 目じるしにする"""
    holes, sw = set(pl["holes"]), set(pl["sw"])
    seq = []  # (c, r, kind, extra)
    for i, (pos, tag) in enumerate(pl["path"]):
        if tag and tag[0] == 'jump':
            pc, pr = tag[1]; lc, lr = tag[2]
            rk = 'brun' if len(tag) > 3 and tag[3] else 'run'   # brun：穴2つ以上の ジャンプ（止まらずに 走りぬける）
            if seq and (seq[-1][0], seq[-1][1]) == (pc, pr):
                if seq[-1][2] == 'step': seq[-1] = (pc, pr, rk, None)
            else:
                seq.append((pc, pr, rk, None))
            seq.append((lc, lr, 'jump', None))
            seq.append((pos[0], pos[1], 'land', None))
        elif tag and tag[0] == 'warp':
            seq.append((tag[1][0], tag[1][1], 'warp', None))
            seq.append((pos[0], pos[1], 'wout', None))
        elif tag and tag[0] == 'spring':
            seq.append((tag[1][0], tag[1][1], 'spring', None))
            seq.append((pos[0], pos[1], 'land', None))
        elif tag and tag[0] == 'plat':
            _, pi, k, e0, e1 = tag
            if seq: seq[-1] = (seq[-1][0], seq[-1][1], 'dock', None)   # 乗る前の床で 止まって 待つ
            seq.append((e0[0], e0[1], 'board', (pi, k)))
            seq.append((e1[0], e1[1], 'ride', (pi, 1 - k)))
            seq.append((pos[0], pos[1], 'dock', None))
        else:
            seq.append((pos[0], pos[1], 'hole' if pos in holes else 'sw' if pos in sw else 'step', None))
    # まっすぐの途中のマスを はぶく
    out = []
    for i, w in enumerate(seq):
        if w[2] != 'step' or i == 0 or i == len(seq) - 1:
            out.append(w); continue
        a, b = seq[i - 1], seq[i + 1]
        if (w[0] - a[0], w[1] - a[1]) != (b[0] - w[0], b[1] - w[1]):
            out.append(w)
    res = []
    for c, r, k, ex in out:
        d = {"x": c + 0.5, "y": r + 0.5, "k": 'arrow' if k == 'step' and m[r][c] in ARROWS else k}
        if ex: d["p"], d["e"] = ex
        res.append(d)
    return res


# 自動操作。look＝先読み（ピストン・羽根・動く床など 時間で動く仕かけ）：今の進み方で 1.6秒先まで ためして 落ちるなら
# 1つ前の目じるしで 待つ（人が タイミングを 見はからうのと同じ）。31面からだけ使う（1〜30面は 今まで通り）
BOT_JS = r"""(([si, wps, maxT, ball, look]) => {
  const M = __meiro, G = M.G, P = M.P;
  M.startStage(si, ball); G.paused = false;
  const B = G.ball;
  const cl = (v) => Math.max(-1, Math.min(1, v));
  const AR = { '>': [1, 0], '<': [-1, 0], '^': [0, -1], 'v': [0, 1] };
  const tile = () => (G.stage.map[Math.floor(G.y)] || '')[Math.floor(G.x)];
  // 目じるしへ 向かう かたむき。矢印の上では おされる分を 反対に 傾けて 打ち消す。重力が変わる床では 反対に
  const aim = (tx, ty, kp, kd, ride) => {   // ride：矢印に 逆らわない（大ジャンプの助走）
    kp = kp || 1.2; kd = kd || 0.9;
    const ar = (!ride && AR[tile()]) || [0, 0];
    const ff = G.air <= 0 ? P.ONEWAY_ACC * B.arrow / B.acc : 0;
    const wd = (G.wind && G.wind.get(Math.floor(G.x) + ',' + Math.floor(G.y))) || [0, 0], wf = P.WIND_ACC * (B.wind == null ? 1 : B.wind) / B.acc;   // 風（71面から）も 打ち消す
    let a = cl(kp * (tx - G.x) - kd * G.vx - ar[0] * ff - wd[0] * wf), b = cl(kp * (ty - G.y) - kd * G.vy - ar[1] * ff - wd[1] * wf);
    if (tile() === '~') { // すべる床（51面から）：止まれる速さを 見こして 傾ける（かたむきの効きが 小さいので）
      const g = B.acc * P.ICE_GRIP * (B.slip || 1);
      const want = (d) => Math.sign(d) * Math.min(B.vmax, Math.sqrt(2 * g * 0.7 * Math.abs(d)));
      a = cl(3 * (want(tx - G.x) - G.vx) / g); b = cl(3 * (want(ty - G.y) - G.vy) / g);
    }
    if (tile() === 'R') { a = -a; b = -b; }
    return [a, b];
  };
  function policy(st, hold) {
    for (let guard = 0; guard < 50; guard++) {
      const w = wps[Math.min(st.wi, wps.length - 1)];
      if (hold && st.wi > 0 && w.k !== 'land') { const h = wps[st.wi - 1]; return h.k === 'wout' ? aim(G.x, G.y) : aim(h.x, h.y); }   // ワープの出口へは もどらない（もどると また ワープ）
      if (w.k === 'warp') { // ワープ（71面から）：穴の まん中へ。ペアの穴に 出たら つぎへ
        const o = wps[st.wi + 1];
        if (Math.hypot(o.x - G.x, o.y - G.y) < 0.35) { st.wi += 2; continue; }
        return aim(w.x, w.y);
      }
      if (w.k === 'jump') { // 穴の手前：着地点へ向かって走り、0.3 マス過ぎたら タップ
        const nx = wps[st.wi + 1], ux = Math.sign(Math.round(nx.x - w.x)), uy = Math.sign(Math.round(nx.y - w.y));
        const along = (G.x - w.x) * ux + (G.y - w.y) * uy;
        if (along > (st.wi > 0 && wps[st.wi - 1].k === 'brun' ? 0.45 : 0.3) && G.air <= 0) { M.jump(); st.jumps++; st.wi++; }   // 大ジャンプは ふみきりの はしで
        if (st.wi > 0 && wps[st.wi - 1].k === 'brun') return aim(nx.x, nx.y, 6, 0.3, true);   // 大ジャンプ：ふみきりまで 速さを 落とさない
        return aim(nx.x, nx.y);
      }
      if (w.k === 'brun') { // 大ジャンプの助走：止まらずに 着地点へ 向かって 走る
        const L = wps[st.wi + 2];
        if (Math.hypot(w.x - G.x, w.y - G.y) < 0.6) { st.wi++; continue; }
        return aim(L.x, L.y, 6, 0.3, true);
      }
      if (w.k === 'spring') { // バネ：着地点へ 向かって 走りぬける（のると とぶ）
        if (G.air > 0) { st.wi++; continue; }
        const nx = wps[st.wi + 1]; return aim(nx.x, nx.y);
      }
      if (w.k === 'board' || w.k === 'ride') {
        const pl = G.plats[w.p], q = M.platAt(pl, G.time), d = Math.hypot(G.x - q.x, G.y - q.y);
        const on = Math.abs(G.x - q.x) <= 0.5 && Math.abs(G.y - q.y) <= 0.5;
        if (w.k === 'board') {
          if (on && d < 0.2) { st.wi++; continue; }
          if (on || (q.dock === w.e && q.rem > 0.6)) return aim(q.x, q.y, 3, 1.4); // のりこむ時は きびきび
          const a = wps[st.wi - 1]; return aim(a.x, a.y);
        }
        if (q.dock === w.e && d < 0.3 && q.rem > 0.3) { st.wi++; continue; }
        return aim(q.x, q.y, 2, 1.2);
      }
      const d = Math.hypot(w.x - G.x, w.y - G.y);
      const R = w.k === 'hole' ? 0.2 : w.k === 'run' ? 0.3 : w.k === 'arrow' ? 0.55 : w.k === 'dock' ? 0.25 : 0.32; // 矢印の上は押されるので そのマスに入ればよい
      const done = w.k === 'hole' ? G.holes.some((h) => h.taken && Math.abs(h.x - w.x) < 0.01 && Math.abs(h.y - w.y) < 0.01)
        : w.k === 'sw' ? G.doorsOpen : w.k === 'land' ? G.air <= 0 && d < 0.6 : d < R;
      if (done && st.wi < wps.length - 1) { st.wi++; continue; }
      return aim(w.x, w.y);
    }
    return [0, 0];
  }
  const snap = () => ({ x: G.x, y: G.y, vx: G.vx, vy: G.vy, air: G.air, z: G.z, time: G.time, phase: G.phase, anim: G.anim, pts: G.pts,
    doorsOpen: G.doorsOpen, warpLock: G.warpLock, springLock: G.springLock, falls: G.falls, fallAt: G.fallAt, fallKind: G.fallKind,
    holes: G.holes.map((h) => h.taken), cr: G.crumbles.map((k) => [k.state, k.t]), pl: G.plats.map((p) => [p.x, p.y, p.vx, p.vy]) });
  const restore = (s) => {
    for (const k of ['x', 'y', 'vx', 'vy', 'air', 'z', 'time', 'phase', 'anim', 'pts', 'doorsOpen', 'warpLock', 'springLock', 'falls', 'fallAt', 'fallKind']) G[k] = s[k];
    G.holes.forEach((h, i) => { h.taken = s.holes[i]; });
    G.crumbles.forEach((k, i) => { [k.state, k.t] = s.cr[i]; });
    G.plats.forEach((p, i) => { [p.x, p.y, p.vx, p.vy] = s.pl[i]; });
  };
  const H = 192; // 1.6 秒
  const sim = (st0, hold) => {
    const s = snap(), st = { wi: st0.wi, jumps: 0 }; let k = 0;
    for (; k < H; k++) {
      const [a, b] = policy(st, hold); G.tiltX = a; G.tiltY = b; M.step(P.DT);
      if (G.phase === 'fall') break;
      if (G.phase === 'goalin' || G.phase === 'clear' || (!hold && st.wi >= st0.wi + 3)) { k = H; break; }
    }
    restore(s); return k;
  };
  const st = { wi: 0, jumps: 0 };
  let t = 0, falls = 0, hold = false, tick = 0, holds = 0;
  while (t < maxT) {
    if (G.phase === 'clear' || G.phase === 'goalin') { M.step(P.DT); t += P.DT; if (G.phase === 'clear') break; continue; }
    if (G.phase === 'fall') { falls++; break; }
    const wk = wps[Math.min(st.wi, wps.length - 1)].k;
    if (look && tick % 6 === 0) {
      if (wk === 'board' || wk === 'ride' || wk === 'brun') hold = false;   // 大ジャンプの助走は 止まらない
      else { const g = sim(st, false); if (g >= H) hold = false; else { const h = sim(st, true); hold = h > g; } }
    }
    if (hold) holds++;
    tick++;
    const [a, b] = policy(st, hold); G.tiltX = a; G.tiltY = b;
    M.step(P.DT); t += P.DT;
  }
  const taken = G.holes.filter((h) => h.taken).length;
  return { clear: G.phase === 'clear', time: +G.time.toFixed(2), falls, jumps: st.jumps, taken, holes: G.holes.length, ball: G.ball.id,
    pos: [+G.x.toFixed(2), +G.y.toFixed(2)], wi: st.wi, nw: wps.length, target: G.stage.target, holds: +(holds / 120).toFixed(1) };
})"""


async def run_stage(pg, i, st, ball, nojump=False):
    """1つの面を 1つの玉で 自動クリア。31面からは 先読みあり・木の玉は 矢印を 横へ 長く 進まない"""
    hard = st["no"] > 30
    pm = st["map"]
    for c, r in ROUTE.get(st["no"], {}).get(ball, []):   # 分かれ道の面（12/23）：この玉は このマスを 通らない＝ねらいの道で ためす（道すじ探しだけ。面は 変えない）
        pm = [row if j != r else row[:c] + '#' + row[c + 1:] for j, row in enumerate(pm)]
    pl = plan(pm, ball, strict_arrow=hard and ball == "wood", ice_world=st["no"] > 50, nojump=nojump)
    if not pl: return None
    wps = waypoints(pm, pl)
    r = await pg.evaluate(BOT_JS, [i, wps, 180, ball, hard])
    r["good"] = r["clear"] and r["falls"] == 0 and r["taken"] == r["holes"] and r["ball"] == ball
    return r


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
        ok(f"A3 面の地図のきまり（{len(stages)}面）", not bad and len(stages) >= 50, bad[:6])

        # A1 自動クリア（1〜30面は 木の玉。31面からは 使える玉 ぜんぶで ためして 解けた玉を 記録）
        await pg.evaluate("[30,50,60].forEach(n=>__meiro.save.stages[n]={best:1,stars:1})")   # 鉄球・氷・ゴムを 使えるように
        rows = []
        fails = []
        for i, st in enumerate(stages):
            balls = ["wood"] if st["no"] <= 30 else ball_try(st["no"])
            res = {}
            nj = {}   # ジャンプなしの 自動クリア（ジャンプの近道が 大きく 得に なっていないかを 見る）
            for ball in balls:
                r = await run_stage(pg, i, st, ball)
                rn = await run_stage(pg, i, st, ball, nojump=True)   # 12/10 区切りD から 全部の面で
                if rn and rn["good"]: nj[ball] = rn["time"]
                if not (r and r["good"]) and rn and rn["good"]: r = rn   # ジャンプなしなら 解ける玉も 記録
                res[ball] = r
            good = {b: r for b, r in res.items() if r and r["good"]}
            best = min(good.values(), key=lambda r: r["time"]) if good else None
            if not good: fails.append(f"{st['no']}: {res}")
            rows.append((st["no"], st["name"], best["time"] if best else None, good, st["target"], min(nj.values()) if nj else None))
            desc = "  ".join(f"{b}:{'○' if r and r['good'] else '×'}{(r['time'] if r else '道なし')}" + ("" if not r or r['good'] else f"(落{r['falls']} 穴{r['taken']}/{r['holes']} wi{r['wi']}/{r['nw']} {r['pos']})") for b, r in res.items())
            print(f"  {st['no']:2d} {st['name']}: {'クリア' if good else 'だめ'} 目標{st['target']}  {desc}", flush=True)
            print(f"     ジャンプなし: {nj or '解けない'}", flush=True)
        await pg.evaluate("[30,50,60].forEach(n=>delete __meiro.save.stages[n])")
        ok("A1 全部の面を 自動操作でクリア（落ちずに・点数の穴 全部。31面からは 使える玉の どれか1つで）", not fails, fails[:5])
        with open(os.path.join(SHOTS, "stages.tsv"), "w") as f:
            f.write("面\t名前\t自動クリア秒(いちばん速い玉)\t×1.6\t目標\t解けた玉(秒)\tジャンプなし(秒)\tいちばん速い玉\n")
            for no, nm, t, good, tg, tn in rows:
                f.write(f"{no}\t{nm}\t{t}\t{round(t * 1.6) if t else ''}\t{tg}\t{' '.join(f'{b}:{r['time']}' for b, r in good.items())}\t{tn if tn else '解けない'}\t{min(good, key=lambda b: good[b]['time']) if good else ''}\n")
        off = [(no, t, tg) for no, nm, t, g, tg, tn in rows if t and not (1.4 <= tg / t <= 2.0)]
        ok("A2 目標タイム ＝ 自動クリア ×1.4〜2.0（仮置き）", not off, off[:6])
        # A7 ジャンプの近道（オーナー 12/10）：全部の面で（区切りD から 1〜70面にも）ジャンプが主役の面（jumpMain）でなければ ジャンプありが ジャンプなしより 20% 以上 速くない
        jm = {st["no"] for st in stages if st.get("jumpMain")}
        big = [(no, t, tn) for no, nm, t, g, tg, tn in rows if no not in jm and t and tn and t < tn * 0.8]
        ok(f"A7 全部の面で ジャンプの近道が 20% 以上 速いのは ジャンプが主役の面だけ（主役：{sorted(jm)}）", not big, big[:6])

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

        # A4 面えらび 全部の面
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
        ok(f"A4 面えらび {len(stages)}面：320/390/430 幅で はみ出さない・最後まで押せる", not bad, bad[:3])

        ok("ページのエラー 0", not errs, errs[:5])
        await br.close()
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


asyncio.run(main())
