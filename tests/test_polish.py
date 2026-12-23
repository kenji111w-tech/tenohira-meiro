#!/usr/bin/env python3
"""手のひら迷路 磨き（設定書 v1・顔だけ）の テスト。 python3 tests/test_polish.py
玉の 顔が 共通リグ（js/kyuppo-rig.js＝brand の 写し）・表情の 対応・曲は 変えない・リグが なくても 前の 顔で 動く"""
import os, sys, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import serve
from playwright.sync_api import sync_playwright
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
res = []
def ok(c, name, d=''):
    res.append(bool(c)); print(('  OK  ' if c else '  NG  ') + name + (('  … ' + str(d)) if d and not c else ''), flush=True)
BR = '/home/claude/brand/bible/kyuppo-rig.js'
if os.path.exists(BR): ok(open(BR).read() == open(os.path.join(REPO, 'js/kyuppo-rig.js')).read(), 'リグの 写しが brand と 同じ')
diff = subprocess.run(['git', 'diff', '--stat', '671bce3', '--', 'js/music.js', 'audio'], cwd=REPO, capture_output=True, text=True).stdout.strip()
ok(diff == '', '曲（js/music.js・audio/）は 変えない（オーナーの お気に入り）', diff)
url = serve() + '/index.html'
errs = []
DRAW = """(useRig) => { const keep = window.KyuppoRig; if (!useRig) window.KyuppoRig = undefined;
  const cv = document.createElement('canvas'); cv.width = cv.height = 120; const c = cv.getContext('2d'); const out = {};
  for (const m of ['normal', 'happy', 'jump', 'fall']) for (const b of __meiro.BALLS) for (const r of [14, 44]) {
    c.clearRect(0, 0, 120, 120); MeiroLook.drawChara(c, 60, 66, r, MeiroLook.L, { mood: m, ball: b }); }
  MeiroLook.drawChara(c, 60, 66, 44, MeiroLook.L, { mood: 'normal', blink: true });
  const d = c.getImageData(0, 0, 120, 120).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i]) n++;
  window.KyuppoRig = keep; return n; }"""
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 844}); pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(url); pg.wait_for_timeout(500)
    ok(pg.evaluate('!!window.KyuppoRig && MeiroLook.RIG_MOOD.fall === "surprised" && MeiroLook.RIG_MOOD.jump === "excited" && MeiroLook.RIG_MOOD.happy === "happy"'), '表情：ゴール＝うれしい・とぶ＝わくわく・落ちる＝びっくり')
    ok(pg.evaluate(DRAW, True) > 1000, 'リグの 顔で 4しゅの 玉 × 表情 × 大小を かける')
    ok(pg.evaluate(DRAW, False) > 1000, 'リグが 読めない ときは 前の 顔で かける')
    b.close()
ok(not errs, 'ページエラー 0', errs)
print('%d 件中 %d 件 OK' % (len(res), sum(res)))
sys.exit(0 if all(res) else 1)
