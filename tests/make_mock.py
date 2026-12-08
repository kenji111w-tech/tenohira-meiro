"""見本の絵（3案）をつくる。 python3 tests/make_mock.py [出力先]
- mock-案N-play.png ：390×844 の遊ぶ画面（2面・とちゅう）
- mock-案N-chara.png：キャラの大きい絵（ふつう・ジャンプ・ゴール・落ちる）
- mock-比べ.png     ：3案を並べた比べの絵
"""
import asyncio, os, sys, html
from playwright.async_api import async_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "file://" + os.path.join(ROOT, "index.html")
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/meiro-mock"
os.makedirs(OUT, exist_ok=True)

CHARA_JS = """(()=>{const M=window.MeiroLook,L=M.L;const c=document.createElement('canvas');c.width=1200;c.height=560;
c.id='mockChara';c.style.cssText='position:fixed;left:0;top:0;width:600px;height:280px;z-index:99;background:'+L.paper;
const x=c.getContext('2d');x.scale(2,2);x.fillStyle=L.paper;x.fillRect(0,0,600,280);
x.fillStyle=L.ink;x.globalAlpha=.08;for(let i=0;i<=600;i+=20){x.fillRect(i,0,1,280)}for(let j=0;j<=280;j+=20){x.fillRect(0,j,600,1)}x.globalAlpha=1;
const moods=[['normal','ふつう',0.2,0.1],['jump','ジャンプ',0,-0.6],['happy','ゴール',0,0],['fall','落ちた',0,0]];
moods.forEach((m,i)=>{const cx=80+i*147,cy=128;x.fillStyle='rgba(40,20,5,.18)';x.beginPath();x.ellipse(cx+8,cy+58,54,16,0,0,7);x.fill();
M.drawChara(x,cx,cy-(m[0]==='jump'?10:0),56,L,{lx:m[2],ly:m[3],mood:m[0]});x.fillStyle=L.ink;x.font='bold 16px sans-serif';x.textAlign='center';x.fillText(m[1],cx,250);});
x.textAlign='left';x.font='bold 18px sans-serif';x.fillText(L.name,12,26);
document.body.appendChild(c);})()"""


async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch()
        pg = await br.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        names = {}
        for look in (1, 2, 3):
            await pg.goto(URL + f"?look={look}")
            await pg.evaluate("localStorage.setItem('meiro.save',JSON.stringify({stages:{1:{best:1350,stars:7}}}));localStorage.setItem('meiro.tut',JSON.stringify({move:true,jump:true,hints:99}))")  # 操作の説明は出さない
            await pg.goto(URL + f"?look={look}")
            names[look] = await pg.evaluate("[MeiroLook.L.name, MeiroLook.L.note]")
            await pg.click("#btnStart")
            await pg.click("[data-stage='2']")
            await pg.wait_for_timeout(1400)  # 面の名前の表示が消えるまで
            await pg.evaluate("""(()=>{const G=__meiro.G;G.paused=true;G.x=3.1;G.y=6.5;G.vx=-1.2;G.vy=0;G.time=9.4;G.pts=60;
              G.holes.forEach(h=>{h.taken=h.pts<100});G.lookX=-1;G.lookY=0;
              document.getElementById('hudTime').textContent='9.4';document.getElementById('hudScore').textContent='60'})()""")
            await pg.wait_for_timeout(200)
            await pg.screenshot(path=f"{OUT}/mock-案{look}-play.png")
            await pg.evaluate(CHARA_JS)
            await pg.locator("#mockChara").screenshot(path=f"{OUT}/mock-案{look}-chara.png")
        # 比べの絵
        cols = "".join(
            f"""<div class=col><h2>案{n}　「{html.escape(names[n][0])}」</h2><p>{html.escape(names[n][1])}</p>
            <img class=play src="file://{OUT}/mock-案{n}-play.png"><img class=ch src="file://{OUT}/mock-案{n}-chara.png"></div>"""
            for n in (1, 2, 3))
        page = f"""<!DOCTYPE html><html><head><meta charset=utf-8><style>
        body{{margin:0;padding:24px;background:#efe6d4;font-family:'Noto Sans CJK JP',sans-serif;color:#4a3424;width:1300px}}
        h1{{margin:0 0 16px;font-size:28px}} .row{{display:flex;gap:28px}} .col{{width:410px}}
        h2{{margin:0;font-size:22px}} p{{margin:4px 0 10px;font-size:15px}}
        img.play{{width:390px;height:844px;border-radius:24px;box-shadow:0 6px 18px rgba(0,0,0,.25);display:block}}
        img.ch{{width:390px;margin-top:14px;border-radius:12px;box-shadow:0 3px 10px rgba(0,0,0,.2);display:block}}
        </style></head><body><h1>手のひら迷路　見本 3案（遊ぶ画面 390×844・キャラ）</h1><div class=row>{cols}</div></body></html>"""
        open("/tmp/meiro-compare.html", "w").write(page)
        pg2 = await br.new_page(viewport={"width": 1350, "height": 1300}, device_scale_factor=1)
        await pg2.goto("file:///tmp/meiro-compare.html")
        await pg2.wait_for_timeout(300)
        await pg2.screenshot(path=f"{OUT}/mock-比べ.png", full_page=True)
        await br.close()
        print("errors", errs, "->", OUT)


asyncio.run(main())
