"""手ざわり（ゴールの ころがし評価：なめらか／すいすい／ゴツゴツ）の確かめ。表示だけで ★・点数・記録は変わらない。
使い方:  python3 tests/test_feel.py   （外部への通信なし）
  F1 評価のきまり（かべに ゴツン の回数 と 目標タイム）
  F2 かべに ぶつかると 数える（かどで 2回 数えない・落ちて やりなおすと 0 から）
  F3 ゴールの画面に 評価。ゴツンの数が ちがっても ★・点数・記録（meiro.save）は 同じ
  F4 今日の1回の結果にも 評価。今日の記録（meiro.daily）の形は 同じ
  F5 動きを減らす設定では はねずに 出るだけ
  F6 320x568 / 375x667 / 390x844・横向きで はみ出さない・刻印と 重ならない
  全体 ページのエラー 0"""
import os, sys, json
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import serve, ok, results

URL = serve() + "/index.html"
SEEN = ("try{if(!sessionStorage.getItem('__m')){sessionStorage.setItem('__m','1');localStorage.setItem('meiro.tut',JSON.stringify({move:true,jump:true,hints:99}));"
        "localStorage.setItem('meiro.balls',JSON.stringify({seen:{iron:true,rubber:true,ice:true}}));"
        "localStorage.setItem('meiro.settings',JSON.stringify({ctl:'drag'}))}}catch(e){}")
GOAL = "(()=>{const M=__meiro,G=M.G;G.x=G.goal.x;G.y=G.goal.y;G.phase='goalin';G.anim=1;M.step(M.P.DT);return G.phase})()"
# 左が かべ・右が 床の ところに 玉を置いて 左へ ころがす
BUMP = """(n) => { const M = __meiro, G = M.G, map = G.stage.map; let at = null;
  for (let r = 1; r < map.length - 1 && !at; r++) for (let c = 0; c < map[r].length - 2; c++)
    if (map[r][c] === '#' && map[r][c + 1] === '.' && map[r][c + 2] === '.') { at = [c, r]; break; }
  const out = [];
  for (let k = 0; k < n; k++) {
    G.x = at[0] + 1 + M.P.R + 0.05; G.y = at[1] + 0.5; G.vx = -4; G.vy = 0; G.air = 0;
    for (let i = 0; i < 6; i++) M.step(M.P.DT);
    out.push(G.bumps); G.time += 0.3; }
  return out; }"""


