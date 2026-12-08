"""手のひら迷路 音楽と傾きの基準の確かめ（Playwright / Python）
使い方:  python3 tests/test_music_tilt.py
確かめること:
  M1 最初のタップまでは鳴らない。タップ後 タイトルは title、遊ぶ画面は play
  M2 デコード後の長さと ループの区間（title 78.37 秒・play 76.80 秒。先頭の余白を除く）
  M3 ループのつなぎ目に 無音・大きな段差がない（OfflineAudioContext で つなぎ目をまたいで鳴らして調べる）
  M4 余白が残るデコード（ブラウザによる）でも 区間を正しく決める（作った音で）
  M5 止めると小さく・つづけると元の大きさ。音楽オフで止まり 設定が残る
  M6 タブが裏に回ると止まり 戻ると再開
  K1 面の開始前 約1秒 持っている姿勢（beta・gamma）の平均を基準にする。その間 玉は動かない
  K2 基準から 2° 以内は傾き0。その先は なめらか（段差なし）
  K3 水平器が出る・設定で消せる。「ここを まっすぐにする」（水平器・ひとやすみ）で 押した瞬間の姿勢が基準に
  K4 なぞる操作・傾きなし（PC）は 今まで通り（待たずに始まる）
  全体 ページのエラー 0
"""
import asyncio, os, sys
from playwright.async_api import async_playwright
NO_TUT = "try{localStorage.setItem('meiro.tut',JSON.stringify({move:true,jump:true,hints:99}));localStorage.setItem('meiro.balls',JSON.stringify({seen:{iron:true,rubber:true,ice:true}}))}catch(e){}"  # 操作の説明は見たことにする（自動操作が止まらないように）
from common import serve, ok, results

URL = serve() + "/index.html"


async def orient(pg, beta, gamma):
    await pg.evaluate(f"window.dispatchEvent(new DeviceOrientationEvent('deviceorientation',{{beta:{beta},gamma:{gamma},alpha:0}}))")


