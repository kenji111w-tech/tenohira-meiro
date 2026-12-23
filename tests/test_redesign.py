"""12/23 面の見直し（ver 1.1。その2＝ver 1.2 は tests/test_redesign2.py）の 確かめ（Playwright / Python。外部への通信なし）
使い方:  python3 tests/test_redesign.py
作り直した面（js/stages.js の MEIRO_STAGES_REV.redone・tools/redesign_v2.py）：
  R1 面のデータ：作り直した面が 一覧と 同じ・地図が tools/redesign_v2.py と 同じ・地図の きまり（形・文字・S と G が1つ・スイッチと扉は組）・番号と エリアは そのまま
  R2 ねらった玉で 自動操作（本物の物理）が クリア（落ちずに・点数の穴 全部）。「この玉は この道」の指定つき（tools/redesign_v2.py の avoid）
  R3 目標タイム ＝ いちばん速い玉の 自動 ×1.4〜2.0・ジャンプの近道が 20% 以上 速いのは ジャンプが主役の面だけ
  R4 まっすぐ 転がすだけでは 終わらない：点数を とらない 最短の 自動でも 4.5 秒以上・S と G が 同じ列で 間が 全部 床、では ない
  R5 画面：320x568・375x667・390x844 で 盤・ひとこと・ボタンが はみ出さない・かさならない
  R6 記録の とり直し：古い記録が ある人は 作り直した面だけ さいこう点・★2・★3・玉ごとの タイムが 0 に（クリアの ★1 は 残る＝次の面・玉は そのまま）・
     ほかの面は そのまま・古い記録は meiro.save.r1（版が 3 なら meiro.save.r2）に・面えらびに 知らせが 1回（OK で 消えて もう出ない）・2回目の 起動では 何も しない・
     はじめての人には 知らせなし・こわれた 保存データでも 起動する
  全体 ページのエラー 0
"""
import asyncio, os, sys, json
from playwright.async_api import async_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
from common import ok, results
import stagebot                     # tests/test_stages.py の 道すじ探し・自動操作を そのまま使う
from redesign_v2 import R as REDO

