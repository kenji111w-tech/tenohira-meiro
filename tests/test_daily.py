"""今日の1回・結果を画像で保存の確かめ（Playwright / Python）
使い方:  python3 tests/test_daily.py   （外部への通信なし）
確かめること:
  D1 日本時間の日付（UTC 14:59 は前の日・15:00 で次の日）。同じ日付なら どの端末でも 同じ面と玉（別のブラウザで開いても）・日付で かわる
  D2 組の表：4〜60面・操作の説明が出る面はない・玉は 4種のどれか
  D3 タイトルの「今日の1回」→ その日の面と玉で始まる（まだ手に入れていない玉でも）。やりなおしボタンは出ない
  D4 ゴール → 今日の1回の結果（点・★・タイム）。面の記録（meiro.save）は 変わらない
  D5 1日1回：開き直すと「今日の記録」。押しても 新しく始まらず 結果を見るだけ。始めて やめた日は もう始まらない。次の日は また遊べる
  D6 結果の画像：720x960 の PNG ができる（点・キュッポのしるし）。ボタンで 保存（共有が使えないときは ダウンロード）
  D7 ふつうの面のクリアにも「結果を画像で保存」
  D8 タイトルの ボタンと 右下の刻印が 重ならない（320x568 / 375x667 / 390x844）
  全体 ページのエラー 0
写真：/home/claude/ui-refresh/shots/daily-tenohira-meiro.png（390x844 のタイトル）・daily-tenohira-meiro-card.png（画像）
"""
import os, sys, json, base64, pathlib
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import serve, ok, results

URL = serve() + "/index.html"
OUT = pathlib.Path(os.environ.get("DAILY_SHOTS", "/home/claude/ui-refresh/shots"))
SEEN = ("try{localStorage.setItem('meiro.tut',JSON.stringify({move:true,jump:true,hints:99}));"
        "localStorage.setItem('meiro.balls',JSON.stringify({seen:{iron:true,rubber:true,ice:true}}));"
        "localStorage.setItem('meiro.settings',JSON.stringify({ctl:'drag'}))}catch(e){}")
GOAL = "(()=>{const M=__meiro,G=M.G;G.x=G.goal.x;G.y=G.goal.y;G.phase='goalin';G.anim=1;M.step(M.P.DT);return G.phase})()"


