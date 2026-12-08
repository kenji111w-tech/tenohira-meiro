"""新しい仕かけの確かめ（Playwright / Python）。テスト専用の面（tests/lab_stages.js）を その場で足して使う（ゲームの面えらびには出さない）
使い方:  python3 tests/test_gimmicks.py   （外部への通信なし）
確かめること:
  G1 磁石（引く M）：鉄球は引かれて まん中に くっつくと 失敗（スタートへ）。木の玉は 引かれない
  G2 磁石（はね返す N）：鉄球は 押し出される（失敗にならない）。とどく距離（2.5マス）の外は 何もない
  G3 回る羽根（F・+）：当たると はじかれる（鉄球は 木より 弱く）。ジャンプ中は 当たらない。十字は 4本
  G4 ピストン（P）：2.4秒ごと（1.2秒休む→出る）。出る途中に当たると 押し出される（木 7・鉄 3.15 マス/秒）。休んでいる時は 何もない
  G5 すべる床（~）：手をはなしても ほとんど へらない・傾きが 効きにくい
  G6 三角バンパー（1〜4）：ななめの面で 強く はね返す（木は 5 以上）。ほかの辺は 木の壁と同じ
  G7 ワープ（W X Y Z）：入ると ペアの穴から 同じ速さで出る。すぐには もどらない
  G8 開閉床（T・t）：3秒ごと 最後の1秒 穴（T は 2.0秒から・t は 0.5秒から）。閉じている時は 床
  G9 今の30面の地図には 新しい仕かけの文字が 入っていない（面は 変えない）
  全体 ページのエラー 0
写真（MEIRO_SHOTS）：lab-magnet.png lab-fan.png lab-piston.png lab-ice.png lab-bumper.png lab-warp.png lab-trap.png
"""
import asyncio, os, sys, json
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import serve, ok, results, SHOTS, BALLS_SEEN

URL = serve() + "/index.html"
NO_TUT = "try{localStorage.setItem('meiro.tut',JSON.stringify({move:true,jump:true,hints:99}))}catch(e){}"
LAB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lab_stages.js")

HELP = r"""
window.T = (() => {
  const M = __meiro, G = M.G, P = M.P;
  [10, 20, 30].forEach((n) => { M.save.stages[n] = M.save.stages[n] || { best: 1, stars: 1 }; });
  const use = (key, ball) => { MEIRO_STAGES.push(MEIRO_LAB[key]); M.startStage(MEIRO_STAGES.length - 1, ball); MEIRO_STAGES.pop(); G.phase = 'play'; G.paused = false; };
  const put = (x, y, vx, vy) => { G.x = x; G.y = y; G.vx = vx || 0; G.vy = vy || 0; };
  const run = (sec, tx, ty, each) => { let t = 0; while (t < sec) { G.tiltX = tx || 0; G.tiltY = ty || 0; M.step(P.DT); t += P.DT; if (each && each(t) === true) break; } return t; };
  return { M, G, P, use, put, run };
})();
"""