async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch()
        errs = []

        # ---------- 音楽 ----------
        ctx = await br.new_context(viewport={"width": 390, "height": 844})
        await ctx.add_init_script(NO_TUT)
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
        await pg.goto(URL)
        await pg.evaluate("localStorage.clear()")
        await pg.reload()
        i0 = await pg.evaluate("MeiroMusic.info()")
        await pg.click("h1")  # 最初のタップ
        await pg.wait_for_function("MeiroMusic.info().playing==='title' && MeiroMusic.info().regions.title && MeiroMusic.info().regions.play", timeout=15000)
        await pg.wait_for_timeout(500)
        i1 = await pg.evaluate("MeiroMusic.info()")
        ok("M1 タップ前は鳴らない・タップ後 title", (not i0["unlocked"]) and i0["playing"] is None and i1["playing"] == "title" and i1["state"] == "running",
           (i0["playing"], i1["playing"], i1["state"]))
        rg = i1["regions"]
        t, pl = rg["title"], rg["play"]
        ok("M2 title の長さ 78.37 秒（区間）", abs((t["end"] - t["start"]) - 78.37) < 0.005 and abs(t["decoded"] - 78.37) < 0.06, t)
        ok("M2 play の長さ 76.80 秒（区間）", abs((pl["end"] - pl["start"]) - 76.80) < 0.002 and abs(pl["decoded"] - 76.80) < 0.06, pl)
        ok("M2 loop=true・区間が title に入っている", i1["loop"]["loop"] and abs(i1["loop"]["end"] - t["end"]) < 1e-6 and abs(i1["loop"]["start"] - t["start"]) < 1e-6, i1["loop"])

        # M3 つなぎ目：ループの終わり 0.15 秒前から 0.3 秒 鳴らして、無音の続きと段差を調べる
        seam = await pg.evaluate("""(async()=>{const out={};for(const f of ['title','play']){
          const ab=await (await fetch('audio/'+f+'.m4a')).arrayBuffer();
          const meta=MeiroMusic.parseM4A(ab.slice(0));
          const sr=44100, oc=new OfflineAudioContext(2,Math.round(sr*0.3),sr);
          const buf=await oc.decodeAudioData(ab);
          const rg=MeiroMusic.loopRegion(buf,meta,f==='title'?78.37:76.80);
          const s=oc.createBufferSource(); s.buffer=buf; s.loop=true; s.loopStart=rg.start; s.loopEnd=rg.end; s.connect(oc.destination);
          s.start(0, rg.end-0.15); const r=await oc.startRendering(); const d=r.getChannelData(0);
          const seamI=Math.round(0.15*sr); let zeroRun=0,run=0,maxJump=0,med=[];
          for(let i=1;i<d.length;i++){ if(Math.abs(d[i])<1e-5){run++;zeroRun=Math.max(zeroRun,run);}else run=0;
            const j=Math.abs(d[i]-d[i-1]); med.push(j); if(Math.abs(i-seamI)<=2) maxJump=Math.max(maxJump,j);}
          med.sort((a,b)=>a-b); const p99=med[Math.floor(med.length*0.99)];
          out[f]={zeroRun,seamJump:+maxJump.toFixed(4),p99:+p99.toFixed(4),meta,start:rg.start,end:rg.end};}
          return out})()""")
        for f in ("title", "play"):
            s = seam[f]
            ok(f"M3 {f} つなぎ目に無音・段差なし", s["zeroRun"] < 32 and s["seamJump"] <= max(0.02, s["p99"]), s)

        # M4 余白が残る デコードをまねた音でも 区間を正しく（先頭 1024 サンプルが ほぼ無音・末尾に 512 の余白）
        m4 = await pg.evaluate("""(()=>{const sr=44100,E=Math.round(76.8*sr),n=1024+E+512;
          const d=new Float32Array(n); for(let i=1024;i<1024+E;i++) d[i]=0.5*Math.sin(i*0.05);
          const fake={sampleRate:sr,length:n,numberOfChannels:1,getChannelData:()=>d};
          const meta={len:76.8,priming:1024/sr};
          const a=MeiroMusic.loopRegion(fake,meta,76.8);
          const d2=d.subarray(1024); const fake2={sampleRate:sr,length:d2.length,numberOfChannels:1,getChannelData:()=>d2};
          const b=MeiroMusic.loopRegion(fake2,meta,76.8);
          const c=MeiroMusic.loopRegion(fake,null,76.8);
          return {a:[a.start*sr,a.end*sr],b:[b.start*sr,b.end*sr],c:[c.start*sr,c.end*sr]}})()""")
        ok("M4 余白あり／なし どちらのデコードでも区間が正しい",
           abs(m4["a"][0] - 1024) < 0.5 and abs(m4["a"][1] - (1024 + 3386880)) < 0.5 and m4["b"][0] == 0 and abs(m4["b"][1] - 3386880) < 0.5
           and abs(m4["c"][0] - 1024) < 0.5, m4)

        # 遊ぶ画面へ → play
        await pg.click("#btnStart"); await pg.click("[data-stage='1']")
        await pg.wait_for_function("MeiroMusic.info().playing==='play'", timeout=5000)
        await pg.wait_for_timeout(600)
        a = await pg.evaluate("MeiroMusic.info()")
        ok("M1 遊ぶ画面は play（クロスフェード後の音量）", a["playing"] == "play" and abs(a["gain"] - a["target"]) < 0.01 and a["target"] > 0.1, (a["gain"], a["target"]))
        await pg.click("#btnPause"); await pg.wait_for_timeout(600)
        b = await pg.evaluate("MeiroMusic.info()")
        await pg.click("#btnResume"); await pg.wait_for_timeout(600)
        c = await pg.evaluate("MeiroMusic.info()")
        ok("M5 止めると小さく・つづけると戻る", b["playing"] == "play" and b["gain"] < a["gain"] * 0.5 and abs(c["gain"] - a["gain"]) < 0.01, (a["gain"], b["gain"], c["gain"]))
        # 音楽オフ
        await pg.click("#btnPause"); await pg.click("#btnPauseSettings")
        await pg.click("[data-mus='0']"); await pg.wait_for_timeout(600)
        d = await pg.evaluate("MeiroMusic.info()")
        st = await pg.evaluate("JSON.parse(localStorage.getItem('meiro.settings'))")
        await pg.reload(); await pg.click("#btnTitleSettings")
        chk = await pg.get_attribute("[data-mus='0']", "aria-checked")
        await pg.wait_for_timeout(500)
        e = await pg.evaluate("MeiroMusic.info()")
        ok("M5 音楽オフで止まり 読みなおしても残る（効果音とは別）", d["playing"] is None and st.get("music") is False and st.get("sound") is True and chk == "true" and e["playing"] is None,
           (d["playing"], st, chk, e["playing"]))
        await pg.click("[data-mus='1']"); await pg.wait_for_timeout(1500)
        f1 = await pg.evaluate("MeiroMusic.info().playing")
        # M6 タブが裏へ
        await pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'))")
        await pg.wait_for_timeout(300)
        h1 = await pg.evaluate("MeiroMusic.info().state")
        await pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});document.dispatchEvent(new Event('visibilitychange'))")
        await pg.wait_for_timeout(300)
        h2 = await pg.evaluate("MeiroMusic.info().state")
        ok("M6 裏に回ると止まり 戻ると再開", f1 == "title" and h1 == "suspended" and h2 == "running", (f1, h1, h2))
        await ctx.close()

        # ---------- 傾きの基準 ----------
        SENSORS = ["accelerometer", "gyroscope", "magnetometer"]
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True, device_scale_factor=2, permissions=SENSORS)
        await ctx.add_init_script(NO_TUT)
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
        await pg.goto(URL)
        await pg.evaluate("localStorage.clear()")
        await pg.reload()
        await pg.click("#btnStart"); await pg.click("[data-stage='1']")
        pv = await pg.is_visible("#ovPermit")
        if pv:  # 許可のいる端末（iOS と 今の Chromium）：「傾けで遊ぶ」
            await pg.click("#btnPermit"); await pg.wait_for_timeout(100)
        ph0 = await pg.evaluate("__meiro.G.phase")
        # 約1秒 beta 35±3・gamma -6±2 で持つ（手のゆれ）
        import math
        mid = None
        for i in range(22):
            await orient(pg, 35 + 3 * math.sin(i * 1.3), -6 + 2 * math.cos(i * 0.9))
            await pg.wait_for_timeout(45)
            if i == 10:
                mid = await pg.evaluate("(()=>{const G=__meiro.G;return {ph:G.phase,x:G.x,y:G.y,t:G.time}})()")
        _ = await pg.evaluate("(()=>{const G=__meiro.G;return {ph:G.phase,x:G.x,y:G.y,t:G.time}})()")
        for i in range(8):
            await orient(pg, 35, -6); await pg.wait_for_timeout(60)
        base = await pg.evaluate("__meiro.orient.base")
        g = await pg.evaluate("(()=>{const G=__meiro.G;return {ph:G.phase,x:G.x,y:G.y,t:G.time,start:G.start}})()")
        ok("K1 開始前は ready（そのまま持っていてね）・玉は動かない", ph0 == "ready" and mid["ph"] == "ready" and abs(mid["y"] - g["start"]["y"]) < 1e-6 and mid["t"] == 0, (ph0, mid))
        ok("K1 基準＝約1秒の beta・gamma の平均", base and abs(base["b"] - 35) < 1.5 and abs(base["g"] + 6) < 1.0 and g["ph"] == "play", (base, g["ph"]))
        # K2 遊び：基準から 1.4°（斜め）では動かない
        await orient(pg, base["b"] + 1, base["g"] + 1)
        await pg.evaluate("__meiro.G.vx=0;__meiro.G.vy=0")
        await pg.wait_for_timeout(400)
        t1 = await pg.evaluate("(()=>{const G=__meiro.G;return {tx:G.tiltX,ty:G.tiltY,vx:G.vx,vy:G.vy}})()")
        ok("K2 2° 以内は 傾き0", t1["tx"] == 0 and t1["ty"] == 0 and abs(t1["vx"]) < 1e-9 and abs(t1["vy"]) < 1e-9, t1)
        curve = await pg.evaluate("""(()=>{const f=(a)=>__meiro.tiltCurve(0,a,25).y;const out=[];let maxStep=0,prev=0,mono=true;
          for(let a=0;a<=30;a+=0.01){const v=f(a);maxStep=Math.max(maxStep,v-prev);if(v<prev-1e-12)mono=false;prev=v;}
          return {at2:f(2),at2_05:f(2.05),at3:f(3),at10:f(10),at25:f(25),at30:f(30),maxStep,mono}})()""")
        ok("K2 2° の先は なめらか（段差なし・25° で最大）", curve["at2"] == 0 and curve["at2_05"] < 0.001 and curve["maxStep"] < 0.001 and curve["mono"]
           and abs(curve["at25"] - 1) < 1e-9 and curve["at30"] == 1 and 0.3 < curve["at10"] < 0.4, curve)
        # 傾けると動く（前へ＝beta が大きい → 下へ）
        await orient(pg, base["b"] + 12, base["g"])
        await pg.wait_for_timeout(300)
        t2 = await pg.evaluate("__meiro.G.tiltY")
        ok("K2 傾けると その向きに", t2 > 0.3, t2)
        # K3 水平器
        lv = await pg.is_visible("#btnLevel")
        bb = await pg.evaluate("(()=>{const r=document.getElementById('btnLevel').getBoundingClientRect();return [r.width,r.height,r.right<=innerWidth]})()")
        await pg.screenshot(path="/tmp/meiro-shots/k3-level.png")
        # 水平器をさわる → 今の姿勢（+12°）が基準に
        await pg.tap("#btnLevel")
        await pg.wait_for_timeout(100)
        b2 = await pg.evaluate("__meiro.orient.base")
        air = await pg.evaluate("__meiro.G.air")
        ok("K3 水平器が出て さわると 今の持ち方がまっすぐに（ジャンプしない）", lv and bb[0] <= 44 and bb[2] and abs(b2["b"] - (base["b"] + 12)) < 1e-6 and air == 0, (lv, bb, b2, air))
        # ひとやすみの「ここを まっすぐにする」
        await orient(pg, 50, 10)
        await pg.click("#btnPause")
        vis = await pg.is_visible("#btnPauseLevel")
        await pg.click("#btnPauseLevel")
        b3 = await pg.evaluate("__meiro.orient.base")
        ok("K3 ひとやすみの「ここを まっすぐにする」", vis and b3["b"] == 50 and b3["g"] == 10, (vis, b3))
        await pg.click("#btnPauseSettings"); await pg.click("[data-lvl='0']"); await pg.click("#btnSettingsClose"); await pg.click("#btnResume")
        await pg.wait_for_timeout(200)
        lv2 = await pg.is_visible("#btnLevel")
        st = await pg.evaluate("JSON.parse(localStorage.getItem('meiro.settings')).level")
        ok("K3 設定で水平器を消せる（保存）", not lv2 and st is False, (lv2, st))
        # 落ちて戻ったときは 基準を保つ・やり直しは 取りなおし
        await pg.evaluate("__meiro.G.x=__meiro.G.pits[0].x;__meiro.G.y=__meiro.G.pits[0].y")
        await pg.wait_for_timeout(1200)
        ph = await pg.evaluate("[__meiro.G.phase,__meiro.G.falls]")
        await pg.click("#btnRetry")
        ph2 = await pg.evaluate("__meiro.G.phase")
        ok("K1 落ちたら すぐ再開・やり直しは 基準を取りなおす", ph == ["play", 1] and ph2 == "ready", (ph, ph2))
        await ctx.close()

        # K4 なぞる操作（タッチ端末）・PC は待たない
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        await ctx.add_init_script(NO_TUT)
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(URL)
        await pg.evaluate("localStorage.setItem('meiro.settings',JSON.stringify({ctl:'drag'}))")
        await pg.reload(); await pg.click("#btnStart"); await pg.click("[data-stage='1']")
        d1 = await pg.evaluate("[__meiro.G.phase, getComputedStyle(document.getElementById('btnLevel')).display]")
        await ctx.close()
        ctx = await br.new_context(viewport={"width": 390, "height": 844})
        await ctx.add_init_script(NO_TUT)
        pg = await ctx.new_page()
        await pg.goto(URL); await pg.click("#btnStart"); await pg.click("[data-stage='1']")
        d2 = await pg.evaluate("[__meiro.G.phase, getComputedStyle(document.getElementById('btnLevel')).display]")
        # 傾きの来ないタッチ端末（ジャイロなし）：0.5 秒ほどで始まる
        await ctx.close()
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True, permissions=SENSORS)
        await ctx.add_init_script(NO_TUT)
        pg = await ctx.new_page()
        await pg.goto(URL); await pg.click("#btnStart"); await pg.click("[data-stage='1']")
        if await pg.is_visible("#ovPermit"):
            await pg.click("#btnPermit")
        await pg.wait_for_timeout(900)
        d3 = await pg.evaluate("[__meiro.G.phase, __meiro.orient.ok]")
        ok("K4 なぞる・PC・ジャイロなし は今まで通り（水平器なし）", d1 == ["play", "none"] and d2 == ["play", "none"] and d3 == ["play", False], (d1, d2, d3))
        await ctx.close()

        ok("ページのエラー 0", not errs, errs[:5])
        await br.close()
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


asyncio.run(main())
