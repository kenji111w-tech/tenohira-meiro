"""玉（ボール）の確かめ（Playwright / Python）
使い方:  python3 tests/test_balls.py   （外部への通信なし）
確かめること:
  P1 玉ごとの動き（テスト専用の面で 測る。ゲームの面えらびには出さない）：
     動き出し（いちばん傾けて 1秒で進む距離）・止まりにくさ（速さ5から反対へ傾けて止まるまで）・
     すべり（速さ4で 手をはなして 2秒）・はずみ（壁に速さ4で当たった はね返り・ゆっくり 当たった はね返り＝ゴムの kick）・矢印の床に押される・いちばん速い速さ
  P2 木の玉は 今までの きまり（加速7・抵抗0.35・最高7・はね返り40%）のまま
  B1 さいしょは 木の玉だけ：面を押すと 玉えらびを出さずに 始まる
  B2 30面を クリアすると 「鉄球が 手に入った！」→ ためしてみる（説明 → ころがすと始まる → ゴールで「できた！」→ 面えらび）
  B3 そのあと 面を押すと 玉えらび（木・鉄は えらべる／氷・ゴムは 鍵で押せない）。知らせは 1回だけ
  B4 最高タイムは 玉ごとに（save.stages[n].bt）。玉えらびに 出る
  B5 解放の面は balls.js の unlock だけ（鉄30/氷50/ゴム60。12/10 オーナー指示）。50面で 氷・60面で ゴム
  B6 設定「操作の説明を もう一度見る」で 玉の知らせも また出る
  B7 玉えらび・知らせが 320 幅で はみ出さない
  全体 ページのエラー 0
写真（MEIRO_SHOTS）：ball-pick.png ball-new-iron.png ball-try-iron.png ball-try-done.png
"""
import asyncio, os, sys, json
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import serve, ok, results, SHOTS

URL = serve() + "/index.html"
NO_TUT = "try{localStorage.setItem('meiro.tut',JSON.stringify({move:true,jump:true,hints:99}))}catch(e){}"

# 物理を測る（テスト専用の面を その場で足して 測ったら 外す）
PHYS_JS = r"""(() => {
  const M = __meiro, G = M.G, P = M.P;
  [30, 50, 60].forEach((n) => { M.save.stages[n] = { best: 1, stars: 1 }; });
  const room = ['#######', ...Array(22).fill('#.....#'), '#..S.G#', '#######'];
  const band = ['#######', '#.....#', '#.....#', '#>>>>>#', '#>>>>>#', '#.....#', '#..S..#', '#.....#', '#..G..#', '#######'];
  const use = (map, ball) => { MEIRO_STAGES.push({ no: 99, name: 't', hint: '', target: 9, map }); M.startStage(MEIRO_STAGES.length - 1, ball); MEIRO_STAGES.pop(); G.phase = 'play'; G.paused = false; };
  const run = (sec, tx, ty, until) => { let t = 0; while (t < sec) { G.tiltX = tx; G.tiltY = ty; M.step(P.DT); t += P.DT; if (until && until()) break; } return t; };
  const out = {};
  for (const b of M.BALLS) {
    const r = {};
    // 動き出し：いちばん傾けて 1秒
    use(room, b.id); G.x = 3.5; G.y = 22; run(1, 0, -1); r.go1s = +(22 - G.y).toFixed(2);
    // いちばん速い（長く傾けつづける）
    use(room, b.id); G.x = 3.5; G.y = 22.5; let vm = 0; run(3, 0, -1, () => { vm = Math.max(vm, Math.hypot(G.vx, G.vy)); return G.y < 2; }); r.vtop = +vm.toFixed(2);
    // 止まりにくさ：速さ5から 反対へ いちばん傾けて 止まるまで
    use(room, b.id); G.x = 3.5; G.y = 20; G.vy = -5; const y0 = G.y; run(5, 0, 1, () => G.vy >= 0); r.stop = +(y0 - G.y).toFixed(2);
    // すべり：速さ4で 手をはなして 2秒
    use(room, b.id); G.x = 3.5; G.y = 20; G.vy = -4; run(2, 0, 0); r.coast = +(20 - G.y).toFixed(2); r.coastV = +Math.abs(G.vy).toFixed(2);
    // はずみ：右の壁に 速さ4で
    use(room, b.id); G.x = 4.5; G.y = 10.5; G.vx = 4; G.vy = 0; let vin = 4; run(0.5, 0, 0, () => { if (G.vx > 0) { vin = G.vx; return false; } return true; }); r.bounce = +(-G.vx / vin).toFixed(2);
    // 矢印の床（右へ押す 2列）を 上へ よこぎる：横に流された距離
    // 壁に ゆっくり（速さ 0.8）当たる → はね返りの速さ（ゴムは kick で 必ず 少し はね返る＝壁に ぴたっと 止まれない）
    use(room, b.id); G.x = 5.5; G.y = 10.5; G.vx = 0.8; G.vy = 0; run(0.5, 0, 0, () => G.vx < 0); r.soft = +(-G.vx).toFixed(2);
    use(band, b.id); G.x = 3.5; G.y = 6.5; let dr = 0; run(3, 0, -1, () => G.y < 2.6); dr = G.x - 3.5; r.arrowDrift = +dr.toFixed(2);
    out[b.id] = r;
  }
  out.params = Object.fromEntries(M.BALLS.map((b) => [b.id, { acc: b.acc, damp: b.damp, vmax: b.vmax, bounce: b.bounce, arrow: b.arrow, push: b.push, magnet: b.magnet, unlock: b.unlock }]));
  return out;
})()"""


