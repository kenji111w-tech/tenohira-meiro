"""新しい仕かけの確かめ（Playwright / Python）。テスト専用の面（tests/lab_stages.js）を その場で足して使う（ゲームの面えらびには出さない）
使い方:  python3 tests/test_gimmicks.py   （外部への通信なし）
確かめること:
  G1 磁石（引く M）：鉄球は引かれて まん中に くっつくと 失敗（スタートへ）。木の玉は 引かれない
  G2 磁石（はね返す N）：鉄球は 押し出される（失敗にならない）。とどく距離（2.5マス）の外は 何もない
  G3 回る羽根（F・+）：当たると はじかれる（鉄球は 木より 弱く）。ジャンプ中は 当たらない。十字は 4本
  G4 ピストン（P）：2.4秒ごと（1.2秒休む→出る）。出る途中に当たると 押し出される（木 7・鉄 3.15 マス/秒）。休んでいる時は 何もない
  G5 すべる床（~）：手をはなしても ほとんど へらない・傾きが 効きにくい。G5b 玉の slip（氷の玉は 止まれない・ゴムは すべりにくい）
  G6 三角バンパー（1〜4）：ななめの面で 強く はね返す（木は 5 以上）。ほかの辺は 木の壁と同じ。G6b ゴムは はねすぎる（bump）
  G7 ワープ（W X Y Z）：入ると ペアの穴から 同じ速さで出る。すぐには もどらない
  G8 開閉床（T・t）：3秒ごと 最後の1秒 穴（T は 2.0秒から・t は 0.5秒から）。閉じている時は 床
  G9 1〜30面の地図には 仕かけの文字が 入っていない（面は 変えない）
  G10 バネ床（J）：のると 自動で ジャンプ（ジャンプと同じ 0.5秒・最低3マス/秒）。穴を とびこえられる・止まって のると その場で とぶ
  G11 動く床（L・=）：はしで 1秒止まる → 1.6マス/秒で 往復。のっている玉を 運ぶ（下が穴でも 落ちない）・のっていないと 道（=）で 落ちる
  G12 くずれる床（C）：通りぬけて 0.4秒で 穴（戻れない）。のっている間は くずれない・ジャンプで こえると くずれない・やり直すと もとにもどる
  G12b くずれる床：もどって のったら 数えなおし（出てから 0.4秒）
  G13 重力が変わる床（R）：上では かたむきの向きが 反対（左右・上下とも）。おりると もとにもどる
  G14 暗やみ（dark: true）：最初の2秒は 全体が見える → 0.5秒で 暗くなる（玉のまわり 3マスだけ）。やり直すと また2秒見える
  G15 風（送風機 B）：となりの床の向きへ 4マス（壁で止まる）。押される強さは 玉の wind（木1・ゴム0.7・氷0.5・鉄0.1）。空中も押される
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
  [30, 50, 60].forEach((n) => { M.save.stages[n] = M.save.stages[n] || { best: 1, stars: 1 }; });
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
          // 玉の slip（12/10）：速さ3から 反対へ いちばん傾けて 0.6秒後の速さ（氷の玉は へりにくい・ゴムは よく へる）
          out.stop={}; for (const b of ['wood','iron','ice','rubber']) { use('ice', b); put(1.5, 4.5, 3, 0); run(0.6, -1, 0); out.stop[b]=+G.vx.toFixed(2); }
          return out;})()""")
        ok("G5 すべる床：手をはなしても ほとんど へらない・傾きが 効きにくい", g5["iceV"] > 2.9 and g5["iceV"] > g5["floorV"] + 0.5 and g5["iceGo"] < g5["floorGo"] * 0.5, g5)
        st5 = g5["stop"]
        ok("G5b すべる床の 玉の ちがい（slip）：止まりにくい順 氷の玉 ＞ 鉄球 ＞ 木 ＞ ゴム", st5["ice"] > st5["iron"] > st5["wood"] > st5["rubber"], st5)

        # G6 三角バンパー 4（◢）は (3,3)：ななめの面は 左上を向く
        g6 = await pg.evaluate("""(()=>{const {G,P,use,put,run}=T;const out={};const n=Math.SQRT1_2;
          for (const b of ['wood','iron','rubber']) { use('bumper', b); put(2.9, 2.9, 2, 2); let vo=0; run(0.4, 0, 0, ()=>{ vo=Math.max(vo, -(G.vx+G.vy)*n); }); out[b]={vout:+vo.toFixed(2), dir:[+G.vx.toFixed(2),+G.vy.toFixed(2)]}; }
          // まっすぐの辺（右の辺）は 木の壁と同じ：右から 左へ 速さ3で
          use('bumper','wood'); put(4.6, 3.5, -3, 0); let vin=3; run(0.4,0,0,()=>{ if(G.vx<0){vin=-G.vx;return false;} return true; }); out.side=+(G.vx/vin).toFixed(2);
          return out;})()""")
        ok("G6 三角バンパー：ななめの面で 強く はね返す（木 5 以上・鉄は 弱い）・まっすぐの辺は 壁と同じ（40%）", g6["wood"]["vout"] >= 4.9 and g6["iron"]["vout"] < g6["wood"]["vout"] and g6["wood"]["dir"][0] < 0 and g6["wood"]["dir"][1] < 0 and abs(g6["side"] - 0.4) < 0.05, g6)
        ok("G6b 三角バンパー：ゴムは はねすぎる（bump 1.5：木の 1.4倍 以上）", g6["rubber"]["vout"] >= g6["wood"]["vout"] * 1.4, (g6["rubber"], g6["wood"]))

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

        # G9 1〜30面は かわっていない（仕かけの文字なし）
        g9 = await pg.evaluate("MEIRO_STAGES.slice(0,30).flatMap(s=>s.map.join('').split('')).filter(c=>'MNF+P~1234WXYZTtJL=CR'.includes(c)).length")
        ok("G9 1〜30面の地図に 仕かけは 入っていない", g9 == 0, g9)

        # G10 バネ床 J は (3,3)、穴 O は (3,2)
        g10 = await pg.evaluate("""(()=>{const {G,P,use,put,run}=T;const out={};
          use('spring','wood'); put(3.5,5.5); let at=-1, air=0; run(2.5,0,-0.6,(t)=>{ if(G.air>0){ if(at<0) at=G.y; air+=P.DT; } if(G.phase!=='play') return true; });
          out.run={jumpAtY:+at.toFixed(2), air:+air.toFixed(2), phase:G.phase, falls:G.falls};
          use('spring','wood'); put(3.5,3.5); run(0.05,0,0); out.still={air:+G.air.toFixed(2), v:+Math.hypot(G.vx,G.vy).toFixed(2)};
          use('spring','wood'); put(3.5,4.2,0,-0.5); let ja=0; run(1.5,0,0,()=>{ if(G.air>0){ ja=Math.hypot(G.vx,G.vy); return true; } }); out.slow=+ja.toFixed(2);
          return out;})()""")
        ok("G10 バネ床：のると 自動で ジャンプ（0.5秒）・穴を こえて ゴール・止まって のると その場で・ゆっくりでも 3マス/秒", g10["run"]["air"] >= 0.45 and g10["run"]["phase"] in ("goalin", "clear") and g10["run"]["falls"] == 0 and 3.5 < g10["run"]["jumpAtY"] < 4.0 and g10["still"]["air"] > 0.4 and g10["still"]["v"] == 0 and abs(g10["slow"] - 3.0) < 0.05, g10)

        # G11 動く床 L は (3,5)、道 = は (3,2)〜(3,4)。上へ 3マス
        g11 = await pg.evaluate("""(()=>{const {G,P,M,use,put,run}=T;const out={};
          use('plat','wood'); const pl=G.plats[0]; out.info=[pl.n, pl.dx, pl.dy];
          out.pos=[0,0.5,1.0,1.5,2.875,3.0,3.875,5.0,6.25].map(t=>{const q=M.platAt(pl,t);return [+q.x.toFixed(2),+q.y.toFixed(2),q.dock];});
          // のって 運ばれる（傾けない）
          use('plat','wood'); put(3.5,5.5); let f=false, ymin=9; run(3.5,0,0,()=>{ if(G.phase==='fall') f=true; ymin=Math.min(ymin,G.y); });
          out.ride={fell:f, ymin:+ymin.toFixed(2), y:+G.y.toFixed(2)};
          // 床が いない時に 道へ 出ると 落ちる
          use('plat','wood'); G.time=1.2; put(3.5,1.6,0,2); let f2=false; run(1,0,0.5,()=>{ if(G.phase==='fall'){ f2=true; return true; } }); out.offFall=f2;
          return out;})()""")
        ok("G11 動く床：はしで1秒止まる→1.6マス/秒で往復・のると運ばれる（下が穴でも落ちない）・いない時に道へ出ると落ちる", g11["info"] == [3, 0, -1] and g11["pos"][0] == [3.5, 5.5, 0] and g11["pos"][3] == [3.5, 4.7, -1] and g11["pos"][4] == [3.5, 2.5, 1] and g11["pos"][5] == [3.5, 2.5, 1] and g11["pos"][8] == [3.5, 5.5, 0] and not g11["ride"]["fell"] and g11["ride"]["ymin"] < 2.6 and g11["offFall"], g11)

        # G12 くずれる床 C は (3,1)〜(3,3)
        g12 = await pg.evaluate("""(()=>{const {G,P,M,use,put,run}=T;const out={};
          use('crumble','wood'); put(3.5,4.5); run(1.5,0,-0.6,()=>G.y<3.0); out.on=G.crumbles.map(k=>k.state);
          run(0.45,0,0); const st=G.crumbles.map(k=>k.state);
          // 下へ もどろうとすると 穴
          let f=false; run(2,0,1,()=>{ if(G.phase==='fall'){ f=true; return true; } }); out.back=f; out.mid=st;
          // やりなおすと もとにもどる
          M.resetBall(false); out.reset=G.crumbles.map(k=>k.state);
          // のって 止まっていれば くずれない
          use('crumble','wood'); put(3.5,3.5); run(2,0,0); out.stay=G.crumbles.map(k=>k.state);
          // ジャンプで こえると くずれない
          use('crumble','wood'); put(3.5,4.6,0,-4); G.air=P.JUMP_T; run(0.45,0,0); run(0.6,0,0); out.jump=G.crumbles[2].state;
          return out;})()""")
        ok("G12 くずれる床：通りぬけて0.4秒で穴（戻ると落ちる）・のっている間は くずれない・ジャンプで こえると そのまま・やり直すと もどる", g12["back"] and 2 in g12["mid"] and g12["reset"] == [0, 0, 0] and g12["stay"][2] == 1 and g12["stay"][1] == 0 and g12["jump"] == 0, g12)

        # G12b 出て 0.3秒で もどって また出る → 出てから 0.4秒（数えなおし。前の 0.3秒を 足さない）
        g12b = await pg.evaluate("""(()=>{const {G,P,M,use,put,run}=T;
          use('crumble','wood'); const k=G.crumbles[2]; put(3.5,3.5); run(0.1,0,0);
          put(3.5,4.5); run(0.3,0,0); const a=k.state; put(3.5,3.5); run(0.1,0,0); put(3.5,4.5); run(0.2,0,0); const b=k.state; run(0.25,0,0);
          return {a, b, c: k.state};})()""")
        ok("G12b くずれる床：もどって のると 数えなおし（出てから 0.4秒で 穴）", g12b == {"a": 1, "b": 1, "c": 2}, g12b)

        # G13 重力が変わる床 R（2〜3行目）
        g13 = await pg.evaluate("""(()=>{const {G,P,use,put,run}=T;const out={};
          use('rev','wood'); put(3.5,2.5); run(0.3,1,0); out.rx=+(G.x-3.5).toFixed(2);
          use('rev','wood'); put(3.5,3.5); run(0.2,0,1); out.ry=+(G.y-3.5).toFixed(2);
          use('rev','wood'); put(3.5,4.5); run(0.3,1,0); out.nx=+(G.x-3.5).toFixed(2);
          return out;})()""")
        ok("G13 重力が変わる床：右へ かたむけると 左へ・下へ かたむけると 上へ／おりると もとどおり", g13["rx"] < -0.1 and g13["ry"] < -0.05 and g13["nx"] > 0.1, g13)

        # G14 暗やみ
        g14 = await pg.evaluate("""(()=>{const {G,P,M,use,put,run}=T;const out={};
          use('dark','wood'); out.d=[0,1.9,2.25,2.6,5].map(t=>{G.time=t;return +M.darkness().toFixed(2);});
          G.time=5; M.resetBall(false); out.retry=+M.darkness().toFixed(2);
          use('magnet','wood'); G.time=5; out.normal=M.darkness(); return out;})()""")
        ok("G14 暗やみ：最初の2秒は 全体（0）→ 0.5秒で 暗く（1）・やり直すと また見える・ふつうの面は 暗くならない", g14["d"] == [0, 0, 0.5, 1, 1] and g14["retry"] == 0 and g14["normal"] == 0, g14)

        # G15 風（送風機 B）：(0,3) から 右へ 4マス・(0,5) から 右へ 3マス（(4,5) の壁で止まる）
        g15 = await pg.evaluate("""(()=>{const {G,P,use,put,run}=T;const out={};
          use('wind','wood'); out.info=G.blowers.map(b=>[b.d[0],b.d[1],b.n]); out.cells=[...G.wind.keys()].sort();
          out.push={}; out.against={};
          for (const b of ['wood','rubber','ice','iron']) {
            use('wind',b); put(1.5,3.5); run(0.5,0,0); out.push[b]=+(G.x-1.5).toFixed(2);
            use('wind',b); put(2.5,3.5); run(1.0,-1,0); out.against[b]=+(G.x-2.5).toFixed(2);   // 風に 逆らって 左へ いちばん傾ける
          }
          use('wind','wood'); put(5.5,3.5); run(0.5,0,0); out.outside=+(G.x-5.5).toFixed(2);   // 4マスより先は 風なし
          use('wind','wood'); put(1.5,3.5,0,0); G.air=P.JUMP_T; run(0.3,0,0); out.air=+(G.x-1.5).toFixed(2);   // 空中も 押される
          return out;})()""")
        p15 = g15["push"]; a15 = g15["against"]
        ok("G15 風：となりの床の向きへ 4マス（壁で止まる）・押される強さ 木＞ゴム＞氷＞鉄（鉄は ほとんど動かない）・木は 逆らえない／ゴム・氷・鉄は 逆らえる・範囲の外は 風なし・空中も 押される",
           g15["info"] == [[1, 0, 4], [1, 0, 3]] and len(g15["cells"]) == 7 and p15["wood"] > p15["rubber"] > p15["ice"] > p15["iron"] and p15["iron"] < 0.15
           and a15["wood"] > 0 and a15["rubber"] < 0 and a15["ice"] < 0 and a15["iron"] < 0 and abs(g15["outside"]) < 0.01 and g15["air"] > 0.1, g15)

        # ---------- 写真 ----------
        shots = [
            ("magnet", "iron", "put(3.2,6.6);G.time=0", "lab-magnet.png"),
            ("fan", "wood", "put(1.5,7.5);G.time=0.6", "lab-fan.png"),
            ("piston", "wood", "put(3.5,5.5);G.time=1.5", "lab-piston.png"),
            ("ice", "ice", "put(3.5,4.5)", "lab-ice.png"),
            ("bumper", "rubber", "put(3.5,6.5)", "lab-bumper.png"),
            ("warp", "wood", "put(3.5,7.5)", "lab-warp.png"),
            ("trap", "wood", "put(3.5,6.5);G.time=0.62", "lab-trap.png"),
            ("spring", "wood", "put(3.5,5.5)", "lab-spring.png"),
            ("plat", "wood", "put(3.5,5.5);G.time=2.0;M.step(P.DT)", "lab-plat.png"),
            ("crumble", "wood", "put(3.5,1.5);G.crumbles[2].state=2;G.crumbles[1].state=1;G.crumbles[1].t=0.2", "lab-crumble.png"),
            ("rev", "wood", "put(3.5,4.5)", "lab-rev.png"),
            ("dark", "wood", "put(5.5,11.5);G.time=4", "lab-dark.png"),
            ("dark", "wood", "put(5.5,11.5);G.time=0.5", "lab-dark-start.png"),
            ("wind", "wood", "put(3.5,7.5);G.time=0.4", "lab-wind.png"),
        ]
        for key, ball, setup, name in shots:
            await pg.evaluate(f"(()=>{{const {{G,P,M,use,put}}=T;use('{key}','{ball}');{setup};G.paused=true;document.getElementById('toast').hidden=true}})()")
            await pg.wait_for_timeout(350)
            await pg.screenshot(path=f"{SHOTS}/{name}")
        ok("ページのエラー 0", not errs, errs[:5])
        await br.close()
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


asyncio.run(main())