def main():
    with sync_playwright() as p:
        br = p.chromium.launch()
        errs = []

        def page(w=390, h=844, reduced=False):
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, reduced_motion="reduce" if reduced else "no-preference")
            ctx.add_init_script(SEEN)
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
            pg.goto(URL)
            pg.wait_for_timeout(300)
            return ctx, pg

        def clear(pg, si, t, bumps):
            pg.evaluate("__meiro.startStage(%d, 'wood')" % si); pg.wait_for_timeout(250)
            pg.evaluate("(a)=>{const G=__meiro.G; G.time = a[0]; G.bumps = a[1];}", [t, bumps])
            pg.evaluate(GOAL)
            pg.wait_for_selector("#ovClear:not([hidden])", timeout=5000)
            pg.wait_for_timeout(200)
            return pg.evaluate("""({feel: document.getElementById('clearFeel') && document.getElementById('clearFeel').innerText,
              k: document.getElementById('clearFeel') && document.getElementById('clearFeel').className,
              total: document.getElementById('csTotal').textContent, stars: document.querySelectorAll('#clearStars .pop').length,
              save: localStorage.getItem('meiro.save')})""")

        # F1
        ctx, pg = page()
        g = pg.evaluate("[__meiro.rollGrade(9, 10, 0), __meiro.rollGrade(10, 10, 2), __meiro.rollGrade(9, 10, 3), __meiro.rollGrade(14, 10, 6), __meiro.rollGrade(14.1, 10, 1), __meiro.rollGrade(5, 10, 7)]")
        ok("F1 なめらか＝ゴツン2回まで かつ 目標以内", [x["k"] for x in g[:2]] == ["smooth", "smooth"], g[:2])
        ok("F1 すいすい＝6回まで かつ 目標の1.4倍まで", [x["k"] for x in g[2:4]] == ["good", "good"], g[2:4])
        ok("F1 ゴツゴツ＝それより 多い・おそい", [x["k"] for x in g[4:]] == ["rough", "rough"], g[4:])
        ok("F1 ひとこと（ゴツンの回数・目標より はやい/おそい）", g[0]["text"] == "かべに ゴツン 0回・目標より 1.0秒 はやい" and "おそい" in g[3]["text"], (g[0]["text"], g[3]["text"]))

        # F2
        pg.evaluate("__meiro.startStage(4, 'wood')"); pg.wait_for_timeout(250)
        b = pg.evaluate(BUMP, 3)
        ok("F2 かべに ぶつかるたびに 1つずつ 数える", b == [1, 2, 3], b)
        pg.evaluate("(()=>{const G=__meiro.G; G.bumpAt = G.time;})()")
        n0 = pg.evaluate("__meiro.G.bumps")
        pg.evaluate("(()=>{const M=__meiro,G=M.G; G.vx=-4; G.x -= 0; for(let i=0;i<3;i++) M.step(M.P.DT);})()")
        ok("F2 0.15秒の間の 続けての ゴツンは 1回に まとめる", pg.evaluate("__meiro.G.bumps") == n0)
        pg.evaluate("__meiro.resetBall(false)")
        ok("F2 落ちて やりなおすと（タイムと同じく）0 から", pg.evaluate("__meiro.G.bumps") == 0)

        # F3
        a = clear(pg, 4, 9.0, 0)
        ok("F3 ゴールに 評価（なめらか）", a["feel"] and a["feel"].startswith("なめらか") and "feel-smooth" in a["k"], a)
        pg.screenshot(path="/tmp/meiro-feel-clear.png")
        ctx.close()
        ctx, pg = page()
        c = clear(pg, 4, 9.0, 12)
        ok("F3 ゴツンが 多いと ゴツゴツ", c["feel"].startswith("ゴツゴツ") and "ゴツン 12回" in c["feel"], c["feel"])
        ok("F3 ゴツンの数が ちがっても ★・点数・記録（meiro.save）は 同じ", (a["total"], a["stars"], a["save"]) == (c["total"], c["stars"], c["save"]), (a, c))
        ok("F3 記録に 評価は 入らない", "bump" not in a["save"] and "feel" not in a["save"] and "grade" not in a["save"], a["save"])
        ctx.close()

        # F4（いちばん 低い 320x568 で）
        ctx, pg = page(320, 568)
        pg.evaluate("localStorage.removeItem('meiro.daily')"); pg.reload(); pg.wait_for_timeout(300)
        pg.click("#btnDaily"); pg.wait_for_timeout(500)
        pg.evaluate("(()=>{const G=__meiro.G; G.time = G.stage.target - 1; G.bumps = 4;})()")
        pg.evaluate(GOAL); pg.wait_for_timeout(500)
        d = pg.evaluate("({ov:!document.getElementById('ovDaily').hidden, feel:document.getElementById('dailyFeel')&&document.getElementById('dailyFeel').innerText, d:JSON.parse(localStorage.getItem('meiro.daily'))})")
        ok("F4 今日の1回の結果にも 評価（すいすい）", d["ov"] and d["feel"] and d["feel"].startswith("すいすい"), d)
        cd = pg.evaluate("(()=>{const c=document.querySelector('#ovDaily .card'); return [c.scrollHeight, c.clientHeight]})()")
        ok("F4 320x568 でも 今日の1回の カードに おさまる", cd[0] <= cd[1] + 1, cd)
        ok("F4 今日の記録の形は 同じ（評価は 入らない）", not any(k in d["d"] for k in ("bumps", "grade", "feel")), d["d"])
        ctx.close()

        # F5
        ctx, pg = page(reduced=True)
        clear(pg, 4, 9.0, 0)
        an = pg.evaluate("getComputedStyle(document.querySelector('#clearFeel b')).animationName")
        ok("F5 動きを減らす：うすく出るだけ", an == "feel-fade", an)
        ctx.close()

        # F6
        for w, h in ((320, 568), (375, 667), (390, 844), (844, 390), (568, 320)):
            ctx, pg = page(w, h)
            clear(pg, 4, 9.0, 0)
            pg.wait_for_timeout(500)
            r = pg.evaluate("""(()=>{const R=e=>e&&e.getClientRects().length?e.getBoundingClientRect():null; const out=[];
              const f=R(document.getElementById('clearFeel')), card=R(document.querySelector('#ovClear .card')), s=R(document.querySelector('.kyb-stamp'));
              const hit=(a,b)=>a&&b&&!(a.right<=b.left||a.left>=b.right||a.bottom<=b.top||a.top>=b.bottom);
              if(!f) out.push('no feel'); else { if(f.left<card.left-0.5||f.right>card.right+0.5) out.push('feel-x'); }
              // 横向きの ボタンと 刻印は 前から（この変更の前から 568x320 で 少し かかる）。評価そのものは どの向きでも 重ならない
              document.querySelectorAll(innerWidth > innerHeight ? '#clearFeel' : '#ovClear .btn, #clearFeel').forEach(e=>{ if(hit(R(e),s)) out.push('stamp:'+e.id); });
              const cd=document.querySelector('#ovClear .card'); if(cd.scrollHeight>cd.clientHeight+1) out.push('card-scroll:'+cd.scrollHeight+'>'+cd.clientHeight);
              if(document.documentElement.scrollWidth>innerWidth+0.5) out.push('scrollX');
              if(card.top<-0.5||card.bottom>innerHeight+0.5) out.push('card-y');
              return out;})()""")
            ok("F6 %dx%d：評価が はみ出さない・刻印と 重ならない" % (w, h), not r, r)
            ctx.close()

        ok("ページのエラー 0", not errs, errs[:5])
        br.close()
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


main()
