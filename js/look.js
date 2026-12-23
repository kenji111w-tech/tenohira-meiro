// 見た目：3つの案（キャラ・木の箱・床）。試作は案1。?look=2 / ?look=3 で切りかえ（見本づくり用）
(function () {
  const LOOKS = {
    1: {
      name: 'まめた', note: 'クリーム色の豆の玉・明るいかえでの箱・生成りの方眼紙',
      ball: '#f3e0b3', ballDark: '#d3ac6c', ballLine: '#8a6337',
      box: '#d9a463', boxGrain: '#b37a3f', boxEdge: '#8e5a2b',
      wall: '#e4b574', wallTop: '#f3d19c', wallGrain: '#c48f52',
      paper: '#f7f0dd', grid: 'rgba(160,120,70,.16)', ink: '#8a5a3a',
      rim: '#c09243', rimHi: '#f2d690', hole: '#2a1a0e',
      goalRim: '#e0b23c', goalHi: '#fff0a8', goal: '#22c25a', goalDeep: '#0b4a22', feature: 'sprout',
    },
    2: {
      name: 'コロン', note: '若草色の玉・こげ茶のくるみの箱・青い罫線の帳面',
      ball: '#94c56a', ballDark: '#5e9441', ballLine: '#3d6428',
      box: '#8a5a33', boxGrain: '#6a4123', boxEdge: '#4a2c16',
      wall: '#9c6a40', wallTop: '#bf8b5c', wallGrain: '#7d5230',
      paper: '#fbf8ee', grid: 'rgba(80,130,190,.22)', ink: '#2f5d8a',
      rim: '#b8834a', rimHi: '#efc88a', hole: '#1e140c',
      goalRim: '#e8b532', goalHi: '#fff4b0', goal: '#1fd06a', goalDeep: '#08401f', feature: 'brows',
    },
    3: {
      name: 'ぽっち', note: '朱色の玉・白木のひのきの箱・藍色の型紙',
      ball: '#e65a3c', ballDark: '#b0381f', ballLine: '#7a2412',
      box: '#efd6a4', boxGrain: '#d4b07a', boxEdge: '#b28a52',
      wall: '#f2dcad', wallTop: '#fff0cf', wallGrain: '#dcbf8a',
      paper: '#2f4b74', grid: 'rgba(220,230,250,.14)', ink: '#e6edf8',
      rim: '#d6ab48', rimHi: '#fff1b0', hole: '#0c1220',
      goalRim: '#f0c443', goalHi: '#fffbd0', goal: '#3be37a', goalDeep: '#0a4a26', feature: 'bigeyes',
    },
  };

  // 玉の 顔（設定書 v1）：ゲームの ようす → リグの 表情。fall＝穴に 落ちる → びっくり・jump＝とぶ → わくわく
  const RIG_MOOD = { normal: 'normal', blink: 'blink', happy: 'happy', fall: 'surprised', jump: 'excited' };
  const RIG_P2 = {};
  function rigFace(ctx, x, y, r, name, cheeks) {
    const R = window.KyuppoRig, X = R.X[name] || R.X.normal, C = R.C, s = r * 0.016;   // 目と目の はば（±20）＝ 玉の 半径の ±0.32
    if (cheeks) {
      ctx.fillStyle = C.cheek;
      for (const k of [-1, 1]) { ctx.beginPath(); ctx.ellipse(x + k * r * 0.56, y + r * 0.27, r * 0.13, r * 0.08, 0, 0, 7); ctx.fill(); }
    }
    const list = [['M-3,12L3,12L0,15Z', C.nose]].concat(X.eyes, X.mouth, r >= 22 ? (X.extra || []) : []);   // 小さい ときは おまけ（汗・キラキラ）を 省く
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    for (const it of list) {
      const p = RIG_P2[it[0]] || (RIG_P2[it[0]] = new Path2D(it[0]));
      if (it[1]) { ctx.fillStyle = it[1]; ctx.fill(p); }
      if (it[2]) { ctx.strokeStyle = it[2]; ctx.lineWidth = Math.max(it[3] || 3, 1.1 / s); ctx.stroke(p); }   // 線は 1.1px より 細くしない（形は リグの まま）
    }
    ctx.restore();
  }

  // 決まった乱数（毎回同じ木目にする）
  function rng(seed) {
    let s = seed >>> 0 || 1;
    return () => { s ^= s << 13; s ^= s >>> 17; s ^= s << 5; return ((s >>> 0) % 100000) / 100000; };
  }

  function woodRect(ctx, x, y, w, h, base, grain, seed, horizontal) {
    ctx.save();
    ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip();
    ctx.fillStyle = base; ctx.fillRect(x, y, w, h);
    const R = rng(seed);
    const len = horizontal ? w : h, cross = horizontal ? h : w;
    const n = Math.max(3, Math.floor(cross / 3));
    ctx.strokeStyle = grain; ctx.lineCap = 'round';
    for (let i = 0; i < n; i++) {
      const c = (i + R() * 0.8) / n * cross;
      const amp = 1 + R() * 3, freq = 0.01 + R() * 0.03, ph = R() * 6;
      ctx.globalAlpha = 0.15 + R() * 0.35;
      ctx.lineWidth = 0.6 + R() * 1.4;
      ctx.beginPath();
      for (let t = 0; t <= len; t += 6) {
        const d = c + Math.sin(t * freq + ph) * amp;
        if (horizontal) (t ? ctx.lineTo(x + t, y + d) : ctx.moveTo(x + t, y + d));
        else (t ? ctx.lineTo(x + d, y + t) : ctx.moveTo(x + d, y + t));
      }
      ctx.stroke();
    }
    // 節
    if (R() < 0.6) {
      const kx = x + R() * w, ky = y + R() * h;
      ctx.globalAlpha = 0.35; ctx.lineWidth = 1;
      for (let k = 1; k < 4; k++) { ctx.beginPath(); ctx.ellipse(kx, ky, k * 3, k * 1.6, horizontal ? 0 : Math.PI / 2, 0, 7); ctx.stroke(); }
    }
    ctx.restore();
  }

  function holeAt(ctx, cx, cy, r, L, kind) {
    const rimW = r * 0.22;
    // 穴の中
    const g = ctx.createRadialGradient(cx - r * 0.2, cy - r * 0.25, r * 0.1, cx, cy, r);
    g.addColorStop(0, '#000'); g.addColorStop(0.75, L.hole); g.addColorStop(1, '#4a3626');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy, r, 0, 7); ctx.fill();
    // 真鍮のふち
    // 落とし穴のふちは 暗い鉄色（ゴールの金・点数の穴の真鍮と はっきり分ける）
    const rim = kind === 'goal' ? L.goalRim : shade(L.rim, -0.55), hi = kind === 'goal' ? L.goalHi : shade(L.rim, -0.25);
    const rg = ctx.createLinearGradient(cx - r, cy - r, cx + r, cy + r);
    rg.addColorStop(0, hi); rg.addColorStop(0.45, rim); rg.addColorStop(1, shade(rim, -0.35));
    ctx.strokeStyle = rg; ctx.lineWidth = rimW * (kind === 'goal' ? 1.5 : 1);
    ctx.beginPath(); ctx.arc(cx, cy, r, 0, 7); ctx.stroke();
    ctx.strokeStyle = 'rgba(0,0,0,.25)'; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.arc(cx, cy, r + rimW * 0.6, 0, 7); ctx.stroke();
  }

  function shade(hex, k) {
    const n = parseInt(hex.slice(1), 16);
    let r = n >> 16, g = (n >> 8) & 255, b = n & 255;
    const f = (c) => Math.max(0, Math.min(255, Math.round(k < 0 ? c * (1 + k) : c + (255 - c) * k)));
    return '#' + ((1 << 24) + (f(r) << 16) + (f(g) << 8) + f(b)).toString(16).slice(1);
  }

  // 盤（動かない部分）をかく。lay = {ox, oy, ts, cols, rows, fw}
  // 2つの色を まぜる（k＝b の割合）
  function mix(a, b, k) {
    const p = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
    const x = p(a), y = p(b);
    return '#' + x.map((v, i) => Math.round(v + (y[i] - v) * k).toString(16).padStart(2, '0')).join('');
  }
  // エリアの色味（絵柄は そのまま。床と 箱の わくの色だけ 少し変える）
  const AREA = {
    factory: (L) => Object.assign({}, L, { // 機械工場（31〜50面）：鉄の灰色を まぜる
      box: mix(L.box, '#7f8a96', 0.5), boxGrain: mix(L.boxGrain, '#5a636d', 0.5), boxEdge: mix(L.boxEdge, '#3c434b', 0.5),
      paper: mix(L.paper, '#9aa6b2', 0.22), bolts: true,
    }),
    ice: (L) => Object.assign({}, L, { // 氷の世界（51〜70面）：わくに 氷の青・床に うすい 水色を まぜる（すべる床より 白っぽく）
      box: mix(L.box, '#a9cfe2', 0.5), boxGrain: mix(L.boxGrain, '#7fa9c0', 0.5), boxEdge: mix(L.boxEdge, '#4f7890', 0.5),
      paper: mix(L.paper, '#eef7fc', 0.35),
    }),
    space: (L) => Object.assign({}, L, { // 宇宙（71〜90面）：わくに 夜空の 紺・床に うすい 星の むらさきを まぜる
      box: mix(L.box, '#3b4170', 0.7), boxGrain: mix(L.boxGrain, '#262a4d', 0.7), boxEdge: mix(L.boxEdge, '#191c36', 0.7),
      paper: mix(L.paper, '#dcdcf2', 0.3),
    }),
    castle: (L) => Object.assign({}, L, { // 最後の城（91〜100面）：わくに 古い石の 赤みがかった 灰色・床に 石だたみの 生成りを まぜる
      box: mix(L.box, '#6e6466', 0.8), boxGrain: mix(L.boxGrain, '#4c4446', 0.8), boxEdge: mix(L.boxEdge, '#2c2628', 0.8),
      paper: mix(L.paper, '#e9dfcc', 0.35),
    }),
  };
  function drawBoard(ctx, stage, lay, L) {
    if (stage.area && AREA[stage.area]) L = AREA[stage.area](L);
    const { ox, oy, ts, cols, rows, fw } = lay;
    const W = cols * ts, H = rows * ts;
    // 箱の外わく（木）
    ctx.save();
    ctx.shadowColor = 'rgba(60,30,10,.35)'; ctx.shadowBlur = ts * 0.6; ctx.shadowOffsetY = ts * 0.2;
    ctx.fillStyle = L.boxEdge;
    roundRect(ctx, ox - fw, oy - fw, W + fw * 2, H + fw * 2, fw * 0.6); ctx.fill();
    ctx.restore();
    ctx.save();
    roundRect(ctx, ox - fw, oy - fw, W + fw * 2, H + fw * 2, fw * 0.6); ctx.clip();
    woodRect(ctx, ox - fw, oy - fw, W + fw * 2, fw, L.box, L.boxGrain, 11, true);
    woodRect(ctx, ox - fw, oy + H, W + fw * 2, fw, L.box, L.boxGrain, 12, true);
    woodRect(ctx, ox - fw, oy, fw, H, shade(L.box, -0.06), L.boxGrain, 13, false);
    woodRect(ctx, ox + W, oy, fw, H, shade(L.box, -0.06), L.boxGrain, 14, false);
    ctx.restore();
    // 外わくのつなぎ目（45度）
    ctx.strokeStyle = 'rgba(0,0,0,.18)'; ctx.lineWidth = 1;
    [[ox - fw, oy - fw, ox, oy], [ox + W + fw, oy - fw, ox + W, oy], [ox - fw, oy + H + fw, ox, oy + H], [ox + W + fw, oy + H + fw, ox + W, oy + H]]
      .forEach(([a, b, c, d]) => { ctx.beginPath(); ctx.moveTo(a, b); ctx.lineTo(c, d); ctx.stroke(); });
    // 工場：わくの すみに ねじ
    if (L.bolts) {
      for (const [x, y] of [[ox - fw / 2, oy - fw / 2], [ox + W + fw / 2, oy - fw / 2], [ox - fw / 2, oy + H + fw / 2], [ox + W + fw / 2, oy + H + fw / 2]]) {
        ctx.fillStyle = '#c9d0d8'; ctx.strokeStyle = '#3c434b'; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.arc(x, y, fw * 0.22, 0, 7); ctx.fill(); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(x - fw * 0.14, y); ctx.lineTo(x + fw * 0.14, y); ctx.stroke();
      }
    }
    // 床（印刷した紙）
    ctx.fillStyle = L.paper; ctx.fillRect(ox, oy, W, H);
    ctx.strokeStyle = L.grid; ctx.lineWidth = 1;
    for (let i = 0; i <= cols * 2; i++) { const x = ox + i * ts / 2; ctx.beginPath(); ctx.moveTo(x, oy); ctx.lineTo(x, oy + H); ctx.stroke(); }
    for (let j = 0; j <= rows * 2; j++) { const y = oy + j * ts / 2; ctx.beginPath(); ctx.moveTo(ox, y); ctx.lineTo(ox + W, y); ctx.stroke(); }
    const R = rng(stage.no * 97 + 5);
    ctx.fillStyle = L.ink;
    for (let i = 0; i < W * H / 120; i++) { ctx.globalAlpha = 0.05 + R() * 0.08; ctx.fillRect(ox + R() * W, oy + R() * H, 1, 1); }
    ctx.globalAlpha = 1;
    // 内側の影（箱のふち）
    const sh = ts * 0.25;
    let g = ctx.createLinearGradient(0, oy, 0, oy + sh); g.addColorStop(0, 'rgba(0,0,0,.28)'); g.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = g; ctx.fillRect(ox, oy, W, sh);
    g = ctx.createLinearGradient(ox, 0, ox + sh, 0); g.addColorStop(0, 'rgba(0,0,0,.2)'); g.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = g; ctx.fillRect(ox, oy, sh, H);

    const map = stage.map;
    const isWall = (c, r) => r < 0 || c < 0 || r >= rows || c >= cols || map[r][c] === '#';
    // 文字は床の上に（下・上・左・右の順でさがす）
    // 横向きで 盤を 回して かくとき（lay.rot：1＝左へ・-1＝右へ）は 文字を 画面の上で まっすぐに し、画面の 下・上・左・右の順で さがす
    const rot = lay.rot || 0;
    const labelPos = (c, r) => {
      const dirs = rot === 1 ? [[-1, 0], [1, 0], [0, 1], [0, -1]] : rot === -1 ? [[1, 0], [-1, 0], [0, -1], [0, 1]] : [[0, 1], [0, -1], [-1, 0], [1, 0]];
      for (const [dc, dr] of dirs) {
        const cc = c + dc, rr = r + dr;
        if (!isWall(cc, rr) && map[rr][cc] === '.') return rot ? [dc * 0.66, dr * 0.75] : [dc * 0.75, dr * 0.66];
      }
      return rot ? [-rot * 0.62, 0] : [0, 0.62];
    };
    const upText = (text, x, y) => {
      if (!rot) { ctx.fillText(text, x, y); return; }
      ctx.save(); ctx.translate(x, y); ctx.rotate(rot * Math.PI / 2); ctx.fillText(text, 0, 0); ctx.restore();
    };
    // 印刷の文字と線
    ctx.fillStyle = L.ink; ctx.strokeStyle = L.ink; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      const ch = map[r][c]; const cx = ox + (c + 0.5) * ts, cy = oy + (r + 0.5) * ts;
      if (ch === 'S') {
        ctx.globalAlpha = 0.55; ctx.lineWidth = 1.5; ctx.setLineDash([3, 3]);
        ctx.beginPath(); ctx.arc(cx, cy, ts * 0.38, 0, 7); ctx.stroke(); ctx.setLineDash([]);
        ctx.font = `bold ${Math.round(ts * 0.2)}px sans-serif`; const lp = labelPos(c, r); upText('スタート', cx + lp[0] * ts, cy + lp[1] * ts);
        ctx.globalAlpha = 1;
      }
    }
    // 一方通行の床（矢印の印刷）
    const AR = { '>': 0, 'v': Math.PI / 2, '<': Math.PI, '^': -Math.PI / 2 };
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      const a = AR[map[r][c]]; if (a === undefined) continue;
      const x = ox + c * ts, y = oy + r * ts;
      ctx.fillStyle = 'rgba(80,150,200,.20)'; ctx.fillRect(x + 1, y + 1, ts - 2, ts - 2);
      ctx.save(); ctx.translate(x + ts / 2, y + ts / 2); ctx.rotate(a);
      ctx.strokeStyle = 'rgba(40,100,150,.75)'; ctx.lineWidth = Math.max(2, ts * 0.09); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      for (const o of [-0.16, 0.14]) { ctx.beginPath(); ctx.moveTo((o - 0.1) * ts, -0.22 * ts); ctx.lineTo((o + 0.12) * ts, 0); ctx.lineTo((o - 0.1) * ts, 0.22 * ts); ctx.stroke(); }
      ctx.restore();
      // 矢印の先の ふち（ここから先は 反対へ もどれない）
      ctx.fillStyle = 'rgba(40,100,150,.55)';
      const e = Math.max(2, ts * 0.06);
      if (map[r][c] === '>') ctx.fillRect(x + ts - e, y, e, ts);
      if (map[r][c] === '<') ctx.fillRect(x, y, e, ts);
      if (map[r][c] === 'v') ctx.fillRect(x, y + ts - e, ts, e);
      if (map[r][c] === '^') ctx.fillRect(x, y, ts, e);
    }
    // すべる床（~）：水色の氷の板と 光の すじ
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      if (map[r][c] !== '~') continue;
      const x = ox + c * ts, y = oy + r * ts;
      const ig = ctx.createLinearGradient(x, y, x + ts, y + ts); ig.addColorStop(0, '#e6f7ff'); ig.addColorStop(1, '#a9dcf2');
      ctx.fillStyle = ig; ctx.fillRect(x, y, ts + 0.5, ts + 0.5);
      ctx.strokeStyle = 'rgba(255,255,255,.9)'; ctx.lineWidth = Math.max(1.5, ts * 0.05); ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(x + ts * 0.2, y + ts * 0.45); ctx.lineTo(x + ts * 0.45, y + ts * 0.2);
      ctx.moveTo(x + ts * 0.5, y + ts * 0.8); ctx.lineTo(x + ts * 0.8, y + ts * 0.5); ctx.stroke();
    }
    // 重力が変わる床（R）：むらさきの板に 黄色の ななめじま＋ぐるっと回る 2本の矢印（かたむきが 反対になる しるし）
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      if (map[r][c] !== 'R') continue;
      const x = ox + c * ts, y = oy + r * ts, cx = x + ts / 2, cy = y + ts / 2;
      ctx.save(); ctx.beginPath(); ctx.rect(x, y, ts + 0.5, ts + 0.5); ctx.clip();
      ctx.fillStyle = '#8a3fc4'; ctx.fillRect(x, y, ts + 0.5, ts + 0.5);
      ctx.strokeStyle = 'rgba(255,214,60,.55)'; ctx.lineWidth = ts * 0.1;
      for (let k = -2; k < 4; k++) { ctx.beginPath(); ctx.moveTo(x + k * ts * 0.33, y); ctx.lineTo(x + k * ts * 0.33 + ts, y + ts); ctx.stroke(); }
      ctx.restore();
      ctx.strokeStyle = '#fff'; ctx.fillStyle = '#fff'; ctx.lineWidth = Math.max(1.5, ts * 0.08); ctx.lineCap = 'round';
      for (const a0 of [0, Math.PI]) {
        ctx.beginPath(); ctx.arc(cx, cy, ts * 0.24, a0 + 0.3, a0 + 2.6); ctx.stroke();
        const a = a0 + 2.6, hx = cx + Math.cos(a) * ts * 0.24, hy = cy + Math.sin(a) * ts * 0.24;
        ctx.beginPath(); ctx.moveTo(hx + Math.cos(a + 0.9) * ts * 0.12, hy + Math.sin(a + 0.9) * ts * 0.12);
        ctx.lineTo(hx + Math.cos(a - 0.7) * ts * 0.12, hy + Math.sin(a - 0.7) * ts * 0.12); ctx.lineTo(hx + Math.cos(a + 1.57) * ts * 0.14, hy + Math.sin(a + 1.57) * ts * 0.14); ctx.closePath(); ctx.fill();
      }
      ctx.strokeStyle = '#4a1670'; ctx.lineWidth = Math.max(1, ts * 0.04); ctx.strokeRect(x + 1, y + 1, ts - 2, ts - 2);
    }
    // バネ床（J）：緑の板に 銀の ばね（ジグザグ）
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      if (map[r][c] !== 'J') continue;
      const x = ox + c * ts, y = oy + r * ts, cx = x + ts / 2, cy = y + ts / 2;
      ctx.fillStyle = 'rgba(40,20,5,.2)'; ctx.beginPath(); ctx.arc(cx + ts * 0.05, cy + ts * 0.07, ts * 0.38, 0, 7); ctx.fill();
      ctx.fillStyle = '#3fae4a'; ctx.strokeStyle = '#1d5a23'; ctx.lineWidth = Math.max(1, ts * 0.04);
      ctx.beginPath(); ctx.arc(cx, cy, ts * 0.38, 0, 7); ctx.fill(); ctx.stroke();
      ctx.strokeStyle = '#eef2f5'; ctx.lineWidth = Math.max(1.5, ts * 0.07); ctx.lineJoin = 'round';
      ctx.beginPath(); for (let k = 0; k <= 6; k++) { const xx = cx - ts * 0.22 + k * ts * 0.0733, yy = cy + (k % 2 ? -1 : 1) * ts * 0.13; k ? ctx.lineTo(xx, yy) : ctx.moveTo(xx, yy); } ctx.stroke();
      ctx.fillStyle = '#fff'; ctx.font = `bold ${Math.round(ts * 0.16)}px sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      if (rot) upText('▲', cx + rot * ts * 0.26, cy); else ctx.fillText('▲', cx, cy - ts * 0.26);
    }
    // 動く床の道（= と L）：下が穴の みぞ＋レール
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      const ch = map[r][c]; if (ch !== '=' && ch !== 'L') continue;
      const x = ox + c * ts, y = oy + r * ts;
      const horiz = map[r][c - 1] === '=' || map[r][c + 1] === '=' || map[r][c - 1] === 'L' || map[r][c + 1] === 'L';
      ctx.fillStyle = '#120c08'; ctx.fillRect(x, y, ts + 0.5, ts + 0.5);
      ctx.fillStyle = 'rgba(255,255,255,.06)'; ctx.fillRect(x + ts * 0.1, y + ts * 0.1, ts * 0.8, ts * 0.8);
      ctx.strokeStyle = '#8d949c'; ctx.lineWidth = Math.max(1.5, ts * 0.06);
      ctx.beginPath();
      if (horiz) { ctx.moveTo(x, y + ts * 0.3); ctx.lineTo(x + ts, y + ts * 0.3); ctx.moveTo(x, y + ts * 0.7); ctx.lineTo(x + ts, y + ts * 0.7); }
      else { ctx.moveTo(x + ts * 0.3, y); ctx.lineTo(x + ts * 0.3, y + ts); ctx.moveTo(x + ts * 0.7, y); ctx.lineTo(x + ts * 0.7, y + ts); }
      ctx.stroke();
    }
    // 三角バンパー（1 ◤ 2 ◥ 3 ◣ 4 ◢）：ななめの面は 赤いゴムの帯
    const TRI = { '1': [[0, 0], [1, 0], [0, 1]], '2': [[0, 0], [1, 0], [1, 1]], '3': [[0, 0], [0, 1], [1, 1]], '4': [[1, 0], [1, 1], [0, 1]] };
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      const v = TRI[map[r][c]]; if (!v) continue;
      const pt = (q) => [ox + (c + q[0]) * ts, oy + (r + q[1]) * ts];
      ctx.fillStyle = 'rgba(40,20,5,.25)'; ctx.beginPath(); v.forEach((q, i) => { const [x, y] = pt(q); ctx[i ? 'lineTo' : 'moveTo'](x + ts * 0.08, y + ts * 0.1); }); ctx.fill();
      ctx.fillStyle = '#f2c14e'; ctx.strokeStyle = '#8a5a1a'; ctx.lineWidth = Math.max(1, ts * 0.04);
      ctx.beginPath(); v.forEach((q, i) => { const [x, y] = pt(q); ctx[i ? 'lineTo' : 'moveTo'](x, y); }); ctx.closePath(); ctx.fill(); ctx.stroke();
      for (let k = 0; k < 3; k++) { // ななめの辺
        const A = v[k], C = v[(k + 1) % 3]; if (A[0] === C[0] || A[1] === C[1]) continue;
        const [x0, y0] = pt(A), [x1, y1] = pt(C);
        ctx.strokeStyle = '#e0412c'; ctx.lineWidth = Math.max(3, ts * 0.14); ctx.lineCap = 'round';
        ctx.beginPath(); ctx.moveTo(x0 + (x1 - x0) * 0.08, y0 + (y1 - y0) * 0.08); ctx.lineTo(x1 - (x1 - x0) * 0.08, y1 - (y1 - y0) * 0.08); ctx.stroke();
        ctx.strokeStyle = 'rgba(255,255,255,.6)'; ctx.lineWidth = Math.max(1, ts * 0.04);
        ctx.beginPath(); ctx.moveTo(x0 + (x1 - x0) * 0.15, y0 + (y1 - y0) * 0.15); ctx.lineTo(x1 - (x1 - x0) * 0.15, y1 - (y1 - y0) * 0.15); ctx.stroke();
      }
    }
    // 壁の影
    ctx.fillStyle = 'rgba(40,20,5,.28)';
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) if (isWall(c, r)) ctx.fillRect(ox + c * ts + ts * 0.12, oy + r * ts + ts * 0.14, ts, ts);
    // 壁（木のブロック）
    // ひとつながりの板から切り出したように、木目を壁全体で続ける
    ctx.save(); ctx.beginPath();
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) if (isWall(c, r)) ctx.rect(ox + c * ts, oy + r * ts, ts + 0.5, ts + 0.5);
    ctx.clip();
    woodRect(ctx, ox, oy, W, H, L.wall, L.wallGrain, stage.no * 13 + 3, true);
    ctx.restore();
    // 壁のふちの明るい線・暗い線（床に面したところだけ）
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      if (!isWall(c, r)) continue;
      const x = ox + c * ts, y = oy + r * ts, e = Math.max(1.5, ts * 0.07);
      ctx.fillStyle = L.wallTop;
      if (!isWall(c, r - 1) && r > 0) ctx.fillRect(x, y, ts, e);
      if (!isWall(c - 1, r) && c > 0) ctx.fillRect(x, y, e, ts);
      ctx.fillStyle = 'rgba(0,0,0,.22)';
      if (!isWall(c, r + 1) && r < rows - 1) ctx.fillRect(x, y + ts - e, ts, e);
      if (!isWall(c + 1, r) && c < cols - 1) ctx.fillRect(x + ts - e, y, e, ts);
    }
    // 穴
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      const ch = map[r][c]; const cx = ox + (c + 0.5) * ts, cy = oy + (r + 0.5) * ts;
      if (ch === 'O') holeAt(ctx, cx, cy, ts * 0.42, L, 'pit');
      if (ch === 'G') {
        // ゴールの穴そのものは 光らせるので 毎回 drawGoal でかく（ここは文字だけ）
        ctx.fillStyle = L.ink; ctx.globalAlpha = 0.75; ctx.font = `bold ${Math.round(ts * 0.22)}px sans-serif`;
        const lp = labelPos(c, r); upText('ゴール', cx + lp[0] * ts, cy + lp[1] * ts); ctx.globalAlpha = 1;
      }
    }
  }

  // ゴールの穴：あざやかな緑の光（ゆっくり脈打つ）＋金のふち＋旗（色が見分けにくくても 形でわかる）。t＝秒
  function drawGoal(ctx, cx, cy, ts, t, L) {
    const r = ts * 0.45, pulse = 0.5 + 0.5 * Math.sin(t * Math.PI * 2 / 1.6);
    ctx.save();
    // 光
    const gr = r * (1.6 + 0.15 * pulse);
    const gg = ctx.createRadialGradient(cx, cy, r * 0.8, cx, cy, gr);
    gg.addColorStop(0, hexA(L.goal, 0.7 + 0.25 * pulse)); gg.addColorStop(1, hexA(L.goal, 0));
    ctx.fillStyle = gg; ctx.beginPath(); ctx.arc(cx, cy, gr, 0, 7); ctx.fill();
    // 穴の中（深い緑。落とし穴の黒とちがう）
    const g = ctx.createRadialGradient(cx - r * 0.2, cy - r * 0.25, r * 0.1, cx, cy, r);
    g.addColorStop(0, L.goalDeep); g.addColorStop(0.55, shade(L.goal, -0.15)); g.addColorStop(1, shade(L.goal, 0.25));
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy, r, 0, 7); ctx.fill();
    // 金のふち
    const rg = ctx.createLinearGradient(cx - r, cy - r, cx + r, cy + r);
    rg.addColorStop(0, L.goalHi); rg.addColorStop(0.45, L.goalRim); rg.addColorStop(1, shade(L.goalRim, -0.3));
    ctx.strokeStyle = rg; ctx.lineWidth = r * 0.3; ctx.beginPath(); ctx.arc(cx, cy, r, 0, 7); ctx.stroke();
    ctx.strokeStyle = 'rgba(0,0,0,.3)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(cx, cy, r * 1.16, 0, 7); ctx.stroke();
    // 旗（穴のまん中から立つ）
    const px = cx + ts * 0.04, top = cy - ts * 0.62, sway = Math.sin(t * 3) * ts * 0.02;
    ctx.lineCap = 'round';
    ctx.strokeStyle = '#3a2614'; ctx.lineWidth = Math.max(2, ts * 0.06);
    ctx.beginPath(); ctx.moveTo(px, cy + r * 0.1); ctx.lineTo(px, top); ctx.stroke();
    ctx.strokeStyle = '#fff'; ctx.lineWidth = Math.max(1, ts * 0.025);
    ctx.beginPath(); ctx.moveTo(px - ts * 0.01, cy); ctx.lineTo(px - ts * 0.01, top + ts * 0.02); ctx.stroke();
    ctx.fillStyle = '#ffd43b'; ctx.strokeStyle = '#7a4a00'; ctx.lineWidth = Math.max(1, ts * 0.03); ctx.lineJoin = 'round';
    ctx.beginPath(); ctx.moveTo(px, top); ctx.lineTo(px + ts * 0.42 + sway, top + ts * 0.13); ctx.lineTo(px, top + ts * 0.27); ctx.closePath();
    ctx.fill(); ctx.stroke();
    // 旗の星
    star(ctx, px + ts * 0.14, top + ts * 0.135, ts * 0.075, '#e0531f');
    ctx.fillStyle = '#ffe680'; ctx.beginPath(); ctx.arc(px, top, Math.max(1.5, ts * 0.04), 0, 7); ctx.fill();
    ctx.restore();
  }
  function star(ctx, x, y, R, col) {
    ctx.fillStyle = col; ctx.beginPath();
    for (let i = 0; i < 10; i++) {
      const a = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? R * 0.45 : R;
      i ? ctx.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr) : ctx.moveTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr);
    }
    ctx.closePath(); ctx.fill();
  }
  function hexA(hex, a) {
    const n = parseInt(hex.slice(1), 16);
    return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a.toFixed(3)})`;
  }

  // 点数の穴（取ったかどうかで変わるので毎回かく）
  function drawScoreHole(ctx, cx, cy, ts, pts, taken, L) {
    const r = ts * 0.3;
    ctx.save();
    if (taken) ctx.globalAlpha = 0.35;
    ctx.fillStyle = shade(L.paper === '#2f4b74' ? '#1b2c48' : '#e8dcc0', 0);
    ctx.beginPath(); ctx.arc(cx, cy, r, 0, 7); ctx.fill();
    const rg = ctx.createLinearGradient(cx - r, cy - r, cx + r, cy + r);
    rg.addColorStop(0, L.rimHi); rg.addColorStop(1, shade(L.rim, -0.3));
    ctx.strokeStyle = rg; ctx.lineWidth = ts * 0.07; ctx.beginPath(); ctx.arc(cx, cy, r, 0, 7); ctx.stroke();
    ctx.fillStyle = L.ink; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.font = `bold ${Math.round(ts * (pts >= 100 ? 0.24 : 0.28))}px sans-serif`;
    ctx.fillText(String(pts), cx, cy + 1);
    ctx.restore();
  }

  // スイッチ（乗ると扉が開く）。on＝押された
  function drawSwitch(ctx, cx, cy, ts, on, L) {
    const r = ts * 0.32;
    ctx.save();
    ctx.fillStyle = 'rgba(0,0,0,.22)'; ctx.beginPath(); ctx.arc(cx + r * 0.12, cy + r * 0.16, r * 1.05, 0, 7); ctx.fill();
    ctx.fillStyle = shade(L.rim, -0.2); ctx.beginPath(); ctx.arc(cx, cy, r * 1.05, 0, 7); ctx.fill();
    const g = ctx.createRadialGradient(cx - r * 0.3, cy - r * 0.35, r * 0.1, cx, cy, r);
    const base = on ? '#7fbf5a' : '#e0644a';
    g.addColorStop(0, shade(base, 0.45)); g.addColorStop(1, shade(base, -0.15));
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy + (on ? r * 0.08 : 0), r * (on ? 0.72 : 0.82), 0, 7); ctx.fill();
    ctx.restore();
  }

  // スイッチ扉（閉まっていると壁）。x,y＝マスの左上
  function drawDoor(ctx, x, y, ts, open, L) {
    ctx.save();
    if (open) {
      ctx.strokeStyle = shade(L.rim, -0.1); ctx.globalAlpha = 0.6; ctx.lineWidth = Math.max(1.5, ts * 0.05); ctx.setLineDash([ts * 0.12, ts * 0.08]);
      ctx.strokeRect(x + ts * 0.08, y + ts * 0.08, ts * 0.84, ts * 0.84);
    } else {
      ctx.fillStyle = 'rgba(40,20,5,.28)'; ctx.fillRect(x + ts * 0.12, y + ts * 0.14, ts, ts);
      const g = ctx.createLinearGradient(x, y, x + ts, y + ts);
      g.addColorStop(0, '#9a6a3e'); g.addColorStop(1, '#6e4524');
      ctx.fillStyle = g; ctx.fillRect(x, y, ts, ts);
      ctx.fillStyle = L.rim; // 真鍮の帯
      ctx.fillRect(x, y + ts * 0.2, ts, ts * 0.12); ctx.fillRect(x, y + ts * 0.68, ts, ts * 0.12);
      ctx.fillStyle = '#e0644a'; // スイッチと同じ色の印
      ctx.beginPath(); ctx.arc(x + ts / 2, y + ts / 2, ts * 0.12, 0, 7); ctx.fill();
      ctx.strokeStyle = 'rgba(0,0,0,.35)'; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, ts - 1, ts - 1);
    }
    ctx.restore();
  }

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
  }

  // キャラ。o = {lx, ly: 見ている向き(-1..1), mood: 'normal'|'happy'|'fall'|'jump', blink}
  function drawChara(ctx, x, y, r, L, o) {
    o = o || {};
    const lx = (o.lx || 0) * r * 0.16, ly = (o.ly || 0) * r * 0.16;
    // 玉の種類（o.ball）：木の玉は 案の色のまま。鉄・ゴム・氷は 色と しるしを かえる（顔と頭のしるしは 同じキャラ）
    const mat = o.ball && o.ball.color ? o.ball.id : null;
    if (mat) L = Object.assign({}, L, { ball: o.ball.color[0], ballDark: o.ball.color[1], ballLine: o.ball.color[2] });
    ctx.save();
    // からだ
    const g = ctx.createRadialGradient(x - r * 0.35, y - r * 0.4, r * 0.1, x, y, r);
    g.addColorStop(0, shade(L.ball, 0.45)); g.addColorStop(0.55, L.ball); g.addColorStop(1, L.ballDark);
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fill();
    ctx.strokeStyle = L.ballLine; ctx.lineWidth = Math.max(1, r * (mat === 'iron' ? 0.09 : 0.06)); ctx.stroke();
    if (mat === 'iron') { // 鉄：金属の光の帯と ねじの点
      ctx.save(); ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.clip();
      ctx.strokeStyle = 'rgba(255,255,255,.55)'; ctx.lineWidth = r * 0.16;
      ctx.beginPath(); ctx.arc(x, y, r * 0.78, Math.PI * 0.95, Math.PI * 1.45); ctx.stroke();
      ctx.restore();
      ctx.fillStyle = 'rgba(40,44,50,.6)';
      for (const a of [0.6, 2.55]) { ctx.beginPath(); ctx.arc(x + Math.cos(a) * r * 0.78, y + Math.sin(a) * r * 0.78, r * 0.06, 0, 7); ctx.fill(); }
    } else if (mat === 'rubber') { // ゴム：まわりに 明るい線（つなぎ目）
      ctx.strokeStyle = 'rgba(255,220,200,.75)'; ctx.lineWidth = r * 0.08;
      ctx.beginPath(); ctx.ellipse(x, y + r * 0.55, r * 0.88, r * 0.28, 0, 0.15, Math.PI - 0.15); ctx.stroke();
    } else if (mat === 'ice') { // 氷：すきとおった面と きらきら
      ctx.fillStyle = 'rgba(255,255,255,.35)';
      ctx.beginPath(); ctx.moveTo(x - r * 0.2, y - r * 0.95); ctx.lineTo(x + r * 0.55, y - r * 0.6); ctx.lineTo(x + r * 0.1, y - r * 0.3); ctx.closePath(); ctx.fill();
      ctx.fillStyle = '#fff';
      for (const [sx, sy, k] of [[0.62, 0.45, 0.13], [-0.7, 0.2, 0.09]]) {
        const px = x + sx * r, py = y + sy * r, s = r * k;
        ctx.beginPath(); ctx.moveTo(px, py - s * 2); ctx.lineTo(px + s * 0.5, py); ctx.lineTo(px, py + s * 2); ctx.lineTo(px - s * 0.5, py); ctx.closePath(); ctx.fill();
        ctx.beginPath(); ctx.moveTo(px - s * 2, py); ctx.lineTo(px, py + s * 0.5); ctx.lineTo(px + s * 2, py); ctx.lineTo(px, py - s * 0.5); ctx.closePath(); ctx.fill();
      }
    }
    // 頭のしるし
    if (L.feature === 'sprout') {
      ctx.fillStyle = '#6aa84f'; ctx.strokeStyle = '#3f6e2c'; ctx.lineWidth = Math.max(0.8, r * 0.04);
      ctx.beginPath(); ctx.moveTo(x, y - r * 0.92);
      ctx.quadraticCurveTo(x + r * 0.5, y - r * 1.45, x + r * 0.62, y - r * 1.05);
      ctx.quadraticCurveTo(x + r * 0.3, y - r * 0.85, x, y - r * 0.92); ctx.fill(); ctx.stroke();
    } else if (L.feature === 'brows') {
      ctx.strokeStyle = L.ballLine; ctx.lineWidth = Math.max(1, r * 0.09); ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(x - r * 0.05, y - r * 0.95); ctx.quadraticCurveTo(x + r * 0.2, y - r * 1.4, x + r * 0.35, y - r * 1.1); ctx.stroke();
    } else if (L.feature === 'bigeyes') {
      ctx.fillStyle = 'rgba(255,255,255,.9)'; ctx.beginPath(); ctx.arc(x + r * 0.05, y - r * 0.78, r * 0.13, 0, 7); ctx.fill();
    }
    // 顔：KYUPPO WORKS 共通リグ（js/kyuppo-rig.js）の 目・はな・口。ほっぺは リグの 色。リグが ないときは 前の 顔
    if (window.KyuppoRig) {
      rigFace(ctx, x + lx, y - r * 0.08 + ly, r, RIG_MOOD[o.blink && (o.mood || 'normal') === 'normal' ? 'blink' : (o.mood || 'normal')] || 'normal', L.feature !== 'brows');
      ctx.fillStyle = 'rgba(255,255,255,.55)';
      ctx.beginPath(); ctx.ellipse(x - r * 0.48, y - r * 0.5, r * 0.16, r * 0.09, -0.7, 0, 7); ctx.fill();
      ctx.restore();
      return;
    }
    const ex = r * 0.32, ey = -r * 0.08;
    ctx.fillStyle = '#2b1a10'; ctx.strokeStyle = '#2b1a10'; ctx.lineCap = 'round';
    ctx.lineWidth = Math.max(1, r * 0.1);
    const mood = o.mood || 'normal';
    for (const s of [-1, 1]) {
      const cx = x + s * ex + lx, cy = y + ey + ly;
      if (mood === 'fall') {
        ctx.beginPath(); ctx.moveTo(cx - r * 0.1, cy - r * 0.1); ctx.lineTo(cx + r * 0.1 * s, cy); ctx.lineTo(cx - r * 0.1, cy + r * 0.1);
        ctx.stroke();
      } else if (mood === 'happy') {
        ctx.beginPath(); ctx.arc(cx, cy + r * 0.05, r * 0.11, Math.PI * 1.1, Math.PI * 1.9); ctx.stroke();
      } else if (o.blink) {
        ctx.beginPath(); ctx.moveTo(cx - r * 0.1, cy); ctx.lineTo(cx + r * 0.1, cy); ctx.stroke();
      } else if (L.feature === 'bigeyes') {
        ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.ellipse(cx, cy, r * 0.19, r * 0.22, 0, 0, 7); ctx.fill();
        ctx.fillStyle = '#1d120b'; ctx.beginPath(); ctx.arc(cx + lx * 0.5, cy + ly * 0.5 + r * 0.03, r * 0.1, 0, 7); ctx.fill();
        ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(cx + lx * 0.5 - r * 0.03, cy + ly * 0.5 - r * 0.02, r * 0.035, 0, 7); ctx.fill();
      } else {
        ctx.fillStyle = '#2b1a10';
        ctx.beginPath(); ctx.ellipse(cx, cy, r * 0.085, r * (mood === 'jump' ? 0.13 : 0.11), 0, 0, 7); ctx.fill();
        ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(cx - r * 0.025, cy - r * 0.04, r * 0.03, 0, 7); ctx.fill();
      }
    }
    // ほっぺ
    if (L.feature !== 'brows') {
      ctx.fillStyle = 'rgba(240,110,110,.45)';
      for (const s of [-1, 1]) { ctx.beginPath(); ctx.ellipse(x + s * r * 0.55 + lx, y + r * 0.2 + ly, r * 0.13, r * 0.08, 0, 0, 7); ctx.fill(); }
    }
    // 口
    const mx = x + lx, my = y + r * 0.22 + ly;
    ctx.strokeStyle = '#2b1a10'; ctx.lineWidth = Math.max(1, r * 0.07);
    if (mood === 'fall' || mood === 'jump') {
      ctx.fillStyle = '#5a1e14'; ctx.beginPath(); ctx.ellipse(mx, my + r * 0.04, r * 0.08, r * 0.11, 0, 0, 7); ctx.fill();
    } else if (mood === 'happy' || L.feature === 'brows') {
      ctx.fillStyle = '#7a2a1c'; ctx.beginPath(); ctx.arc(mx, my - r * 0.02, r * 0.16, 0.1, Math.PI - 0.1); ctx.closePath(); ctx.fill();
    } else if (L.feature === 'bigeyes') {
      ctx.beginPath(); ctx.arc(mx, my + r * 0.04, r * 0.05, 0, 7); ctx.stroke();
    } else {
      ctx.beginPath(); ctx.arc(mx - r * 0.06, my, r * 0.06, 0.2, Math.PI - 0.2); ctx.stroke();
      ctx.beginPath(); ctx.arc(mx + r * 0.06, my, r * 0.06, 0.2, Math.PI - 0.2); ctx.stroke();
    }
    // つや
    ctx.fillStyle = 'rgba(255,255,255,.55)';
    ctx.beginPath(); ctx.ellipse(x - r * 0.48, y - r * 0.5, r * 0.16, r * 0.09, -0.7, 0, 7); ctx.fill();
    ctx.restore();
  }

  // ---- 仕かけ（毎回かく） ----
  // 磁石：M（引く）は赤い U の字、N（はね返す）は青。鉄球の時だけ 力の輪が 動く
  function drawMagnet(ctx, cx, cy, ts, pull, active, t) {
    const col = pull ? '#d8322a' : '#2f6fd0';
    ctx.save();
    if (active) { // 力のとどく輪（引く＝内へ・はね返す＝外へ 動く）
      for (let k = 0; k < 3; k++) {
        let f = ((t * 0.6 + k / 3) % 1); if (pull) f = 1 - f;
        ctx.strokeStyle = col; ctx.globalAlpha = 0.35 * (1 - Math.abs(f - 0.5) * 2) + 0.05; ctx.lineWidth = Math.max(1, ts * 0.04);
        ctx.beginPath(); ctx.arc(cx, cy, ts * (0.4 + f * 2.1), 0, 7); ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }
    ctx.fillStyle = 'rgba(0,0,0,.2)'; ctx.beginPath(); ctx.arc(cx + ts * 0.05, cy + ts * 0.07, ts * 0.36, 0, 7); ctx.fill();
    ctx.fillStyle = '#ece6d6'; ctx.strokeStyle = '#6b6258'; ctx.lineWidth = Math.max(1, ts * 0.04);
    ctx.beginPath(); ctx.arc(cx, cy, ts * 0.36, 0, 7); ctx.fill(); ctx.stroke();
    // U の字の磁石
    ctx.lineCap = 'butt'; ctx.strokeStyle = col; ctx.lineWidth = ts * 0.13;
    ctx.beginPath(); ctx.arc(cx, cy + ts * 0.02, ts * 0.17, 0, Math.PI); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(cx - ts * 0.17, cy + ts * 0.02); ctx.lineTo(cx - ts * 0.17, cy - ts * 0.16);
    ctx.moveTo(cx + ts * 0.17, cy + ts * 0.02); ctx.lineTo(cx + ts * 0.17, cy - ts * 0.16); ctx.stroke();
    ctx.strokeStyle = '#d9d9d9'; ctx.lineWidth = ts * 0.13;
    ctx.beginPath(); ctx.moveTo(cx - ts * 0.17, cy - ts * 0.16); ctx.lineTo(cx - ts * 0.17, cy - ts * 0.26);
    ctx.moveTo(cx + ts * 0.17, cy - ts * 0.16); ctx.lineTo(cx + ts * 0.17, cy - ts * 0.26); ctx.stroke();
    // しるし（引く ＝ ⇥⇤ ／ はね返す ＝ ⇤⇥）
    ctx.fillStyle = col; ctx.font = `bold ${Math.round(ts * 0.2)}px sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(pull ? '引' : '反', cx, cy - ts * 0.02);
    ctx.restore();
  }
  // 回る羽根：真ちゅうの棒（arms 本＝2 で1本の棒、4 で十字）と まん中の軸
  function drawFan(ctx, cx, cy, ts, ang, arms, len, L) {
    ctx.save(); ctx.lineCap = 'round';
    for (const [col, w, dx] of [['rgba(30,15,5,.25)', 0.2, 0.07], ['#7a4f22', 0.2, 0], ['#d9a441', 0.12, 0]]) {
      ctx.strokeStyle = col; ctx.lineWidth = ts * w;
      for (let k = 0; k < arms; k++) {
        const a = ang + k * Math.PI * 2 / arms;
        ctx.beginPath(); ctx.moveTo(cx + dx * ts, cy + dx * ts * 1.2); ctx.lineTo(cx + dx * ts + Math.cos(a) * len * ts, cy + dx * ts * 1.2 + Math.sin(a) * len * ts); ctx.stroke();
      }
    }
    ctx.fillStyle = '#5b3a1a'; ctx.beginPath(); ctx.arc(cx, cy, ts * 0.14, 0, 7); ctx.fill();
    ctx.fillStyle = '#f3d27a'; ctx.beginPath(); ctx.arc(cx, cy, ts * 0.07, 0, 7); ctx.fill();
    ctx.restore();
  }
  // ピストン：鉄の箱（マス x,y）から d の向きへ 押し板が ext（0〜1）出る
  function drawPiston(ctx, x, y, ts, d, ext, L) {
    ctx.save();
    const [dx, dy] = d, len = ext * 0.9 * ts;
    // 棒と押し板
    if (len > 0.5) {
      const cx = x + ts / 2 + dx * ts / 2, cy = y + ts / 2 + dy * ts / 2;
      ctx.fillStyle = '#9aa0a8';
      if (dx) ctx.fillRect(Math.min(cx, cx + dx * len), cy - ts * 0.08, Math.abs(len), ts * 0.16);
      else ctx.fillRect(cx - ts * 0.08, Math.min(cy, cy + dy * len), ts * 0.16, Math.abs(len));
      const hx = cx + dx * len, hy = cy + dy * len, pw = ts * 0.8, ph = ts * 0.16;
      ctx.fillStyle = '#c8492f'; ctx.strokeStyle = '#5a1d10'; ctx.lineWidth = Math.max(1, ts * 0.03);
      if (dx) { ctx.fillRect(hx - (dx > 0 ? ph : 0), hy - pw / 2, ph, pw); ctx.strokeRect(hx - (dx > 0 ? ph : 0), hy - pw / 2, ph, pw); }
      else { ctx.fillRect(hx - pw / 2, hy - (dy > 0 ? ph : 0), pw, ph); ctx.strokeRect(hx - pw / 2, hy - (dy > 0 ? ph : 0), pw, ph); }
    }
    // 鉄の箱
    const g = ctx.createLinearGradient(x, y, x + ts, y + ts); g.addColorStop(0, '#c3c8cf'); g.addColorStop(1, '#5e646c');
    ctx.fillStyle = g; ctx.fillRect(x, y, ts, ts);
    ctx.strokeStyle = '#33373d'; ctx.lineWidth = Math.max(1, ts * 0.05); ctx.strokeRect(x + 1, y + 1, ts - 2, ts - 2);
    // 黄と黒の しま（出る向きの 辺）
    ctx.save(); ctx.beginPath();
    const e = ts * 0.18;
    if (dx > 0) ctx.rect(x + ts - e, y, e, ts); else if (dx < 0) ctx.rect(x, y, e, ts); else if (dy > 0) ctx.rect(x, y + ts - e, ts, e); else ctx.rect(x, y, ts, e);
    ctx.clip(); ctx.fillStyle = '#f5c518'; ctx.fillRect(x, y, ts, ts);
    ctx.strokeStyle = '#222'; ctx.lineWidth = ts * 0.08;
    for (let k = -2; k < 6; k++) { ctx.beginPath(); ctx.moveTo(x + k * ts * 0.25, y); ctx.lineTo(x + k * ts * 0.25 + ts, y + ts); ctx.stroke(); }
    ctx.restore();
    // 向きの 三角
    ctx.fillStyle = '#2b2f35'; ctx.save(); ctx.translate(x + ts / 2, y + ts / 2); ctx.rotate(Math.atan2(dy, dx));
    ctx.beginPath(); ctx.moveTo(ts * 0.18, 0); ctx.lineTo(-ts * 0.1, -ts * 0.15); ctx.lineTo(-ts * 0.1, ts * 0.15); ctx.closePath(); ctx.fill(); ctx.restore();
    ctx.restore();
  }
  // 風（送風機 B）：風の範囲に うすい 水色の帯＋流れる線（向きと 長さが わかる）・送風機は 丸い あみの箱＋回る羽
  function drawWind(ctx, ox, oy, ts, bw, t) {
    const [dx, dy] = bw.d, n = bw.n;
    ctx.save();
    if (n > 0) {
      // 範囲：送風機の となりから n マス
      const x0 = ox + (dx < 0 ? bw.c - n : dx > 0 ? bw.c + 1 : bw.c) * ts, y0 = oy + (dy < 0 ? bw.r - n : dy > 0 ? bw.r + 1 : bw.r) * ts;
      const w = (dx ? n : 1) * ts, h = (dy ? n : 1) * ts;
      const g = ctx.createLinearGradient(x0 + (dx < 0 ? w : 0), y0 + (dy < 0 ? h : 0), x0 + (dx > 0 ? w : 0), y0 + (dy > 0 ? h : 0));
      g.addColorStop(0, 'rgba(120,200,255,.30)'); g.addColorStop(1, 'rgba(120,200,255,.06)');
      ctx.fillStyle = g; ctx.fillRect(x0, y0, w, h);
      // 流れる線（3本。風の向きへ 流れる）
      ctx.beginPath(); ctx.rect(x0, y0, w, h); ctx.clip();
      ctx.strokeStyle = 'rgba(255,255,255,.9)'; ctx.lineCap = 'round'; ctx.lineWidth = Math.max(1.5, ts * 0.06);
      const L = n * ts, seg = ts * 0.45;
      for (let k = 0; k < 3; k++) {
        const lane = (k + 0.5) / 3 * ts;
        for (let j = 0; j < n + 1; j++) {
          const s = ((t * 2.2 * ts + j * ts + k * ts * 0.37) % (L + ts)) - ts * 0.5;
          const a = Math.max(0, s), b = Math.min(L, s + seg);
          if (b <= a) continue;
          const px = (u) => dx ? (dx > 0 ? x0 + u : x0 + w - u) : x0 + lane, py = (u) => dy ? (dy > 0 ? y0 + u : y0 + h - u) : y0 + lane;
          ctx.globalAlpha = 0.35 + 0.5 * (1 - s / L);
          ctx.beginPath(); ctx.moveTo(px(a), py(a)); ctx.lineTo(px(b), py(b)); ctx.stroke();
        }
      }
      ctx.globalAlpha = 1;
    }
    ctx.restore();
    // 送風機の箱
    const x = ox + bw.c * ts, y = oy + bw.r * ts, cx = x + ts / 2, cy = y + ts / 2;
    ctx.save();
    const bg = ctx.createLinearGradient(x, y, x + ts, y + ts); bg.addColorStop(0, '#d7e2ea'); bg.addColorStop(1, '#6f8594');
    ctx.fillStyle = bg; ctx.fillRect(x, y, ts, ts);
    ctx.strokeStyle = '#2f3d48'; ctx.lineWidth = Math.max(1, ts * 0.05); ctx.strokeRect(x + 1, y + 1, ts - 2, ts - 2);
    ctx.fillStyle = '#243039'; ctx.beginPath(); ctx.arc(cx, cy, ts * 0.36, 0, 7); ctx.fill();
    ctx.fillStyle = '#bfe6ff';
    for (let k = 0; k < 3; k++) { const a = t * 9 + k * Math.PI * 2 / 3; ctx.beginPath(); ctx.ellipse(cx + Math.cos(a) * ts * 0.16, cy + Math.sin(a) * ts * 0.16, ts * 0.15, ts * 0.07, a, 0, 7); ctx.fill(); }
    ctx.fillStyle = '#e9f0f5'; ctx.beginPath(); ctx.arc(cx, cy, ts * 0.06, 0, 7); ctx.fill();
    // 吹き出し口（風の向きの辺に 水色の帯）
    ctx.fillStyle = '#5fc3f5'; const e = ts * 0.12, [dx2, dy2] = bw.d;
    if (dx2 > 0) ctx.fillRect(x + ts - e, y, e, ts); else if (dx2 < 0) ctx.fillRect(x, y, e, ts); else if (dy2 > 0) ctx.fillRect(x, y + ts - e, ts, e); else ctx.fillRect(x, y, ts, e);
    ctx.restore();
  }
  // ワープ：紫のうず（ペアは 同じ文字の色）
  const WARP_COL = { W: '#8e44ec', X: '#e0408a', Y: '#1aa6a6', Z: '#e08a1a' };
  function drawWarp(ctx, cx, cy, ts, t, id) {
    const col = WARP_COL[id] || '#8e44ec', r = ts * 0.4;
    ctx.save();
    const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, r); g.addColorStop(0, '#120624'); g.addColorStop(0.7, col); g.addColorStop(1, hexA(col, 0.2));
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy, r, 0, 7); ctx.fill();
    ctx.strokeStyle = 'rgba(255,255,255,.8)'; ctx.lineWidth = Math.max(1, ts * 0.04);
    for (let k = 0; k < 3; k++) {
      const a = t * 3 + k * Math.PI * 2 / 3;
      ctx.beginPath(); ctx.arc(cx, cy, r * 0.65, a, a + 1.4); ctx.stroke();
    }
    ctx.strokeStyle = col; ctx.lineWidth = Math.max(1.5, ts * 0.06); ctx.beginPath(); ctx.arc(cx, cy, r, 0, 7); ctx.stroke();
    ctx.fillStyle = '#fff'; ctx.font = `bold ${Math.round(ts * 0.22)}px sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(id, cx, cy + 1);
    ctx.restore();
  }
  // 開閉床：state 0＝閉じている（板）・0.5＝もうすぐ開く（点滅）・1＝開いている（穴）
  function drawTrap(ctx, cx, cy, ts, state, t, L) {
    const x = cx - ts / 2, y = cy - ts / 2;
    ctx.save();
    if (state === 1) { holeAt(ctx, cx, cy, ts * 0.42, L, 'pit'); }
    else {
      ctx.fillStyle = '#b98a54'; ctx.fillRect(x + ts * 0.06, y + ts * 0.06, ts * 0.88, ts * 0.88);
      ctx.strokeStyle = '#6b4520'; ctx.lineWidth = Math.max(1, ts * 0.04); ctx.strokeRect(x + ts * 0.06, y + ts * 0.06, ts * 0.88, ts * 0.88);
      ctx.beginPath(); ctx.moveTo(cx, y + ts * 0.06); ctx.lineTo(cx, y + ts * 0.94); ctx.stroke(); // 2枚の とびら
      if (state === 0.5 && Math.sin(t * 20) > 0) { ctx.fillStyle = 'rgba(230,60,30,.45)'; ctx.fillRect(x + ts * 0.06, y + ts * 0.06, ts * 0.88, ts * 0.88); }
    }
    // まわりの しま（開閉床の しるし）
    ctx.strokeStyle = '#e0531f'; ctx.setLineDash([ts * 0.12, ts * 0.08]); ctx.lineWidth = Math.max(1, ts * 0.04);
    ctx.strokeRect(x + ts * 0.03, y + ts * 0.03, ts * 0.94, ts * 0.94); ctx.setLineDash([]);
    ctx.restore();
  }

  // くずれる床：state 0＝石の板（ひび少し）・1＝ひびが広がって ゆれる・2＝穴（k＝くずれるまでの進み 0〜1）
  function drawCrumble(ctx, x, y, ts, state, k, t, L) {
    const cx = x + ts / 2, cy = y + ts / 2;
    ctx.save();
    if (state === 2) {
      holeAt(ctx, cx, cy, ts * 0.42, L, 'pit');
      ctx.fillStyle = '#8b7a66';
      for (const [a, b] of [[-0.38, -0.4], [0.32, -0.36], [-0.4, 0.3], [0.36, 0.38]]) { ctx.beginPath(); ctx.arc(cx + a * ts, cy + b * ts, ts * 0.05, 0, 7); ctx.fill(); }
      ctx.restore(); return;
    }
    const sh = state === 1 ? Math.sin(t * 60) * ts * 0.03 * (0.4 + k) : 0;
    ctx.translate(sh, 0);
    ctx.fillStyle = state === 1 ? '#b9a688' : '#c9b89c'; ctx.strokeStyle = '#6e5c46'; ctx.lineWidth = Math.max(1, ts * 0.04);
    ctx.fillRect(x + ts * 0.05, y + ts * 0.05, ts * 0.9, ts * 0.9); ctx.strokeRect(x + ts * 0.05, y + ts * 0.05, ts * 0.9, ts * 0.9);
    ctx.strokeStyle = '#4a3a2a'; ctx.lineWidth = Math.max(1, ts * (state === 1 ? 0.06 : 0.035)); ctx.lineJoin = 'round';
    ctx.beginPath(); ctx.moveTo(x + ts * 0.2, y + ts * 0.15); ctx.lineTo(x + ts * 0.42, y + ts * 0.45); ctx.lineTo(x + ts * 0.35, y + ts * 0.7); ctx.lineTo(x + ts * 0.5, y + ts * 0.88);
    ctx.moveTo(x + ts * 0.42, y + ts * 0.45); ctx.lineTo(x + ts * 0.75, y + ts * 0.35); ctx.lineTo(x + ts * 0.85, y + ts * 0.15);
    if (state === 1) { ctx.moveTo(x + ts * 0.42, y + ts * 0.45); ctx.lineTo(x + ts * 0.7, y + ts * 0.7); ctx.lineTo(x + ts * 0.9, y + ts * 0.75); ctx.moveTo(x + ts * 0.1, y + ts * 0.55); ctx.lineTo(x + ts * 0.35, y + ts * 0.7); }
    ctx.stroke();
    ctx.restore();
  }
  // 動く床：鉄の板（黄と黒の ふち・ねじ）。x,y＝左上
  function drawPlat(ctx, x, y, ts, L) {
    ctx.save();
    ctx.fillStyle = 'rgba(0,0,0,.35)'; ctx.fillRect(x + ts * 0.08, y + ts * 0.1, ts, ts);
    ctx.fillStyle = '#f5c518'; ctx.fillRect(x, y, ts, ts);
    ctx.save(); ctx.beginPath(); ctx.rect(x, y, ts, ts); ctx.clip();
    ctx.strokeStyle = '#222'; ctx.lineWidth = ts * 0.07;
    for (let k = -2; k < 6; k++) { ctx.beginPath(); ctx.moveTo(x + k * ts * 0.22, y); ctx.lineTo(x + k * ts * 0.22 + ts, y + ts); ctx.stroke(); }
    ctx.restore();
    const g = ctx.createLinearGradient(x, y, x + ts, y + ts); g.addColorStop(0, '#d5dae0'); g.addColorStop(1, '#8a929b');
    ctx.fillStyle = g; ctx.fillRect(x + ts * 0.12, y + ts * 0.12, ts * 0.76, ts * 0.76);
    ctx.strokeStyle = '#3c434b'; ctx.lineWidth = Math.max(1, ts * 0.04); ctx.strokeRect(x + 1, y + 1, ts - 2, ts - 2);
    ctx.fillStyle = '#5b636c';
    for (const [a, b] of [[0.22, 0.22], [0.78, 0.22], [0.22, 0.78], [0.78, 0.78]]) { ctx.beginPath(); ctx.arc(x + a * ts, y + b * ts, ts * 0.04, 0, 7); ctx.fill(); }
    ctx.restore();
  }

  const q = new URLSearchParams(location.search);
  const id = LOOKS[q.get('look')] ? q.get('look') : '1';
  window.MeiroLook = { LOOKS, id, L: LOOKS[id], RIG_MOOD, drawBoard, drawGoal, drawScoreHole, drawSwitch, drawDoor, drawChara, holeAt, shade, drawMagnet, drawFan, drawPiston, drawWind, drawWarp, drawTrap, drawCrumble, drawPlat, mix };
})();
