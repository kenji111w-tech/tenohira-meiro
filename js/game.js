// 手のひら迷路 試作 0.1
(function () {
  'use strict';
  const STAGES = window.MEIRO_STAGES;
  const LOOK = window.MeiroLook;
  const L = LOOK.L;

  // ---- きまり（単位：マス・秒） ----
  const P = {
    DT: 1 / 120,          // 物理の刻み（固定）
    ACC: 7,               // いちばん傾けたときの加速
    DAMP: 0.35,           // ころがりの抵抗
    BRAKE: 5,             // ブレーキの強さ
    BRAKE_ACC: 0.3,       // ブレーキ中の傾きの効き
    VMAX: 7,
    R: 0.32,              // 玉の半径
    PIT_R: 0.42, GOAL_R: 0.45, SCORE_R: 0.3,
    PULL: 0.5,            // 玉の半径のこの割合まで穴にかかると吸いこまれはじめる
    PULL_ACC: 10,
    BOUNCE: 0.4,          // 壁ではね返る速さ（当たった速さの40%）
    JUMP_T: 0.5, JUMP_MINV: 3.0, JUMP_H: 0.5,
    MAX_DEG: 25,          // この角度で最大の傾き
    DRAG_PX: 70,          // なぞる操作：この長さで最大の傾き
    TAP_MS: 250, MOVE_PX: 12,
  };

  // ---- 保存 ----
  const SKEY = 'meiro.settings', VKEY = 'meiro.save';
  const load = (k, d) => { try { return Object.assign(d, JSON.parse(localStorage.getItem(k) || '{}')); } catch (e) { return d; } };
  const settings = load(SKEY, { ctl: 'tilt', sens: 1, sound: true });
  const save = load(VKEY, { stages: {} });
  const storeSettings = () => { try { localStorage.setItem(SKEY, JSON.stringify(settings)); } catch (e) {} };
  const storeSave = () => { try { localStorage.setItem(VKEY, JSON.stringify(save)); } catch (e) {} };
  const rec = (i) => save.stages[i + 1] || { best: 0, stars: 0 };

  // ---- 画面 ----
  const $ = (id) => document.getElementById(id);
  const screens = ['scrTitle', 'scrSelect', 'scrPlay'];
  function show(id) { screens.forEach((s) => { $(s).hidden = s !== id; }); }
  function overlay(id, on) { $(id).hidden = !on; }

  // ---- 音（WebAudio で短い音） ----
  let ac = null;
  function sfx(kind) {
    if (!settings.sound) return;
    try {
      if (!ac) ac = new (window.AudioContext || window.webkitAudioContext)();
      if (ac.state === 'suspended') ac.resume();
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
      if (kind === 'goal') [523, 659, 784, 1047].forEach((f, i) => tone(f, f, 0.18, 'triangle', 0.1, i * 0.09));
    } catch (e) {}
  }

  // ---- 遊びの状態 ----
  const G = {
    si: 0, stage: null, cols: 0, rows: 0, start: null, pits: [], goal: null, holes: [],
    x: 0, y: 0, vx: 0, vy: 0, air: 0, z: 0,
    phase: 'idle', // idle / play / fall / goalin / clear
    paused: false, time: 0, pts: 0, anim: 0, falls: 0,
    tiltX: 0, tiltY: 0, brake: false,
    lookX: 0, lookY: 0, blinkT: 2,
  };

  function parseStage(i) {
    const st = STAGES[i];
    G.si = i; G.stage = st; G.rows = st.map.length; G.cols = st.map[0].length;
    G.pits = []; G.holes = []; G.goal = null;
    st.map.forEach((row, r) => [...row].forEach((ch, c) => {
      const p = { x: c + 0.5, y: r + 0.5 };
      if (ch === 'S') G.start = p;
      if (ch === 'G') G.goal = p;
      if (ch === 'O') G.pits.push(p);
      if (ch === 'a' || ch === 'b' || ch === 'c') G.holes.push(Object.assign(p, { pts: { a: 10, b: 50, c: 100 }[ch], taken: false }));
    }));
  }
  const isWall = (c, r) => r < 0 || c < 0 || r >= G.rows || c >= G.cols || G.stage.map[r][c] === '#';

  function resetBall() {
    G.x = G.start.x; G.y = G.start.y; G.vx = G.vy = 0; G.air = 0; G.z = 0;
    G.time = 0; G.pts = 0; G.anim = 0; G.holes.forEach((h) => { h.taken = false; });
    G.phase = 'play';
    orient.calibrate();
    hud();
  }

  function startStage(i) {
    parseStage(i);
    show('scrPlay'); ['ovClear', 'ovPause', 'ovSettings'].forEach((o) => overlay(o, false));
    G.falls = 0; G.paused = false;
    layout(); resetBall();
    $('playHint').textContent = G.stage.no + '．' + G.stage.name + '　' + G.stage.hint;
    toast(G.stage.no + '．' + G.stage.name, 1200);
    if (settings.ctl === 'tilt') orient.begin();
  }

  // ---- 物理（1刻み） ----
  function step(dt) {
    if (G.phase === 'fall' || G.phase === 'goalin') {
      G.anim += dt;
      const tgt = G.phase === 'fall' ? G.fallAt : G.goal;
      G.x += (tgt.x - G.x) * Math.min(1, dt * 12); G.y += (tgt.y - G.y) * Math.min(1, dt * 12);
      if (G.phase === 'fall' && G.anim > 0.8) { G.falls++; resetBall(); toast('もういちど！', 800); }
      if (G.phase === 'goalin' && G.anim > 0.7) finish();
      return;
    }
    if (G.phase !== 'play' || G.paused) return;
    G.time += dt;
    let ax = 0, ay = 0;
    const onGround = G.air <= 0;
    if (onGround) {
      const k = G.brake ? P.BRAKE_ACC : 1;
      ax = G.tiltX * P.ACC * k; ay = G.tiltY * P.ACC * k;
      // 穴に吸いこまれる力
      const pull = (h, R) => {
        const dx = h.x - G.x, dy = h.y - G.y, d = Math.hypot(dx, dy);
        if (d < R + P.R * P.PULL && d > 1e-4) { ax += dx / d * P.PULL_ACC; ay += dy / d * P.PULL_ACC; }
      };
      G.pits.forEach((h) => pull(h, P.PIT_R));
      pull(G.goal, P.GOAL_R);
    }
    G.vx += ax * dt; G.vy += ay * dt;
    let damp = P.DAMP + (G.brake && onGround ? P.BRAKE : 0);
    if (!onGround) damp = 0;
    const f = Math.exp(-damp * dt); G.vx *= f; G.vy *= f;
    const sp = Math.hypot(G.vx, G.vy);
    if (sp > P.VMAX) { G.vx *= P.VMAX / sp; G.vy *= P.VMAX / sp; }
    G.x += G.vx * dt; G.y += G.vy * dt;
    collide();
    if (G.air > 0) {
      G.air -= dt;
      G.z = G.air > 0 ? Math.sin(Math.PI * (1 - G.air / P.JUMP_T)) * P.JUMP_H : 0;
      if (G.air <= 0) { G.air = 0; G.z = 0; }
      return;
    }
    // 落とし穴・ゴール・点数の穴
    for (const h of G.pits) {
      if (Math.hypot(h.x - G.x, h.y - G.y) < P.PIT_R) { G.phase = 'fall'; G.fallAt = h; G.anim = 0; sfx('fall'); return; }
    }
    if (Math.hypot(G.goal.x - G.x, G.goal.y - G.y) < P.GOAL_R * 0.7) { G.phase = 'goalin'; G.anim = 0; sfx('goal'); return; }
    for (const h of G.holes) {
      if (!h.taken && Math.hypot(h.x - G.x, h.y - G.y) < P.SCORE_R) { h.taken = true; G.pts += h.pts; sfx('coin'); hud(); }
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
        G.vx -= (1 + P.BOUNCE) * vn * nx; G.vy -= (1 + P.BOUNCE) * vn * ny;
        if (vn < -1.5) sfx('bump');
      }
    }
  }

  function jump() {
    if (G.phase !== 'play' || G.paused || G.air > 0) return;
    let sp = Math.hypot(G.vx, G.vy);
    if (sp < P.JUMP_MINV) {
      let dx = G.vx, dy = G.vy, d = sp;
      if (d < 0.2) { dx = G.tiltX; dy = G.tiltY; d = Math.hypot(dx, dy); }
      if (d > 0.05) { G.vx = dx / d * P.JUMP_MINV; G.vy = dy / d * P.JUMP_MINV; }
    }
    G.air = P.JUMP_T; sfx('jump');
  }

  // ---- クリア ----
  function finish() {
    G.phase = 'clear';
    const st = G.stage, t = G.time;
    const timeBonus = Math.max(0, Math.floor(st.target - t)) * 50;
    const total = 1000 + timeBonus + G.pts;
    const stars = [true, t <= st.target, G.holes.every((h) => h.taken)];
    const mask = (stars[0] ? 1 : 0) | (stars[1] ? 2 : 0) | (stars[2] ? 4 : 0);
    const old = rec(G.si);
    const isBest = total > old.best;
    save.stages[G.si + 1] = { best: Math.max(old.best, total), stars: old.stars | mask };
    storeSave();
    $('csTime').textContent = timeBonus; $('csHoles').textContent = G.pts; $('csTotal').textContent = total;
    $('clearStars').innerHTML = stars.map((s, i) => `<span class="${s ? 'pop' : 'off'}" style="animation-delay:${i * 0.25}s">★</span>`).join('');
    const lines = [
      'タイム ' + t.toFixed(1) + ' 秒（目標 ' + st.target + ' 秒）',
      '点数の穴 ' + G.holes.filter((h) => h.taken).length + '/' + G.holes.length,
      isBest ? 'さいこう点！' : 'さいこう点 ' + old.best,
    ];
    $('clearInfo').innerHTML = lines.join('<br>');
    const last = G.si >= STAGES.length - 1;
    $('btnNext').disabled = last; $('btnNext').textContent = last ? 'つづきは準備中' : 'つぎの面';
    overlay('ovClear', true);
  }

  // ---- 入力：傾け（DeviceOrientation） ----
  const orient = {
    ok: false, asked: false, granted: false, beta0: null, beta: null, gamma: null, timer: 0, listening: false,
    needsPermission() { return typeof DeviceOrientationEvent !== 'undefined' && typeof DeviceOrientationEvent.requestPermission === 'function'; },
    listen() {
      if (this.listening) return;
      this.listening = true;
      window.addEventListener('deviceorientation', (e) => {
        if (e.beta == null || e.gamma == null) return;
        this.beta = e.beta; this.gamma = e.gamma;
        if (!this.ok) { this.ok = true; this.calibrate(); }
      });
    },
    hasTouch() { return (navigator.maxTouchPoints || 0) > 0 || 'ontouchstart' in window; },
    begin() {
      if (this.ok) { this.calibrate(); return; }
      if (!this.hasTouch()) return; // PC：傾きは使わず ドラッグと矢印キー
      if (this.needsPermission() && !this.granted) {
        G.paused = true; overlay('ovPermit', true); return;
      }
      this.listen();
      clearTimeout(this.timer);
      this.timer = setTimeout(() => { if (!this.ok && settings.ctl === 'tilt' && !$('scrPlay').hidden) toast('傾きが使えないので なぞる操作で遊べます', 2200); }, 1200);
    },
    async request() {
      try {
        const r = await DeviceOrientationEvent.requestPermission();
        this.granted = r === 'granted';
      } catch (e) { this.granted = false; }
      overlay('ovPermit', false); G.paused = false;
      if (this.granted) { this.listen(); toast('傾けて あそぼう', 1000); }
      else { settings.ctl = 'drag'; storeSettings(); toast('なぞる操作に しました', 1500); }
    },
    calibrate() { this.beta0 = this.beta; },
    read() {
      if (!this.ok || this.beta0 == null) return null;
      const max = P.MAX_DEG / settings.sens;
      let db = this.beta - this.beta0; if (db > 180) db -= 360; if (db < -180) db += 360;
      return { x: Math.max(-1, Math.min(1, this.gamma / max)), y: Math.max(-1, Math.min(1, db / max)) };
    },
  };
  const useDrag = () => settings.ctl === 'drag' || !orient.ok;

  // ---- 入力：さわる（なぞる・タップ・長押し）とキー ----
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
    keys[e.key] = true;
    if (e.key === ' ' || e.code === 'Space') { e.preventDefault(); if (!e.repeat) jump(); }
    if (e.key.startsWith('Arrow')) e.preventDefault();
    if (e.key === 'Escape') togglePause(true);
  });
  window.addEventListener('keyup', (e) => { keys[e.key] = false; });
  window.addEventListener('blur', () => { for (const k in keys) keys[k] = false; ptrs.clear(); });

  function readInput(dt) {
    const now = performance.now();
    let brake = !!keys.Shift;
    let drag = null;
    for (const p of ptrs.values()) {
      if (p.role === 'pending' && now - p.t0 >= P.TAP_MS) p.role = 'brake';
      if (p.role === 'brake') brake = true;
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
    G.tiltX = tx; G.tiltY = ty; G.brake = brake;
  }

  // ---- 描画 ----
  const cv = $('cv'), ctx = cv.getContext('2d');
  const boardCv = document.createElement('canvas'), bctx = boardCv.getContext('2d');
  let lay = null, dpr = 1;
  function layout() {
    if (!G.stage) return;
    const wrap = $('stageWrap'); const w = wrap.clientWidth, h = wrap.clientHeight;
    dpr = Math.min(3, window.devicePixelRatio || 1);
    cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
    const ts = Math.floor(Math.min(w / (G.cols + 1.3), h / (G.rows + 1.3)));
    const fw = ts * 0.6;
    lay = { ts, fw, cols: G.cols, rows: G.rows, ox: Math.round((w - G.cols * ts) / 2), oy: Math.round((h - G.rows * ts) / 2), w, h };
    boardCv.width = cv.width; boardCv.height = cv.height;
    bctx.setTransform(dpr, 0, 0, dpr, 0, 0); bctx.clearRect(0, 0, w, h);
    LOOK.drawBoard(bctx, G.stage, lay, L);
  }
  window.addEventListener('resize', layout);

  function draw(t) {
    if (!lay) return;
    const { ts, ox, oy, w, h } = lay;
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.drawImage(boardCv, 0, 0);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    G.holes.forEach((hh) => LOOK.drawScoreHole(ctx, ox + hh.x * ts, oy + hh.y * ts, ts, hh.pts, hh.taken, L));
    // 玉
    let r = P.R * ts, bx = ox + G.x * ts, by = oy + G.y * ts, scale = 1, mood = 'normal';
    if (G.phase === 'fall') { scale = Math.max(0, 1 - G.anim / 0.45); mood = 'fall'; }
    if (G.phase === 'goalin' || G.phase === 'clear') { scale = Math.max(0.55, 1 - G.anim * 0.6); mood = 'happy'; }
    if (G.air > 0) mood = 'jump';
    const lift = G.z * ts;
    // 影
    if (scale > 0) {
      ctx.fillStyle = 'rgba(30,15,5,' + (0.3 - G.z * 0.25) + ')';
      ctx.beginPath(); ctx.ellipse(bx + r * 0.25 - G.tiltX * r * 0.2, by + r * 0.35 - G.tiltY * r * 0.2, r * scale * (1 - G.z * 0.3), r * 0.8 * scale * (1 - G.z * 0.3), 0, 0, 7); ctx.fill();
      const sp = Math.hypot(G.vx, G.vy);
      const tl = sp > 0.3 ? 1 : sp / 0.3;
      G.lookX += ((sp > 0.05 ? G.vx / sp : 0) * tl - G.lookX) * 0.15;
      G.lookY += ((sp > 0.05 ? G.vy / sp : 0) * tl - G.lookY) * 0.15;
      G.blinkT -= 1 / 60; const blink = G.blinkT < 0.12; if (G.blinkT < 0) G.blinkT = 2 + Math.random() * 3;
      LOOK.drawChara(ctx, bx, by - lift, r * scale * (1 + G.z * 0.35), L, { lx: G.lookX, ly: G.lookY, mood, blink });
    }
    // なぞる操作の目じるし
    if (dragTilt) {
      const rc = $('stageWrap').getBoundingClientRect();
      const sx = dragTilt.sx - rc.left, sy = dragTilt.sy - rc.top;
      ctx.strokeStyle = 'rgba(80,50,30,.35)'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(sx, sy, P.DRAG_PX / settings.sens, 0, 7); ctx.stroke();
      ctx.fillStyle = 'rgba(80,50,30,.35)';
      ctx.beginPath(); ctx.arc(sx + G.tiltX * P.DRAG_PX / settings.sens, sy + G.tiltY * P.DRAG_PX / settings.sens, 10, 0, 7); ctx.fill();
    }
    if (G.brake && G.phase === 'play') {
      ctx.fillStyle = 'rgba(80,50,30,.75)'; ctx.font = 'bold 14px sans-serif'; ctx.textAlign = 'right'; ctx.textBaseline = 'top';
      ctx.fillText('ブレーキ', w - 8, 4);
    }
  }

  function hud() {
    $('hudTime').textContent = G.time.toFixed(1);
    $('hudScore').textContent = G.pts;
  }

  let last = 0, acc = 0, hudT = 0;
  function frame(t) {
    const dt = Math.min(0.25, last ? (t - last) / 1000 : 0); last = t;
    if (!$('scrPlay').hidden && G.stage) {
      readInput(dt);
      acc += dt;
      while (acc >= P.DT) { step(P.DT); acc -= P.DT; }
      hudT += dt; if (hudT > 0.1) { hudT = 0; hud(); }
      draw(t);
    } else acc = 0;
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
    STAGES.forEach((st, i) => {
      const r = rec(i), open = i === 0 || (rec(i - 1).stars & 1);
      const b = document.createElement('button'); b.className = 'stage-btn'; b.disabled = !open;
      b.dataset.stage = st.no;
      const stars = [1, 2, 4].map((m) => `<span class="${r.stars & m ? '' : 'off'}">★</span>`).join('');
      b.innerHTML = `<span class="no">${st.no}</span> <span class="nm">${open ? st.name : '？？？'}</span><span class="st">${stars}</span><br><span class="bs">さいこう点 ${r.best}</span>`;
      b.addEventListener('click', () => startStage(i));
      list.appendChild(b);
    });
    const n = document.createElement('p'); n.className = 'stage-note'; n.textContent = 'ほかの面は じゅんびちゅう';
    list.appendChild(n);
  }
  function togglePause(on) {
    if (G.phase !== 'play') return;
    G.paused = on; overlay('ovPause', on);
  }
  let settingsBack = null;
  function openSettings(back) {
    settingsBack = back;
    document.querySelectorAll('[data-ctl]').forEach((b) => b.setAttribute('aria-checked', String(b.dataset.ctl === settings.ctl)));
    document.querySelectorAll('[data-snd]').forEach((b) => b.setAttribute('aria-checked', String((b.dataset.snd === '1') === settings.sound)));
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
  $('setSens').addEventListener('input', (e) => { settings.sens = Number(e.target.value); storeSettings(); $('setSensVal').textContent = settings.sens.toFixed(1); });
  $('btnSettingsClose').addEventListener('click', () => { overlay('ovSettings', false); if (settingsBack) settingsBack(); });

  $('btnStart').addEventListener('click', () => { renderSelect(); show('scrSelect'); });
  $('btnTitleSettings').addEventListener('click', () => openSettings(null));
  $('btnSelectBack').addEventListener('click', () => show('scrTitle'));
  $('btnRetry').addEventListener('click', () => { if (G.phase === 'play' || G.phase === 'fall') { G.paused = false; overlay('ovPause', false); resetBall(); } });
  $('btnPause').addEventListener('click', () => togglePause(!G.paused));
  $('btnResume').addEventListener('click', () => togglePause(false));
  $('btnPauseRetry').addEventListener('click', () => { overlay('ovPause', false); G.paused = false; resetBall(); });
  $('btnPauseSettings').addEventListener('click', () => { overlay('ovPause', false); openSettings(() => overlay('ovPause', true)); });
  $('btnPauseSelect').addEventListener('click', () => { overlay('ovPause', false); G.paused = false; G.phase = 'idle'; renderSelect(); show('scrSelect'); });
  $('btnNext').addEventListener('click', () => startStage(G.si + 1));
  $('btnClearRetry').addEventListener('click', () => startStage(G.si));
  $('btnClearSelect').addEventListener('click', () => { overlay('ovClear', false); G.phase = 'idle'; renderSelect(); show('scrSelect'); });
  $('btnPermit').addEventListener('click', () => orient.request());
  $('btnUseDrag').addEventListener('click', () => { overlay('ovPermit', false); G.paused = false; settings.ctl = 'drag'; storeSettings(); });
  document.addEventListener('visibilitychange', () => { if (document.hidden) togglePause(true); });

  // タイトルのキャラ
  (function () {
    const c = $('titleChara'), x = c.getContext('2d');
    LOOK.drawChara(x, 120, 132, 80, L, { lx: 0.2, ly: 0.1 });
  })();

  // テスト用の入り口（遊びには使わない）
  window.__meiro = { G, P, settings, save, startStage, jump, step, lay: () => lay, orient };
})();
