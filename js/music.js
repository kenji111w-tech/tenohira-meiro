// 音楽（BGM）。Web Audio の AudioBufferSourceNode で切れ目なくループする。
// - 最初のタップ（iOS の音の許可）より後に鳴らす
// - 画面の切りかえで 0.4 秒のクロスフェード。止めている間は音量を下げる
// - AAC の先頭の余白（エンコーダの遅れ）は loopStart / loopEnd で除く
(function () {
  'use strict';
  const TRACKS = {
    // len：曲の長さ（秒）。ファイルの中の情報（elst）が読めないときの目安
    title: { url: 'audio/title.m4a', len: 78.37 },
    play: { url: 'audio/play.m4a', len: 76.80 },
    // boss：30面「ゴールの城」の戦いの曲。最初の intro 秒（ベースのリフ）は1回だけ、そのあとをループ
    boss: { url: 'audio/boss.m4a', len: 54.00, intro: 6.00 },
  };
  const VOL = 0.22;      // 効果音（0.05〜0.12 の短い音）より少し小さめ
  const DUCK = 0.35;     // 止めている間は この割合
  const FADE = 0.4;      // クロスフェード（秒）

  let ac = null, master = null, unlocked = false, enabled = true, ducked = false, want = null;
  const bufs = {}, metas = {}, loading = {};
  let cur = null; // { name, src, gain }

  // ---- m4a の箱を読む：曲の長さ（elst の区間）と 先頭の余白（elst の media_time） ----
  function parseM4A(ab) {
    try {
      const v = new DataView(ab);
      const type = (p) => String.fromCharCode(v.getUint8(p + 4), v.getUint8(p + 5), v.getUint8(p + 6), v.getUint8(p + 7));
      // 箱を順にたどる（中身の音のデータの中を さがさない）
      const child = (from, to, name) => {
        for (let p = from; p + 8 <= to;) {
          let size = v.getUint32(p);
          if (size === 1) size = Number(v.getBigUint64(p + 8)); else if (size === 0) size = to - p;
          if (size < 8) return -1;
          if (type(p) === name) return p;
          p += size;
        }
        return -1;
      };
      const end = (p) => p + v.getUint32(p);
      const moov = child(0, ab.byteLength, 'moov'); if (moov < 0) return null;
      const mvhd = child(moov + 8, end(moov), 'mvhd');
      const trak = child(moov + 8, end(moov), 'trak');
      if (mvhd < 0 || trak < 0) return null;
      const edts = child(trak + 8, end(trak), 'edts');
      const mdia = child(trak + 8, end(trak), 'mdia');
      if (edts < 0 || mdia < 0) return null;
      const elst = child(edts + 8, end(edts), 'elst');
      const mdhd = child(mdia + 8, end(mdia), 'mdhd');
      if (elst < 0 || mdhd < 0) return null;
      const ts = (p) => (v.getUint8(p + 8) === 1 ? v.getUint32(p + 8 + 4 + 16) : v.getUint32(p + 8 + 4 + 8));
      const movieTS = ts(mvhd), mediaTS = ts(mdhd);
      const ver = v.getUint8(elst + 8);
      if (v.getUint32(elst + 12) < 1) return null;
      let segDur, mediaTime;
      if (ver === 1) { segDur = Number(v.getBigUint64(elst + 16)); mediaTime = Number(v.getBigInt64(elst + 24)); }
      else { segDur = v.getUint32(elst + 16); mediaTime = v.getInt32(elst + 20); }
      if (!movieTS || !mediaTS || segDur <= 0 || mediaTime < 0) return null;
      return { len: segDur / movieTS, priming: mediaTime / mediaTS };
    } catch (e) { return null; }
  }

  // ---- ループの区間を決める ----
  // buf：デコードした音（ブラウザにより 先頭の余白が残る・残らない がある）
  // meta：{len, priming}（読めなければ null）／ expected：期待の長さ（秒）
  function loopRegion(buf, meta, expected) {
    const sr = buf.sampleRate, D = buf.length / sr;
    const E = meta && meta.len ? meta.len : expected;
    const cands = meta && meta.priming != null ? [meta.priming] : [2112 / 44100, 1024 / 44100];
    let start = 0;
    const extra = D - E;
    for (const p of cands) {
      if (p <= 0 || extra < p - 0.0005) continue;
      // 余白が残っているなら 先頭はほぼ無音のはず（曲の頭が鳴っていれば もう除かれている）
      const nS = Math.floor(p * sr) - 16;
      let peak = 0;
      for (let ch = 0; ch < buf.numberOfChannels; ch++) {
        const d = buf.getChannelData(ch);
        for (let i = 0; i < nS; i++) { const a = Math.abs(d[i]); if (a > peak) peak = a; }
      }
      if (peak < 0.05) { start = p; break; }
    }
    const end = Math.min(D, start + E);
    return { start, end, decoded: D, expected: E, priming: meta ? meta.priming : null };
  }

  function ensureCtx() {
    if (ac) return ac;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    ac = new AC();
    master = ac.createGain(); master.gain.value = 1; master.connect(ac.destination);
    return ac;
  }

  function load(name) {
    if (bufs[name] || loading[name] || !ac) return loading[name];
    const t = TRACKS[name];
    loading[name] = fetch(t.url).then((r) => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }).then((ab) => {
      metas[name] = parseM4A(ab);
      return new Promise((res, rej) => {
        const p = ac.decodeAudioData(ab, res, rej);
        if (p && p.then) p.then(res, rej);
      });
    }).then((buf) => {
      bufs[name] = { buf, region: loopRegion(buf, metas[name], t.len) };
      apply();
    }).catch(() => { /* 読めないとき（file:// など）は 音楽なしで遊べる */ });
    return loading[name];
  }

  const level = () => (enabled ? VOL * (ducked ? DUCK : 1) : 0);

  function fadeOut(node) {
    const t = ac.currentTime;
    node.gain.gain.cancelScheduledValues(t);
    node.gain.gain.setValueAtTime(node.gain.gain.value, t);
    node.gain.gain.linearRampToValueAtTime(0, t + FADE);
    try { node.src.stop(t + FADE + 0.05); } catch (e) {}
  }

  // 今 鳴らすべき曲に合わせる
  function apply() {
    if (!ac || !unlocked) return;
    const name = enabled ? want : null;
    if (cur && cur.name === name) { // 同じ曲：音量だけ
      const t = ac.currentTime;
      cur.gain.gain.cancelScheduledValues(t);
      cur.gain.gain.setValueAtTime(cur.gain.gain.value, t);
      cur.gain.gain.linearRampToValueAtTime(level(), t + FADE);
      return;
    }
    if (cur) { fadeOut(cur); cur = null; }
    if (!name) return;
    const b = bufs[name];
    if (!b) { load(name); return; }
    const src = ac.createBufferSource(), g = ac.createGain();
    src.buffer = b.buf; src.loop = true; src.loopStart = b.region.start + (TRACKS[name].intro || 0); src.loopEnd = b.region.end;
    g.gain.value = 0; src.connect(g).connect(master);
    const t = ac.currentTime;
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(level(), t + FADE);
    src.start(t, b.region.start);
    cur = { name, src, gain: g };
  }

  // 最初のタップで 音を使えるようにする（iOS は さわった中で resume が必要）
  function unlock() {
    if (!ensureCtx()) return;
    if (ac.state !== 'running' && !document.hidden) ac.resume(); // suspended / interrupted（iOS）
    if (!unlocked) {
      unlocked = true;
      try { // 無音を1つ鳴らす（古い iOS の解錠）
        const s = ac.createBufferSource(); s.buffer = ac.createBuffer(1, 1, 22050); s.connect(ac.destination); s.start(0);
      } catch (e) {}
      Object.keys(TRACKS).forEach(load);
      apply();
    }
  }
  ['pointerdown', 'touchend', 'click', 'keydown'].forEach((ev) => window.addEventListener(ev, unlock, { capture: true, passive: true }));

  // タブが裏に回ったら止める・戻ったら再開
  document.addEventListener('visibilitychange', () => {
    if (!ac) return;
    if (document.hidden) { if (ac.state === 'running') ac.suspend(); }
    else if (unlocked && ac.state !== 'running') ac.resume();
  });

  window.MeiroMusic = {
    ctx: () => ensureCtx(),
    setTrack(name) { want = name; apply(); },
    setEnabled(on) { enabled = !!on; apply(); },
    duck(on) { if (ducked === !!on) return; ducked = !!on; apply(); },
    // テスト用
    info: () => ({
      unlocked, enabled, ducked, want, playing: cur ? cur.name : null, state: ac ? ac.state : 'none',
      gain: cur ? cur.gain.gain.value : 0, target: level(),
      loop: cur ? { start: cur.src.loopStart, end: cur.src.loopEnd, loop: cur.src.loop } : null,
      regions: Object.fromEntries(Object.entries(bufs).map(([k, b]) => [k, b.region])),
    }),
    loopRegion, parseM4A,
  };
})();
