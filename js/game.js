// 手のひら迷路 ver 1.2
(function () {
  'use strict';
  const STAGES = window.MEIRO_STAGES;
  const BALLS = window.MEIRO_BALLS;
  const ballById = (id) => BALLS.find((b) => b.id === id) || BALLS[0];
  const LOOK = window.MeiroLook;
  const L = LOOK.L;

  // ---- きまり（単位：マス・秒） ----
  const P = {
    DT: 1 / 120,          // 物理の刻み（固定）
    ACC: 7,               // いちばんかたむけたときの加速
    DAMP: 0.35,           // ころがりの抵抗
    VMAX: 7,
    R: 0.32,              // 玉の半径
    PIT_R: 0.42, GOAL_R: 0.45, SCORE_R: 0.3,
    PULL: 0.5,            // 玉の半径のこの割合まで穴にかかると吸いこまれはじめる
    PULL_ACC: 10,
    BOUNCE: 0.4,          // 壁ではね返る速さ（当たった速さの40%）
    JUMP_T: 0.5, JUMP_MINV: 3.0, JUMP_H: 0.5,
    MAX_DEG: 25,          // この角度で最大のかたむき
    DEAD_DEG: 2,          // まっすぐの基準から この角度までは かたむき0（遊び）
    KNEE_DEG: 2,          // 遊びの先 この幅で なめらかに立ち上がる（段差なし）
    CAL_MS: 1000,         // 面の開始前に 持っている姿勢を平均する時間
    DRAG_PX: 70,          // なぞる操作：この長さで最大のかたむき
    TAP_MS: 250, MOVE_PX: 12,
    ONEWAY_ACC: 8,        // 一方通行の床：上にいる間 矢印の向きに押す（いちばんかたむけた 7 より少し強い）
    SWITCH_R: 0.38,       // スイッチ：玉の中心がこの内に入ると 扉が開く
    // ---- 仕かけ（12/08 午後に 仕組み。31面から 面に出る） ----
    MAG_RANGE: 2.5,       // 磁石（M 引く／N はね返す）：この距離まで 鉄球に 力（中心で MAG_ACC、ふちで0）
    MAG_ACC: 14,
    MAG_CATCH: 0.3,       // 引く磁石の中心から この内に入ると くっついて 失敗（スタートへ）
    FAN_L: 1.3, FAN_HALF: 0.08, FAN_SPD: 1.4, FAN_KICK: 3, // 回る羽根（F 1本／+ 十字）：腕の長さ・太さの半分・回る速さ(rad/秒)・はじく速さ
    PISTON_T: 2.4, PISTON_V: 7, // ピストン（P）：1回り2.4秒（1.2秒休む→0.15秒で出る→0.45秒そのまま→0.6秒でもどる）・押し出す速さ
    ICE_GRIP: 0.35, ICE_DAMP: 0.02, // すべる床（~）：かたむきの効き 35%・抵抗 0.02
    BUMP_E: 1.0, BUMP_KICK: 5,  // 三角バンパー（1 2 3 4）：ななめの面で 当たった速さ×1.0 か 5 の大きいほうで はじく
    WARP_R: 0.3, WARP_OUT: 0.55, // ワープ（W X Y Z が2つずつ）：中心から0.3で ペアへ。出た穴から0.55はなれるまで もう一度は入らない
    TRAP_T: 3.0, TRAP_OPEN: 1.0, TRAP_WARN: 0.5, // 開閉床（T／t は半分ずれ）：3秒ごと 最後の1秒 穴が開く（その前0.5秒 点滅）
    // ---- 新しい仕かけ（12/10。31面から） ----
    SPRING_R: 0.3,        // バネ床（J）：中心から この内に入ると 自動で ジャンプ（ジャンプと同じ 0.5秒・最低 3マス/秒）
    PLAT_V: 1.6, PLAT_WAIT: 1.0, // 動く床（L＝床・= ＝床の通る道〔下は穴〕）：速さ（マス/秒）・はしで 止まる秒
    CRUMBLE_T: 0.4,       // くずれる床（C）：玉が 通りぬけて（中心が マスから出て）この秒のあと 穴になる
    DARK_SHOW: 2.0, DARK_FADE: 0.5, DARK_R: 3.0, // 暗やみ（面の dark: true）：最初の2秒は 全体を見せる・0.5秒で 暗くなる・見える半径（マス）
    // ---- 風（12/10 夜。71面から） ----
    KICK_MIN: 0.3, // 玉の kick（ゴム）：この速さ（マス/秒）より 強く 壁に 当たると 最低 kick で はね返る
    WIND_ACC: 8, WIND_LEN: 4, // 送風機（B）：となりの床の向きへ 4マス先まで（壁で止まる）風。押す強さ×玉の wind（木8＝いちばん傾けた7より強い）
  };
  const BUMPERS = { // 三角バンパー：三角の頂点（マスの中の位置）と ななめの面の外向き
    '1': { v: [[0, 0], [1, 0], [0, 1]], n: [1, 1] },   // ◤
    '2': { v: [[0, 0], [1, 0], [1, 1]], n: [-1, 1] },  // ◥
    '3': { v: [[0, 0], [0, 1], [1, 1]], n: [1, -1] },  // ◣
    '4': { v: [[1, 0], [1, 1], [0, 1]], n: [-1, -1] }, // ◢
  };
  const ARROWS = { '>': [1, 0], '<': [-1, 0], '^': [0, -1], 'v': [0, 1] };

  // ---- 保存 ----
  const SKEY = 'meiro.settings', VKEY = 'meiro.save';
  // 読みこみ：こわれた・古いデータでも 止まらないように、決まった項目だけ 同じ型のときに 使う（ちがえば はじめの値）
  const load = (k, d) => {
    try {
      const v = JSON.parse(localStorage.getItem(k) || '{}');
      if (v && typeof v === 'object' && !Array.isArray(v)) Object.keys(d).forEach((key) => {
        const a = v[key], b = d[key];
        if (a != null && typeof a === typeof b && Array.isArray(a) === Array.isArray(b) && !(typeof a === 'number' && !isFinite(a))) d[key] = a;
      });
    } catch (e) {}
    return d;
  };
  const settings = load(SKEY, { ctl: 'tilt', sens: 1, sound: true, music: true, level: true, ball: 'wood' });
  if (settings.ctl !== 'tilt' && settings.ctl !== 'drag') settings.ctl = 'tilt';
  settings.sens = Math.max(0.5, Math.min(2, settings.sens));
  const save = load(VKEY, { stages: {}, rev: 0 });
  const storeSettings = () => { try { localStorage.setItem(SKEY, JSON.stringify(settings)); } catch (e) {} };
  const storeSave = () => { try { localStorage.setItem(VKEY, JSON.stringify(save)); } catch (e) {} };
  // 面の作り直し（ver 1.1・12/23）：作り直した面（stages.js の MEIRO_STAGES_REV.redone）の 古い記録は 新しい面と 比べられないので、
  // その面の さいこう点・★2・★3・玉ごとの タイムだけ とり直しに する（1回だけ）。クリアの ★1 は 残す＝次の面・玉の 入手は そのまま。
  // 古い記録は 'meiro.save.r1' に 残す（残せなかったら 何も 変えずに 次の 起動で もう一度）。知らせは 面えらびに 1回（'meiro.notice'）
  const REV = window.MEIRO_STAGES_REV || { rev: 0, redone: {} };
  const NKEY = 'meiro.notice';
  const revNote = load(NKEY, { rev: 0, nos: [], seen: true });
  const storeNote = () => { try { localStorage.setItem(NKEY, JSON.stringify(revNote)); } catch (e) {} };
  (function migrateRev() {
    if (!(save.rev < REV.rev)) return;
    const nos = [];   // 前に 見た版より あとに 作り直した面 ぜんぶ（版を とばして 開いた人も もれなく）
    Object.keys(REV.redone).forEach((v) => { if (Number(v) > save.rev && Number(v) <= REV.rev) (REV.redone[v] || []).forEach((no) => { if (nos.indexOf(no) < 0) nos.push(no); }); });
    nos.sort((x, y) => x - y);
    const hit = nos.filter((no) => { const r = save.stages[no]; return r && typeof r === 'object' && ((Number(r.stars) & 7) || Number(r.best) > 0); });
    if (hit.length) {
      try {
        const AK = VKEY + '.r' + (REV.rev - 1);
        if (!localStorage.getItem(AK)) {
          const old = {}; hit.forEach((no) => { old[no] = save.stages[no]; });
          localStorage.setItem(AK, JSON.stringify({ rev: save.rev, stages: old }));
          if (!localStorage.getItem(AK)) return;
        }
      } catch (e) { return; }
      hit.forEach((no) => { save.stages[no] = { best: 0, stars: Number(save.stages[no].stars) & 1, bt: {} }; });
      revNote.rev = REV.rev; revNote.nos = hit; revNote.seen = false; storeNote();
    }
    save.rev = REV.rev; storeSave();
  })();
  const rec = (i) => {
    const r = save.stages[i + 1];
    if (!r || typeof r !== 'object') return { best: 0, stars: 0 };
    const bt = {}; // 玉ごとの 最高タイム（数でないものは すてる）
    if (r.bt && typeof r.bt === 'object') Object.keys(r.bt).forEach((b) => { const t = Number(r.bt[b]); if (r.bt[b] != null && isFinite(t) && t > 0) bt[b] = t; });
    return { best: Number(r.best) || 0, stars: Number(r.stars) & 7, bt };
  };
  // 操作の説明を見たか（move＝ころがす・jump＝ジャンプ）と 穴の前の吹き出しを出した回数
  const TKEY = 'meiro.tut';
  const tutSeen = load(TKEY, { move: false, jump: false, hints: 0 });
  const storeTut = () => { try { localStorage.setItem(TKEY, JSON.stringify(tutSeen)); } catch (e) {} };
  const HINT_MAX = 3;   // 穴の前の「タップで ジャンプ」吹き出しは 最初の3回だけ
  // 玉：unlock の面を クリアすると 使える。手に入った知らせ（＋ためしてみる）を 見たか
  const BKEY = 'meiro.balls';
  const ballSeen = load(BKEY, { seen: {} });
  const storeBalls = () => { try { localStorage.setItem(BKEY, JSON.stringify(ballSeen)); } catch (e) {} };
  const ballOpen = (b) => !b.unlock || !!(rec(b.unlock - 1).stars & 1);
  const openBalls = () => BALLS.filter(ballOpen);
  const unseenBall = () => BALLS.find((b) => b.unlock && ballOpen(b) && !ballSeen.seen[b.id]);

  // ---- 画面 ----
  const $ = (id) => document.getElementById(id);
  const screens = ['scrTitle', 'scrSelect', 'scrPlay'];
  const MUSIC = window.MeiroMusic;
  function show(id) {
    screens.forEach((s) => { $(s).hidden = s !== id; });
    if (id === 'scrTitle' && window.__meiro) refreshDaily();
    orientUI();
    if (id !== 'scrPlay') closeTut();
    // 音楽：タイトルと面えらびは title、遊ぶ画面は play（boss: true の面は戦いの曲 boss）。切りかえはクロスフェード
    MUSIC.setTrack(id === 'scrPlay' ? (G.stage && G.stage.boss ? 'boss' : 'play') : 'title');
    MUSIC.duck(false);
  }
  function overlay(id, on) { $(id).hidden = !on; if (id !== 'ovRotate' && typeof orientUI === 'function') orientUI(); }

  // ---- 音（WebAudio で短い音） ----
  let ac = null;
  function sfx(kind) {
    if (!settings.sound) return;
    try {
      if (!ac) ac = MUSIC.ctx();
      if (!ac) return;
      if (ac.state === 'suspended' && !document.hidden) ac.resume();
      const t = ac.currentTime;
      const tone = (f0, f1, dur, type, vol, at) => {
        const o = ac.createOscillator(), g = ac.createGain();
        o.type = type; o.frequency.setValueAtTime(f0, t + at); o.frequency.exponentialRampToValueAtTime(f1, t + at + dur);
        g.gain.setValueAtTime(vol, t + at); g.gain.exponentialRampToValueAtTime(0.001, t + at + dur);
        o.connect(g).connect(ac.destination); o.start(t + at); o.stop(t + at + dur + 0.02);
      };
      if (kind === 'jump') tone(300, 700, 0.15, 'square', 0.06, 0);
      if (kind === 'bump') tone(180, 90, 0.07, 'triangle', 0.12, 0);
      if (kind === 'coin') { tone(990, 990, 0.08, 'square', 0.05, 0); tone(1320, 1320, 0.15, 'square', 0.05, 0.07); }
      if (kind === 'fall') tone(500, 60, 0.5, 'sawtooth', 0.06, 0);
      if (kind === 'switch') { tone(440, 440, 0.06, 'square', 0.05, 0); tone(660, 880, 0.18, 'triangle', 0.08, 0.06); }
      if (kind === 'clunk') { tone(160, 70, 0.18, 'square', 0.1, 0); tone(900, 300, 0.06, 'triangle', 0.06, 0); }
      if (kind === 'warp') { tone(300, 1400, 0.22, 'sine', 0.08, 0); tone(600, 2000, 0.18, 'sine', 0.04, 0.05); }
      if (kind === 'boing') tone(260, 520, 0.12, 'triangle', 0.1, 0);
      if (kind === 'crumble') { tone(220, 60, 0.25, 'sawtooth', 0.05, 0); tone(120, 50, 0.2, 'square', 0.04, 0.05); }
      if (kind === 'goal') [523, 659, 784, 1047].forEach((f, i) => tone(f, f, 0.18, 'triangle', 0.1, i * 0.09));
    } catch (e) {}
  }

  // ころがる音（玉の roll：低い音だけ通す。鉄球の ゴロゴロ）。速さで 大きくなる
  const roll = { src: null, flt: null, gain: null, on: 0 };
  function rollSound() {
    const B = G.ball, want = settings.sound && B.roll && !$('scrPlay').hidden && G.phase === 'play' && !G.paused && G.air <= 0
      ? Math.min(1, Math.hypot(G.vx, G.vy) / 5) * 0.5 : 0;
    if (!want && !roll.src) return;
    try {
      if (!ac) ac = MUSIC.ctx();
      if (!ac || ac.state !== 'running') return;
      if (!roll.src) {
        const n = ac.sampleRate, buf = ac.createBuffer(1, n, n), d = buf.getChannelData(0);
        let v = 0; for (let i = 0; i < n; i++) { v = v * 0.97 + (Math.random() * 2 - 1) * 0.3; d[i] = v; } // こもった ざらざら
        roll.src = ac.createBufferSource(); roll.src.buffer = buf; roll.src.loop = true;
        roll.flt = ac.createBiquadFilter(); roll.flt.type = 'lowpass'; roll.flt.Q.value = 4;
        roll.gain = ac.createGain(); roll.gain.gain.value = 0;
        roll.src.connect(roll.flt).connect(roll.gain).connect(ac.destination); roll.src.start();
      }
      if (B.roll) roll.flt.frequency.setTargetAtTime(B.roll * (0.8 + want), ac.currentTime, 0.05);
      if (Math.abs(want - roll.on) > 0.01) { roll.gain.gain.setTargetAtTime(want, ac.currentTime, 0.06); roll.on = want; }
    } catch (e) {}
  }

  // ---- 遊びの状態 ----
  const G = {
    si: 0, stage: null, ball: BALLS[0], cols: 0, rows: 0, start: null, pits: [], goal: null, holes: [],
    arrows: [], switches: [], doors: [], doorsOpen: false,
    x: 0, y: 0, vx: 0, vy: 0, air: 0, z: 0,
    phase: 'idle', // idle / play / fall / goalin / clear
    paused: false, time: 0, pts: 0, anim: 0, falls: 0,
    tiltX: 0, tiltY: 0, sTiltX: 0, sTiltY: 0, // tilt＝盤の 向き・sTilt＝画面の 向き
    lookX: 0, lookY: 0, blinkT: 2,
    tut: null, tutPending: null,   // 操作の説明（phase 'tut' の間 玉は動かずタイムも止まる）
    bubbleT: 0, bubbleLife: false, // 穴の前の吹き出し（残り秒・この1回で もう出したか）
  };

  function parseStage(i, practice) {
    const st = practice || STAGES[i];
    G.si = practice ? -1 : i; G.stage = st; G.rows = st.map.length; G.cols = st.map[0].length;
    G.pits = []; G.holes = []; G.goal = null; G.arrows = []; G.switches = []; G.doors = [];
    G.magnets = []; G.fans = []; G.pistons = []; G.bumpers = []; G.warps = []; G.traps = []; G.ice = false;
    G.springs = []; G.plats = []; G.crumbles = []; G.voids = new Set(); G.rev = false; G.blowers = []; G.wind = new Map();
    st.map.forEach((row, r) => [...row].forEach((ch, c) => {
      const p = { x: c + 0.5, y: r + 0.5 };
      if (ch === 'S') G.start = p;
      if (ch === 'G') G.goal = p;
      if (ch === 'O') G.pits.push(p);
      if (ARROWS[ch]) G.arrows.push({ c, r, d: ARROWS[ch] });
      if (ch === 'K') G.switches.push(p);
      if (ch === 'D') G.doors.push({ c, r });
      if (ch === 'M' || ch === 'N') G.magnets.push(Object.assign(p, { pull: ch === 'M' }));
      if (ch === 'F' || ch === '+') G.fans.push(Object.assign(p, { arms: ch === 'F' ? 2 : 4 }));
      if (ch === 'P') G.pistons.push({ c, r });
      if (ch === 'B') G.blowers.push({ c, r });
      if (BUMPERS[ch]) G.bumpers.push({ c, r, b: BUMPERS[ch] });
      if ('WXYZ'.includes(ch)) G.warps.push(Object.assign(p, { id: ch }));
      if (ch === 'T' || ch === 't') G.traps.push(Object.assign(p, { off: ch === 't' ? P.TRAP_T / 2 : 0 }));
      if (ch === '~') G.ice = true;
      if (ch === 'J') G.springs.push(p);
      if (ch === 'C') G.crumbles.push(Object.assign(p, { c, r, state: 0, t: 0 }));
      if (ch === 'R') G.rev = true;
      if (ch === '=' || ch === 'L') G.voids.add(c + ',' + r);
      if (ch === 'L') G.plats.push({ c, r });
      if (ch === 'a' || ch === 'b' || ch === 'c') G.holes.push(Object.assign(p, { pts: { a: 10, b: 50, c: 100 }[ch], taken: false }));
    }));
    // ワープの ペア・ピストンの向き（となりの 床のほうへ出る）
    G.warps.forEach((w) => { w.to = G.warps.find((o) => o !== w && o.id === w.id) || w; });
    // 動く床：L から となりの = を まっすぐ たどった はしまで 往復（L は 道の はしに 置く）
    G.plats.forEach((pl) => {
      const at = (c, r) => (st.map[r] || '')[c];
      const horiz = at(pl.c + 1, pl.r) === '=' || at(pl.c - 1, pl.r) === '=';
      const [dx, dy] = horiz ? (at(pl.c + 1, pl.r) === '=' ? [1, 0] : [-1, 0]) : (at(pl.c, pl.r + 1) === '=' ? [0, 1] : [0, -1]);
      let n = 0; while (at(pl.c + dx * (n + 1), pl.r + dy * (n + 1)) === '=') n++;
      Object.assign(pl, { dx, dy, n, x: pl.c + 0.5, y: pl.r + 0.5, vx: 0, vy: 0 });
    });
    G.pistons.forEach((pp) => {
      const d = [[0, 1], [0, -1], [1, 0], [-1, 0]].find(([dx, dy]) => { const ch = (st.map[pp.r + dy] || '')[pp.c + dx]; return ch && ch !== '#' && ch !== 'P' && ch !== 'B'; });
      pp.d = d || [0, 1];
    });
    // 送風機：となりの床（下・上・右・左の順）の向きへ 風。WIND_LEN マス先まで・壁（# P B D）で止まる（穴の上も 吹く）
    G.blowers.forEach((bw) => {
      const at = (c, r) => (st.map[r] || '')[c];
      const d = [[0, 1], [0, -1], [1, 0], [-1, 0]].find(([dx, dy]) => { const ch = at(bw.c + dx, bw.r + dy); return ch && !'#PBD'.includes(ch); }) || [0, 1];
      let n = 0; while (n < P.WIND_LEN) { const ch = at(bw.c + d[0] * (n + 1), bw.r + d[1] * (n + 1)); if (!ch || '#PBD'.includes(ch)) break; n++; G.wind.set((bw.c + d[0] * n) + ',' + (bw.r + d[1] * n), d); }
      Object.assign(bw, { d, n });
    });
  }
  const isWall = (c, r) => {
    if (r < 0 || c < 0 || r >= G.rows || c >= G.cols) return true;
    const ch = G.stage.map[r][c];
    return ch === '#' || ch === 'P' || ch === 'B' || (ch === 'D' && !G.doorsOpen);
  };
  // 動く床の 位置（t 秒）：はしで PLAT_WAIT 止まる → n マス 進む → 止まる → もどる。dock：0＝はじめのはし・1＝先のはし・-1＝動いている
  function platAt(pl, t) {
    const tm = pl.n / P.PLAT_V, W = P.PLAT_WAIT, cyc = 2 * (W + tm), u = ((t % cyc) + cyc) % cyc;
    let s, dock = -1, rem = 0;
    if (u < W) { s = 0; dock = 0; rem = W - u; }
    else if (u < W + tm) s = (u - W) * P.PLAT_V;
    else if (u < 2 * W + tm) { s = pl.n; dock = 1; rem = 2 * W + tm - u; }
    else s = pl.n - (u - 2 * W - tm) * P.PLAT_V;
    return { x: pl.c + 0.5 + pl.dx * s, y: pl.r + 0.5 + pl.dy * s, s, dock, rem };
  }
  const onPlat = (pl, x, y) => Math.abs(x - pl.x) <= 0.5 && Math.abs(y - pl.y) <= 0.5;
  const tileAt = (x, y) => { const c = Math.floor(x), r = Math.floor(y); return r < 0 || c < 0 || r >= G.rows || c >= G.cols ? '#' : G.stage.map[r][c]; };

  // recal：面の開始・やりなおしのとき true（持っている姿勢を約1秒 平均して まっすぐの基準にする）
  //        落ちて戻ったときは false（基準はそのまま）
  function resetBall(recal) {
    G.x = G.start.x; G.y = G.start.y; G.vx = G.vy = 0; G.air = 0; G.z = 0;
    G.time = 0; G.pts = 0; G.bumps = 0; G.bumpAt = -1; G.anim = 0; G.holes.forEach((h) => { h.taken = false; }); G.doorsOpen = false;
    if (recal) { G.rotRecal = false; G.recalNext = false; }
    G.phase = 'play'; G.bubbleT = 0; G.bubbleLife = false; G.warpLock = null; G.springLock = null;
    G.crumbles.forEach((k) => { k.state = 0; k.t = 0; });
    G.plats.forEach((pl) => { const q = platAt(pl, 0); pl.x = q.x; pl.y = q.y; pl.vx = pl.vy = 0; });
    if (G.tut) { if (!G.tut.done) G.tutPending = G.tut.kind; closeTut(); } // 説明の途中でやりなおし → もう一度出す
    if (recal && settings.ctl === 'tilt' && (orient.ok || orient.listening)) {
      G.phase = 'ready';
      orient.calibrate(P.CAL_MS);
      toast('そのまま持っていてね', P.CAL_MS + 200);
    }
    hud();
  }

  // ballId：使う玉（省くと 前に えらんだ玉）。practice：玉を ためす場所（面ではない。記録しない）
  // daily：今日の1回（玉は 日ごとに 決まる。まだ 手に入れていない玉でも 使える。面の記録には 入れない・やりなおしなし）
  function startStage(i, ballId, practice, daily) {
    const b = ballById(ballId || settings.ball);
    G.ball = ballOpen(b) || practice || daily ? b : BALLS[0];
    if (!practice && !daily && ballId) { settings.ball = G.ball.id; storeSettings(); }
    parseStage(i, practice);
    G.daily = !!daily;
    $('btnRetry').hidden = G.daily; $('btnPauseRetry').hidden = G.daily;
    show('scrPlay'); ['ovClear', 'ovPause', 'ovSettings', 'ovBall', 'ovNewBall', 'ovDaily'].forEach((o) => overlay(o, false));
    G.falls = 0; G.paused = false;
    closeTut();
    G.tutPending = G.stage.tut && !tutSeen[G.stage.tut] ? G.stage.tut : null;
    if (settings.ctl === 'tilt') orient.begin();
    G.hintRaw = (G.daily ? '今日の1回 ' : '') + (G.ball.unlock && !practice ? '〔' + G.ball.name + '〕' : '') + (practice ? '' : G.stage.no + '．') + G.stage.name + '　' + G.stage.hint;
    $('playHint').textContent = G.hintRaw; // 横向きでは layout が 方向の ことばを 入れかえて 入れなおす
    layout(); resetBall(true); // 横向きでは ひとことの 長さで 盤の 置き場所が かわるので 先に 入れる
    if (G.phase !== 'ready' && !G.tutPending) toast(practice ? G.stage.name : G.stage.no + '．' + G.stage.name, 1200);
  }

  // ---- 物理（1刻み） ----
  function step(dt) {
    if (G.phase === 'fall' || G.phase === 'goalin') {
      if (G.paused) return;
      G.anim += dt;
      const tgt = G.phase === 'fall' ? G.fallAt : G.goal;
      G.x += (tgt.x - G.x) * Math.min(1, dt * 12); G.y += (tgt.y - G.y) * Math.min(1, dt * 12);
      if (G.phase === 'fall' && G.anim > 0.8) {
        G.falls++;
        if (G.recalNext) { G.recalNext = false; resetBall(true); } // 落ちている途中に 画面が 回った → 基準を とり直す
        else { resetBall(false); toast('もういちど！', 800); }
      }
      if (G.phase === 'goalin' && G.anim > 0.7) finish();
      return;
    }
    if (G.phase === 'ready' && !G.paused) {
      // まっすぐの基準をとっている間は 玉は動かない（タイムも進まない）
      G.anim += dt;
      orient.finishCal();
      const waiting = orient.ok ? !!orient.cal : G.anim < 0.5; // かたむきが来ない端末は 0.5 秒で始める
      if (!waiting || G.anim > P.CAL_MS / 1000 + 0.8) { orient.cal = null; G.phase = 'play'; G.anim = 0; }
      return;
    }
    if (G.phase === 'tut') { if (!G.paused) tutStep(dt); return; }
    if (G.phase === 'play' && !G.paused && G.tutPending) { openTut(G.tutPending); return; } // まっすぐの基準をとったあとで 説明
    if (G.phase !== 'play' || G.paused) return;
    G.time += dt;
    if (G.bubbleT > 0) G.bubbleT -= dt;
    let ax = 0, ay = 0;
    const B = G.ball;
    const onGround = G.air <= 0;
    const onIce = G.ice && onGround && tileAt(G.x, G.y) === '~';
    let pits = G.traps.length ? G.pits.concat(G.traps.filter(trapOpen)) : G.pits;
    if (G.crumbles.length) pits = pits.concat(G.crumbles.filter((k) => k.state === 2));
    // 動く床：のっている玉を いっしょに 運ぶ（玉の速さは 床に対しての速さ）
    for (const pl of G.plats) {
      const q = platAt(pl, G.time);
      if (onGround && onPlat(pl, G.x, G.y)) { G.x += q.x - pl.x; G.y += q.y - pl.y; }
      pl.vx = (q.x - pl.x) / dt; pl.vy = (q.y - pl.y) / dt; pl.x = q.x; pl.y = q.y;
    }
    if (onGround) {
      const grip = onIce ? P.ICE_GRIP * (B.slip || 1) : 1; // すべる床：かたむきが 効きにくい（玉の slip：氷の玉は もっと 効かない・ゴムは 効きやすい）
      const rev = G.rev && tileAt(G.x, G.y) === 'R' ? -1 : 1; // 重力が変わる床：かたむきの向きが 反対（左右・上下とも）
      ax = G.tiltX * B.acc * grip * rev; ay = G.tiltY * B.acc * grip * rev;
      // 一方通行の床：矢印の向きに押される（鉄球は 押されにくい）
      const ar = ARROWS[tileAt(G.x, G.y)];
      if (ar) { ax += ar[0] * P.ONEWAY_ACC * B.arrow; ay += ar[1] * P.ONEWAY_ACC * B.arrow; }
      // 穴に吸いこまれる力
      const pull = (h, R) => {
        const dx = h.x - G.x, dy = h.y - G.y, d = Math.hypot(dx, dy);
        if (d < R + P.R * P.PULL && d > 1e-4) { ax += dx / d * P.PULL_ACC; ay += dy / d * P.PULL_ACC; }
      };
      pits.forEach((h) => pull(h, P.PIT_R));
      pull(G.goal, P.GOAL_R);
    }
    // 磁石：鉄球だけ（M＝引く／N＝はね返す）。近いほど強い（空中でも）
    if (B.magnet) for (const m of G.magnets) {
      const dx = m.x - G.x, dy = m.y - G.y, d = Math.hypot(dx, dy);
      if (d >= P.MAG_RANGE || d < 1e-4) continue;
      const k = P.MAG_ACC * (1 - d / P.MAG_RANGE) * (m.pull ? 1 : -1);
      ax += dx / d * k; ay += dy / d * k;
    }
    // 風（送風機 B）：風の中は 地面でも 空中でも 押される（軽い玉ほど 強く。鉄球は ほとんど 動かない）
    if (G.wind.size) { const wd = G.wind.get(Math.floor(G.x) + ',' + Math.floor(G.y)); if (wd) { const k = P.WIND_ACC * (B.wind == null ? 1 : B.wind); ax += wd[0] * k; ay += wd[1] * k; } }
    G.vx += ax * dt; G.vy += ay * dt;
    const damp = onGround ? (onIce ? Math.min(B.damp, P.ICE_DAMP) : B.damp) : 0;
    const f = Math.exp(-damp * dt); G.vx *= f; G.vy *= f;
    const sp = Math.hypot(G.vx, G.vy);
    if (sp > B.vmax) { G.vx *= B.vmax / sp; G.vy *= B.vmax / sp; }
    const px = G.x, py = G.y;
    G.x += G.vx * dt; G.y += G.vy * dt;
    oneWayGates(px, py);
    machines();
    collide();
    // くずれる床：玉の中心が のると ひびが入り、マスから出て CRUMBLE_T 秒で 穴になる（落ちる・やり直すと もとにもどる）
    for (const k of G.crumbles) {
      const inside = Math.floor(G.x) === k.c && Math.floor(G.y) === k.r;
      if (k.state === 0 && inside && G.air <= 0) { k.state = 1; k.t = 0; }
      else if (k.state === 1 && inside) k.t = 0; // もどって のったら 数えなおし（出てから 0.4秒）
      else if (k.state === 1 && !inside) { k.t += dt; if (k.t >= P.CRUMBLE_T) { k.state = 2; sfx('crumble'); } }
    }
    if (G.air > 0) {
      G.air -= dt;
      G.z = G.air > 0 ? Math.sin(Math.PI * (1 - G.air / P.JUMP_T)) * P.JUMP_H : 0;
      if (G.air <= 0) {
        G.air = 0; G.z = 0;
        // 動く床に 着地：玉の速さは 床に対しての速さに（床に 運ばれる分を 引く）
        const pl = G.plats.find((q) => onPlat(q, G.x, G.y));
        if (pl) { G.vx -= pl.vx; G.vy -= pl.vy; }
      }
      return;
    }
    // 落とし穴（開いている開閉床も）・ゴール・点数の穴
    G.fallKind = 'pit';
    for (const h of pits) {
      if (Math.hypot(h.x - G.x, h.y - G.y) < P.PIT_R) { G.phase = 'fall'; G.fallAt = h; G.anim = 0; sfx('fall'); return; }
    }
    // 動く床の道（下は穴）：床に のっていないと 落ちる
    if (G.voids.size && G.voids.has(Math.floor(G.x) + ',' + Math.floor(G.y)) && !G.plats.some((pl) => onPlat(pl, G.x, G.y))) {
      G.phase = 'fall'; G.fallAt = { x: G.x, y: G.y }; G.anim = 0; sfx('fall'); return;
    }
    // 引く磁石の まん中に くっついたら 失敗（スタートへ）
    if (B.magnet) for (const m of G.magnets) {
      if (m.pull && Math.hypot(m.x - G.x, m.y - G.y) < P.MAG_CATCH) { G.phase = 'fall'; G.fallKind = 'magnet'; G.fallAt = m; G.anim = 0; sfx('clunk'); toast('磁石に くっついた！', 900); return; }
    }
    // ワープ：入ると ペアの穴から出る（速さは そのまま）。出た穴から はなれるまで もう一度は入らない
    if (G.warpLock && Math.hypot(G.warpLock.x - G.x, G.warpLock.y - G.y) > P.WARP_OUT) G.warpLock = null;
    for (const w of G.warps) {
      if (w !== G.warpLock && w.to !== w && Math.hypot(w.x - G.x, w.y - G.y) < P.WARP_R) {
        G.x = w.to.x; G.y = w.to.y; G.warpLock = w.to; sfx('warp'); break;
      }
    }
    // バネ床：のると 自動で ジャンプ（ジャンプと同じ）。はなれるまで もう一度は とばない
    if (G.springLock && Math.hypot(G.springLock.x - G.x, G.springLock.y - G.y) > 0.5) G.springLock = null;
    for (const s of G.springs) {
      if (s !== G.springLock && Math.hypot(s.x - G.x, s.y - G.y) < P.SPRING_R) { G.springLock = s; jump(true); sfx('boing'); return; }
    }
    jumpBubble();
    if (Math.hypot(G.goal.x - G.x, G.goal.y - G.y) < P.GOAL_R * 0.7) { G.phase = 'goalin'; G.anim = 0; sfx('goal'); return; }
    for (const h of G.holes) {
      if (!h.taken && Math.hypot(h.x - G.x, h.y - G.y) < P.SCORE_R) { h.taken = true; G.pts += h.pts; sfx('coin'); hud(); }
    }
    // スイッチ：ころがって乗ると 扉が全部開く（落ちる・やり直すと閉まる）
    if (!G.doorsOpen) for (const k of G.switches) {
      if (Math.hypot(k.x - G.x, k.y - G.y) < P.SWITCH_R) { G.doorsOpen = true; sfx('switch'); toast('扉が ひらいた！', 900); break; }
    }
  }

  // 一方通行の床：矢印の先の側から 矢印の床へは入れない（玉のふちが床のふちで止まる。ジャンプ中も同じ）
  function oneWayGates(px, py) {
    for (const a of G.arrows) {
      const [dx, dy] = a.d;
      if (dx) {
        if (G.y < a.r || G.y > a.r + 1) continue;
        const line = dx > 0 ? a.c + 1 + P.R : a.c - P.R; // 矢印の先の ふち（玉の半径ぶん外）
        if (dx > 0 && px >= line && G.x < line) { G.x = line; if (G.vx < 0) G.vx = -G.vx * G.ball.bounce; }
        if (dx < 0 && px <= line && G.x > line) { G.x = line; if (G.vx > 0) G.vx = -G.vx * G.ball.bounce; }
      } else {
        if (G.x < a.c || G.x > a.c + 1) continue;
        const line = dy > 0 ? a.r + 1 + P.R : a.r - P.R;
        if (dy > 0 && py >= line && G.y < line) { G.y = line; if (G.vy < 0) G.vy = -G.vy * G.ball.bounce; }
        if (dy < 0 && py <= line && G.y > line) { G.y = line; if (G.vy > 0) G.vy = -G.vy * G.ball.bounce; }
      }
    }
  }

  // 開閉床が 開いているか（3秒ごと 最後の1秒）。warn：もうすぐ開く（点滅）
  const trapPhase = (tr) => (G.time + tr.off) % P.TRAP_T;
  const trapOpen = (tr) => trapPhase(tr) >= P.TRAP_T - P.TRAP_OPEN;
  // ピストンの出ぐあい 0〜1 と 出ている途中か
  function pistonExt(t) {
    const u = t % P.PISTON_T;
    if (u < 1.2) return [0, false];
    if (u < 1.35) return [(u - 1.2) / 0.15, true];
    if (u < 1.8) return [1, false];
    return [1 - (u - 1.8) / 0.6, false];
  }
  const fanAngle = (f) => G.time * P.FAN_SPD;
  // 玉を 点 (qx,qy) から 押し出す（当たっていれば true）。mv＝当たった物の その点の速さ、kick＝はじく速さ
  function pushOut(qx, qy, rad, mvx, mvy, e, kick) {
    let dx = G.x - qx, dy = G.y - qy, d = Math.hypot(dx, dy);
    if (d >= rad) return false;
    if (d < 1e-6) { dx = mvx || 0; dy = mvy || -1; d = Math.hypot(dx, dy) || 1; }
    const nx = dx / d, ny = dy / d;
    G.x = qx + nx * rad; G.y = qy + ny * rad;
    const rvn = (G.vx - mvx) * nx + (G.vy - mvy) * ny;
    if (rvn < 0) { G.vx -= (1 + e) * rvn * nx; G.vy -= (1 + e) * rvn * ny; }
    const out = (G.vx - mvx) * nx + (G.vy - mvy) * ny;
    if (kick > out) { G.vx += (kick - out) * nx; G.vy += (kick - out) * ny; }
    return true;
  }
  const segClosest = (x, y, ax, ay, bx, by) => {
    const vx = bx - ax, vy = by - ay, l2 = vx * vx + vy * vy;
    const t = l2 ? Math.max(0, Math.min(1, ((x - ax) * vx + (y - ay) * vy) / l2)) : 0;
    return [ax + vx * t, ay + vy * t];
  };
  // 動く仕かけ：回る羽根・ピストン・三角バンパー
  function machines() {
    const B = G.ball;
    // 回る羽根（低い棒：ジャンプ中は 下を とおりすぎる）
    if (G.air <= 0) for (const f of G.fans) {
      const a0 = fanAngle(f);
      for (let k = 0; k < f.arms; k++) {
        const a = a0 + k * Math.PI * 2 / f.arms;
        const [qx, qy] = segClosest(G.x, G.y, f.x, f.y, f.x + Math.cos(a) * P.FAN_L, f.y + Math.sin(a) * P.FAN_L);
        const mvx = -(qy - f.y) * P.FAN_SPD, mvy = (qx - f.x) * P.FAN_SPD; // 棒の その点の速さ
        if (pushOut(qx, qy, P.R + P.FAN_HALF, mvx, mvy, B.bounce, P.FAN_KICK * B.push)) sfx('bump');
      }
    }
    // ピストン：となりの床へ 押し板が出る（押し板は 壁と同じ。出る途中に当たると 押し出される）
    if (G.pistons.length) {
      const [ext, moving] = pistonExt(G.time);
      if (ext > 0) for (const pp of G.pistons) {
        const [dx, dy] = pp.d, len = ext * 0.9;
        // 押し板の四角（マスの中 0.1〜0.9 の幅）
        let x0, x1, y0, y1;
        if (dx) { x0 = dx > 0 ? pp.c + 1 : pp.c - len; x1 = dx > 0 ? pp.c + 1 + len : pp.c; y0 = pp.r + 0.1; y1 = pp.r + 0.9; }
        else { y0 = dy > 0 ? pp.r + 1 : pp.r - len; y1 = dy > 0 ? pp.r + 1 + len : pp.r; x0 = pp.c + 0.1; x1 = pp.c + 0.9; }
        const qx = Math.max(x0, Math.min(G.x, x1)), qy = Math.max(y0, Math.min(G.y, y1));
        const inside = qx === G.x && qy === G.y;
        if (inside) { // 中に入りこんだ → 押し板の先へ
          if (dx) G.x = (dx > 0 ? x1 : x0) + dx * P.R; else G.y = (dy > 0 ? y1 : y0) + dy * P.R;
        }
        if (inside || pushOut(qx, qy, P.R, 0, 0, B.bounce, 0)) {
          const along = G.vx * dx + G.vy * dy, want = moving ? P.PISTON_V * B.push : 0;
          if (moving && along < want) { G.vx += (want - along) * dx; G.vy += (want - along) * dy; sfx('bump'); }
        }
      }
    }
    // 三角バンパー：ななめの面は 強く はじく・ほかの2辺は 木の壁と同じ
    for (const bp of G.bumpers) {
      if (Math.abs(G.x - bp.c - 0.5) > 1 || Math.abs(G.y - bp.r - 0.5) > 1) continue;
      const v = bp.b.v.map(([x, y]) => [bp.c + x, bp.r + y]);
      const nl = Math.SQRT1_2, hx = bp.b.n[0] * nl, hy = bp.b.n[1] * nl;
      // ななめの辺は 直角でない2頂点を結ぶ辺（法線と 同じ向きの側）
      let best = null;
      for (let k = 0; k < 3; k++) {
        const A = v[k], C = v[(k + 1) % 3];
        const [qx, qy] = segClosest(G.x, G.y, A[0], A[1], C[0], C[1]);
        const d = Math.hypot(G.x - qx, G.y - qy);
        const hyp = A[0] !== C[0] && A[1] !== C[1];
        if (!best || d < best.d) best = { d, qx, qy, hyp };
      }
      // 三角の中に入っていたら ななめの面の外へ
      const hypLine = v.filter((q, k) => { const C = v[(k + 1) % 3]; return q[0] !== C[0] && q[1] !== C[1]; })[0];
      const inTri = (() => { const sd = (p1, p2) => (G.x - p2[0]) * (p1[1] - p2[1]) - (p1[0] - p2[0]) * (G.y - p2[1]);
        const d1 = sd(v[0], v[1]), d2 = sd(v[1], v[2]), d3 = sd(v[2], v[0]);
        return !((d1 < 0 || d2 < 0 || d3 < 0) && (d1 > 0 || d2 > 0 || d3 > 0)); })();
      if (inTri) {
        const off = (G.x - hypLine[0]) * hx + (G.y - hypLine[1]) * hy; // 負＝中
        G.x += (P.R - off) * hx; G.y += (P.R - off) * hy;
        best = { d: P.R, hyp: true };
      } else if (best.d >= P.R) continue;
      if (best.hyp) {
        if (!inTri) { G.x = best.qx + (G.x - best.qx) / best.d * P.R; G.y = best.qy + (G.y - best.qy) / best.d * P.R; }
        const vn = G.vx * hx + G.vy * hy;
        const bk = B.bump || 1; // 玉の bump：ゴムは バンパーで はねすぎる
        const out = Math.max(vn < 0 ? -vn * P.BUMP_E * bk : 0, P.BUMP_KICK * B.push * bk);
        if (vn < out) { G.vx += (out - vn) * hx; G.vy += (out - vn) * hy; sfx('boing'); }
      } else pushOut(best.qx, best.qy, P.R, 0, 0, B.bounce, 0);
    }
  }

  function collide() {
    const c0 = Math.floor(G.x - P.R) , c1 = Math.floor(G.x + P.R), r0 = Math.floor(G.y - P.R), r1 = Math.floor(G.y + P.R);
    for (let r = r0; r <= r1; r++) for (let c = c0; c <= c1; c++) {
      if (!isWall(c, r)) continue;
      const px = Math.max(c, Math.min(G.x, c + 1)), py = Math.max(r, Math.min(G.y, r + 1));
      let dx = G.x - px, dy = G.y - py, d = Math.hypot(dx, dy);
      if (d >= P.R) continue;
      if (d < 1e-6) { dx = G.x - (c + 0.5); dy = G.y - (r + 0.5); d = Math.hypot(dx, dy) || 1; }
      const nx = dx / d, ny = dy / d;
      G.x = px + nx * P.R; G.y = py + ny * P.R;
      const vn = G.vx * nx + G.vy * ny;
      if (vn < 0) {
        // 玉の kick（ゴム）：当たると 必ず 少しは はね返る（壁に ぴたっと 止まれない）
        const out = Math.max(-vn * G.ball.bounce, G.ball.kick && vn < -P.KICK_MIN ? G.ball.kick : 0);
        G.vx += (out - vn) * nx; G.vy += (out - vn) * ny;
        if (vn < -1.5) {
          sfx('bump');
          // かべに ゴツン の数（見た目の評価だけに使う。かどで 2回 数えないよう 0.15秒は まとめる）
          if (G.phase === 'play' && G.time - G.bumpAt > 0.15) { G.bumps++; G.bumpAt = G.time; }
        }
      }
    }
  }

  function jump(spring) {
    if (G.phase === 'tut') { // 説明の中：その場で ぴょんと とぶ → できた！
      if (G.paused || G.air > 0 || G.tut.kind !== 'jump' || G.tut.done) return;
      G.vx = G.vy = 0; G.air = P.JUMP_T; sfx('jump'); tutDone();
      return;
    }
    if (G.phase !== 'play' || G.paused || G.air > 0) return;
    let sp = Math.hypot(G.vx, G.vy);
    if (sp < P.JUMP_MINV) {
      let dx = G.vx, dy = G.vy, d = sp;
      if (d < 0.2 && !spring) { dx = G.tiltX; dy = G.tiltY; d = Math.hypot(dx, dy); } // バネ床で 止まっていたら その場で とぶ
      if (d > 0.05 && (!spring || d >= 0.2)) { G.vx = dx / d * P.JUMP_MINV; G.vy = dy / d * P.JUMP_MINV; }
    }
    // 動く床の上で とぶ：床の 速さを 引きつぐ（空中は 運ばれないので、引きつがないと うしろに 着地して 落ちる）
    const pl = G.plats.find((q) => onPlat(q, G.x, G.y));
    if (pl) { G.vx += pl.vx; G.vy += pl.vy; }
    G.air = P.JUMP_T; if (!spring) sfx('jump');
  }

  // ---- 操作の説明（チュートリアル） ----
  // 面の tut（'move' / 'jump'）を初めて始めたとき、ゲームを止めて 図と言葉を出す。
  // 読むだけでは閉じない：実際に ころがす（かたむける／なぞる／矢印キー）・ジャンプ（タップ／スペース）をすると「できた！」→ 始まる。
  const ctlMode = () => (settings.ctl === 'tilt' && orient.ok ? 'tilt' : orient.hasTouch() ? 'drag' : 'pc');
  const FIG = {
    // 指がトンとタップ → 玉が穴をとびこえる
    jump: (pc) => `<svg viewBox="0 0 220 130">
      <rect x="4" y="96" width="212" height="12" rx="3" fill="#e8d6b0"/>
      <ellipse cx="110" cy="99" rx="22" ry="7" fill="#1e140c" stroke="#6b5440" stroke-width="3"/>
      <g class="tf-run"><g class="tf-hop"><circle cx="22" cy="86" r="11" fill="#f3e0b3" stroke="#8a6337" stroke-width="2.5"/>
        <circle cx="19" cy="84" r="1.8" fill="#2b1a10"/><circle cx="27" cy="84" r="1.8" fill="#2b1a10"/></g></g>
      ${pc ? `<g class="tf-key"><rect x="62" y="14" width="96" height="30" rx="7" fill="#fff8e8" stroke="#8e5a2b" stroke-width="3"/>
        <text x="110" y="35" text-anchor="middle" font-size="15" font-weight="bold" fill="#4a3424">スペース</text></g>`
      : `<circle class="tf-ripple" cx="110" cy="48" r="16" fill="none" stroke="#e0531f" stroke-width="3"/>
        <g class="tf-tap"><path d="M102 48 q8 6 16 0 v-34 q0-8-8-8 q-8 0-8 8 z" fill="#ffd9b8" stroke="#8a5a3a" stroke-width="2.5"/>
        <path d="M105 18 q5-4 10 0" fill="none" stroke="#8a5a3a" stroke-width="1.5"/></g>`}
    </svg>`,
    // 本体を左右に かたむける → 玉がころがる
    tilt: () => `<svg viewBox="0 0 220 130"><g class="tf-phone">
      <rect x="40" y="38" width="140" height="80" rx="12" fill="#d9a463" stroke="#8e5a2b" stroke-width="3"/>
      <rect x="52" y="48" width="116" height="60" rx="4" fill="#f7f0dd"/>
      <g class="tf-roll"><circle cx="110" cy="96" r="10" fill="#f3e0b3" stroke="#8a6337" stroke-width="2.5"/></g></g>
      <path d="M30 26 q80-30 160 0" fill="none" stroke="#e0531f" stroke-width="3" stroke-dasharray="6 5"/>
      <path d="M22 20 l10 10 l-14 2 z M198 20 l-10 10 l14 2 z" fill="#e0531f"/></svg>`,
    // 画面を なぞる（指を左右に すべらせる）
    drag: () => `<svg viewBox="0 0 220 130">
      <circle cx="110" cy="78" r="44" fill="none" stroke="rgba(80,50,30,.35)" stroke-width="2.5"/>
      <g class="tf-arrow"><path d="M60 78 h-16 M160 78 h16" stroke="#e0531f" stroke-width="3" stroke-linecap="round"/>
      <path d="M40 78 l10 -7 v14 z M180 78 l-10 -7 v14 z" fill="#e0531f"/></g>
      <g class="tf-slide"><circle cx="110" cy="78" r="9" fill="rgba(80,50,30,.4)"/>
      <path d="M102 76 q8 6 16 0 v-34 q0-8-8-8 q-8 0-8 8 z" fill="#ffd9b8" stroke="#8a5a3a" stroke-width="2.5"/></g></svg>`,
    // 矢印キー
    pc: () => `<svg viewBox="0 0 220 130">${[[95, 24, '▲'], [55, 68, '◀'], [95, 68, '▼'], [135, 68, '▶']].map(([x, y, t], i) =>
      `<g class="tf-arrow" style="animation-delay:${i * 0.3}s"><rect x="${x}" y="${y}" width="34" height="34" rx="6" fill="#fff8e8" stroke="#8e5a2b" stroke-width="3"/>
      <text x="${x + 17}" y="${y + 23}" text-anchor="middle" font-size="15" fill="#4a3424">${t}</text></g>`).join('')}</svg>`,
  };
  const TUT_TEXT = {
    move: {
      tilt: ['本体を かたむけると\nころがる！', 'かたむけた ほうへ 玉が ころがるよ。かたむけて みよう'],
      drag: ['画面を なぞると\nころがる！', '指を すべらせた向きに ころがるよ。なぞって みよう'],
      pc: ['矢印キーで ころがる！', 'マウスの ドラッグでも いいよ。矢印キーを 押して みよう'],
    },
    jump: {
      tilt: ['画面を タップすると\nジャンプ！', 'ジャンプで 穴を とびこえよう。画面を トンと タップして みよう'],
      drag: ['画面を タップすると\nジャンプ！', 'なぞっている時は ほかの指で トン。画面を タップして みよう'],
      pc: ['スペースキーで ジャンプ！', 'クリックでも とべるよ。ジャンプで 穴を とびこえよう。押して みよう'],
    },
  };
  function openTut(kind) {
    const mode = ctlMode();
    G.tutPending = null;
    G.tut = { kind, mode, done: false, hold: 0, t: 0 };
    G.phase = 'tut'; G.vx = G.vy = 0;
    let msg, sub;
    if (kind === 'ball') { // 玉を ためす場所：玉の絵と 特徴。ころがすと 始まる
      $('tutFig').innerHTML = ''; $('tutFig').appendChild(ballFig(G.ball, 110));
      msg = G.ball.name + '：' + G.ball.lines[0]; sub = hintDir(G.stage.hint, lay ? lay.rot : 0) + '。' + TUT_TEXT.move[mode][0].replace('\n', ' ');
    } else {
      $('tutFig').innerHTML = kind === 'jump' ? FIG.jump(mode === 'pc') : FIG[mode]();
      [msg, sub] = TUT_TEXT[kind][mode];
    }
    $('tutMsg').textContent = msg; $('tutSub').textContent = sub;
    $('tutDone').hidden = true; $('tut').classList.remove('done'); $('tut').hidden = false;
    $('tut').dataset.kind = kind; $('tut').dataset.mode = mode;
    if (kind === 'move') kyuSay('玉を ゴールの穴まで ころがそう');
    else if (kind === 'jump') kyuSay('穴は ジャンプで とびこえよう');
  }
  function tutStep(dt) {
    const T = G.tut;
    if (G.air > 0) { // その場ジャンプ
      G.air -= dt;
      G.z = G.air > 0 ? Math.sin(Math.PI * (1 - G.air / P.JUMP_T)) * P.JUMP_H : 0;
      if (G.air <= 0) { G.air = 0; G.z = 0; }
    }
    if (!T.done) {
      if (T.kind === 'move' || T.kind === 'ball') { // しっかり（3割以上）かたむけて 0.25 秒 → できた
        T.hold = Math.hypot(G.tiltX, G.tiltY) > 0.3 ? T.hold + dt : 0;
        G.lookX = G.tiltX; G.lookY = G.tiltY;
        if (T.hold > 0.25) tutDone();
      }
      return;
    }
    T.t += dt;
    if (T.t > 1.0 && G.air <= 0) { closeTut(); G.phase = 'play'; toast('スタート！', 700); }
  }
  function tutDone() {
    G.tut.done = true;
    if (G.tut.kind !== 'ball') { tutSeen[G.tut.kind] = true; storeTut(); }
    $('tutDone').hidden = false; $('tut').classList.add('done');
    sfx('coin');
  }
  function closeTut() {
    G.tut = null;
    const el = $('tut'); if (el) el.hidden = true;
  }
  // 穴の手前の「タップで ジャンプ」吹き出し：ジャンプを教えた面から先・最初の数回だけ・1回の挑戦で1度
  function jumpBubble() {
    if (G.bubbleLife || tutSeen.hints >= HINT_MAX || !G.stage.jumpHint) return;
    const sp = Math.hypot(G.vx, G.vy); if (sp < 0.8) return;
    for (const h of G.pits) {
      const dx = h.x - G.x, dy = h.y - G.y, d = Math.hypot(dx, dy);
      if (d < 1.6 && d > P.PIT_R + P.R && (dx * G.vx + dy * G.vy) / (d * sp) > 0.8) {
        G.bubbleLife = true; G.bubbleT = 1.8;
        tutSeen.hints++; storeTut();
        return;
      }
    }
  }

  // ---- ころがしの評価（表示だけ。★・点数・記録には 入れない） ----
  // なめらか：かべに ゴツン 2回まで かつ 目標タイム以内 / すいすい：6回まで かつ 目標の 1.4倍まで / ほかは ゴツゴツ
  const FEEL = { SMOOTH_BUMPS: 2, GOOD_BUMPS: 6, GOOD_TIME: 1.4 };
  function rollGrade(t, target, bumps) {
    const r = t / target;
    const k = bumps <= FEEL.SMOOTH_BUMPS && r <= 1 ? 'smooth' : bumps <= FEEL.GOOD_BUMPS && r <= FEEL.GOOD_TIME ? 'good' : 'rough';
    const d = Math.round(Math.abs(target - t) * 10) / 10;
    return { k, label: { smooth: 'なめらか', good: 'すいすい', rough: 'ゴツゴツ' }[k], bumps,
      text: 'かべに ゴツン ' + bumps + '回・' + (t <= target ? '目標より ' + d.toFixed(1) + '秒 はやい' : '目標より ' + d.toFixed(1) + '秒 おそい') };
  }
  function gradeHTML(g, id) {
    return '<span class="feel-grade feel-' + g.k + '" id="' + id + '"><b>' + g.label + '</b><small>' + g.text + '</small></span>';
  }

  // ---- クリア ----
  function finish() {
    G.phase = 'clear';
    if (G.stage.practice) { practiceDone(); return; }
    // タイムは 0.1秒に まるめて 使う（画面の「17.0 秒（目標 17 秒）」で ★2 が つかない ことが ないように）
    const st = G.stage, t = Math.round(G.time * 10) / 10;
    const before = openBalls().length;
    const timeBonus = Math.max(0, Math.floor(st.target - t)) * 50;
    const total = 1000 + timeBonus + G.pts;
    const stars = [true, t <= st.target, G.holes.every((h) => h.taken)];
    const mask = (stars[0] ? 1 : 0) | (stars[1] ? 2 : 0) | (stars[2] ? 4 : 0);
    const grade = rollGrade(t, st.target, G.bumps || 0);
    lastGrade = grade;
    if (G.daily) { dailyFinish(st, t, total, stars, grade); return; }
    const old = rec(G.si);
    const isBest = total > old.best;
    // 最高タイムは 玉ごとに（bt：{ wood: 7.6, iron: … }）
    const bt = Object.assign({}, old.bt || {});
    const prevT = bt[G.ball.id], ballBest = prevT == null || t < prevT;
    if (ballBest) bt[G.ball.id] = t;
    save.stages[G.si + 1] = { best: Math.max(old.best, total), stars: old.stars | mask, bt };
    storeSave();
    $('csTime').textContent = timeBonus; $('csHoles').textContent = G.pts; $('csTotal').textContent = total;
    $('clearStars').innerHTML = stars.map((s, i) => `<span class="${s ? 'pop' : 'off'}" style="animation-delay:${i * 0.25}s">★</span>`).join('');
    const lines = [
      'タイム ' + t.toFixed(1) + ' 秒（目標 ' + st.target + ' 秒）',
      '点数の穴 ' + G.holes.filter((h) => h.taken).length + '/' + G.holes.length,
      isBest ? 'さいこう点！' : 'さいこう点 ' + old.best,
      G.ball.name + 'の さいこうタイム ' + bt[G.ball.id].toFixed(1) + ' 秒' + (ballBest && prevT != null ? '（こうしん！）' : ''),
    ];
    $('clearInfo').innerHTML = gradeHTML(grade, 'clearFeel') + lines.join('<br>');
    lastResult = { mode: 'stage', no: st.no, name: st.name, ball: G.ball.id, time: t, target: st.target, score: total, stars: stars.filter(Boolean).length,
      holes: G.holes.filter((h) => h.taken).length, nholes: G.holes.length, newBest: isBest, date: KD.jstDate() };
    const last = G.si >= STAGES.length - 1;
    $('btnNext').disabled = last; $('btnNext').textContent = last ? 'つづきは じゅんびちゅう' : 'つぎの面';
    overlay('ovClear', true);
    kyuSay(stars.every(Boolean) ? 'かんぺき！ ころがし名人だね' : isBest ? 'ゴール！ さいこう点 こうしん！' : 'ゴール！ じょうずに ころがせたね');
    // 新しい玉が 手に入った → 知らせ（クリア画面の上に）
    // （0.9秒の間に「つぎの面」などで 先に知らせを 出していたら 出さない）
    if (openBalls().length > before && unseenBall()) setTimeout(() => { const nb = unseenBall(); if (nb && !$('ovClear').hidden && $('ovNewBall').hidden) showNewBall(nb); }, 900);
  }

  // ---- 今日の1回・結果を画像で保存 ----
  const KD = window.KyuDaily, DAILY = window.MEIRO_DAILY;
  const dailySlot = KD.slot(DAILY.KEY);
  let lastResult = null;
  function startDaily() {
    const r = dailySlot.today();
    if (r && r.done) { showDaily(r); return; }               // 今日は もう 記録ずみ → 結果を もう一度（画像の保存も できる）
    if (r && r.started) { kyuSay('今日の1回は もう あそんだよ。また あした'); refreshDaily(); return; }
    const d = DAILY.pick(KD.jstDate());
    dailySlot.start({ no: d.no, ball: d.ball });               // 始めた時点で 今日の1回は 使ったことに（とちゅうで やめても）
    startStage(d.no - 1, d.ball, null, true);
    toast('今日の1回 ' + d.no + '面・' + ballById(d.ball).name, 1600);
  }
  let lastGrade = null;
  function dailyFinish(st, t, total, stars, grade) {
    const r = dailySlot.finish({ score: total, time: t, stars: stars.filter(Boolean).length, no: st.no, ball: G.ball.id,
      holes: G.holes.filter((h) => h.taken).length, nholes: G.holes.length, target: st.target });
    showDaily(r, grade);
    kyuSay(r.stars === 3 ? '今日の1回 かんぺき！ また あした' : '今日の1回 ゴール！ また あした');
  }
  function showDaily(r, grade) {
    const st = STAGES[r.no - 1] || { name: '', target: r.target };
    lastResult = { mode: 'daily', no: r.no, name: st.name, ball: r.ball, time: r.time, target: r.target || st.target, score: r.score, stars: r.stars,
      holes: r.holes, nholes: r.nholes, date: r.date };
    $('dailyWhat').textContent = r.date.slice(5).replace('-', '/') + '　' + r.no + '面「' + st.name + '」・' + ballById(r.ball).name;
    $('dailyStars').innerHTML = [0, 1, 2].map((i) => `<span class="${i < r.stars ? 'pop' : 'off'}" style="animation-delay:${i * 0.25}s">★</span>`).join('');
    $('dailyScore').textContent = r.score;
    $('dailyInfo').innerHTML = (grade ? gradeHTML(grade, 'dailyFeel') : '') + 'タイム ' + Number(r.time).toFixed(1) + ' 秒（目標 ' + lastResult.target + ' 秒）<br>点数の穴 ' + r.holes + '/' + r.nholes + '<br>あしたは べつの面と玉だよ';
    overlay('ovDaily', true);
  }
  function refreshDaily() {
    const r = dailySlot.today(), b = $('btnDaily');
    b.classList.toggle('done', !!(r && r.started));
    $('dailySub').textContent = r && r.done ? '今日の記録 ' + r.score + '点・あしたまた' : r && r.started ? '今日は もう遊んだよ・あしたまた' : '日替わり・1日1回';
  }
  function makeCard() {
    const r = lastResult; if (!r) return null;
    const ball = ballById(r.ball);
    return KD.card({
      game: '手のひら迷路', mode: r.mode === 'daily' ? '今日の1回' : r.no + '面 クリア', date: r.date, score: r.score, unit: '点',
      stars: r.stars, starMax: 3, newBest: !!r.newBest,
      lines: [r.no + '面「' + r.name + '」・' + ball.name, 'タイム ' + Number(r.time).toFixed(1) + ' 秒（目標 ' + r.target + ' 秒）', '点数の穴 ' + r.holes + '/' + r.nholes],
      theme: { bg: '#F7F0DD', line: '#EADCBE', ink: '#4A3424', sub: '#7A5A3C' },
      art: (g, W, H) => { LOOK.drawChara(g, W - 130, H - 300, 100, L, { lx: 0.2, ly: 0.1, ball }); },
    });
  }
  function saveCard() {
    const c = makeCard(); if (!c) return;
    window.__meiroCard = c;
    KD.save(c, 'tenohira-meiro-' + lastResult.date + '-' + lastResult.score + '.png', '手のひら迷路', '手のひら迷路 ' + (lastResult.mode === 'daily' ? '今日の1回 ' : '') + lastResult.score + '点');
  }

  // ---- 玉えらび・新しい玉の知らせ・ためしてみる ----
  const ballFig = (b, size) => {
    const c = document.createElement('canvas'); const d = Math.min(3, window.devicePixelRatio || 1);
    c.width = c.height = Math.round(size * d); c.style.width = c.style.height = size + 'px';
    const x = c.getContext('2d'); x.scale(d, d);
    LOOK.drawChara(x, size / 2, size * 0.56, size * 0.36, L, { lx: 0.15, ly: 0.1, ball: b });
    return c;
  };
  let pickFor = 0;
  // 面を始める前に 玉をえらぶ（使える玉が1つなら 出さずに始める）。まだ見ていない新しい玉があれば 先に知らせる
  function choose(i) {
    const nb = unseenBall();
    if (nb) { showNewBall(nb, () => choose(i)); return; }
    if (openBalls().length < 2) { startStage(i, 'wood'); return; }
    pickFor = i;
    const st = STAGES[i], r = rec(i), list = $('ballList');
    $('ballTitle').textContent = st.no + '．' + st.name;
    list.innerHTML = '';
    BALLS.forEach((b) => {
      const open = ballOpen(b), btn = document.createElement('button');
      btn.className = 'ball-btn'; btn.dataset.ball = b.id; btn.disabled = !open;
      btn.setAttribute('aria-pressed', String(b.id === settings.ball));
      const t = r.bt && r.bt[b.id];
      btn.appendChild(ballFig(b, 54));
      const tx = document.createElement('span'); tx.className = 'bt';
      tx.innerHTML = open ? `<b>${b.name}</b><small>${b.lines[0]}</small><small class="rec">${t != null ? 'さいこう ' + t.toFixed(1) + ' 秒' : 'きろく なし'}</small>`
        : `<b>🔒 ？？？</b><small>${b.unlock}面を クリアすると 使える</small>`;
      btn.appendChild(tx);
      if (!open) btn.classList.add('locked');
      btn.addEventListener('click', () => { overlay('ovBall', false); startStage(pickFor, b.id); });
      list.appendChild(btn);
    });
    overlay('ovBall', true);
  }
  let newBallNext = null;
  function showNewBall(b, next) {
    ballSeen.seen[b.id] = true; storeBalls();
    newBallNext = next || null;
    $('nbFig').innerHTML = ''; $('nbFig').appendChild(ballFig(b, 96));
    $('nbName').textContent = b.name + 'が 手に入った！';
    $('nbLines').innerHTML = b.lines.map((l) => `<li>${l}</li>`).join('');
    $('btnNbTry').dataset.ball = b.id; $('btnNbTry').hidden = false; $('btnNbLater').textContent = 'あとで';
    overlay('ovNewBall', true); sfx('goal');
  }
  function practiceDone() {
    $('nbName').textContent = 'できた！'; $('nbFig').innerHTML = ''; $('nbFig').appendChild(ballFig(G.ball, 96));
    $('nbLines').innerHTML = `<li>${G.ball.name}は 面を始める前に えらべるよ</li><li>面によって 向き・不向きが あるよ</li>`;
    $('btnNbTry').hidden = true; $('btnNbLater').textContent = '面えらびへ';
    newBallNext = null; overlay('ovNewBall', true); sfx('coin');
  }

  // 画面の 回り（0・90・180・270 度）。古い iOS は window.orientation（-90 など）
  const screenAngle = () => {
    const so = window.screen && screen.orientation;
    const a = so && typeof so.angle === 'number' ? so.angle : typeof window.orientation === 'number' ? window.orientation : 0;
    return ((a % 360) + 360) % 360;
  };
  // ---- 入力：かたむけ（DeviceOrientation） ----
  const orient = {
    ok: false, asked: false, granted: false, beta: null, gamma: null, timer: 0, listening: false,
    base: null,   // まっすぐの基準 {b, g}（beta と gamma）
    cal: null,    // 基準をとっている途中 {until, n, sb, sg, b0}
    needsPermission() { return typeof DeviceOrientationEvent !== 'undefined' && typeof DeviceOrientationEvent.requestPermission === 'function'; },
    listen() {
      if (this.listening) return;
      this.listening = true;
      window.addEventListener('deviceorientation', (e) => {
        if (e.beta == null || e.gamma == null) return;
        this.beta = e.beta; this.gamma = e.gamma;
        if (!this.ok) { this.ok = true; if (!this.base && !this.cal) this.calibrate(600); }
        this.sample();
      });
    },
    hasTouch() { return (navigator.maxTouchPoints || 0) > 0 || 'ontouchstart' in window; },
    begin() {
      if (this.ok) return;
      if (!this.hasTouch()) return; // PC：かたむきは使わず ドラッグと矢印キー
      if (this.needsPermission() && !this.granted) {
        G.paused = true; overlay('ovPermit', true); return;
      }
      this.listen();
      clearTimeout(this.timer);
      this.timer = setTimeout(() => { if (!this.ok && settings.ctl === 'tilt' && !$('scrPlay').hidden) toast('かたむきが使えないので なぞる操作で遊べます', 2200); }, 1200);
    },
    async request() {
      try {
        const r = await DeviceOrientationEvent.requestPermission();
        this.granted = r === 'granted';
      } catch (e) { this.granted = false; }
      overlay('ovPermit', false); G.paused = false;
      if (this.granted) {
        this.listen();
        if (!$('scrPlay').hidden && (G.phase === 'play' || G.phase === 'ready')) resetBall(true); // 持っている姿勢を基準に
        else toast('かたむけて あそぼう', 1000);
      }
      else { settings.ctl = 'drag'; storeSettings(); toast('なぞる操作に しました', 1500); }
    },
    // ms ミリ秒のあいだ 持っている姿勢を平均して 基準にする
    calibrate(ms) { this.cal = { until: performance.now() + ms, n: 0, sb: 0, sg: 0, b0: this.beta }; this.sample(); },
    sample() {
      const c = this.cal; if (!c || this.beta == null) return;
      if (c.b0 == null) c.b0 = this.beta;
      let db = this.beta - c.b0; if (db > 180) db -= 360; if (db < -180) db += 360;
      c.sb += db; c.sg += this.gamma; c.n++;
      this.finishCal();
    },
    finishCal() {
      const c = this.cal; if (!c || performance.now() < c.until) return;
      if (c.n > 0) this.base = { b: c.b0 + c.sb / c.n, g: c.sg / c.n };
      this.cal = null;
    },
    // 「ここを まっすぐにする」：押した瞬間の姿勢を基準に
    setNow() { if (this.beta == null) return false; this.base = { b: this.beta, g: this.gamma }; this.cal = null; return true; },
    // 基準からのずれ（度）。x＝左右（gamma）、y＝前後（beta）
    offset() {
      if (!this.ok || !this.base || this.beta == null) return null;
      let db = this.beta - this.base.b; if (db > 180) db -= 360; if (db < -180) db += 360;
      const gx = this.gamma - this.base.g;
      // 画面が 横に 回っているとき（スマホの 自動回転）は 画面の 向きに 合わせる（beta・gamma は 本体の 縦向きの 軸）
      const a = screenAngle() * Math.PI / 180;
      if (!a) return { x: gx, y: db };
      const cs = Math.round(Math.cos(a)), sn = Math.round(Math.sin(a));
      return { x: gx * cs + db * sn, y: -gx * sn + db * cs }; // 90°＝本体を 左へ 回した（上が 左）：本体の右は 画面の上・本体の下は 画面の右
    },
    read() {
      this.finishCal();
      if (this.cal) return null;
      const o = this.offset(); if (!o) return null;
      return tiltCurve(o.x, o.y, P.MAX_DEG / settings.sens);
    },
  };
  // かたむき（度）→ 玉へのかたむき（-1〜1）。遊び DEAD_DEG まで0、KNEE_DEG の幅で 2次曲線で立ち上がり、その先はまっすぐ。
  // 値も かたむき方（微分）も つながっていて 段差がない。max 度で 1。
  function tiltCurve(dx, dy, max) {
    const d = Math.hypot(dx, dy), D = P.DEAD_DEG, W = P.KNEE_DEG;
    const g = (a) => (a <= D ? 0 : a < D + W ? (a - D) * (a - D) / (2 * W) : a - D - W / 2);
    if (d <= D) return { x: 0, y: 0 };
    const m = g(d) / g(Math.max(max, D + W + 0.1));
    const cl = (v) => Math.max(-1, Math.min(1, v));
    return { x: cl(dx / d * m), y: cl(dy / d * m) };
  }
  const tiltActive = () => settings.ctl === 'tilt' && orient.ok;
  const useDrag = () => settings.ctl === 'drag' || !orient.ok;

  // ---- 入力：さわる（なぞる・タップ）とキー（ブレーキはない：止まるのは 反対に かたむけるだけ） ----
  const ptrs = new Map();
  let dragTilt = null; // {x,y}
  const playEl = $('scrPlay');
  playEl.addEventListener('pointerdown', (e) => {
    if (e.target.closest('button') || e.target.closest('.overlay')) return;
    e.preventDefault();
    try { playEl.setPointerCapture(e.pointerId); } catch (_) {}
    ptrs.set(e.pointerId, { sx: e.clientX, sy: e.clientY, x: e.clientX, y: e.clientY, t0: performance.now(), role: 'pending' });
    sfx('none');
  });
  playEl.addEventListener('pointermove', (e) => {
    const p = ptrs.get(e.pointerId); if (!p) return;
    p.x = e.clientX; p.y = e.clientY;
    if (p.role === 'pending' && Math.hypot(p.x - p.sx, p.y - p.sy) > P.MOVE_PX) {
      const hasDrag = [...ptrs.values()].some((q) => q.role === 'drag');
      p.role = useDrag() && !hasDrag ? 'drag' : 'moved';
    }
  });
  const up = (e) => {
    const p = ptrs.get(e.pointerId); if (!p) return;
    ptrs.delete(e.pointerId);
    if (p.role === 'pending' && performance.now() - p.t0 < P.TAP_MS && e.type === 'pointerup') jump();
  };
  playEl.addEventListener('pointerup', up);
  playEl.addEventListener('pointercancel', up);
  playEl.addEventListener('contextmenu', (e) => e.preventDefault());

  const keys = {};
  let keyTilt = { x: 0, y: 0 };
  window.addEventListener('keydown', (e) => {
    if ($('scrPlay').hidden) return;
    if (e.target && e.target.closest && e.target.closest('.overlay')) return; // ひとやすみ・クリアの ボタンは スペース／エンターで 押せる
    keys[e.key] = true;
    if (e.key === ' ' || e.code === 'Space') { e.preventDefault(); if (!e.repeat) jump(); }
    if (e.key.startsWith('Arrow')) e.preventDefault();
    if (e.key === 'Escape') togglePause(true);
  });
  window.addEventListener('keyup', (e) => { keys[e.key] = false; });
  window.addEventListener('blur', () => { for (const k in keys) keys[k] = false; ptrs.clear(); });

  function readInput(dt) {
    let drag = null;
    for (const p of ptrs.values()) {
      if (p.role === 'drag') drag = p;
    }
    // キー：おしている間だけ ゆっくり傾く
    const kx = (keys.ArrowRight ? 1 : 0) - (keys.ArrowLeft ? 1 : 0), ky = (keys.ArrowDown ? 1 : 0) - (keys.ArrowUp ? 1 : 0);
    const ramp = (v, t) => (t === 0 ? v * Math.exp(-10 * dt) : Math.max(-1, Math.min(1, v + Math.sign(t - v) * Math.min(Math.abs(t - v), 4 * dt))));
    keyTilt.x = ramp(keyTilt.x, kx * Math.min(1, settings.sens)); keyTilt.y = ramp(keyTilt.y, ky * Math.min(1, settings.sens));
    let tx = 0, ty = 0;
    if (drag) {
      const m = P.DRAG_PX / settings.sens;
      tx = (drag.x - drag.sx) / m; ty = (drag.y - drag.sy) / m;
      const l = Math.hypot(tx, ty); if (l > 1) { tx /= l; ty /= l; }
      dragTilt = { sx: drag.sx, sy: drag.sy, x: drag.x, y: drag.y };
    } else dragTilt = null;
    if (!drag) {
      if (kx || ky || Math.abs(keyTilt.x) > 0.01 || Math.abs(keyTilt.y) > 0.01) { tx = keyTilt.x; ty = keyTilt.y; }
      else if (settings.ctl === 'tilt') { const o = orient.read(); if (o) { tx = o.x; ty = o.y; } }
    }
    // ここまでは 画面の上での 向き（右・下が ＋）。盤を 回して かいているときは 盤の 向きに なおす（物理は 盤の 座標のまま）
    G.sTiltX = tx; G.sTiltY = ty;
    const [bx, by] = vecBoard(tx, ty);
    G.tiltX = bx; G.tiltY = by;
  }

  // ---- 描画 ----
  const cv = $('cv'), ctx = cv.getContext('2d');
  const boardCv = document.createElement('canvas'), bctx = boardCv.getContext('2d');
  let lay = null, dpr = 1;
  // 盤の 向き（ver 1.1）：横向きでは 盤を 90° 回して 横長に かく。盤は 本体に くっついている（自動回転を 切ったときと 同じ見え方）：
  //   画面 90°（本体を 左へ 回した＝本体の上が 画面の左）→ 盤も 左へ 回す（ゴール側が 左）。270°（本体の上が 右）→ 右へ（ゴール側が 右）。
  //   ほかの 横長（PC の 窓など 0°）は 左へ。物理（地図の座標）は そのままで、かくときと 入力だけ 変える。
  //   rot：0＝そのまま／1＝左へ 回す（盤の上 → 画面の左）／-1＝右へ 回す（盤の上 → 画面の右）
  const boardRot = () => (isLand() ? (screenAngle() === 270 ? -1 : 1) : 0);
  // 盤の座標（px）→ 画面（px）の 行列 [a, b, c, d, e, f]（X = a x + c y + e, Y = b x + d y + f）
  const rotMat = (rot, sw, sh) => (rot === 1 ? [0, -1, 1, 0, 0, sh] : rot === -1 ? [0, 1, -1, 0, sw, 0] : [1, 0, 0, 1, 0, 0]);
  const toScr = (x, y) => { const m = lay.m; return [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]]; };
  const vecScr = (x, y) => { const m = lay ? lay.m : [1, 0, 0, 1]; return [m[0] * x + m[2] * y, m[1] * x + m[3] * y]; };
  const vecBoard = (X, Y) => { const m = lay ? lay.m : [1, 0, 0, 1]; return [m[0] * X + m[1] * Y, m[2] * X + m[3] * Y]; };
  const HINT_FONT = 12, HINT_LH = 17;
  let measureCtx = null;
  // ひとことを 幅 width に 入れたときの 行の数
  function hintLines(text, width) {
    if (!text) return 0;
    if (!measureCtx) measureCtx = document.createElement('canvas').getContext('2d');
    measureCtx.font = `${HINT_FONT}px ${getComputedStyle(document.body).fontFamily}`;
    let n = 1, cur = 0;
    for (const ch of text) { const cw = measureCtx.measureText(ch).width; if (cur + cw > width) { n++; cur = cw; } else cur += cw; }
    return n + 1; // ことばの 切れ目で 折り返すぶん 1行 よけいに みる
  }
  // ---- ひとことの 方向の ことば（12/11 案B）：横向きで 盤が 回ったら 画面の上の 向きに 入れかえる ----
  // rot 1（画面 90°・ゴール側が 左）：盤の 上→左・右→上・下→右・左→下／rot -1（270°）：上→右・右→下・下→左・左→上
  // 方向で ない 語は そのまま：「橋の上」「氷の上へ」（の＋上＝〜の 上に のる）・「風上」「地下」「以上」（漢字の つづき）・
  // 「上る」「上がる」（あとが 助詞で ない）・「上の段」。「左右」「上下」は 入れかわる（左右↔上下）。「右上」などは 両方 回して「左上」の 形に
  const DIR_TURN = { 1: { 上: '左', 右: '上', 下: '右', 左: '下' }, '-1': { 上: '右', 右: '下', 下: '左', 左: '上' } };
  const DIR_RE = /(右上|左上|右下|左下|上下|左右|上|下|左|右)(?=へ|から|の|は|に|で|が|も|を|側|、|。|・|）|\)|\s|$)/g;
  function hintDir(text, rot) {
    const T = DIR_TURN[rot];
    if (!T || !text) return text || '';
    return text.replace(DIR_RE, (w, _m, at, all) => {
      const prev = all[at - 1] || '';
      if (/[\u4e00-\u9fff々ァ-ヶー]/.test(prev)) return w; // 風上・地下・以上 など
      if (w === '上' && prev === 'の') return w; // 橋の上・矢印の上で・氷の上へ（〜に のる）
      if ((w === '上' || w === '下') && all.startsWith('の段', at + 1)) return w; // 上の段
      if (w === '上下' || w === '左右') return w === '上下' ? '左右' : '上下';
      if (w.length === 2) { // 右上 など：横（左・右）＋たて（上・下）の 順に
        const a = T[w[0]], b = T[w[1]];
        return /[左右]/.test(a) ? a + b : b + a;
      }
      return T[w];
    });
  }
  function layout() {
    if (!G.stage) return;
    const wrap = $('stageWrap'), hint = $('playHint');
    const rot = boardRot();
    if (G.hintRaw != null) hint.textContent = hintDir(G.hintRaw, rot);
    hint.removeAttribute('style');
    const sw = wrap.clientWidth, sh = wrap.clientHeight;
    dpr = Math.min(3, window.devicePixelRatio || 1);
    cv.width = Math.round(sw * dpr); cv.height = Math.round(sh * dpr);
    // 画面の上での 盤の 大きさ（マスの数。回すと 列と行が 入れかわる）
    const nx = rot ? G.rows : G.cols, ny = rot ? G.cols : G.rows;
    let ts = Math.floor(Math.min(sw / (nx + 1.3), sh / (ny + 1.3)));
    let area = { l: 0, t: 0, w: sw, h: sh };
    if (rot) {
      // 横向き：盤を いちばん大きく。ひとこと（面の名前）は 盤の 右か 下の あまりに（入らなければ 盤を 少し 小さく）
      const text = hint.textContent, ts0 = ts, wl = wrap.offsetLeft, wt = wrap.offsetTop;
      let put = null;
      for (let t = ts0; t >= Math.floor(ts0 * 0.75) && !put; t--) {
        ts = t;
        const bw = Math.ceil((nx + 1.3) * t), bh = Math.ceil((ny + 1.3) * t);
        const rw = Math.min(200, sw - bw), rb = sh - bh;
        if (rw >= 72 && hintLines(text, rw - 14) * HINT_LH <= sh - 8) {
          area = { l: 0, t: 0, w: sw - rw, h: sh }; put = [sw - rw, 0, rw, sh, 'right'];
          break;
        }
        const hw = Math.min(sw, 640), nl = hintLines(text, hw - 16), hh = nl * HINT_LH + 4;
        if (hh <= rb) { area = { l: 0, t: 0, w: sw, h: sh - hh }; put = [Math.round((sw - hw) / 2), sh - hh, hw, hh, 'bottom']; }
      }
      if (put) {
        Object.assign(hint.style, { left: (put[0] + wl) + 'px', top: (put[1] + wt) + 'px', width: put[2] + 'px', height: put[3] + 'px' });
        hint.dataset.at = put[4];
      } else { ts = ts0; hint.dataset.at = 'none'; }
    } else delete hint.dataset.at;
    const fw = ts * 0.6;
    // 画面の上での 盤（わくを のぞく）の 位置
    const bwS = nx * ts, bhS = ny * ts;
    const left = Math.round(area.l + (area.w - bwS) / 2), top = Math.round(area.t + (area.h - bhS) / 2);
    let ox = left, oy = top, w = sw, h = sh;
    if (rot === 1) { w = sh; h = sw; oy = left; ox = sh - top - G.cols * ts; }
    if (rot === -1) { w = sh; h = sw; ox = top; oy = sw - left - G.rows * ts; }
    lay = { ts, fw, cols: G.cols, rows: G.rows, ox, oy, w, h, rot, sw, sh, m: rotMat(rot, sw, sh),
      board: { l: left, t: top, w: bwS, h: bhS } };
    boardCv.width = cv.width; boardCv.height = cv.height;
    const m = lay.m;
    bctx.setTransform(1, 0, 0, 1, 0, 0); bctx.clearRect(0, 0, boardCv.width, boardCv.height);
    bctx.setTransform(dpr * m[0], dpr * m[1], dpr * m[2], dpr * m[3], dpr * m[4], dpr * m[5]);
    LOOK.drawBoard(bctx, G.stage, lay, L);
  }
  // ---- 横向き（ver 1.0）：横長で 高さ 540 まで＝スマホの 横向き ----
  // 遊ぶ画面（ゲーム中・ひとやすみ・クリア）は 横向きの レイアウト（css の .land）。ホーム・面えらび・設定・玉えらびは 縦向きのまま → 案内
  const isLand = () => window.innerWidth > window.innerHeight && window.innerHeight <= 540;
  let wasLand = null, wasRot = null;
  function orientUI() {
    const land = isLand();
    document.documentElement.classList.toggle('land', land);
    const portraitOnly = $('scrPlay').hidden || ['ovSettings', 'ovBall', 'ovNewBall'].some((id) => !$(id).hidden);
    $('ovRotate').hidden = !(land && orient.hasTouch() && portraitOnly);
    // 縦↔横 のほか、横のまま 反対の 横向きへ（90°↔270°）回ったときも 盤が 回るので ひとやすみ
    const rot = boardRot();
    if (wasLand !== null && (land !== wasLand || rot !== wasRot) && orient.hasTouch()) rotated();
    wasLand = land; wasRot = rot;
  }
  // 遊んでいる途中に 画面が 回った（傾けすぎて 自動回転・90°↔270° の 持ちかえ）→ ひとやすみは 出さない（12/11 夕）。
  // その場で 玉を 止め（速さ 0）・タイムを 止め、面の 始めと 同じ「そのまま 持っていてね」で 約1秒 基準を とり直して 自動で 再開。
  // 落ちている途中なら もどるときに とる。説明（チュートリアル）中は その場で とる。止めている（ひとやすみ）ときは つづけるときに とる。
  // なぞる操作の ときは とり直す ものが ないので 玉を 止めるだけ
  function rotated() {
    if ($('scrPlay').hidden || !G.stage) return;
    if (G.phase !== 'play' && G.phase !== 'ready' && G.phase !== 'tut' && G.phase !== 'fall') return;
    if (G.paused) { G.rotRecal = true; return; }
    if (!tiltActive()) { if (G.phase === 'play') G.vx = G.vy = 0; return; }
    if (G.phase === 'fall') { G.recalNext = true; return; }
    G.vx = G.vy = 0;
    if (G.phase === 'play' || G.phase === 'ready') { G.phase = 'ready'; G.anim = 0; }
    orient.calibrate(P.CAL_MS); toast('そのまま持っていてね', P.CAL_MS + 200);
  }
  const relayout = () => { orientUI(); layout(); };
  window.addEventListener('resize', relayout);
  window.addEventListener('orientationchange', () => setTimeout(relayout, 250));
  if (window.screen && screen.orientation && screen.orientation.addEventListener) screen.orientation.addEventListener('change', () => setTimeout(relayout, 250));

  function draw(t) {
    if (!lay) return;
    const { ts, ox, oy } = lay, m = lay.m;
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.drawImage(boardCv, 0, 0);
    // 盤の上の もの：盤の 座標で かく（横向きでは 行列で 90° 回る）
    ctx.setTransform(dpr * m[0], dpr * m[1], dpr * m[2], dpr * m[3], dpr * m[4], dpr * m[5]);
    // 向きの ない もの（ゴールの旗・点数・ワープの文字・磁石・スイッチ）は 画面の上で まっすぐ 立つように 回し もどす
    const up = (x, y, fn) => { if (!lay.rot) return fn(); ctx.save(); ctx.translate(x, y); ctx.rotate(lay.rot * Math.PI / 2); ctx.translate(-x, -y); fn(); ctx.restore(); };
    if (G.goal) { const gx = ox + G.goal.x * ts, gy = oy + G.goal.y * ts; up(gx, gy, () => LOOK.drawGoal(ctx, gx, gy, ts, t / 1000, L)); }
    G.holes.forEach((hh) => { const x = ox + hh.x * ts, y = oy + hh.y * ts; up(x, y, () => LOOK.drawScoreHole(ctx, x, y, ts, hh.pts, hh.taken, L)); });
    G.switches.forEach((k) => { const x = ox + k.x * ts, y = oy + k.y * ts; up(x, y, () => LOOK.drawSwitch(ctx, x, y, ts, G.doorsOpen, L)); });
    G.doors.forEach((d) => LOOK.drawDoor(ctx, ox + d.c * ts, oy + d.r * ts, ts, G.doorsOpen, L));
    // 仕かけ
    const ts1 = t / 1000;
    G.traps.forEach((tr) => { const ph = trapPhase(tr); LOOK.drawTrap(ctx, ox + tr.x * ts, oy + tr.y * ts, ts, trapOpen(tr) ? 1 : ph >= P.TRAP_T - P.TRAP_OPEN - P.TRAP_WARN ? 0.5 : 0, ts1, L); });
    G.warps.forEach((w) => { const x = ox + w.x * ts, y = oy + w.y * ts; up(x, y, () => LOOK.drawWarp(ctx, x, y, ts, ts1, w.id)); });
    G.magnets.forEach((mg) => { const x = ox + mg.x * ts, y = oy + mg.y * ts; up(x, y, () => LOOK.drawMagnet(ctx, x, y, ts, mg.pull, G.ball.magnet, ts1)); });
    if (G.pistons.length) { const [ext] = pistonExt(G.time); G.pistons.forEach((pp) => LOOK.drawPiston(ctx, ox + pp.c * ts, oy + pp.r * ts, ts, pp.d, ext, L)); }
    G.blowers.forEach((bw) => LOOK.drawWind(ctx, ox, oy, ts, bw, ts1));
    G.fans.forEach((f) => LOOK.drawFan(ctx, ox + f.x * ts, oy + f.y * ts, ts, fanAngle(f), f.arms, P.FAN_L, L));
    G.crumbles.forEach((k) => LOOK.drawCrumble(ctx, ox + k.c * ts, oy + k.r * ts, ts, k.state, k.t / P.CRUMBLE_T, ts1, L));
    G.plats.forEach((pl) => { const q = platAt(pl, G.time); LOOK.drawPlat(ctx, ox + (q.x - 0.5) * ts, oy + (q.y - 0.5) * ts, ts, L); });
    // ここから 画面の 座標（玉・影・暗やみ・吹き出し・なぞる目じるし）。玉の顔と 文字は 回さない
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const { sw: w, sh: h } = lay;
    let r = P.R * ts, scale = 1, mood = 'normal';
    let [bx, by] = toScr(ox + G.x * ts, oy + G.y * ts);
    if (G.phase === 'fall') { scale = G.fallKind === 'magnet' ? 1 : Math.max(0, 1 - G.anim / 0.45); mood = 'fall'; }
    if (G.phase === 'goalin' || G.phase === 'clear') { scale = Math.max(0.55, 1 - G.anim * 0.6); mood = 'happy'; }
    if (G.air > 0) mood = 'jump';
    const lift = G.z * ts;
    // 影
    if (scale > 0) {
      ctx.fillStyle = 'rgba(30,15,5,' + (0.3 - G.z * 0.25) + ')';
      ctx.beginPath(); ctx.ellipse(bx + r * 0.25 - G.sTiltX * r * 0.2, by + r * 0.35 - G.sTiltY * r * 0.2, r * scale * (1 - G.z * 0.3), r * 0.8 * scale * (1 - G.z * 0.3), 0, 0, 7); ctx.fill();
      const sp = Math.hypot(G.vx, G.vy);
      const tl = sp > 0.3 ? 1 : sp / 0.3;
      G.lookX += ((sp > 0.05 ? G.vx / sp : 0) * tl - G.lookX) * 0.15;
      G.lookY += ((sp > 0.05 ? G.vy / sp : 0) * tl - G.lookY) * 0.15;
      G.blinkT -= 1 / 60; const blink = G.blinkT < 0.12; if (G.blinkT < 0) G.blinkT = 2 + Math.random() * 3;
      const [lx, ly] = vecScr(G.lookX, G.lookY); // 見ている向き（盤の 向き → 画面の 向き）
      LOOK.drawChara(ctx, bx, by - lift, r * scale * (1 + G.z * 0.35), L, { lx, ly, mood, blink, ball: G.ball });
    }
    // 暗やみ：玉のまわり DARK_R マスだけ 見える（最初の DARK_SHOW 秒は 全体＝ゴールの位置が わかる）
    const dk = darkness();
    if (dk > 0) {
      const g = ctx.createRadialGradient(bx, by - lift, P.DARK_R * ts * 0.72, bx, by - lift, P.DARK_R * ts);
      g.addColorStop(0, 'rgba(8,6,14,0)'); g.addColorStop(1, 'rgba(8,6,14,' + (0.97 * dk) + ')');
      ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
    }
    // 穴の前の吹き出し
    if (G.bubbleT > 0 && G.phase === 'play') drawBubble(bx, by - lift - r * 1.3, ctlMode() === 'pc' ? 'スペースで ジャンプ！' : 'タップで ジャンプ！', Math.min(1, G.bubbleT / 0.25));
    // なぞる操作の目じるし
    if (dragTilt) {
      const rc = $('stageWrap').getBoundingClientRect();
      const sx = dragTilt.sx - rc.left, sy = dragTilt.sy - rc.top;
      ctx.strokeStyle = 'rgba(80,50,30,.35)'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(sx, sy, P.DRAG_PX / settings.sens, 0, 7); ctx.stroke();
      ctx.fillStyle = 'rgba(80,50,30,.35)';
      ctx.beginPath(); ctx.arc(sx + G.sTiltX * P.DRAG_PX / settings.sens, sy + G.sTiltY * P.DRAG_PX / settings.sens, 10, 0, 7); ctx.fill();
    }
  }

  // 暗やみの こさ 0〜1（説明・まっすぐの基準の間と 最初の2秒は 0）
  function darkness() {
    if (!G.stage || !G.stage.dark) return 0;
    if (G.phase !== 'play' && G.phase !== 'fall' && G.phase !== 'goalin') return 0;
    return Math.max(0, Math.min(1, (G.time - P.DARK_SHOW) / P.DARK_FADE));
  }
  function drawBubble(x, y, text, a) {
    ctx.save(); ctx.globalAlpha = a;
    ctx.font = 'bold 15px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    const w = ctx.measureText(text).width + 20, h = 30;
    const bx = Math.max(4, Math.min(lay.sw - w - 4, x - w / 2)), by = Math.max(4, y - h - 8);
    ctx.fillStyle = '#fffdf3'; ctx.strokeStyle = '#e0531f'; ctx.lineWidth = 2.5;
    ctx.beginPath(); ctx.moveTo(bx + 10, by); ctx.arcTo(bx + w, by, bx + w, by + h, 10); ctx.arcTo(bx + w, by + h, bx, by + h, 10);
    const tx = Math.max(bx + 14, Math.min(bx + w - 14, x));
    ctx.lineTo(tx + 7, by + h); ctx.lineTo(tx, by + h + 8); ctx.lineTo(tx - 7, by + h);
    ctx.arcTo(bx, by + h, bx, by, 10); ctx.arcTo(bx, by, bx + w, by, 10); ctx.closePath();
    ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#4a3424'; ctx.fillText(text, bx + w / 2, by + h / 2 + 1);
    ctx.restore();
  }

  function hud() {
    $('hudTime').textContent = G.time.toFixed(1);
    $('hudScore').textContent = G.pts;
  }

  // 水平器：泡が真ん中の円に入れば まっすぐ（円＝遊びの DEAD_DEG、外わく＝10°）
  const levelCv = $('levelCv'), lctx = levelCv.getContext('2d');
  let levelShown = null, pauseLevelShown = null;
  function drawLevel() {
    const on = tiltActive();
    const show = on && settings.level !== false;
    if (show !== levelShown) { $('btnLevel').hidden = !show; levelShown = show; }
    if (on !== pauseLevelShown) { $('btnPauseLevel').hidden = !on; pauseLevelShown = on; }
    if (!show) return;
    const o = orient.offset() || { x: 0, y: 0 };
    const S = levelCv.width, c = S / 2, R = S * 0.44, FULL = 10, k = (R * 0.78) / FULL;
    lctx.clearRect(0, 0, S, S);
    lctx.fillStyle = 'rgba(255,250,235,.9)'; lctx.strokeStyle = '#8e5a2b'; lctx.lineWidth = S * 0.05;
    lctx.beginPath(); lctx.arc(c, c, R, 0, 7); lctx.fill(); lctx.stroke();
    // 泡は 高いほうへ（玉がころがる向きの反対）
    let bx = -o.x * k, by = -o.y * k; const bl = Math.hypot(bx, by), lim = R * 0.78;
    if (bl > lim) { bx *= lim / bl; by *= lim / bl; }
    const inside = Math.hypot(o.x, o.y) <= P.DEAD_DEG;
    const cr = Math.max(S * 0.14, P.DEAD_DEG * k + S * 0.1);
    lctx.fillStyle = inside ? 'rgba(120,190,90,.95)' : 'rgba(230,180,70,.95)';
    lctx.beginPath(); lctx.arc(c + bx, c + by, S * 0.1, 0, 7); lctx.fill();
    lctx.strokeStyle = '#6a4a30'; lctx.lineWidth = S * 0.035;
    lctx.beginPath(); lctx.arc(c, c, cr, 0, 7); lctx.stroke();
    if (orient.cal) { // 基準をとっている間は 外わくを点線に
      lctx.setLineDash([S * 0.06, S * 0.06]); lctx.strokeStyle = '#6a4a30'; lctx.lineWidth = S * 0.03;
      lctx.beginPath(); lctx.arc(c, c, R * 0.9, 0, 7); lctx.stroke(); lctx.setLineDash([]);
    }
  }

  let last = 0, acc = 0, hudT = 0;
  function frame(t) {
    const dt = Math.min(0.25, last ? (t - last) / 1000 : 0); last = t;
    // 音楽：止めている間（ひとやすみ・クリア・設定）は小さく
    MUSIC.duck(!$('scrPlay').hidden && (!$('ovPause').hidden || !$('ovClear').hidden || !$('ovSettings').hidden));
    if (!$('scrPlay').hidden && G.stage) {
      drawLevel();
      readInput(dt);
      acc += dt;
      while (acc >= P.DT) { step(P.DT); acc -= P.DT; }
      hudT += dt; if (hudT > 0.1) { hudT = 0; hud(); }
      draw(t);
    } else acc = 0;
    rollSound();
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);

  let toastT = 0;
  function toast(msg, ms) {
    const el = $('toast'); el.textContent = msg; el.hidden = false;
    clearTimeout(toastT); toastT = setTimeout(() => { el.hidden = true; }, ms || 1000);
  }

  // ---- 画面のつなぎ ----
  function renderSelect() {
    const list = $('stageList'); list.innerHTML = '';
    const note = $('revNote');   // 作り直した面の 知らせ（古い記録が あった人に 1回だけ。OK で 消える）
    if (note) {
      const on = !revNote.seen && Array.isArray(revNote.nos) && revNote.nos.length > 0;
      note.hidden = !on;
      if (on) $('revNoteText').textContent = (revNote.nos.length > 8 ? revNote.nos.slice(0, 6).join('・') + '面など ' + revNote.nos.length + 'この ' : revNote.nos.join('・')) + '面が 新しくなりました。その面の さいこう点と ★2・★3 は とり直しです（クリアの ★ と 進みぐあいは そのまま）';   // ver 1.2：面が 多いときは 短く（6つ＋数）
    }
    STAGES.forEach((st, i) => {
      const r = rec(i), open = i === 0 || (rec(i - 1).stars & 1);
      const b = document.createElement('button'); b.className = 'stage-btn'; b.disabled = !open;
      b.dataset.stage = st.no;
      const stars = [1, 2, 4].map((m) => `<span class="${r.stars & m ? '' : 'off'}">★</span>`).join('');
      b.innerHTML = `<span class="no">${st.no}</span><span class="nm">${open ? st.name : '？？？'}</span><span class="st">${stars}</span><span class="bs">さいこう ${r.best}</span>`;
      b.setAttribute('aria-label', `${st.no}面 ${open ? st.name : 'まだ ひらいていない'} さいこう点 ${r.best}`);
      b.addEventListener('click', () => choose(i));
      list.appendChild(b);
    });
    const n = document.createElement('p'); n.className = 'stage-note'; n.textContent = 'ほかの面は じゅんびちゅう';
    list.appendChild(n);
  }
  function togglePause(on) {
    // 落ちている途中（fall）も 止められる（画面を はなれた時に 止まらず、もどると 動いていた）
    if (G.phase !== 'play' && G.phase !== 'ready' && G.phase !== 'tut' && G.phase !== 'fall') return;
    // まっすぐの基準を とっている途中で 止めた → つづけるときに とりなおす（止めている間の 持ち方を 使わない）
    // 画面が 回って 止まった → つづけるときに 基準を とり直す（玉は 止めて、基準が とれるまで 動かさない）
    if (!on && G.paused && G.rotRecal && $('ovPermit').hidden) {
      G.rotRecal = false;
      if (tiltActive()) {
        if (G.phase === 'play') { G.phase = 'ready'; G.anim = 0; G.vx = G.vy = 0; }
        else if (G.phase === 'tut') { orient.calibrate(P.CAL_MS); toast('そのまま持っていてね', P.CAL_MS + 200); }
        else if (G.phase === 'fall') G.recalNext = true; // 落ちて もどるときに とる
      }
    }
    if (!on && G.paused && G.phase === 'ready' && orient.ok) { orient.calibrate(P.CAL_MS); G.anim = 0; toast('そのまま持っていてね', P.CAL_MS + 200); }
    // 「傾けで遊ぶ」の 許可を まだ 答えていない（iOS）：つづけても 止めたまま（許可の 画面に もどる）
    if (!on && !$('ovPermit').hidden) { overlay('ovPause', false); return; }
    G.paused = on; overlay('ovPause', on);
  }
  let settingsBack = null;
  function openSettings(back) {
    settingsBack = back;
    document.querySelectorAll('[data-ctl]').forEach((b) => b.setAttribute('aria-checked', String(b.dataset.ctl === settings.ctl)));
    document.querySelectorAll('[data-snd]').forEach((b) => b.setAttribute('aria-checked', String((b.dataset.snd === '1') === settings.sound)));
    document.querySelectorAll('[data-mus]').forEach((b) => b.setAttribute('aria-checked', String((b.dataset.mus === '1') === (settings.music !== false))));
    document.querySelectorAll('[data-lvl]').forEach((b) => b.setAttribute('aria-checked', String((b.dataset.lvl === '1') === (settings.level !== false))));
    $('setSens').value = settings.sens; $('setSensVal').textContent = Number(settings.sens).toFixed(1);
    overlay('ovSettings', true);
  }
  document.querySelectorAll('[data-ctl]').forEach((b) => b.addEventListener('click', () => {
    settings.ctl = b.dataset.ctl; storeSettings(); openSettings(settingsBack);
    if (settings.ctl === 'tilt') orient.begin();
  }));
  document.querySelectorAll('[data-snd]').forEach((b) => b.addEventListener('click', () => {
    settings.sound = b.dataset.snd === '1'; storeSettings(); openSettings(settingsBack);
  }));
  document.querySelectorAll('[data-mus]').forEach((b) => b.addEventListener('click', () => {
    settings.music = b.dataset.mus === '1'; storeSettings(); MUSIC.setEnabled(settings.music); openSettings(settingsBack);
  }));
  document.querySelectorAll('[data-lvl]').forEach((b) => b.addEventListener('click', () => {
    settings.level = b.dataset.lvl === '1'; storeSettings(); openSettings(settingsBack);
  }));
  $('setSens').addEventListener('input', (e) => { settings.sens = Number(e.target.value); storeSettings(); $('setSensVal').textContent = settings.sens.toFixed(1); });
  $('btnTutAgain').addEventListener('click', () => {
    tutSeen.move = false; tutSeen.jump = false; tutSeen.hints = 0; storeTut();
    ballSeen.seen = {}; storeBalls(); // 手に入れた玉の知らせ（ためしてみる）も もう一度
    $('btnTutAgain').textContent = '1面・3面を始めると 出ます ✓';
    setTimeout(() => { $('btnTutAgain').textContent = '操作の説明を もう一度見る'; }, 1800);
  });
  $('btnSettingsClose').addEventListener('click', () => { overlay('ovSettings', false); if (settingsBack) settingsBack(); });

  // ---- キュッポ工房キット（https://kenji111w-tech.github.io/kit/）。読めなくても何もしないだけ ----
  function kyuSay(t) { try { const k = window.KyuppoBrand; if (k && k.say && t) k.say(t); } catch (e) {} }
  // 一覧の「▶ チュートリアル」（?tutorial=1）から来たら、操作の説明を もう一度 出すようにして 1面を始める
  let tutStarted = false;
  function startTutorial() {
    if (tutStarted || $('scrTitle').hidden) return;
    tutStarted = true;
    tutSeen.move = false; tutSeen.jump = false; tutSeen.hints = 0; storeTut();
    choose(0);
  }
  const KB = window.KyuppoBrand = window.KyuppoBrand || {};
  KB.onTutorial = startTutorial;
  if (/[?&]tutorial=1(&|$)/.test(location.search)) window.addEventListener('load', () => { if (!KB.ready) startTutorial(); });

  $('btnStart').addEventListener('click', () => {
    renderSelect(); show('scrSelect');
    // タイトルから 来たときは いちばん先の 開いている面が 見えるように（100面あるので 毎回 下まで さがさなくて よいように）
    const open = [...document.querySelectorAll('.stage-btn:not([disabled])')].pop(), list = $('stageList');
    if (open && list.scrollTop === 0) {
      const y = open.getBoundingClientRect().top - list.getBoundingClientRect().top; // リストの 上からの 位置
      if (y + open.offsetHeight > list.clientHeight) list.scrollTop = y - list.clientHeight / 2 + open.offsetHeight / 2;
    }
  });
  $('btnTitleSettings').addEventListener('click', () => openSettings(null));
  $('btnSelectBack').addEventListener('click', () => show('scrTitle'));
  $('btnRetry').addEventListener('click', () => { if (G.phase === 'play' || G.phase === 'fall' || G.phase === 'ready' || G.phase === 'tut') { G.paused = false; overlay('ovPause', false); resetBall(true); } });
  $('btnPause').addEventListener('click', () => togglePause(!G.paused));
  $('btnResume').addEventListener('click', () => togglePause(false));
  $('btnPauseRetry').addEventListener('click', () => { overlay('ovPause', false); G.paused = !$('ovPermit').hidden; resetBall(true); });
  // ここを まっすぐにする（押した瞬間の持ち方を基準に）
  $('btnLevel').addEventListener('click', () => { if (orient.setNow()) toast('ここを まっすぐに しました', 900); });
  $('btnPauseLevel').addEventListener('click', () => {
    if (!orient.setNow()) return;
    const b = $('btnPauseLevel'); b.textContent = 'まっすぐに しました ✓';
    setTimeout(() => { b.textContent = 'ここを まっすぐにする'; }, 1200);
  });
  $('btnPauseSettings').addEventListener('click', () => { overlay('ovPause', false); openSettings(() => overlay('ovPause', true)); });
  $('btnPauseSelect').addEventListener('click', () => { overlay('ovPause', false); overlay('ovPermit', false); G.paused = false; G.phase = 'idle'; renderSelect(); show('scrSelect'); });
  $('btnNext').addEventListener('click', () => choose(G.si + 1));
  $('btnBallBack').addEventListener('click', () => overlay('ovBall', false));
  $('btnNbTry').addEventListener('click', () => {
    const b = ballById($('btnNbTry').dataset.ball);
    overlay('ovNewBall', false); overlay('ovClear', false);
    startStage(-1, b.id, Object.assign({ no: 0, target: 99, tut: 'ball', practice: b.id }, b.practice));
  });
  $('btnNbLater').addEventListener('click', () => {
    overlay('ovNewBall', false);
    $('btnNbTry').hidden = false; $('btnNbLater').textContent = 'あとで';
    const nx = newBallNext; newBallNext = null;
    if (nx) nx();
    else if (G.stage && G.stage.practice) { G.phase = 'idle'; renderSelect(); show('scrSelect'); }
  });
  if ($('btnRevNote')) $('btnRevNote').addEventListener('click', () => { revNote.seen = true; storeNote(); $('revNote').hidden = true; });
  $('btnClearRetry').addEventListener('click', () => startStage(G.si));
  $('btnClearCard').addEventListener('click', saveCard);
  $('btnDailyCard').addEventListener('click', saveCard);
  $('btnDailyHome').addEventListener('click', () => { overlay('ovDaily', false); G.phase = 'idle'; G.daily = false; show('scrTitle'); });
  $('btnDaily').addEventListener('click', startDaily);
  $('btnClearSelect').addEventListener('click', () => { overlay('ovClear', false); G.phase = 'idle'; renderSelect(); show('scrSelect'); });
  $('btnPermit').addEventListener('click', () => orient.request());
  $('btnUseDrag').addEventListener('click', () => { overlay('ovPermit', false); G.paused = false; settings.ctl = 'drag'; storeSettings(); });
  document.addEventListener('visibilitychange', () => { if (document.hidden) togglePause(true); });

  // タイトルのキャラ
  (function () {
    const c = $('titleChara'), x = c.getContext('2d');
    LOOK.drawChara(x, 120, 132, 80, L, { lx: 0.2, ly: 0.1 });
  })();

  refreshDaily();
  orientUI();
  MUSIC.setEnabled(settings.music !== false);
  MUSIC.setTrack('title');

  // テスト用の入り口（遊びには使わない）
  window.__meiro = { REV, revNote, rollGrade, grade: () => lastGrade, FEEL, daily: DAILY, dailySlot, startDaily, makeCard, KD, G, P, BALLS, ballSeen, choose, settings, save, tutSeen, startStage, resetBall, jump, step, platAt, darkness, lay: () => lay, orient, tiltCurve, hintDir, music: MUSIC, togglePause };
})();
