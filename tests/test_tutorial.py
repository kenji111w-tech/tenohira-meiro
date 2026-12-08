"""操作の説明（チュートリアル）と ゴールの見た目の確かめ（Playwright / Python）
使い方:  python3 tests/test_tutorial.py   （外部への通信なし）
確かめること:
  U1 1面を初めて始めると ころがす説明が出る（止まっている・読むだけでは閉じない）。矢印キーで傾けると「できた！」→ 始まる
  U2 2回目は出ない（localStorage meiro.tut）
  U3 3面（ジャンプが初めている面）で ジャンプの説明。PC はスペースの言い方。クリック（タップ）すると その場でとんで「できた！」→ 始まる
  U4 スマホ（なぞる操作）の言い方：なぞる／タップ（ほかの指）。タッチのタップで閉じる。320幅でもはみ出さない
  U5 設定「操作の説明を もう一度見る」で また出る
  U6 穴の手前の「タップで ジャンプ」吹き出し：近づくと出る・最初の3回だけ
  U7 ゴールの見た目：3案とも ゴールは緑・旗（黄）、落とし穴は暗い。ゴールの文字ラベルは残る
  全体 ページのエラー 0
写真（MEIRO_SHOTS、標準 /tmp/meiro-shots）：goal-s01.png goal-s30.png tut-jump.png tut-move.png hint-bubble.png
"""
import asyncio, os, sys, json
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import serve, ok, results, SHOTS, BALLS_SEEN, pick_ball

URL = serve() + "/index.html"
OPEN_ALL = BALLS_SEEN + ";localStorage.setItem('meiro.save',JSON.stringify({stages:Object.fromEntries(Array.from({length:30},(_, i)=>[i+1,{best:1000,stars:1}]))}))"


async def open_stage(pg, no, look=None, wait=400):
    await pg.goto(URL + (f"?look={look}" if look else ""))
    await pg.click("#btnStart")
    await pg.click(f"[data-stage='{no}']")
    await pick_ball(pg)
    await pg.wait_for_timeout(wait)


async def state(pg):
    return await pg.evaluate("""(()=>{const G=__meiro.G,t=document.getElementById('tut');return {ph:G.phase,time:+G.time.toFixed(2),
      tut:!t.hidden,kind:t.dataset.kind,mode:t.dataset.mode,msg:document.getElementById('tutMsg').textContent,
      sub:document.getElementById('tutSub').textContent,done:!document.getElementById('tutDone').hidden,air:G.air,
      seen:JSON.parse(localStorage.getItem('meiro.tut')||'{}')}})()""")