async def main():
    errs = []
    async with async_playwright() as p:
        br = await p.chromium.launch()
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        await ctx.add_init_script(NO_TUT + ";" + BALLS_SEEN)
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
        await pg.goto(URL)
        await pg.evaluate("localStorage.removeItem('meiro.save')")
        await pg.goto(URL)
        await pg.add_script_tag(path=LAB)
        await pg.evaluate(HELP)
        await pg.evaluate("__meiro.settings.ctl='drag'")

        # G1 磁石（引く）M は (4.5,5.5)
        g1 = await pg.evaluate("""(()=>{const {G,P,use,put,run}=T;const out={};
          for (const b of ['iron','wood']) { use('magnet', b); put(4.5, 4.3); let caught=-1;
            run(3, 0, 0, (t)=>{ if (G.phase==='fall' && caught<0) { caught=t; out[b+'Kind']=G.fallKind; } });
            out[b] = { caught: +caught.toFixed(2), falls: G.falls, back: G.phase==='play' && Math.hypot(G.x-G.start.x,G.y-G.start.y)<0.01, y: +G.y.toFixed(2) }; }
          // 遠く（2.5マス より外）からは 引かれない
          use('magnet','iron'); put(4.5, 8.4); run(1, 0, 0); out.far = +Math.hypot(G.vx,G.vy).toFixed(3);
          // 速く 横を とおりすぎれば ぬけられる（1.6マス はなれて 速さ5）
          use('magnet','iron'); put(1.4, 7.1, 5, 0); let f2=false; run(1.2, 0, 0, ()=>{ if(G.phase==='fall') f2=true; }); out.passBy = !f2;
          return out;})()""")
        ok("G1 引く磁石：鉄球は 引かれて くっつくと 失敗（スタートへ）・木の玉は 引かれない・遠くは 何もない", g1["iron"]["caught"] > 0 and g1["iron"]["falls"] == 1 and g1["iron"]["back"] and g1.get("ironKind") == "magnet" and g1["wood"]["caught"] < 0 and g1["wood"]["y"] == 4.3 and g1["far"] == 0, g1)

        # G2 磁石（はね返す）N は (2.5,3.5)
        g2 = await pg.evaluate("""(()=>{const {G,P,use,put,run}=T;use('magnet','iron');put(2.5,4.3);run(1.5,0,0);
          const d=Math.hypot(G.x-2.5,G.y-3.5);const r={d:+d.toFixed(2),phase:G.phase,falls:G.falls};
          use('magnet','iron');put(2.5,4.3);run(1.2,0,-1);r.pushUp={d:+Math.hypot(G.x-2.5,G.y-3.5).toFixed(2),falls:G.falls};
          use('magnet','wood');put(2.5,4.3);run(1.5,0,0);r.wood=+Math.hypot(G.x-2.5,G.y-3.5).toFixed(2);return r})()""")
        ok("G2 はね返す磁石：鉄球は 押し出される（失敗にならない）・木の玉は そのまま", g2["d"] > 1.5 and g2["phase"] == "play" and g2["falls"] == 0 and g2["pushUp"]["falls"] == 0 and g2["wood"] == 0.8, g2)

        # G3 回る羽根 F は (3.5,2.5)。G.time=0 で 腕は 右向き（+x）
        g3 = await pg.evaluate("""(()=>{const {G,P,M,use,put,run}=T;const out={};
          for (const b of ['wood','iron']) { use('fan', b); G.time = 0; put(3.5, 3.5); let vm=0; run(3, 0, 0, ()=>{ vm=Math.max(vm,Math.hypot(G.vx,G.vy)); }); out[b]=+vm.toFixed(2); }
          // ジャンプ中は 棒の上を こえる（棒に重なっていても 押されない）
          use('fan','wood'); G.time=0; put(4.4, 2.5); G.air=P.JUMP_T; M.step(P.DT); out.air=[+G.x.toFixed(3), +G.y.toFixed(3)];
          use('fan','wood'); G.time=0; put(4.4, 2.5); M.step(P.DT); out.ground=+Math.hypot(G.x-4.4,G.y-2.5).toFixed(3);
          out.arms=[G.fans.map(f=>f.arms)];
          return out;})()""")
        ok("G3 回る羽根：当たると はじかれる（鉄球は 木より弱い）・ジャンプ中は 当たらない・F=1本(2腕)・+=十字(4腕)", g3["wood"] > 2.5 and g3["iron"] < g3["wood"] and g3["air"] == [4.4, 2.5] and g3["ground"] > 0.1 and g3["arms"] == [[2, 4]], g3)

        # G4 ピストン P は (0,2) → 右へ
        g4 = await pg.evaluate("""(()=>{const {G,P,use,put,run}=T;const out={};
          for (const b of ['wood','iron']) { use('piston', b); put(1.45, 2.5); G.time=1.15; let vm=0, t0=-1; run(0.6,0,0,(t)=>{const v=Math.abs(G.vx); if(v>0.5&&t0<0) t0=G.time; vm=Math.max(vm,v);}); out[b]={vmax:+vm.toFixed(2), start:+t0.toFixed(2), x:+G.x.toFixed(2)}; }
          use('piston','wood'); put(1.45, 2.5); G.time=0; run(1.1,0,0); out.rest=+Math.hypot(G.x-1.45,G.y-2.5).toFixed(3);
          use('piston','wood'); put(1.45, 2.5); G.time=2.4+1.15; let v2=0; run(0.6,0,0,()=>{v2=Math.max(v2,Math.abs(G.vx));}); out.second=+v2.toFixed(2);
          return out;})()""")
        ok("G4 ピストン：1.2秒から 出て 押し出す（木 約7・鉄 約3.15）・休んでいる時は 動かない・2.4秒ごと", 6.5 <= g4["wood"]["vmax"] <= 7.01 and 2.9 <= g4["iron"]["vmax"] <= 3.6 and 1.2 <= g4["wood"]["start"] <= 1.36 and g4["rest"] < 0.01 and g4["second"] >= 6.5, g4)

        # G5 すべる床（4行目は 氷）
        g5 = await pg.evaluate("""(()=>{const {G,P,use,put,run}=T;const out={};
          use('ice','wood'); put(1.5, 4.5, 3, 0); run(1, 0, 0); out.iceV=+G.vx.toFixed(2);
          use('ice','wood'); put(1.5, 6.5, 3, 0); run(1, 0, 0); out.floorV=+G.vx.toFixed(2);
          use('ice','wood'); put(1.5, 4.5); run(0.6, 1, 0); out.iceGo=+(G.x-1.5).toFixed(2);
          use('ice','wood'); put(1.5, 6.5); run(0.6, 1, 0); out.floorGo=+(G.x-1.5).toFixed(2);
          return out;})()""")
        ok("G5 すべる床：手をはなしても ほとんど へらない・傾きが 効きにくい", g5["iceV"] > 2.9 and g5["iceV"] > g5["floorV"] + 0.5 and g5["iceGo"] < g5["floorGo"] * 0.5, g5)

        # G6 三角バンパー 4（◢）は (3,3)：ななめの面は 左上を向く
        g6 = await pg.evaluate("""(()=>{const {G,P,use,put,run}=T;const out={};const n=Math.SQRT1_2;
          for (const b of ['wood','iron','rubber']) { use('bumper', b); put(2.9, 2.9, 2, 2); let vo=0; run(0.4, 0, 0, ()=>{ vo=Math.max(vo, -(G.vx+G.vy)*n); }); out[b]={vout:+vo.toFixed(2), dir:[+G.vx.toFixed(2),+G.vy.toFixed(2)]}; }
          // まっすぐの辺（右の辺）は 木の壁と同じ：右から 左へ 速さ3で
          use('bumper','wood'); put(4.6, 3.5, -3, 0); let vin=3; run(0.4,0,0,()=>{ if(G.vx<0){vin=-G.vx;return false;} return true; }); out.side=+(G.vx/vin).toFixed(2);
          return out;})()""")
        ok("G6 三角バンパー：ななめの面で 強く はね返す（木 5 以上・鉄は 弱い）・まっすぐの辺は 壁と同じ（40%）", g6["wood"]["vout"] >= 4.9 and g6["iron"]["vout"] < g6["wood"]["vout"] and g6["wood"]["dir"][0] < 0 and g6["wood"]["dir"][1] < 0 and abs(g6["side"] - 0.4) < 0.05, g6)

        # G7 ワープ W：(5.5,5.5) ⇔ (1.5,3.5)
        g7 = await pg.evaluate("""(()=>{const {G,P,use,put,run}=T;use('warp','wood');put(4.6,5.5,2.5,0);let at=-1;
          run(0.6,0,0,(t)=>{ if(at<0 && G.x<3){at=t; return true;} });
          const r={at:+at.toFixed(2), pos:[+G.x.toFixed(2),+G.y.toFixed(2)], v:+G.vx.toFixed(2)};
          run(0.4,0,0); r.after=[+G.x.toFixed(2),+G.y.toFixed(2)];
          use('warp','wood');put(4.6,5.5,0,0);run(0.3,0,0);r.notTouch=[+G.x.toFixed(2),+G.y.toFixed(2)];
          // 空中では 入らない
          use('warp','wood');put(5.5,5.5,0,0);G.air=0.3;run(0.1,0,0);r.air=[+G.x.toFixed(2),+G.y.toFixed(2)];
          return r})()""")
        ok("G7 ワープ：入ると ペアの穴から 同じ速さで出る・すぐには もどらない・空中は 入らない", g7["at"] > 0 and g7["pos"] == [1.5, 3.5] and g7["v"] > 2 and g7["after"][0] < 2.0 and g7["notTouch"] == [4.6, 5.5] and g7["air"][0] == 5.5, g7)

        # G8 開閉床：T (1,2)・t (2,2)
        g8 = await pg.evaluate("""(()=>{const {G,P,use,put,run}=T;const out={};
          for (const [k,x] of [['T',1.5],['t',2.5]]) { use('trap','wood'); put(x,2.5); let at=-1; run(3.2,0,0,()=>{ if(G.phase==='fall'){ at=G.time; return true; } }); out[k]=+at.toFixed(3); }
          // 2回目（落ちて もどると 時間も0から）。ころがって 閉じた床を とおれる
          use('trap','wood'); put(1.4,2.5,4,0); let f=false; run(0.5,0,0,()=>{ if(G.phase==='fall') f=true; }); out.rollOver=!f && G.x>3;
          return out;})()""")
        ok("G8 開閉床：T は 2.0秒で開く・t は 0.5秒で開く（1秒ずつ 交互）・閉じている時は とおれる", 2.0 <= g8["T"] <= 2.02 and 0.5 <= g8["t"] <= 0.52 and g8["rollOver"], g8)

        # G9 今の30面は かわっていない（新しい文字なし）
        g9 = await pg.evaluate("MEIRO_STAGES.length + ':' + MEIRO_STAGES.flatMap(s=>s.map.join('').split('')).filter(c=>'MNF+P~1234WXYZTt'.includes(c)).length")
        ok("G9 30面のまま・地図に 新しい仕かけは 入っていない", g9 == "30:0", g9)

        # ---------- 写真 ----------
        shots = [
            ("magnet", "iron", "put(3.2,6.6);G.time=0", "lab-magnet.png"),
            ("fan", "wood", "put(1.5,7.5);G.time=0.6", "lab-fan.png"),
            ("piston", "wood", "put(3.5,5.5);G.time=1.5", "lab-piston.png"),
            ("ice", "ice", "put(3.5,4.5)", "lab-ice.png"),
            ("bumper", "rubber", "put(3.5,6.5)", "lab-bumper.png"),
            ("warp", "wood", "put(3.5,7.5)", "lab-warp.png"),
            ("trap", "wood", "put(3.5,6.5);G.time=0.62", "lab-trap.png"),
        ]
        for key, ball, setup, name in shots:
            await pg.evaluate(f"(()=>{{const {{G,use,put}}=T;use('{key}','{ball}');{setup};G.paused=true;document.getElementById('toast').hidden=true}})()")
            await pg.wait_for_timeout(350)
            await pg.screenshot(path=f"{SHOTS}/{name}")
        ok("ページのエラー 0", not errs, errs[:5])
        await br.close()
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


asyncio.run(main())
