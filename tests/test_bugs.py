"""見つけた不具合が もどっていないかの確かめ（Playwright / Python。12/10 夜 バグ洗い出し）
使い方:  python3 tests/test_bugs.py   （外部への通信なし）
確かめること:
  X1 こわれた・古い 保存データ（localStorage）でも 起動して 面を始められる（stages が null・配列・文字・数でない値・感度が文字 など）
  X2 30面クリアの すぐ後（知らせが出る 0.9秒の前）に「つぎの面」を押しても エラーにならない（知らせは 1回だけ）
  X4 クリアの タイムは 0.1秒に まるめて ★2・はやさの点・玉ごとの記録に使う（「12.0 秒（目標 12 秒）」なら ★2）
  X5 画面が 横に 回ったとき（自動回転）：傾きを 画面の向きに 合わせる（90°＝本体を 左へ 回した：本体の右が 下 → 画面の 上へ／270°＝下へ／180°＝反対）。縦は 今まで通り
  X6 落ちている途中に 画面を はなれても 止まる（もどると ひとやすみ）。止めている間は 落ちる動きも 進まない・つづけると 最初から
  X7 タイトルから 面えらびへ：いちばん先の 開いている面（80面まで クリア → 81面）が 見える（1面だけの ときは 上のまま）
  X8 PC：クリア画面で ボタンに フォーカスが あるとき スペースで 押せる（スペースを ジャンプに とられない）
  X9 全部の面・全部の玉で しばらく でたらめに 動かして 落ちる → もどったとき 仕かけ（くずれる床・扉・点数の穴・動く床・ワープ・バネ・タイム・点）が はじめと 同じ
  X10 iOS（傾きの 許可が いる）：許可の 画面の 間に 画面を はなれて もどり「つづける」→ 許可の 画面のまま 止まっている（タイムが 進まない）。面えらびへ もどると 許可の 画面は 消える
  X3 壁を すりぬけない：全部の面・使える玉で でたらめに 傾けて／ジャンプして（穴なしにして 速いまま 壁に当てる）壁に めりこまない・箱の外へ出ない・数が こわれない
  全体 ページのエラー 0
"""
import asyncio, os, sys, json
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import serve, ok, results, BALLS_SEEN, pick_ball

URL = serve() + "/index.html"
NO_TUT = "try{localStorage.setItem('meiro.tut',JSON.stringify({move:true,jump:true,hints:99}))}catch(e){}"
CLEARED = lambda n: "localStorage.setItem('meiro.save',JSON.stringify({stages:Object.fromEntries(Array.from({length:%d},(_, i)=>[i+1,{best:1500,stars:7}]))}));" % n
ONCE = lambda js: "if(!sessionStorage.getItem('once')){sessionStorage.setItem('once',1);" + js + "}"

