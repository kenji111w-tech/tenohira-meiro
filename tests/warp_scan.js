// ワープの出口の 確かめ（test_v1 V2）：全部の ワープに 4方向から 入り、出た あと react 秒は 何もせず その後 ブレーキ（反対に いっぱい 傾ける）。
// 出て within 秒の間に 穴（落とし穴・動く床の道・くずれた床）へ 落ちたら 記録。磁石・開閉床・矢印の橋（仕かけ）は 対象外
(args) => {
  const M = __meiro, G = M.G, P = M.P;
  [30, 50, 60].forEach((n) => { M.save.stages[n] = { best: 1, stars: 1 }; });
  const out = [];
  for (let si = 0; si < MEIRO_STAGES.length; si++) {
    const st = MEIRO_STAGES[si];
    if (!/[WXYZ]/.test(st.map.join(''))) continue;
    const balls = ['wood'].concat(st.no > 30 ? ['iron'] : [], st.no > 50 ? ['ice'] : [], st.no > 60 ? ['rubber'] : []);
    const ws = []; st.map.forEach((row, r) => [...row].forEach((ch, c) => { if ('WXYZ'.includes(ch)) ws.push({ ch, c, r }); }));
    for (const w of ws) for (const [dx, dy] of [[0, 1], [0, -1], [1, 0], [-1, 0]]) {
      const pch = (st.map[w.r - dy] || '')[w.c - dx];
      if (!pch || !'.abcSK~R'.includes(pch)) continue;
      for (const b of balls) for (const v of args.speeds) {
        M.startStage(si, b); G.phase = 'play'; G.paused = false; G.tutPending = null; G.doorsOpen = true;
        G.traps = []; G.magnets = [];  // 仕かけは 対象外
        G.x = w.c + 0.5 - dx * 0.6; G.y = w.r + 0.5 - dy * 0.6; G.vx = dx * v; G.vy = dy * v;
        let warped = -1, ex = null;
        for (let k = 0; k < 300; k++) {
          const t = warped < 0 ? 0 : (k - warped) / 120;
          let tx = dx * 0.2, ty = dy * 0.2;
          if (warped >= 0) {
            if (t < args.react) { tx = 0; ty = 0; }
            else { const s = Math.hypot(G.vx, G.vy); tx = s > 0.2 ? -G.vx / s : 0; ty = s > 0.2 ? -G.vy / s : 0; }
            const ar = { '>': 1, '<': 1, '^': 1, v: 1 }[st.map[Math.floor(G.y)][Math.floor(G.x)]];
            if (ar) break;  // 矢印の橋に のったら 対象外
          }
          G.tiltX = tx; G.tiltY = ty;
          const ox = G.x, oy = G.y; M.step(P.DT);
          if (warped < 0 && Math.hypot(G.x - ox, G.y - oy) > 0.8) { warped = k; ex = [Math.floor(G.x), Math.floor(G.y)]; }
          if (G.phase === 'fall') {
            if (warped >= 0 && (k - warped) / 120 <= args.within) out.push([st.no, w.ch + '(' + w.c + ',' + w.r + ')', '入る向き' + [dx, dy], b, v, '出口' + ex, '穴' + [Math.floor(G.fallAt.x), Math.floor(G.fallAt.y)], +((k - warped) / 120).toFixed(2)]);
            break;
          }
          if (G.phase !== 'play') break;
          if (warped >= 0 && (k - warped) / 120 > args.within) break;
        }
      }
    }
  }
  return out;
}