async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch()
        errs = []

        def watch(pg):
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: m.type == "error" and errs.append(m.text))

        # ---- PC（タッチなし） ----
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        pg = await ctx.new_page(); watch(pg)
        await pg.goto(URL); await pg.evaluate("localStorage.clear()")

        # U1 1面：ころがす説明
        await open_stage(pg, 1)
        s = await state(pg)
        ok("U1 1面を初めて始めると 説明が出る（止まっている）", s["tut"] and s["kind"] == "move" and s["ph"] == "tut", s)
        ok("U1 PC の言い方（矢印キー）", s["mode"] == "pc" and "矢印キー" in s["msg"], s["msg"])
        await pg.wait_for_timeout(700)
        await pg.mouse.click(195, 500)  # 読むだけ・クリックでは閉じない
        await pg.wait_for_timeout(300)
        s2 = await state(pg)
        ok("U1 待っても・クリックしても閉じない（タイム0・玉も動かない）", s2["tut"] and not s2["done"] and s2["time"] == 0 and s2["ph"] == "tut", s2)
        await pg.screenshot(path=f"{SHOTS}/tut-move-pc.png")
        await pg.keyboard.down("ArrowUp"); await pg.wait_for_timeout(450); await pg.keyboard.up("ArrowUp")
        s3 = await state(pg)
        ok("U1 矢印キーで傾けると「できた！」", s3["done"] and s3["seen"].get("move") is True, s3)
        await pg.wait_for_timeout(1300)
        s4 = await state(pg)
        ok("U1 そのあと 説明が閉じて 始まる", not s4["tut"] and s4["ph"] == "play", s4)

        # U2 2回目は出ない
        await open_stage(pg, 1)
        s = await state(pg)
        ok("U2 2回目は 説明が出ない", not s["tut"] and s["ph"] == "play", s)

        # U3 3面：ジャンプの説明（PC）
        await pg.evaluate(OPEN_ALL)
        await open_stage(pg, 3)
        s = await state(pg)
        ok("U3 3面で ジャンプの説明が出る", s["tut"] and s["kind"] == "jump" and s["ph"] == "tut", s)
        ok("U3 PC の言い方（スペースキー）", "スペース" in s["msg"] and "クリック" in s["sub"], s["msg"] + " / " + s["sub"])
        await pg.wait_for_timeout(500)
        s = await state(pg)
        ok("U3 説明の間は タイムが進まない", s["time"] == 0, s["time"])
        await pg.mouse.click(195, 450)  # クリック＝タップ
        await pg.wait_for_timeout(120)
        s = await state(pg)
        ok("U3 タップ（クリック）で その場でジャンプして「できた！」", s["done"] and s["air"] > 0 and s["seen"].get("jump") is True, s)
        await pg.wait_for_timeout(1400)
        s = await state(pg)
        ok("U3 そのあと 閉じて 始まる", not s["tut"] and s["ph"] == "play", s)
        await open_stage(pg, 3)
        s = await state(pg)
        ok("U3 2回目は 出ない", not s["tut"] and s["ph"] == "play", s)

        # U5 設定「操作の説明を もう一度見る」
        await pg.goto(URL); await pg.click("#btnTitleSettings")
        await pg.click("#btnTutAgain"); await pg.click("#btnSettingsClose")
        await open_stage(pg, 1)
        s = await state(pg)
        ok("U5 「もう一度見る」で また出る", s["tut"] and s["kind"] == "move", s)
        await pg.keyboard.press("Space"); await pg.wait_for_timeout(200)
        s = await state(pg)
        ok("U5 ころがす説明は スペース（ジャンプ）では閉じない", s["tut"] and not s["done"], s)

        # U7 ゴールの見た目（3案）・写真
        for look in (1, 2, 3):
            await pg.goto(URL); await pg.evaluate("localStorage.setItem('meiro.tut',JSON.stringify({move:true,jump:true,hints:99}))")
            await open_stage(pg, 1, look=look, wait=500)
            await pg.evaluate("__meiro.G.paused=true")
            px = await pg.evaluate("""(()=>{const M=__meiro,G=M.G,l=M.lay(),cv=document.getElementById('cv'),c=cv.getContext('2d'),d=cv.width/l.w;
              const at=(x,y)=>Array.from(c.getImageData(Math.round(x*d),Math.round(y*d),1,1).data).slice(0,3);
              const gx=l.ox+G.goal.x*l.ts,gy=l.oy+G.goal.y*l.ts,ts=l.ts,pit=G.pits[0];
              return {ring:at(gx-ts*0.2,gy+ts*0.25),flag:at(gx+ts*0.04+ts*0.2,gy-ts*0.62+ts*0.135),
                      pit:at(l.ox+pit.x*ts,l.oy+pit.y*ts),pitRim:at(l.ox+pit.x*ts,l.oy+pit.y*ts+ts*0.42)}})()""")
            r, f, pt = px["ring"], px["flag"], px["pit"]
            green = r[1] > r[0] + 30 and r[1] > r[2] + 20
            yellow = f[0] > 190 and f[1] > 150 and f[2] < 130
            dark = sum(pt) < 120
            ok(f"U7 案{look}：ゴールは緑・旗は黄・落とし穴は暗い", green and yellow and dark, px)
            if look == 1:
                await pg.screenshot(path=f"{SHOTS}/goal-s01.png")
        # 30面
        await pg.goto(URL); await pg.evaluate(OPEN_ALL)
        await open_stage(pg, 30, wait=600)
        await pg.screenshot(path=f"{SHOTS}/goal-s30.png")
        for look in (2, 3):
            await open_stage(pg, 30, look=look, wait=600)
            await pg.screenshot(path=f"{SHOTS}/goal-s30-look{look}.png")
        await ctx.close()

        # ---- スマホ（傾きなし → なぞる操作の言い方） ----
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True, is_mobile=True)
        pg = await ctx.new_page(); watch(pg)
        await pg.goto(URL); await pg.evaluate("localStorage.clear()"); await pg.evaluate("localStorage.setItem('meiro.settings',JSON.stringify({ctl:'drag'}))")
        await open_stage(pg, 1, wait=500)
        s = await state(pg)
        ok("U4 なぞる操作：ころがす説明は「なぞる」", s["tut"] and s["mode"] == "drag" and "なぞる" in s["msg"], s["msg"])
        await pg.wait_for_timeout(900)
        await pg.screenshot(path=f"{SHOTS}/tut-move.png")
        # なぞる（タッチの移動は CDP で）
        cdp = await ctx.new_cdp_session(pg)
        async def touch(kind, x, y):
            await cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if kind == "touchEnd" else [{"x": x, "y": y}]})
        await touch("touchStart", 195, 600)
        for i in range(1, 8):
            await touch("touchMove", 195, 600 - i * 10); await pg.wait_for_timeout(40)
        await pg.wait_for_timeout(400)
        await touch("touchEnd", 0, 0)
        s = await state(pg)
        ok("U4 なぞると「できた！」", s["done"], s)
        await pg.evaluate(OPEN_ALL)
        await open_stage(pg, 3, wait=500)
        s = await state(pg)
        ok("U4 なぞる操作：ジャンプは「タップ」（ほかの指）", s["kind"] == "jump" and "タップ" in s["msg"] and "ほかの指" in s["sub"], s["msg"] + " / " + s["sub"])
        await pg.wait_for_timeout(700)  # 指がトンとタップする所
        await pg.screenshot(path=f"{SHOTS}/tut-jump.png")
        await pg.touchscreen.tap(195, 500)
        await pg.wait_for_timeout(150)
        await pg.screenshot(path=f"{SHOTS}/tut-jump-done.png")
        s = await state(pg)
        ok("U4 タッチのタップで ジャンプして「できた！」", s["done"] and s["air"] > 0, s)
        await pg.wait_for_timeout(1300)
        s = await state(pg)
        ok("U4 そのあと 始まる", not s["tut"] and s["ph"] == "play", s)

        # U6 穴の手前の吹き出し（3面：下の穴の列へ 上向きに ころがる）
        async def approach():
            await pg.evaluate("""(()=>{const G=__meiro.G;G.x=3.5;G.y=9.95;G.vx=0;G.vy=-1.2;G.air=0})()""")
            await pg.wait_for_timeout(120)
            return await pg.evaluate("[__meiro.G.bubbleT, __meiro.tutSeen.hints]")
        await open_stage(pg, 3, wait=400)
        pits = await pg.evaluate("__meiro.G.pits.map(p=>[p.x,p.y])")
        b = await approach()
        await pg.evaluate("__meiro.G.paused=true")
        await pg.screenshot(path=f"{SHOTS}/hint-bubble.png")
        ok("U6 穴に近づくと 吹き出しが出る", b[0] > 0 and b[1] == 1, {"bubble": b, "pits": pits[:3]})
        cnt = [b[1]]
        for _ in range(4):
            await open_stage(pg, 3, wait=400)
            cnt.append((await approach())[1])
        b2 = await pg.evaluate("__meiro.G.bubbleT")
        ok("U6 吹き出しは 最初の3回だけ", cnt[-1] == 3 and b2 <= 0, cnt)

        # 320幅：説明がはみ出さない
        await pg.set_viewport_size({"width": 320, "height": 568})
        await pg.evaluate("localStorage.removeItem('meiro.tut')")
        await open_stage(pg, 3, wait=500)
        bad = await pg.evaluate("""(()=>{const out=[];document.querySelectorAll('#tut *').forEach(e=>{const r=e.getBoundingClientRect();
          if(!r.width)return;if(r.left<-0.5||r.right>innerWidth+0.5||r.top<-0.5||r.bottom>innerHeight+0.5)out.push((e.id||e.className.baseVal||e.className||e.tagName)+':'+[r.left,r.top,r.right,r.bottom].map(Math.round))});
          return [!document.getElementById('tut').hidden,out]})()""")
        await pg.screenshot(path=f"{SHOTS}/tut-jump-320.png")
        ok("U4 320幅でも 説明がはみ出さない", bad[0] and not bad[1], bad)
        await ctx.close()

        ok("ページのエラー 0", not errs, errs[:5])
        await br.close()
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


asyncio.run(main())