FUZZ = r"""
(args) => {
  const M = __meiro, G = M.G, P = M.P;
  [30, 50, 60].forEach((n) => { M.save.stages[n] = { best: 1, stars: 1 }; });
  let seed = args.seed; const rnd = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; };
  const wall = (c, r) => { if (r < 0 || c < 0 || r >= G.rows || c >= G.cols) return true; const ch = G.stage.map[r][c]; return ch === '#' || ch === 'P' || ch === 'B' || (ch === 'D' && !G.doorsOpen); };
  const bad = [];
  for (let si = 0; si < MEIRO_STAGES.length; si++) {
    const st = MEIRO_STAGES[si];
    const balls = ['wood'].concat(st.no > 30 ? ['iron'] : [], st.no > 50 ? ['ice'] : [], st.no > 60 ? ['rubber'] : []);
    const free = []; st.map.forEach((row, r) => [...row].forEach((ch, c) => { if ('.abcSK<>^v~R'.includes(ch)) free.push([c, r]); }));
    for (const b of balls) {
      M.startStage(si, b); G.pits = []; G.voids = new Set(); G.traps = []; G.crumbles = []; G.phase = 'play'; G.paused = false; G.tutPending = null;
      let tx = 0, ty = 0, tchg = 0, pen = 0, at = null;
      for (let k = 0; k < args.sec * 120; k++) {
        if (k % 1200 === 0) { const [c, r] = free[Math.floor(rnd() * free.length)]; const a = rnd() * 7, v = rnd() * G.ball.vmax; G.x = c + 0.5; G.y = r + 0.5; G.vx = Math.cos(a) * v; G.vy = Math.sin(a) * v; }
        if (--tchg <= 0) { const a = rnd() * 7; tx = Math.cos(a); ty = Math.sin(a); tchg = 20 + rnd() * 120; if (rnd() < 0.15) M.jump(); }
        G.tiltX = tx; G.tiltY = ty;
        M.step(P.DT);
        if (G.phase === 'goalin' || G.phase === 'fall') { M.resetBall(false); continue; }
        if (![G.x, G.y, G.vx, G.vy].every(isFinite) || G.x < 0 || G.y < 0 || G.x > G.cols || G.y > G.rows) { bad.push([st.no, b, 'out', G.x, G.y]); break; }
        for (let r = Math.floor(G.y - P.R); r <= Math.floor(G.y + P.R); r++) for (let c = Math.floor(G.x - P.R); c <= Math.floor(G.x + P.R); c++) {
          if (!wall(c, r)) continue;
          const d = P.R - Math.hypot(G.x - Math.max(c, Math.min(G.x, c + 1)), G.y - Math.max(r, Math.min(G.y, r + 1)));
          if (d > pen) { pen = d; at = [c, r, +G.x.toFixed(2), +G.y.toFixed(2)]; }
        }
      }
      if (pen > 0.03) bad.push([st.no, b, 'pen', +pen.toFixed(3), at]);
    }
  }
  return bad;
}
"""


async def page(br, init, w=390):
    ctx = await br.new_context(viewport={"width": w, "height": 844})
    await ctx.add_init_script(init)
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
    return ctx, pg, errs


