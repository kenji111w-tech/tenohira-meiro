"""12/23 面の見直し その2（ver 1.2）の 確かめ（Playwright / Python。外部への通信なし）
使い方:  python3 tests/test_redesign2.py
作り直した面（js/stages.js の MEIRO_STAGES_REV.redone[3]・tools/redesign_v3.py）：1玉だけ・一直線の 4面（24・43・60・89）／見た目が 似ていた 素の面 10面（32・35・38・44・49・52・55・62・85・95）／
  自動では 木・ゴムだけ だった 素の面 7面（65・68・73・83・88・92・99）。90面は 地図は そのまま（木の玉の 道すじの 指定だけ。tests/test_redesign.py R2）
  S1 面のデータ：一覧と 同じ・地図・名前・ひとことが tools/redesign_v3.py と 同じ・地図の きまり・番号と エリアは そのまま・説明の面は 入っていない・形の 考え（idea）が 面ごとに ちがう
  S2 4つの玉 ぜんぶで 自動操作（本物の物理）が クリア（落ちずに・点数の穴 全部）＝ 1玉だけの面が ない・今日の1回の 組（4〜60面）も そのまま 解ける
  S3 目標タイム ＝ その面で 使える玉の いちばん速い 自動 ×1.4〜2.0・ジャンプの近道が 20% 以上 速いのは ジャンプが主役の面（60・89）だけ
  S4 まっすぐ 転がすだけでは 終わらない：点数なしの 最短でも 4.5 秒以上・S と G の間が 一直線の 床でない
  S5 玉の つりあい：鉄球は どの面でも 解けて、いちばん速い玉から 15% 以内（1つの玉だけが 飛びぬけて 速い面が ない＝ジャンプが主役の面を のぞく）
  S6 画面：320x568・375x667・390x844 で 盤・ひとこと・ボタンが はみ出さない・かさならない
  S7 記録の とり直し（版 2 → 3）：ver 1.1 で 遊んだ人は その2の面だけ とり直し（★1 は 残る）・ほかの面（ver 1.1 で 作り直した面も）は そのまま・古い記録は meiro.save.r2 に・
     知らせは 短い形（6つ＋数）で 1回・meiro.save.r1 は さわらない・次の 起動では 何も しない
  全体 ページのエラー 0
"""
import asyncio, os, sys, json
from playwright.async_api import async_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
from common import ok, results
import stagebot                     # tests/test_stages.py の 道すじ探し・自動操作を そのまま使う
from redesign_v3 import R as REDO

URL = stagebot.URL
NO_TUT = stagebot.NO_TUT
LEGAL = set("#.SGOabcKD><^v") | set("MNF+P~JLCR=1234") | set("WXYZTtB")
ALL4 = ["wood", "iron", "ice", "rubber"]
AREA = lambda no: None if no <= 30 else "factory" if no <= 50 else "ice" if no <= 70 else "space" if no <= 90 else "castle"
SIZES = [(320, 568), (375, 667), (390, 844)]
MEASURE = r"""
() => {
  const W = innerWidth, H = innerHeight, out = [], r = (id) => document.getElementById(id).getBoundingClientRect();
  const lay = __meiro.lay(), wr = r('stageWrap'), fw = lay.ts * 0.6;
  const board = { l: wr.left + lay.board.l, t: wr.top + lay.board.t, r: wr.left + lay.board.l + lay.board.w, b: wr.top + lay.board.t + lay.board.h };
  const chk = (n, b) => { if (b.left < -0.5 || b.top < -0.5 || b.right > W + 0.5 || b.bottom > H + 0.5) out.push([n, Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)]); };
  ['btnRetry', 'btnPause', 'hudTime', 'hudScore', 'playHint', 'stageWrap'].forEach((id) => chk(id, r(id)));
  const frame = { left: board.l - fw, top: board.t - fw, right: board.r + fw, bottom: board.b + fw };
  chk('board', frame);
  if (frame.left < wr.left - 0.5 || frame.top < wr.top - 0.5 || frame.right > wr.right + 0.5 || frame.bottom > wr.bottom + 0.5) out.push(['盤が 入れ物の外']);
  const hn = document.getElementById('playHint'), hr = hn.getBoundingClientRect();
  const hintOn = getComputedStyle(hn).display !== 'none' && hr.width > 0;
  if (hintOn && hr.left < frame.right - 0.5 && hr.right > frame.left + 0.5 && hr.top < frame.bottom - 0.5 && hr.bottom > frame.top + 0.5) out.push(['ひとことが 盤に かさなる']);
  if (hintOn && hn.scrollHeight > hn.clientHeight + 1) out.push(['ひとことが 切れる', hn.scrollHeight, hn.clientHeight]);
  const hud = document.querySelector('.hud').getBoundingClientRect();
  if (hud.bottom > board.t + 0.5 && hud.top < board.b && hud.right > board.l && hud.left < board.r) out.push(['帯が 盤に かさなる']);
  if (lay.ts < 14) out.push(['マスが 小さすぎる', lay.ts]);
  return out;
}
"""
OLD_SAVE = "localStorage.setItem('meiro.save',JSON.stringify({rev:2,stages:Object.fromEntries(Array.from({length:100},(_, i)=>[i+1,{best:1500+i,stars:7,bt:{wood:12.3,iron:11.1}}]))}));localStorage.setItem('meiro.save.r1',JSON.stringify({rev:0,stages:{48:{best:1,stars:7}}}));"
ONCE = lambda js: "try{if(!sessionStorage.getItem('once')){sessionStorage.setItem('once',1);" + js + "}}catch(e){}"


