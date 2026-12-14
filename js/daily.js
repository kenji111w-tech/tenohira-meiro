// 今日の1回（日替わり・1日1回）：日本時間の日付から 面と玉を 1組 えらぶ（どの端末でも 同じ組）。
// 組の表 POOL は 自動操作で クリアできた（落ちずに・点数の穴 全部）組だけ（4〜60面・操作の説明が出る面は のぞく）。
// 書き方：「面:玉」 玉は w＝木の玉 i＝鉄球 c＝氷の玉 r＝ゴム玉。表を変えると 日ごとの組が 変わるので 変えない（足すときは 最後に）
// 記録は localStorage 'meiro.daily'（{date, started, done, score, time, stars, no, ball}）。面の記録（meiro.save）には 入れない
(function () {
  'use strict';
  var RAW = '4:wicr 5:wicr 6:wicr 7:wicr 8:wicr 9:wicr 10:wicr 11:wir 12:wir 13:wicr 14:wicr 15:wicr 16:wicr 17:wicr 18:wicr 19:wicr 20:wicr 21:wir 22:wicr 23:wicr 24:wicr 25:wi 26:wicr 27:wicr 28:wicr 29:wicr 30:wi 31:wicr 32:wicr 33:wicr 34:ir 35:wicr 36:wcr 37:wicr 38:wicr 39:wicr 40:wr 41:wicr 42:wicr 43:i 44:wicr 45:wicr 46:wicr 47:wicr 48:wicr 49:wicr 50:wicr 51:wicr 52:wicr 53:wicr 54:wicr 55:wicr 56:wcr 57:wicr 58:wicr 59:i 60:c';
  var B = { w: 'wood', i: 'iron', c: 'ice', r: 'rubber' };
  var POOL = [];
  RAW.split(' ').forEach(function (t) { var p = t.split(':'); p[1].split('').forEach(function (ch) { POOL.push({ no: +p[0], ball: B[ch] }); }); });
  function pick(date) {
    var K = window.KyuDaily;
    var h = K.hash('tenohira-meiro-daily-' + date);
    return POOL[Math.floor(K.rng(h)() * POOL.length)];
  }
  window.MEIRO_DAILY = { POOL: POOL, pick: pick, KEY: 'meiro.daily' };
})();
