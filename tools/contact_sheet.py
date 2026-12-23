"""作り直した面の 前／後を 1枚に ならべる（見直し用の絵）。
使い方:  python3 tools/contact_sheet.py <前の stages.js> <出力フォルダ> [版＝2]   例（ver 1.2 の 21面）：git show 718e807:js/stages.js > /tmp/old.js; python3 tools/contact_sheet.py /tmp/old.js shots/review2 3
      git show HEAD~1:js/stages.js > /tmp/old.js; python3 tools/contact_sheet.py /tmp/old.js shots/review"""
import asyncio, os, sys, io
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from common import serve
from playwright.async_api import async_playwright
from PIL import Image, ImageDraw

async def main():
    old_js, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    url = serve() + "/index.html"
    async with async_playwright() as p:
        br = await p.chromium.launch()
        ctx = await br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
        await ctx.add_init_script("try{localStorage.setItem('meiro.tut',JSON.stringify({move:true,jump:true,hints:99}));localStorage.setItem('meiro.balls',JSON.stringify({seen:{iron:true,rubber:true,ice:true}}))}catch(e){}")
        pg = await ctx.new_page(); await pg.goto(url)
        await pg.evaluate("__meiro.settings.ctl='drag'; [30,50,60].forEach(n=>__meiro.save.stages[n]={best:1,stars:1})")
        rv = sys.argv[3] if len(sys.argv) > 3 else "2"   # どの版で 作り直した面か（2＝ver 1.1・3＝ver 1.2）
        nos = await pg.evaluate("MEIRO_STAGES_REV.redone[%s]" % rv)
        new = await pg.evaluate("MEIRO_STAGES")
        old = await pg.evaluate("(src)=>{const w={};new Function('window',src)(w);return w.MEIRO_STAGES}", open(old_js, encoding="utf-8").read())
        async def shot(st, i):
            await pg.evaluate("([i,s])=>{MEIRO_STAGES[i]=s; __meiro.startStage(i,'wood'); const G=__meiro.G; G.phase='play'; G.paused=true; G.time=0.01}", [i, st])
            await pg.wait_for_timeout(1400)   # 面の名前の 札が 消えるまで
            png = await pg.locator("#stageWrap").screenshot()
            return Image.open(io.BytesIO(png)).convert("RGB")
        pairs = []
        for no in nos:
            a = await shot(dict(old[no - 1], dark=False), no - 1); b = await shot(dict(new[no - 1], dark=False), no - 1)
            pairs.append((no, new[no - 1]["name"], a, b))
        await br.close()
    W, H = pairs[0][2].size; sc = 0.6; w, h = int(W * sc), int(H * sc)
    per = 4
    for k in range(0, len(pairs), per):
        grp = pairs[k:k + per]
        sheet = Image.new("RGB", (len(grp) * (2 * w + 26) + 10, h + 40), "#f4ead6"); d = ImageDraw.Draw(sheet)
        for j, (no, name, a, b) in enumerate(grp):
            x = 10 + j * (2 * w + 26)
            d.text((x, 6), f"{no}  before", fill="#553"); d.text((x + w + 6, 6), f"{no}  after", fill="#a22")
            sheet.paste(a.resize((w, h)), (x, 30)); sheet.paste(b.resize((w, h)), (x + w + 6, 30))
        fn = os.path.join(out, f"redesign-{grp[0][0]}-{grp[-1][0]}.png"); sheet.save(fn); print(fn)

asyncio.run(main())