async def main():
    allerrs = []
    async with async_playwright() as p:
        br = await p.chromium.launch()

        async def page(w=390, h=844, init=""):
            ctx = await br.new_context(viewport={"width": w, "height": h})
            await ctx.add_init_script(NO_TUT + ";" + init)
            pg = await ctx.new_page()
            pg.on("pageerror", lambda e: allerrs.append(str(e)))
            pg.on("console", lambda m: m.type == "error" and allerrs.append(m.text))
            await pg.goto(URL); await pg.wait_for_timeout(200)
            return ctx, pg

        ctx, pg = await page()
        await pg.evaluate("__meiro.settings.ctl='drag'")
        stages = await pg.evaluate("MEIRO_STAGES")
        rev = await pg.evaluate("MEIRO_STAGES_REV")
        nos = sorted(x["no"] for x in REDO)

        # S1 データ
        bad = []
        if sorted(rev["redone"]["3"]) != nos or rev["rev"] != 3 or set(nos) & set(rev["redone"]["2"]): bad.append(("一覧", rev))
        for c in REDO:
            st = stages[c["no"] - 1]; m = st["map"]; s = "".join(m)
            if st["no"] != c["no"] or m != c["map"] or st["name"] != c["name"] or st["hint"] != c["hint"]: bad.append((c["no"], "データが tools/redesign_v3.py と ちがう"))
            if len({len(r) for r in m}) != 1 or len(m[0]) != 7 or not (8 <= len(m) <= 15): bad.append((c["no"], "形"))
            if set(s) - LEGAL or s.count('S') != 1 or s.count('G') != 1 or ('K' in s) != ('D' in s): bad.append((c["no"], "文字"))
            if any(r[0] not in '#PB' or r[-1] not in '#PB' for r in m): bad.append((c["no"], "まわりが 壁で ない"))
            if [s.count(x) for x in 'abc'] != [1, 1, 1]: bad.append((c["no"], "点数の穴は 10・50・100 が 1つずつ"))
            if any(s.count(w) not in (0, 2) for w in "WXYZ"): bad.append((c["no"], "ワープは 2つで 組"))
            if st.get("area") != AREA(c["no"]) or not st.get("target"): bad.append((c["no"], "エリア・目標"))
            if st.get("tut"): bad.append((c["no"], "説明の面は 作り直さない"))
            if bool(st.get("jumpMain")) != (c["no"] in (60, 89)): bad.append((c["no"], "jumpMain"))
        ideas = [c.get("idea") for c in REDO]
        if None in ideas or len(set(ideas)) != len(ideas): bad.append(("形の 考えが 同じ面が ある", ideas))
        ok(f"S1 作り直した面のデータ（{len(nos)}面：{nos}）・形の 考えが 面ごとに ちがう", not bad and len(nos) == 21, bad[:5])

        # S2〜S5 自動操作
        await pg.evaluate("[30,50,60].forEach(n=>__meiro.save.stages[n]={best:1,stars:1})")
        bad2, bad3, bad4, bad5, rows = [], [], [], [], []
        for c in REDO:
            i = c["no"] - 1; no = c["no"]
            st = dict(stages[i]); st["avoid"] = c.get("avoid")
            o = await stagebot.test_stage(pg, i, st, balls=ALL4)
            print("  " + stagebot.line(o), flush=True)
            B = o["balls"]; t = lambda v: v["j"] if v["j"] is not None else v["nj"]
            good = {b: t(v) for b, v in B.items() if t(v) is not None}
            miss = [b for b in ALL4 if b not in good]
            if miss: bad2.append((no, "解けない玉", miss, {b: B[b]["why"] for b in miss}))
            avail = ["wood"] if no <= 30 else stagebot.ball_try(no)   # その面に 初めて 来たときに 使える玉（目標タイム・最速は この中で）
            ga = {b: good[b] for b in avail if b in good}
            if not ga: continue
            best = min(ga.values()); fast = min(ga, key=ga.get)
            if not (1.4 <= st["target"] / best <= 2.0): bad3.append((no, "目標", st["target"], best))
            nj = [B[b]["nj"] for b in avail if B[b]["nj"] is not None]
            if not st.get("jumpMain") and nj and best < min(nj) * 0.8: bad3.append((no, "ジャンプの近道", best, min(nj)))
            d = [B[b]["d"] for b in avail if B[b]["d"] is not None]
            g = o["geom"]; (sc, sr), (gc, gr) = g["S"], g["G"]
            line = sc == gc and all(st["map"][r][sc] in ".abcSG~R" for r in range(min(sr, gr), max(sr, gr) + 1))
            if (d and min(d) < 4.5) or line: bad4.append((no, "まっすぐ", min(d) if d else None, line))
            if "iron" in avail and not st.get("jumpMain") and ("iron" not in ga or ga["iron"] > best * 1.15): bad5.append((no, "鉄球が おそい", ga))
            if not st.get("jumpMain") and len(ga) > 1 and sorted(ga.values())[1] > best * 1.15: bad5.append((no, "1つの玉だけ 飛びぬけて 速い", ga))
            rows.append((no, fast, best, len(good), min(d) if d else None))
        await pg.evaluate("[30,50,60].forEach(n=>delete __meiro.save.stages[n])")
        print("  いちばん速い玉（その面で 使える玉の 中）:", {f: [r[0] for r in rows if r[1] == f] for f in ALL4}, flush=True)
        ok("S2 作り直した 21面：4つの玉 ぜんぶで 自動クリア（落ちずに・点数の穴 全部。1玉だけの面が ない・今日の1回の 組も そのまま）", not bad2, bad2[:5])
        ok("S3 目標タイム ＝ 自動 ×1.4〜2.0・ジャンプの近道は 20% 未満（ジャンプが主役の 60・89面を のぞく）", not bad3, bad3[:5])
        ok("S4 まっすぐ 転がすだけでは 終わらない（点数なしの 最短でも 4.5 秒以上・S と G の間が 一直線の 床でない）", not bad4, (bad4[:5], rows))
        ok("S5 玉の つりあい：鉄球は どの面でも 解けて 最速から 15% 以内・1つの玉だけ 飛びぬけて 速い面が ない（60・89面を のぞく）", not bad5, bad5[:5])
        await ctx.close()

        # S6 画面
        bad6 = []
        for w, h in SIZES:
            ctx, pg = await page(w, h)
            await pg.evaluate("__meiro.settings.ctl='drag'; [30,50,60].forEach(n=>__meiro.save.stages[n]={best:1,stars:1})")
            for no in nos:
                await pg.evaluate(f"__meiro.startStage({no - 1}, 'wood')"); await pg.wait_for_timeout(60)
                out = await pg.evaluate(MEASURE)
                if out: bad6.append((w, h, no, out))
            await ctx.close()
        ok(f"S6 画面 {SIZES}：作り直した面で 盤・ひとこと・帯が はみ出さない・かさならない", not bad6, bad6[:4])

        # S7 記録の とり直し（ver 1.1 で 遊んだ人＝版 2 → 3）
        ctx, pg = await page(390, 844, ONCE(OLD_SAVE))
        g = await pg.evaluate("({save:JSON.parse(localStorage.getItem('meiro.save')), arch:JSON.parse(localStorage.getItem('meiro.save.r2')), r1:localStorage.getItem('meiro.save.r1'), note:JSON.parse(localStorage.getItem('meiro.notice'))})")
        sv = g["save"]["stages"]
        redo_ok = all(sv[str(n)] == {"best": 0, "stars": 1, "bt": {}} for n in nos)
        rest_ok = all(sv[str(n)] == {"best": 1500 + n - 1, "stars": 7, "bt": {"wood": 12.3, "iron": 11.1}} for n in range(1, 101) if n not in nos)
        arch_ok = g["arch"] and g["arch"]["rev"] == 2 and sorted(map(int, g["arch"]["stages"])) == nos and all(g["arch"]["stages"][str(n)]["best"] == 1500 + n - 1 for n in nos)
        ok("S7 版 2 → 3：その2の 21面だけ とり直し（★1 は 残る）・ほかの面（ver 1.1 で 作り直した 48面なども）は そのまま", redo_ok and rest_ok and g["save"]["rev"] == 3, {n: sv[str(n)] for n in nos[:2]})
        ok("S7 古い記録は meiro.save.r2 に 残る・meiro.save.r1 は さわらない", arch_ok and g["r1"] == json.dumps({"rev": 0, "stages": {"48": {"best": 1, "stars": 7}}}, separators=(",", ":")), (str(g["arch"])[:160], g["r1"]))
        await pg.click("#btnStart"); await pg.wait_for_timeout(250)
        nt = await pg.evaluate("({vis:!document.getElementById('revNote').hidden, text:document.getElementById('revNoteText').textContent, box:(()=>{const b=document.getElementById('revNote').getBoundingClientRect();return [b.left,b.top,b.right,b.bottom,innerWidth]})(),"
                               " open:[...document.querySelectorAll('#stageList button')].filter(b=>!b.disabled).length, list:document.getElementById('stageList').getBoundingClientRect().top})")
        want = "・".join(map(str, nos[:6])) + f"面など {len(nos)}この 面が 新しくなりました"
        ok("S7 知らせは 短い形「24・32・…面など 21この 面が 新しくなりました」（はみ出さない・面は 全部 開いたまま）", nt["vis"] and nt["text"].startswith(want) and nt["box"][0] >= 0 and nt["box"][2] <= nt["box"][4] and nt["box"][3] <= nt["list"] + 0.5 and nt["open"] == 100, nt)
        os.makedirs("/tmp/meiro-shots", exist_ok=True)
        await pg.screenshot(path="/tmp/meiro-shots/redesign2-notice.png")
        for w, h in ((320, 568),):   # いちばん せまい 画面でも 知らせが 面の 一覧を かくさない
            await pg.set_viewport_size({"width": w, "height": h}); await pg.wait_for_timeout(150)
            n2 = await pg.evaluate("(()=>{const b=document.getElementById('revNote').getBoundingClientRect(), l=document.getElementById('stageList').getBoundingClientRect();return [b.left,b.right,innerWidth,b.bottom,l.top,l.bottom-l.top,innerHeight]})()")
            ok(f"S7 知らせ {w}x{h}：はみ出さない・面の 一覧が 見える（高さ 120px 以上）", n2[0] >= 0 and n2[1] <= n2[2] and n2[3] <= n2[4] + 0.5 and min(n2[5], n2[6] - n2[4]) >= 120, n2)
        await pg.set_viewport_size({"width": 390, "height": 844})
        await pg.click("#btnRevNote"); await pg.wait_for_timeout(100)
        hid = await pg.evaluate("document.getElementById('revNote').hidden")
        await pg.evaluate("(()=>{const M=__meiro,G=M.G; M.startStage(31,'wood'); G.phase='play'; G.paused=false; G.time=5; G.x=G.goal.x; G.y=G.goal.y; for(let k=0;k<400&&G.phase!=='clear';k++) M.step(M.P.DT);})()")
        await pg.reload(); await pg.wait_for_timeout(250)
        g2 = await pg.evaluate("({s32:JSON.parse(localStorage.getItem('meiro.save')).stages[32], s35:JSON.parse(localStorage.getItem('meiro.save')).stages[35], s48:JSON.parse(localStorage.getItem('meiro.save')).stages[48], arch:JSON.parse(localStorage.getItem('meiro.save.r2')).stages[32].best})")
        await pg.click("#btnStart"); await pg.wait_for_timeout(200)
        hid2 = await pg.evaluate("document.getElementById('revNote').hidden")
        ok("S7 OK で 知らせが 消える・次の起動では とり直さない（新しい記録は 残る）・知らせは もう出ない", hid and hid2 and g2["s32"]["best"] >= 1000 and g2["s32"]["stars"] & 1 and g2["s35"] == {"best": 0, "stars": 1, "bt": {}} and g2["s48"]["best"] == 1547 and g2["arch"] == 1531, (hid, hid2, g2))
        await ctx.close()
        await br.close()
    ok("ページのエラー 0", not allerrs, allerrs[:3])
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


asyncio.run(main())