async def main():
    allerrs = []
    async with async_playwright() as p:
        br = await p.chromium.launch()
        # X1 こわれた 保存データ
        bad = {
            "stages:null": "localStorage.setItem('meiro.save','{\"stages\":null}')",
            "stages[1]:null": "localStorage.setItem('meiro.save','{\"stages\":{\"1\":null}}')",
            "save 配列": "localStorage.setItem('meiro.save','[1,2]')",
            "save こわれた JSON": "localStorage.setItem('meiro.save','{garbage')",
            "save 文字": "localStorage.setItem('meiro.save','\"abc\"')",
            "bt が文字": "localStorage.setItem('meiro.save','{\"stages\":{\"1\":{\"best\":\"x\",\"stars\":\"7\",\"bt\":{\"wood\":\"abc\",\"iron\":null}},\"30\":{\"best\":1,\"stars\":1}}}')",
            "settings 型ちがい": "localStorage.setItem('meiro.settings','{\"sens\":\"x\",\"ball\":5,\"ctl\":7,\"sound\":\"no\"}')",
            "settings null": "localStorage.setItem('meiro.settings','null')",
            "balls.seen null": "localStorage.setItem('meiro.balls','{\"seen\":null}');localStorage.setItem('meiro.save','{\"stages\":{\"30\":{\"best\":1,\"stars\":1}}}')",
            "tut 配列": "localStorage.setItem('meiro.tut','[]')",
        }
        for name, js in bad.items():
            ctx, pg, errs = await page(br, ONCE(NO_TUT + ";" + js))
            state = ""
            try:
                await pg.goto(URL)
                await pg.evaluate("__meiro.settings.ctl='drag'")
                await pg.click("#btnStart", timeout=2000)
                await pg.click("[data-stage='1']", timeout=2000)
                await pick_ball(pg)
                await pg.wait_for_timeout(300)
                await pg.mouse.move(195, 500); await pg.mouse.down(); await pg.mouse.move(195, 440, steps=4)
                await pg.wait_for_timeout(300); await pg.mouse.up()
                st = await pg.evaluate("({play: !document.getElementById('scrPlay').hidden, y: __meiro.G.y, sens: __meiro.settings.sens, tut: !document.getElementById('tut').hidden})")
                # 動いた（説明の記録が こわれていたら 説明が もう一度 出る＝それも よい）
                good = st["play"] and isinstance(st["y"], (int, float)) and (st["y"] < 13.5 or st["tut"]) and 0.5 <= st["sens"] <= 2
                state = st
            except Exception as e:
                good, state = False, str(e)[:100]
            ok(f"X1 こわれた保存データ（{name}）でも 遊べる", good and not errs, (state, errs[:2]))
            await ctx.close()

        # X2 30面クリア → 0.9秒の前に つぎの面
        ctx, pg, errs = await page(br, ONCE(NO_TUT + CLEARED(29)))
        await pg.goto(URL); await pg.evaluate("__meiro.settings.ctl='drag'")
        await pg.click("#btnStart"); await pg.click("[data-stage='30']")
        await pg.evaluate("(()=>{const G=__meiro.G; G.phase='play'; G.x=G.goal.x; G.y=G.goal.y;})()")
        await pg.wait_for_selector("#ovClear:not([hidden])", timeout=3000)
        await pg.click("#btnNext")
        await pg.wait_for_timeout(1300)
        nb = await pg.is_visible("#ovNewBall")
        await pg.click("#btnNbLater"); await pg.wait_for_timeout(200)
        ok("X2 30面クリアの すぐ後に つぎの面 → 知らせ → 玉えらび（エラーなし）", nb and await pg.is_visible("#ovBall") and not errs, errs[:2])
        await ctx.close()

        # X4 タイムの まるめ（1面 目標12秒）
        ctx, pg, errs = await page(br, ONCE(NO_TUT))
        await pg.goto(URL); await pg.evaluate("__meiro.settings.ctl='drag'")
        await pg.click("#btnStart")
        got = []
        for t0 in (12.03, 12.07):
            await pg.evaluate("__meiro.save.stages = {}")
            await pg.evaluate(f"(()=>{{const M=__meiro,G=M.G; M.startStage(0,'wood'); G.phase='play'; G.time={t0}; G.x=G.goal.x; G.y=G.goal.y; for(let k=0;k<200&&G.phase!=='clear';k++) M.step(M.P.DT);}})()")
            got.append(await pg.evaluate("({info: document.getElementById('clearInfo').textContent, star2: !document.querySelectorAll('#clearStars span')[1].classList.contains('off'), rec: __meiro.save.stages[1]})"))
        ok("X4 12.0 秒なら ★2・12.1 秒なら なし（表示と ★が 合う）", "12.0 秒" in got[0]["info"] and got[0]["star2"] and got[0]["rec"]["bt"]["wood"] == 12.0
           and "12.1 秒" in got[1]["info"] and not got[1]["star2"], got)
        allerrs += errs
        await ctx.close()

        # X5 画面の 回り
        ctx, pg, errs = await page(br, ONCE(NO_TUT))
        await pg.goto(URL)
        rot = await pg.evaluate("""(()=>{const o=__meiro.orient, out={}; o.ok=true; o.base={b:30,g:0};
          for (const A of [0,90,180,270]) { Object.defineProperty(screen.orientation,'angle',{get:()=>A,configurable:true});
            o.beta=30; o.gamma=10; const r=o.offset(); o.beta=40; o.gamma=0; const f=o.offset();
            out[A]={right:[Math.round(r.x)+0,Math.round(r.y)+0], front:[Math.round(f.x)+0,Math.round(f.y)+0]}; }
          return out;})()""")
        # 90°＝本体を 左へ 回した（本体の上が 左）：本体の右を 下げる → 画面の上へ／本体の上を 上げる（beta＋）→ 画面の右へ
        exp = {"0": {"right": [10, 0], "front": [0, 10]}, "90": {"right": [0, -10], "front": [10, 0]},
               "180": {"right": [-10, 0], "front": [0, -10]}, "270": {"right": [0, 10], "front": [-10, 0]}}
        ok("X5 画面の 回りに 合わせた 傾き（0・90・180・270°）", rot == exp, rot)
        allerrs += errs
        await ctx.close()

        # X6 落ちている途中に 画面を はなれる
        ctx, pg, errs = await page(br, ONCE(NO_TUT))
        await pg.goto(URL); await pg.evaluate("__meiro.settings.ctl='drag'")
        await pg.click("#btnStart"); await pg.click("[data-stage='1']"); await pg.wait_for_timeout(200)
        await pg.evaluate("(()=>{const G=__meiro.G; const h=G.pits[0]; G.x=h.x; G.y=h.y; G.vx=G.vy=0;})()")
        await pg.wait_for_timeout(150)
        ph0 = await pg.evaluate("__meiro.G.phase")
        await pg.evaluate("Object.defineProperty(document,'hidden',{get:()=>true,configurable:true}); document.dispatchEvent(new Event('visibilitychange'))")
        await pg.wait_for_timeout(1200)
        mid = await pg.evaluate("({ph: __meiro.G.phase, paused: __meiro.G.paused, ov: !document.getElementById('ovPause').hidden})")
        await pg.evaluate("Object.defineProperty(document,'hidden',{get:()=>false,configurable:true}); document.dispatchEvent(new Event('visibilitychange'))")
        await pg.click("#btnResume"); await pg.wait_for_timeout(1200)
        end = await pg.evaluate("({ph: __meiro.G.phase, y: __meiro.G.y, sy: __meiro.G.start.y})")
        ok("X6 落ちている途中に 画面を はなれると 止まる → つづけると 最初から", ph0 == "fall" and mid == {"ph": "fall", "paused": True, "ov": True} and end["ph"] == "play" and abs(end["y"] - end["sy"]) < 0.5, (ph0, mid, end))
        allerrs += errs
        await ctx.close()

        # X7 面えらびの スクロール
        for n, want_top in ((80, False), (0, True)):
            ctx, pg, errs = await page(br, ONCE(NO_TUT + (CLEARED(n) if n else "")))
            await pg.goto(URL); await pg.click("#btnStart"); await pg.wait_for_timeout(100)
            r = await pg.evaluate(f"""(()=>{{const l=document.getElementById('stageList'), b=document.querySelector('[data-stage="{n + 1}"]').getBoundingClientRect(), lr=l.getBoundingClientRect();
              return {{top: l.scrollTop, vis: b.top >= lr.top && b.bottom <= lr.bottom}};}})()""")
            ok(f"X7 面えらび：{n + 1}面が 見える" + ("（上のまま）" if want_top else ""), r["vis"] and ((r["top"] == 0) == want_top), r)
            allerrs += errs
            await ctx.close()

        # X8 クリア画面の ボタンを スペースで
        ctx, pg, errs = await page(br, ONCE(NO_TUT))
        await pg.goto(URL); await pg.evaluate("__meiro.settings.ctl='drag'")
        await pg.click("#btnStart"); await pg.click("[data-stage='1']"); await pg.wait_for_timeout(200)
        await pg.evaluate("(()=>{const G=__meiro.G; G.x=G.goal.x; G.y=G.goal.y;})()")
        await pg.wait_for_selector("#ovClear:not([hidden])", timeout=3000)
        await pg.focus("#btnClearSelect"); await pg.keyboard.press("Space"); await pg.wait_for_timeout(200)
        ok("X8 クリア画面で スペース → フォーカスの ボタン（面えらび）", await pg.is_visible("#scrSelect"))
        allerrs += errs
        await ctx.close()

        # X9 落ちて もどると 仕かけが はじめと 同じ
        ctx, pg, errs = await page(br, NO_TUT + ";" + BALLS_SEEN)
        await pg.goto(URL); await pg.evaluate("__meiro.settings.ctl='drag'")
        diff = await pg.evaluate(r"""(()=>{const M=__meiro,G=M.G,P=M.P; [30,50,60].forEach((n)=>{M.save.stages[n]={best:1,stars:1};});
          const snap=()=>JSON.stringify({x:G.x,y:G.y,vx:G.vx,vy:G.vy,air:G.air,t:G.time,pts:G.pts,door:G.doorsOpen,wl:G.warpLock,sl:G.springLock,
            cr:G.crumbles.map(k=>[k.state,k.t]),h:G.holes.map(h=>h.taken),pl:G.plats.map(p=>[p.x,p.y])});
          let seed=7; const rnd=()=>{seed=(seed*1103515245+12345)&0x7fffffff; return seed/0x7fffffff;}; const bad=[];
          MEIRO_STAGES.forEach((st,si)=>{ ['wood','iron','ice','rubber'].forEach((b)=>{ if(M.BALLS.find(x=>x.id===b).unlock>=st.no) return;
            M.startStage(si,b); G.phase='play'; const s0=snap();
            let tx=0,ty=0; for(let k=0;k<1200;k++){ if(k%60===0){const a=rnd()*7; tx=Math.cos(a); ty=Math.sin(a); if(rnd()<0.2) M.jump();} G.tiltX=tx; G.tiltY=ty; M.step(P.DT); if(G.phase==='fall'||G.phase==='goalin') break; }
            if (G.phase==='play') { G.holes.forEach(h=>{h.taken=true;}); G.doorsOpen=true; G.crumbles.forEach(k=>{k.state=2;}); const h=G.pits[0]||G.goal; G.x=h.x; G.y=h.y; G.air=0; M.step(P.DT); }
            if (G.phase==='goalin') return;
            for(let k=0;k<200&&G.phase==='fall';k++) M.step(P.DT);
            const s1=snap(); if(s1!==s0) bad.push([st.no,b,s0,s1]); }); });
          return bad;})()""")
        ok("X9 落ちて もどると 仕かけが はじめと 同じ（全部の面・玉）", not diff, diff[:2])
        allerrs += errs
        await ctx.close()

        # X10 許可の 画面と ひとやすみ
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        await ctx.add_init_script(ONCE(NO_TUT) + ";DeviceOrientationEvent.requestPermission=()=>new Promise(()=>{});")
        pg = await ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(URL); await pg.click("#btnStart"); await pg.click("[data-stage='1']"); await pg.wait_for_timeout(200)
        pv = await pg.is_visible("#ovPermit")
        await pg.evaluate("Object.defineProperty(document,'hidden',{get:()=>true,configurable:true}); document.dispatchEvent(new Event('visibilitychange'))")
        await pg.evaluate("Object.defineProperty(document,'hidden',{get:()=>false,configurable:true}); document.dispatchEvent(new Event('visibilitychange'))")
        await pg.click("#btnResume"); await pg.wait_for_timeout(800)
        st = await pg.evaluate("({permit: !document.getElementById('ovPermit').hidden, paused: __meiro.G.paused, t: __meiro.G.time})")
        await pg.evaluate("Object.defineProperty(document,'hidden',{get:()=>true,configurable:true}); document.dispatchEvent(new Event('visibilitychange'))")
        await pg.click("#btnPauseSelect"); await pg.wait_for_timeout(100)
        gone = not await pg.is_visible("#ovPermit")
        ok("X10 許可の 画面の 間は「つづける」でも 止まったまま・面えらびで 消える", pv and st == {"permit": True, "paused": True, "t": 0} and gone and not errs, (pv, st, gone, errs[:2]))
        allerrs += errs
        await ctx.close()

        # X3 壁を すりぬけない
        ctx, pg, errs = await page(br, NO_TUT + ";" + BALLS_SEEN)
        await pg.goto(URL); await pg.evaluate("__meiro.settings.ctl='drag'")
        found = []
        for seed in (1234, 98765):
            found += await pg.evaluate(FUZZ, {"seed": seed, "sec": 60})
        ok("X3 全部の面・全部の玉で 壁に めりこまない・箱の外へ出ない", not found, found[:5])
        allerrs += errs
        await ctx.close()
        ok("ページのエラー 0", not allerrs, allerrs[:5])
        await br.close()
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


asyncio.run(main())
