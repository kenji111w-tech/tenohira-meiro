"""面の見直し用の道具：tests/test_stages.py の 道すじ探し・自動操作（本物の物理）を そのまま使って、
面（今の面 または 作りかけの面）を 玉ごとに ためす。
使い方:
  python3 tools/stagebot.py audit            → 全部の面を ためして /tmp/meiro-audit.json に書く
  python3 tools/stagebot.py try cand.json    → cand.json（[{no, map, ...}, ...]）を その番号の面と 入れかえて ためす（stages.js は 変えない）
  python3 tools/stagebot.py nos 64 66        → 今の stages.js の その面だけ
"""
import asyncio, os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tests"))
src = open(os.path.join(ROOT, "tests", "test_stages.py"), encoding="utf-8").read()
ns = {"__name__": "stagebot_ns"}
exec(compile(src.split("\nasync def main")[0], "test_stages_head", "exec"), ns)   # plan・waypoints・BOT_JS・run_stage・URL
plan, waypoints, BOT_JS, URL, NO_TUT, ball_try = ns["plan"], ns["waypoints"], ns["BOT_JS"], ns["URL"], ns["NO_TUT"], ns["ball_try"]
from playwright.async_api import async_playwright


def geom(m):
    """地図の形の ものさし"""
    R, C = len(m), len(m[0]); s = "".join(m)
    S = next((c, r) for r in range(R) for c in range(C) if m[r][c] == 'S')
    G = next((c, r) for r in range(R) for c in range(C) if m[r][c] == 'G')
    inner = sum(1 for r in range(R) for c in range(1, C - 1) if m[r][c] == '#')
    gim = sorted({ {'M':'磁石','N':'磁石','F':'羽根','+':'羽根','P':'ピストン','~':'すべる','1':'バンパー','2':'バンパー','3':'バンパー','4':'バンパー',
                    'W':'ワープ','X':'ワープ','Y':'ワープ','Z':'ワープ','T':'開閉','t':'開閉','J':'バネ','L':'動く床','C':'くずれる','R':'重力','B':'風',
                    '>':'矢印','<':'矢印','^':'矢印','v':'矢印','K':'扉'}.get(ch) for ch in s } - {None})
    return {"S": S, "G": G, "rows": R, "holes": s.count('O'), "inner": inner, "gim": gim, "samecol": S[0] == G[0]}


async def run(pg, i, st, ball, nojump=False, direct=False):
    no = st["no"]; hard = no > 30
    m = st["map"]
    pm = [r.replace('a', '.').replace('b', '.').replace('c', '.') for r in m] if direct else m
    for cell in (st.get("avoid") or {}).get(ball, []):   # 道すじ探しだけ：この玉は このマスを 通らない（「この玉は こっちの道」を ためす）
        c, r = cell; pm = [row if j != r else row[:c] + '#' + row[c + 1:] for j, row in enumerate(pm)]
    pl = plan(pm, ball, strict_arrow=hard and ball == "wood", ice_world=no > 50, nojump=nojump)
    if not pl: return None
    wps = waypoints(pm, pl)
    r = await pg.evaluate(BOT_JS, [i, wps, 120, ball, hard and not st.get("nolook")])
    if st.get("nolook"): print("   nolook", ball, r)
    r["good"] = r["clear"] and r["falls"] == 0 and (direct or r["taken"] == r["holes"]) and r["ball"] == ball
    r["turns"] = sum(1 for w in wps if w["k"] in ("step", "arrow")) 
    r["nw"] = len(wps)
    r["len"] = len(pl["path"])
    return r


async def test_stage(pg, i, st, balls=None, quick=False):
    no = st["no"]
    balls = balls or (["wood"] if no <= 30 else ball_try(no))
    out = {"no": no, "name": st["name"], "target": st["target"], "geom": geom(st["map"]), "balls": {}}
    for b in balls:
        r = await run(pg, i, st, b)
        rn = await run(pg, i, st, b, nojump=True)
        rd = None if quick else await run(pg, i, st, b, direct=True)
        f = lambda x: (x["time"] if x and x["good"] else None)
        out["balls"][b] = {"j": f(r), "nj": f(rn), "d": f(rd), "turns": (rd or {}).get("turns"), "jumps": (r or {}).get("jumps") if r and r["good"] else None,
                           "dj": (rd or {}).get("jumps") if rd and rd["good"] else None,
                           "why": None if (r and r["good"]) else ((("落ちた" if r["falls"] else "進めない") + str(r["pos"]) + f" wi{r['wi']}/{r['nw']} 穴{r['taken']}/{r['holes']}") if r else "道なし")}
    return out


def line(o):
    def one(b, v):
        t = v["j"] if v["j"] is not None else v["nj"]
        return f"{b[:2]}:" + (f"{t}" + ("" if v["j"] is not None else "(nj)") + (f"/nj{v['nj']}" if v["j"] is not None and v["nj"] is not None else "/nj×" if v["j"] is not None else "") + (f"/d{v['d']}" if v["d"] else "") if t is not None else f"×[{v['why']}]")
    return f"{o['no']:3d} {o['name']} 目標{o['target']}  " + "  ".join(one(b, v) for b, v in o["balls"].items())


async def main():
    mode = sys.argv[1]
    async with async_playwright() as p:
        br = await p.chromium.launch()
        ctx = await br.new_context(viewport={"width": 390, "height": 844})
        await ctx.add_init_script(NO_TUT)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(URL)
        await pg.evaluate("localStorage.clear()")
        await pg.evaluate("__meiro.settings.ctl='drag'")
        await pg.evaluate("[30,50,60].forEach(n=>__meiro.save.stages[n]={best:1,stars:1})")
        stages = await pg.evaluate("MEIRO_STAGES")
        res = []
        if mode == "audit":
            for i, st in enumerate(stages):
                o = await test_stage(pg, i, st); res.append(o); print(line(o), flush=True)
            json.dump(res, open("/tmp/meiro-audit.json", "w"), ensure_ascii=False)
        elif mode == "nos":
            for n in sys.argv[2:]:
                i = int(n) - 1; o = await test_stage(pg, i, stages[i]); print(line(o), flush=True)
        elif mode == "try":
            cands = json.load(open(sys.argv[2]))
            only = set(map(int, sys.argv[3:]))
            for c in cands:
                if only and c["no"] not in only: continue
                i = c["no"] - 1
                st = dict(stages[i]); st.update(c)
                st = {k: v for k, v in st.items() if v is not None}
                await pg.evaluate("([i,s])=>{MEIRO_STAGES[i]=s}", [i, {k: v for k, v in st.items() if k not in ('avoid', 'balls', 'nolook')}])
                o = await test_stage(pg, i, st, balls=c.get("balls"), quick=False); res.append(o); print(line(o), flush=True)
            json.dump(res, open("/tmp/meiro-try.json", "w"), ensure_ascii=False)
        if errs: print("ページのエラー", errs[:3])
        await br.close()

if __name__ == "__main__":
    asyncio.run(main())
