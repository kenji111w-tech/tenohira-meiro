"""手のひら迷路 磨き（設定書 v1・顔だけ）の 前後の 写真（390x844）→ shots/polish/<name>_<ver>.png ＋ contact_sheet.png ＋ faces_after.png
使い方: python3 tools/polish/shots.py [before] [after]（before は git archive で /home/claude/polish_srv_tenohira-meiro/before）"""
import functools, http.server, socketserver, sys, threading, pathlib, base64
REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'tests'))
import kyuppo_kit_pw as KIT
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont
ROOT = '/home/claude/polish_srv_tenohira-meiro'
OUT = REPO / 'shots' / 'polish'; OUT.mkdir(parents=True, exist_ok=True)
VERS = sys.argv[1:] or ['before', 'after']
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def end_headers(self): self.send_header('Cache-Control', 'no-store'); super().end_headers()
srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), functools.partial(Q, directory=ROOT)); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
PORT = srv.server_address[1]
def snap(pg, name, ver): pg.screenshot(path=str(OUT / ('%s_%s.png' % (name, ver))))
FACES = '''()=>{ const cv=document.createElement('canvas'); cv.width=1000; cv.height=560; const c=cv.getContext('2d'); c.fillStyle='#F7F0DD'; c.fillRect(0,0,1000,560);
  const M=[['normal',0],['normal',1],['happy',0],['jump',0],['fall',0]], B=__meiro.BALLS, L=MeiroLook.L;
  c.font='bold 16px sans-serif'; c.textAlign='center'; c.fillStyle='#4A3424';
  M.forEach((m,j)=>c.fillText(m[0]+(m[1]?'(blink)':''), 220+j*170, 28));
  B.forEach((b,i)=>{ c.textAlign='right'; c.fillText(b.name, 110, 110+i*125); c.textAlign='center';
    M.forEach((m,j)=>MeiroLook.drawChara(c,220+j*170,105+i*125,44,L,{lx:0.15,ly:0.1,mood:m[0],blink:!!m[1],ball:b}));
    MeiroLook.drawChara(c,960,105+i*125,14,L,{mood:'normal',ball:b}); });
  return cv.toDataURL('image/png'); }'''
with sync_playwright() as p:
    b = p.chromium.launch()
    for ver in VERS:
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, locale='ja-JP', timezone_id='Asia/Tokyo')
        ctx.route(KIT.PATTERN, KIT._sync_handler)
        ctx.add_init_script("try{localStorage.setItem('meiro.tut',JSON.stringify({move:true,jump:true,hints:99}));localStorage.setItem('meiro.balls',JSON.stringify({seen:{iron:true,rubber:true,ice:true}}))}catch(e){}")
        pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('http://127.0.0.1:%d/%s/index.html' % (PORT, ver)); pg.wait_for_timeout(1500)
        snap(pg, '1_title', ver)
        pg.evaluate("__meiro.settings.ctl='drag'; [30,50,60].forEach(n=>__meiro.save.stages[n]={best:1,stars:1}); __meiro.choose(5)"); pg.wait_for_timeout(500)
        snap(pg, '2_ballpick', ver)
        pg.evaluate("__meiro.startStage(5,'wood'); const G=__meiro.G; G.phase='play'; G.paused=true; G.time=0.01"); pg.wait_for_timeout(1500)
        snap(pg, '3_play', ver)
        pg.evaluate("__meiro.startStage(61,'rubber'); const G=__meiro.G; G.phase='play'; G.paused=true; G.time=0.01"); pg.wait_for_timeout(1500)
        snap(pg, '4_play_rubber', ver)
        url = pg.evaluate(FACES); (OUT / ('faces_%s.png' % ver)).write_bytes(base64.b64decode(url.split(',')[1]))
        print(ver, 'errors', errs); ctx.close()
    b.close()
names = sorted({f.name.rsplit('_', 1)[0] for f in OUT.glob('*_*.png') if not f.name.startswith(('contact', 'faces'))})
TW = 195; TH = 422
font = ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc', 16)
COLS = 2; cellw = TW * 2 + 24; cellh = TH + 30
rows = (len(names) + COLS - 1) // COLS
sheet = Image.new('RGB', (COLS * cellw + 10, rows * cellh + 10), '#20202a'); d = ImageDraw.Draw(sheet)
for i, n in enumerate(names):
    x0 = 10 + (i % COLS) * cellw; y0 = 10 + (i // COLS) * cellh
    d.text((x0, y0), n + '（左：前／右：後）', fill='#fff', font=font)
    for j, v in enumerate(['before', 'after']):
        f = OUT / ('%s_%s.png' % (n, v))
        if f.exists(): sheet.paste(Image.open(f).convert('RGB').resize((TW, TH)), (x0 + j * (TW + 6), y0 + 24))
sheet.save(OUT / 'contact_sheet.png')
print('sheet', OUT / 'contact_sheet.png')