async def main():
    errs = []
    async with async_playwright() as p:
        br = await p.chromium.launch()
        ctx = await br.new_context(viewport={"width": 390, "height": 844})
        await ctx.add_init_script(NO_TUT)
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
        await pg.goto(URL)
        await pg.evaluate("localStorage.removeItem('meiro.save');localStorage.removeItem('meiro.balls')")
        await pg.goto(URL)

        # ---------- 物理 ----------
        ph = await pg.evaluate(PHYS_JS)
        print("  玉ごとの きまり:", json.dumps(ph["params"], ensure_ascii=False), flush=True)
        for k in ("wood", "iron", "rubber", "ice"):
            print(f"  {k:6s}", json.dumps(ph[k], ensure_ascii=False), flush=True)
        w, i, r, c = ph["wood"], ph["iron"], ph["rubber"], ph["ice"]
        pw = ph["params"]["wood"]
        ok("P2 木の玉は 今までのきまり（加速7・抵抗0.35・最高7・はね返り40%）", (pw["acc"], pw["damp"], pw["vmax"], pw["bounce"]) == (7, 0.35, 7, 0.4) and abs(w["bounce"] - 0.4) < 0.03, pw)
        ok("P1 鉄球：動き出しが ゆっくり（1秒で 木より 短い）", i["go1s"] < w["go1s"] * 0.75, (i["go1s"], w["go1s"]))
        ok("P1 鉄球：止まりにくい（反対へ傾けて 止まるまでが 木より長い）", i["stop"] > w["stop"] * 1.4, (i["stop"], w["stop"]))
        ok("P1 鉄球：矢印の床に 押されにくい（横へ流されるのが 木の半分より少ない）", abs(i["arrowDrift"]) < abs(w["arrowDrift"]) * 0.5, (i["arrowDrift"], w["arrowDrift"]))
        ok("P1 ゴムの玉：壁で はずむ（はね返り 0.8 以上・木の2倍以上）", r["bounce"] >= 0.8 and r["bounce"] > w["bounce"] * 2, (r["bounce"], w["bounce"]))
        ok("P1 ゴムの玉：壁に ゆっくり 当たっても 必ず はね返る（kick：速さ0.8で 当たって 1.2 以上・木は 0.5 未満）", r["soft"] >= 1.2 and w["soft"] < 0.5, (r["soft"], w["soft"]))
        ok("P1 ゴムの玉：勢いが へりにくい（手をはなして2秒後の速さが 木より大きい）", r["coastV"] > w["coastV"], (r["coastV"], w["coastV"]))
        ok("P1 氷の玉：すべって止まりにくい（手をはなして2秒で 木より遠く・速さが ほぼ へらない）", c["coast"] > w["coast"] and c["coastV"] > 3.6, (c["coast"], c["coastV"], w["coast"]))
        ok("P1 氷の玉：まっすぐが速い（いちばん速い速さが 木より上）", c["vtop"] > w["vtop"] + 1, (c["vtop"], w["vtop"]))
        ok("P1 氷の玉：止まるまでが 木より長い", c["stop"] > w["stop"] * 1.2, (c["stop"], w["stop"]))

        # ---------- B1 さいしょは 木の玉だけ ----------
        await pg.goto(URL)
        await pg.evaluate("localStorage.removeItem('meiro.save');localStorage.removeItem('meiro.balls')")
        await pg.goto(URL)
        await pg.click("#btnStart"); await pg.click("[data-stage='1']"); await pg.wait_for_timeout(200)
        b1 = await pg.evaluate("[__meiro.G.ball.id, __meiro.G.stage.no, !document.getElementById('ovBall').hidden]")
        ok("B1 さいしょは 木の玉だけ（玉えらびは出ずに 始まる）", b1 == ["wood", 1, False], b1)

        # ---------- B2 30面クリア → 鉄球 ----------
        save9 = "localStorage.setItem('meiro.save',JSON.stringify({stages:Object.fromEntries(Array.from({length:29},(_, i)=>[i+1,{best:1000,stars:1}]))}))"
        await pg.evaluate(save9); await pg.goto(URL)
        await pg.click("#btnStart"); await pg.click("[data-stage='30']"); await pg.wait_for_timeout(200)
        pre = await pg.evaluate("[!document.getElementById('ovBall').hidden, __meiro.G.ball.id]")
        await pg.evaluate("(()=>{const G=__meiro.G;G.phase='play';G.paused=false;G.time=5;G.x=G.goal.x;G.y=G.goal.y;for(let i=0;i<200&&G.phase!=='clear';i++)__meiro.step(__meiro.P.DT);})()")
        await pg.wait_for_timeout(1300)
        nb = await pg.evaluate("[!document.getElementById('ovClear').hidden, !document.getElementById('ovNewBall').hidden, document.getElementById('nbName').textContent, document.getElementById('nbLines').innerText]")
        await pg.screenshot(path=f"{SHOTS}/ball-new-iron.png")
        ok("B2 30面を クリアすると「鉄球が 手に入った！」と 特徴", pre == [False, "wood"] and nb[0] and nb[1] and nb[2] == "鉄球が 手に入った！" and "磁石" in nb[3], (pre, nb))
        await pg.click("#btnNbTry"); await pg.wait_for_timeout(300)
        t1 = await pg.evaluate("[__meiro.G.ball.id, __meiro.G.stage.practice, __meiro.G.phase, !document.getElementById('tut').hidden, document.getElementById('tutMsg').textContent, __meiro.G.si]")
        await pg.screenshot(path=f"{SHOTS}/ball-try-iron.png")
        await pg.keyboard.down("ArrowUp"); await pg.wait_for_timeout(700); await pg.keyboard.up("ArrowUp"); await pg.wait_for_timeout(1500)
        t2 = await pg.evaluate("[__meiro.G.phase, document.getElementById('tut').hidden]")
        ok("B2 ためしてみる：鉄球で ためす場所（説明 → ころがすと 始まる）", t1[0] == "iron" and t1[1] == "iron" and t1[2] == "tut" and t1[3] and t1[4].startswith("鉄球：") and t2 == ["play", True], (t1, t2))
        await pg.evaluate("(()=>{const G=__meiro.G;G.x=G.goal.x;G.y=G.goal.y;G.vx=G.vy=0;for(let i=0;i<200&&G.phase!=='clear';i++)__meiro.step(__meiro.P.DT);})()")
        await pg.wait_for_timeout(300)
        d = await pg.evaluate("[!document.getElementById('ovNewBall').hidden, document.getElementById('nbName').textContent, JSON.stringify(__meiro.save.stages[0]||null)]")
        await pg.screenshot(path=f"{SHOTS}/ball-try-done.png")
        await pg.click("#btnNbLater"); await pg.wait_for_timeout(200)
        sel = await pg.is_visible("#scrSelect")
        ok("B2 ゴールで「できた！」→ 面えらびへ（ためす場所は 記録しない）", d[0] and d[1] == "できた！" and d[2] == "null" and sel, (d, sel))

        # ---------- B3 玉えらび ----------
        await pg.click("[data-stage='3']"); await pg.wait_for_timeout(200)
        b3 = await pg.evaluate("""(()=>{const bs=[...document.querySelectorAll('#ballList .ball-btn')];
          return {nb:!document.getElementById('ovNewBall').hidden, pick:!document.getElementById('ovBall').hidden,
                  ids:bs.map(b=>b.dataset.ball), en:bs.map(b=>!b.disabled), txt:bs.map(b=>b.innerText.replace(/\\n/g,' '))}})()""")
        await pg.screenshot(path=f"{SHOTS}/ball-pick.png")
        ok("B3 玉えらび：木・鉄は えらべる／氷・ゴムは 鍵（押せない・50面/60面）・知らせは 出ない", (not b3["nb"]) and b3["pick"] and b3["ids"] == ["wood", "iron", "ice", "rubber"] and b3["en"] == [True, True, False, False] and "50面" in b3["txt"][2] and "60面" in b3["txt"][3], b3)
        await pg.click("[data-ball='ice']", force=True); await pg.wait_for_timeout(100)
        still = await pg.is_visible("#ovBall")
        await pg.click("[data-ball='iron']"); await pg.wait_for_timeout(200)
        b3b = await pg.evaluate("[__meiro.G.ball.id, __meiro.G.stage.no, __meiro.settings.ball]")
        ok("B3 鍵の玉は 押しても始まらない・鉄球を押すと 鉄球で始まる（次も 鉄球が えらばれている）", still and b3b == ["iron", 3, "iron"], (still, b3b))

        # ---------- B4 玉ごとの記録 ----------
        fin = "(t)=>{const G=__meiro.G;G.phase='play';G.paused=false;G.time=t;G.x=G.goal.x;G.y=G.goal.y;G.vx=G.vy=0;for(let i=0;i<200&&G.phase!=='clear';i++)__meiro.step(__meiro.P.DT);}"
        await pg.evaluate(f"({fin})(9.04)")
        info_iron = await pg.inner_text("#clearInfo")
        await pg.evaluate("__meiro.startStage(2,'wood')"); await pg.evaluate(f"({fin})(12.3)")
        await pg.evaluate("__meiro.startStage(2,'iron')"); await pg.evaluate(f"({fin})(11.0)")
        bt = await pg.evaluate("JSON.parse(localStorage.getItem('meiro.save')).stages[3].bt")
        await pg.click("#btnClearSelect"); await pg.click("[data-stage='3']"); await pg.wait_for_timeout(200)
        recs = await pg.evaluate("[...document.querySelectorAll('#ballList .rec')].map(e=>e.textContent)")
        ok("B4 最高タイムは 玉ごと（遅い記録で 上書きしない）・クリア画面と 玉えらびに出る", bt == {"iron": 9.0, "wood": 12.3} and "鉄球の さいこうタイム 9.0" in info_iron and recs[:2] == ["さいこう 12.3 秒", "さいこう 9.0 秒"], (bt, info_iron, recs))
        await pg.click("#btnBallBack")

        # ---------- B5 50面（氷）・60面（ゴム） ----------
        un = await pg.evaluate("__meiro.BALLS.map(b=>[b.id,b.unlock])")
        res = {}
        for no, bid in ((50, "ice"), (60, "rubber")):
            await pg.evaluate(f"(()=>{{const s=JSON.parse(localStorage.getItem('meiro.save'));for(let i=1;i<{no};i++)s.stages[i]=s.stages[i]||{{best:1000,stars:1}};localStorage.setItem('meiro.save',JSON.stringify(s))}})()")
            await pg.goto(URL); await pg.click("#btnStart"); await pg.click(f"[data-stage='{no}']"); await pg.wait_for_timeout(200)
            if await pg.is_visible("#ovBall"): await pg.click("[data-ball='wood']"); await pg.wait_for_timeout(200)
            await pg.evaluate(f"({fin})(5)"); await pg.wait_for_timeout(1300)
            res[no] = await pg.evaluate("[document.getElementById('nbName').textContent, !document.getElementById('ovNewBall').hidden]")
            await pg.click("#btnNbLater")
        ok("B5 解放は unlock（鉄30/氷50/ゴム60）：50面で 氷・60面で ゴム", un == [["wood", 0], ["iron", 30], ["ice", 50], ["rubber", 60]] and res[50] == ["氷の玉が 手に入った！", True] and res[60] == ["ゴムの玉が 手に入った！", True], (un, res))

        # ---------- B6 もう一度見る ----------
        await pg.click("#btnClearSelect"); await pg.click("#btnSelectBack"); await pg.click("#btnTitleSettings"); await pg.click("#btnTutAgain"); await pg.click("#btnSettingsClose")
        await pg.click("#btnStart"); await pg.click("[data-stage='1']"); await pg.wait_for_timeout(200)
        again = await pg.evaluate("[!document.getElementById('ovNewBall').hidden, document.getElementById('nbName').textContent]")
        ok("B6 設定「操作の説明を もう一度見る」で 玉の知らせも また出る", again == [True, "鉄球が 手に入った！"], again)

        # ---------- B7 320幅 ----------
        bad = []
        for wdt, hgt in ((320, 568), (390, 844)):
            await pg.set_viewport_size({"width": wdt, "height": hgt})
            await pg.wait_for_timeout(100)
            for ov in ("#ovNewBall",):
                r7 = await pg.evaluate(f"""(()=>{{const W=innerWidth,H=innerHeight,c=document.querySelector('{ov} .card').getBoundingClientRect();return [c.left>=0&&c.right<=W, Math.round(c.height), H]}})()""")
                if not r7[0]: bad.append((wdt, ov, r7))
            for _ in range(4):
                if await pg.is_visible("#ovNewBall"): await pg.click("#btnNbLater"); await pg.wait_for_timeout(50)  # 手に入った玉の数だけ 知らせ
            await pg.wait_for_timeout(100)
            r8 = await pg.evaluate("""(()=>{const W=innerWidth,c=document.querySelector('#ovBall .card');const r=c.getBoundingClientRect();
               const over=[...c.querySelectorAll('*')].filter(e=>{const q=e.getBoundingClientRect();return q.right>W+0.5||q.left<-0.5}).length;
               return [over, c.scrollHeight<=c.clientHeight+1, document.documentElement.scrollWidth<=W]})()""")
            if r8[0] or not r8[2]: bad.append((wdt, "ovBall", r8))
            if wdt == 320: await pg.screenshot(path=f"{SHOTS}/ball-pick-320.png")
            await pg.click("#btnBallBack")
            await pg.evaluate("__meiro.ballSeen.seen={};"); await pg.click("[data-stage='1']"); await pg.wait_for_timeout(150)
        ok("B7 玉えらび・知らせが 320/390 幅で はみ出さない", not bad, bad)

        ok("ページのエラー 0", not errs, errs[:5])
        await br.close()
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


asyncio.run(main())