URL = stagebot.URL
NO_TUT = stagebot.NO_TUT
LEGAL = set("#.SGOabcKD><^v") | set("MNF+P~JLCR=1234") | set("WXYZTtB")
# ねらった玉（この玉で 自動クリアできること）。ほかの玉は 苦手で よい
WANT = {48: "wood iron ice rubber", 59: "wood iron ice", 64: "wood iron ice rubber", 80: "wood iron ice rubber", 66: "wood rubber", 69: "wood iron ice rubber", 70: "wood ice rubber", 72: "wood iron ice rubber",
        75: "wood iron ice rubber", 78: "wood iron ice rubber", 79: "wood iron ice rubber", 84: "wood iron ice rubber", 90: "wood iron ice rubber", 93: "wood iron",
        94: "wood iron ice rubber", 96: "wood iron ice rubber", 97: "wood iron ice rubber", 98: "wood iron ice rubber", 100: "wood iron ice rubber"}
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
OLD_SAVE = "localStorage.setItem('meiro.save',JSON.stringify({stages:Object.fromEntries(Array.from({length:100},(_, i)=>[i+1,{best:1500+i,stars:7,bt:{wood:12.3,iron:11.1}}]))}));"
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
        REVN = rev["rev"]; AK = "meiro.save.r%d" % (REVN - 1)
        allnos = sorted({n for v in rev["redone"].values() for n in v})   # R6：古い記録の人は 今までに 作り直した面 ぜんぶ（版 2・3…）を とり直し

        # R1 データ
        bad = []
        if sorted(rev["redone"]["2"]) != nos or rev["rev"] < 2: bad.append(("一覧", rev))
        for c in REDO:
            st = stages[c["no"] - 1]; m = st["map"]; s = "".join(m)
            if st["no"] != c["no"] or m != c["map"] or st["name"] != c["name"] or st["hint"] != c["hint"]: bad.append((c["no"], "データが tools/redesign_v2.py と ちがう"))
            if len({len(r) for r in m}) != 1 or len(m[0]) != 7 or not (8 <= len(m) <= 15): bad.append((c["no"], "形"))
            if set(s) - LEGAL or s.count('S') != 1 or s.count('G') != 1 or ('K' in s) != ('D' in s): bad.append((c["no"], "文字"))
            if any(s.count(w) not in (0, 2) for w in "WXYZ"): bad.append((c["no"], "ワープは 2つで 組"))
            if st.get("area") != AREA(c["no"]) or not st.get("target"): bad.append((c["no"], "エリア・目標"))
            if st.get("tut"): bad.append((c["no"], "説明の面は 作り直さない"))
        ok(f"R1 作り直した面のデータ（{len(nos)}面：{nos}）", not bad and len(nos) >= 15, bad[:5])

        # R2〜R4 自動操作
        await pg.evaluate("[30,50,60].forEach(n=>__meiro.save.stages[n]={best:1,stars:1})")
        bad2, bad3, bad4, rows = [], [], [], []
        for c in REDO:
            i = c["no"] - 1
            st = dict(stages[i]); st["avoid"] = c.get("avoid")
            o = await stagebot.test_stage(pg, i, st, balls=["wood", "iron", "ice", "rubber"])
            print("  " + stagebot.line(o), flush=True)
            B = o["balls"]; t = lambda v: v["j"] if v["j"] is not None else v["nj"]
            good = {b: t(v) for b, v in B.items() if t(v) is not None}
            miss = [b for b in WANT[c["no"]].split() if b not in good]
            if miss: bad2.append((c["no"], "解けない玉", miss, {b: B[b]["why"] for b in miss}))
            if not good: continue
            best = min(good.values())
            if not (1.4 <= st["target"] / best <= 2.0): bad3.append((c["no"], "目標", st["target"], best))
            nj = [v["nj"] for v in B.values() if v["nj"] is not None]
            if not st.get("jumpMain") and nj and best < min(nj) * 0.8: bad3.append((c["no"], "ジャンプの近道", best, min(nj)))
            d = [v["d"] for v in B.values() if v["d"] is not None]
            g = o["geom"]; (sc, sr), (gc, gr) = g["S"], g["G"]
            line = sc == gc and all(st["map"][r][sc] in ".abcSG~R" for r in range(min(sr, gr), max(sr, gr) + 1))
            if (d and min(d) < 4.5) or line: bad4.append((c["no"], "まっすぐ", min(d) if d else None, line))
            rows.append((c["no"], best, len(good), min(d) if d else None))
        await pg.evaluate("[30,50,60].forEach(n=>delete __meiro.save.stages[n])")
        ok("R2 作り直した面：ねらった玉で 自動クリア（落ちずに・点数の穴 全部）", not bad2, bad2[:5])
        ok("R3 目標タイム ＝ 自動 ×1.4〜2.0・ジャンプの近道は 20% 未満（ジャンプが主役の面を のぞく）", not bad3, bad3[:5])
        ok("R4 まっすぐ 転がすだけでは 終わらない（点数なしの 最短でも 4.5 秒以上・S と G の間が 一直線の 床でない）", not bad4, (bad4[:5], rows))
        await ctx.close()

        # R5 画面
        bad5 = []
        for w, h in SIZES:
            ctx, pg = await page(w, h)
            await pg.evaluate("__meiro.settings.ctl='drag'; [30,50,60].forEach(n=>__meiro.save.stages[n]={best:1,stars:1})")
            for no in nos:
                await pg.evaluate(f"__meiro.startStage({no - 1}, 'wood')"); await pg.wait_for_timeout(60)
                out = await pg.evaluate(MEASURE)
                if out: bad5.append((w, h, no, out))
            await ctx.close()
        ok(f"R5 画面 {SIZES}：作り直した面で 盤・ひとこと・帯が はみ出さない・かさならない", not bad5, bad5[:4])

        # R6 記録の とり直し
        ctx, pg = await page(390, 844, ONCE(OLD_SAVE))
        g = await pg.evaluate("({save:JSON.parse(localStorage.getItem('meiro.save')), arch:JSON.parse(localStorage.getItem('" + AK + "')), note:JSON.parse(localStorage.getItem('meiro.notice')), mem:__meiro.save})")
        sv = g["save"]["stages"]
        redo_ok = all(sv[str(n)] == {"best": 0, "stars": 1, "bt": {}} for n in allnos)
        rest_ok = all(sv[str(n)] == {"best": 1500 + n - 1, "stars": 7, "bt": {"wood": 12.3, "iron": 11.1}} for n in range(1, 101) if n not in allnos)
        arch_ok = g["arch"] and sorted(map(int, g["arch"]["stages"])) == allnos and all(g["arch"]["stages"][str(n)]["best"] == 1500 + n - 1 and g["arch"]["stages"][str(n)]["stars"] == 7 for n in allnos)
        ok("R6 作り直した面だけ さいこう点・★2・★3・玉ごとの タイムを とり直しに（★1 は 残る）・ほかの面は そのまま", redo_ok and rest_ok and g["save"]["rev"] == REVN, {n: sv[str(n)] for n in allnos[:2]})
        ok(f"R6 古い記録は {AK} に 残る", arch_ok, str(g["arch"])[:200])
        await pg.click("#btnStart"); await pg.wait_for_timeout(250)
        nt = await pg.evaluate("({vis:!document.getElementById('revNote').hidden, text:document.getElementById('revNoteText').textContent, box:(()=>{const b=document.getElementById('revNote').getBoundingClientRect();return [b.left,b.top,b.right,b.bottom,innerWidth]})(),"
                               " open:[...document.querySelectorAll('#stageList button')].filter(b=>!b.disabled).length, list:document.getElementById('stageList').getBoundingClientRect().top})")
        ok("R6 面えらびに 知らせ「◯面が 新しくなりました」（はみ出さない・面は 全部 開いたまま）", nt["vis"] and nt["text"].startswith(("・".join(map(str, allnos[:6])) + f"面など {len(allnos)}この 面が 新しくなりました") if len(allnos) > 8 else ("・".join(map(str, allnos)) + "面が 新しくなりました")) and nt["box"][0] >= 0 and nt["box"][2] <= nt["box"][4] and nt["box"][3] <= nt["list"] + 0.5 and nt["open"] == 100, nt)
        os.makedirs("/tmp/meiro-shots", exist_ok=True)
        await pg.screenshot(path="/tmp/meiro-shots/redesign-notice.png")
        unl = await pg.evaluate("__meiro.BALLS.map(b=>b.id)")   # 玉は 4つとも（30・50・60面の ★1 は そのまま）
        await pg.click("#stageList button:nth-child(48)"); await pg.wait_for_timeout(250)
        locked = await pg.evaluate("[...document.querySelectorAll('#ballList [data-ball]')].filter(b=>b.disabled||b.classList.contains('locked')).length")
        ok("R6 玉の 入手は そのまま（作り直した 48面を 押すと 玉えらびに 4つ 使える）", await pg.is_visible("#ovBall") and locked == 0 and len(unl) == 4, (locked, unl))
        await pg.click("#btnBallBack"); await pg.wait_for_timeout(100)
        await pg.click("#btnRevNote"); await pg.wait_for_timeout(100)
        hid = await pg.evaluate("document.getElementById('revNote').hidden")
        # 作り直した面を クリアし直す → 記録が 入る。もう一度 開いても とり直しは 1回だけ・知らせも 出ない
        await pg.evaluate("(()=>{const M=__meiro,G=M.G; M.startStage(47,'wood'); G.phase='play'; G.paused=false; G.time=5; G.x=G.goal.x; G.y=G.goal.y; for(let k=0;k<400&&G.phase!=='clear';k++) M.step(M.P.DT);})()")
        await pg.reload(); await pg.wait_for_timeout(250)
        g2 = await pg.evaluate("({s48:JSON.parse(localStorage.getItem('meiro.save')).stages[48], s59:JSON.parse(localStorage.getItem('meiro.save')).stages[59], arch:JSON.parse(localStorage.getItem('" + AK + "')).stages[48].best})")
        await pg.click("#btnStart"); await pg.wait_for_timeout(200)
        hid2 = await pg.evaluate("document.getElementById('revNote').hidden")
        ok("R6 OK で 知らせが 消える・次の起動では とり直さない（新しい記録は 残る）・知らせは もう出ない", hid and hid2 and g2["s48"]["best"] >= 1000 and g2["s48"]["stars"] & 1 and g2["s59"] == {"best": 0, "stars": 1, "bt": {}} and g2["arch"] == 1547, (hid, hid2, g2))
        await ctx.close()

        ctx, pg = await page()
        g = await pg.evaluate("({save:JSON.parse(localStorage.getItem('meiro.save')||'null'), arch:localStorage.getItem('" + AK + "'), note:localStorage.getItem('meiro.notice')})")
        await pg.click("#btnStart"); await pg.wait_for_timeout(200)
        hid = await pg.evaluate("document.getElementById('revNote').hidden")
        ok("R6 はじめての人：知らせなし・古い記録の 置き場なし・版だけ 入る", hid and g["arch"] is None and g["note"] is None and g["save"] and g["save"]["rev"] == REVN and g["save"]["stages"] == {}, g)
        await ctx.close()
        # 一部だけ 記録が ある人（48面は クリアだけ・59面は まだ）／こわれた データ
        part = "localStorage.setItem('meiro.save',JSON.stringify({stages:{1:{best:1200,stars:3},47:{best:1100,stars:1},48:{best:1050,stars:1,bt:{wood:30}},93:'x',94:null,96:{best:'abc',stars:'q'}}}));"
        ctx, pg = await page(390, 844, ONCE(part))
        g = await pg.evaluate("({save:JSON.parse(localStorage.getItem('meiro.save')), arch:JSON.parse(localStorage.getItem('" + AK + "')), note:JSON.parse(localStorage.getItem('meiro.notice'))})")
        await pg.click("#btnStart"); await pg.wait_for_timeout(200)
        txt = await pg.evaluate("document.getElementById('revNoteText').textContent")
        opened = await pg.evaluate("[...document.querySelectorAll('#stageList button')].filter(b=>!b.disabled).length")
        ok("R6 記録が ある面だけ 知らせる（48面）・こわれた 記録でも 起動する・49面は 開いたまま", g["save"]["stages"]["48"] == {"best": 0, "stars": 1, "bt": {}} and g["save"]["stages"]["1"] == {"best": 1200, "stars": 3}
           and list(g["arch"]["stages"]) == ["48"] and g["note"]["nos"] == [48] and txt.startswith("48面が 新しくなりました") and opened == 4, (g, txt, opened))
        await ctx.close()
        await br.close()
    ok("ページのエラー 0", not allerrs, allerrs[:3])
    ng = [r for r in results if not r[1]]
    print(f"\n結果 {len(results) - len(ng)}/{len(ng)}（OK/NG）")
    sys.exit(1 if ng else 0)


asyncio.run(main())