def main():
    with sync_playwright() as p:
        br = p.chromium.launch()
        errs = []

        def page(w=390, h=844, clock=None):
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, accept_downloads=True)
            ctx.add_init_script(SEEN)
            if clock is not None:
                ctx.add_init_script("(()=>{const T=%d,R=Date.now;Date.now=()=>T+(R()-R.t0);R.t0=R();})()" % clock)
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
            pg.goto(URL)
            pg.wait_for_timeout(300)
            return ctx, pg

        # D1・D2
        ctx, pg = page()
        r = pg.evaluate("[__meiro.KD.jstDate(Date.UTC(2026,11,13,14,59)), __meiro.KD.jstDate(Date.UTC(2026,11,13,15,0))]")
        ok("D1 日本時間の日付（UTC 14:59→前の日・15:00→次の日）", r == ["2026-12-13", "2026-12-14"], r)
        days = [f"2026-12-{d:02d}" for d in range(1, 29)]
        a = pg.evaluate("(ds)=>ds.map(d=>JSON.stringify(__meiro.daily.pick(d)))", days)
        ctx.close()
        ctx, pg = page(320, 568)
        b = pg.evaluate("(ds)=>ds.map(d=>JSON.stringify(__meiro.daily.pick(d)))", days)
        ok("D1 同じ日付なら 別のブラウザでも 同じ面と玉", a == b, (a[:2], b[:2]))
        ok("D1 日付で かわる（28日で 20組以上）", len(set(a)) >= 20, len(set(a)))
        pool = pg.evaluate("__meiro.daily.POOL.map(e=>[e.no,e.ball,!!MEIRO_STAGES[e.no-1].tut])")
        bad = [e for e in pool if not (4 <= e[0] <= 60) or e[2] or e[1] not in ("wood", "iron", "ice", "rubber")]
        ok(f"D2 組の表（{len(pool)}組）：4〜60面・説明の面なし・4種の玉", len(pool) >= 100 and not bad, bad[:3])
        ctx.close()

        # D3〜D6
        ctx, pg = page()
        pg.evaluate("localStorage.removeItem('meiro.daily'); localStorage.removeItem('meiro.save')")
        pg.reload(); pg.wait_for_timeout(300)
        today = pg.evaluate("__meiro.KD.jstDate()")
        want = pg.evaluate("__meiro.daily.pick(__meiro.KD.jstDate())")
        ok("D3 タイトルに 今日の1回（日替わり・1日1回）", pg.is_visible("#btnDaily") and "1日1回" in pg.inner_text("#dailySub"), pg.inner_text("#btnDaily"))
        pg.screenshot(path=str(OUT / "daily-tenohira-meiro.png"))
        pg.click("#btnDaily"); pg.wait_for_timeout(400)
        st = pg.evaluate("({play:!document.getElementById('scrPlay').hidden, no:__meiro.G.stage.no, ball:__meiro.G.ball.id, daily:__meiro.G.daily,"
                         " retry:document.getElementById('btnRetry').hidden, saved:JSON.parse(localStorage.getItem('meiro.daily')), hint:document.getElementById('playHint').textContent})")
        ok("D3 その日の面と玉で始まる（まだ手に入れていない玉でも）", st["play"] and st["no"] == want["no"] and st["ball"] == want["ball"] and st["daily"], (st, want))
        ok("D3 やりなおしボタンは出ない・ひとことに「今日の1回」", st["retry"] and st["hint"].startswith("今日の1回"), st["hint"])
        ok("D5 始めた時点で 今日の1回を使った印（meiro.daily）", st["saved"]["date"] == today and st["saved"]["started"] and not st["saved"]["done"], st["saved"])
        pg.wait_for_timeout(1200)
        ph = pg.evaluate(GOAL)
        pg.wait_for_timeout(500)
        res = pg.evaluate("({ov:!document.getElementById('ovDaily').hidden, clear:!document.getElementById('ovClear').hidden, score:+document.getElementById('dailyScore').textContent,"
                          " stars:document.querySelectorAll('#dailyStars .pop').length, info:document.getElementById('dailyInfo').innerText, save:localStorage.getItem('meiro.save'), d:JSON.parse(localStorage.getItem('meiro.daily'))})")
        ok("D4 ゴール → 今日の1回の結果（点・★・タイム）", ph == "clear" and res["ov"] and not res["clear"] and res["score"] >= 1000 and res["stars"] >= 1 and "タイム" in res["info"], res)
        ok("D4 面の記録（meiro.save）は 変わらない（面の記録なし。ver 1.1 から 版の rev だけ 入る）", res["save"] in (None, '{"stages":{}}', '{"stages":{},"rev":2}', '{"stages":{},"rev":3}'), res["save"])   # 版は ver 1.2 で 3
        ok("D5 結果を記録（done・点）", res["d"]["done"] and res["d"]["score"] == res["score"], res["d"])
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.screenshot(path=str(OUT / "daily-tenohira-meiro-result.png"))
        # D6 画像
        info = pg.evaluate("(()=>{const c=__meiro.makeCard();const g=c.getContext('2d');const px=g.getImageData(142,856,1,1).data;return {w:c.width,h:c.height,url:c.toDataURL('image/png'),mark:[px[0],px[1],px[2]]}})()")
        open(OUT / "daily-tenohira-meiro-card.png", "wb").write(base64.b64decode(info["url"].split(",")[1]))
        ok("D6 結果の画像 720x960 の PNG（キュッポのしるし入り）", info["w"] == 720 and info["h"] == 960 and info["url"].startswith("data:image/png") and len(info["url"]) > 20000
           and info["mark"][0] > 200 and info["mark"][2] < 120, (info["w"], info["h"], len(info["url"]), info["mark"]))
        with pg.expect_download() as dl:
            pg.click("#btnDailyCard")
        d = dl.value
        ok("D6 「結果を画像で保存」→ PNG を保存（共有が使えないときは ダウンロード）", d.suggested_filename == f"tenohira-meiro-{today}-{res['score']}.png", d.suggested_filename)
        # D5 開き直す
        pg.reload(); pg.wait_for_timeout(300)
        sub = pg.inner_text("#dailySub")
        ok("D5 開き直すと「今日の記録」・ボタンは うすく", "今日の記録" in sub and pg.evaluate("document.getElementById('btnDaily').classList.contains('done')"), sub)
        before = pg.evaluate("localStorage.getItem('meiro.daily')")
        pg.click("#btnDaily"); pg.wait_for_timeout(300)
        ok("D5 押しても 新しく始まらず 結果を見るだけ", pg.is_visible("#ovDaily") and pg.evaluate("document.getElementById('scrPlay').hidden") and pg.evaluate("localStorage.getItem('meiro.daily')") == before)
        pg.click("#btnDailyHome"); pg.wait_for_timeout(200)
        ok("D5 タイトルへ もどる", pg.is_visible("#btnDaily") and not pg.is_visible("#ovDaily"))
        # 始めて やめた日
        pg.evaluate("localStorage.setItem('meiro.daily', JSON.stringify({date:__meiro.KD.jstDate(), started:true, done:false, score:0}))")
        pg.reload(); pg.wait_for_timeout(300)
        pg.click("#btnDaily"); pg.wait_for_timeout(300)
        ok("D5 始めて やめた日は もう始まらない（今日は もう遊んだよ）", pg.evaluate("document.getElementById('scrPlay').hidden") and "もう遊んだ" in pg.inner_text("#dailySub"), pg.inner_text("#dailySub"))
        # 次の日
        pg.evaluate("localStorage.setItem('meiro.daily', JSON.stringify({date:'2000-01-01', started:true, done:true, score:1234}))")
        pg.reload(); pg.wait_for_timeout(300)
        pg.click("#btnDaily"); pg.wait_for_timeout(300)
        ok("D5 前の日の記録なら 今日は また遊べる", pg.is_visible("#scrPlay") and pg.evaluate("__meiro.G.daily"))
        # D7 ふつうの面
        pg.evaluate("localStorage.removeItem('meiro.daily')")
        pg.reload(); pg.wait_for_timeout(300)
        pg.click("#btnStart"); pg.click("[data-stage='1']"); pg.wait_for_timeout(1300)
        pg.evaluate(GOAL); pg.wait_for_timeout(400)
        ok("D7 ふつうの面のクリア：画像の保存ボタン・面の記録は 今までどおり", pg.is_visible("#btnClearCard") and pg.evaluate("!!JSON.parse(localStorage.getItem('meiro.save')).stages[1]")
           and not pg.evaluate("__meiro.G.daily") and not pg.evaluate("document.getElementById('btnRetry').hidden"))
        with pg.expect_download() as dl:
            pg.click("#btnClearCard")
        ok("D7 ふつうの面の画像も 保存できる", dl.value.suggested_filename.startswith("tenohira-meiro-"), dl.value.suggested_filename)
        ctx.close()

        # D8 刻印と重ならない
        for w, h in [(320, 568), (375, 667), (390, 844)]:
            ctx, pg = page(w, h)
            pg.wait_for_timeout(700)
            r = pg.evaluate("""(()=>{const R=e=>e&&e.getClientRects().length?e.getBoundingClientRect():null;
              const s=R(document.querySelector('.kyb-stamp'));const out=[];
              for(const id of ['btnStart','btnDaily','btnTitleSettings']){const b=R(document.getElementById(id));
                if(!b||b.bottom>innerHeight||b.top<0) out.push(id+':はみ出し');
                if(s&&b&&!(s.right<=b.left||s.left>=b.right||s.bottom<=b.top||s.top>=b.bottom)) out.push(id+':刻印');}
              return {out, stamp:!!s}})()""")
            ok(f"D8 {w}x{h}：タイトルのボタンが 画面の中・刻印と重ならない", not r["out"], r)
            ctx.close()

        ok("ページのエラー 0", not errs, errs[:5])
        br.close()
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


main()
