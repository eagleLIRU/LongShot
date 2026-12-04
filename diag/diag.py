"""Diagnostics on a real Windows desktop: (1) automatic scrolling capture of a real Edge window,
exactly as the floating button starts it; (2) the floating LongShot app before/after captures."""
import ctypes, os, subprocess, sys, threading, time, json, pathlib, urllib.request
from ctypes import wintypes
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
OUT = pathlib.Path(sys.argv[1]).resolve(); OUT.mkdir(parents=True, exist_ok=True)
u = ctypes.windll.user32
try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception: pass
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
log = open(OUT / 'log.txt', 'a', encoding='utf-8')
def L(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); log.write(s + '\n'); log.flush()

def shot(name):
    from PIL import ImageGrab
    ImageGrab.grab(all_screens=True).save(OUT / f'{name}.png')

def edge(url, profile):
    p = subprocess.Popen([EDGE, '--no-first-run', '--no-default-browser-check', '--disable-features=msEdgeSidebarV2', f'--user-data-dir={profile}', '--window-position=0,0', '--window-size=1000,760', '--new-window', url])
    time.sleep(8); return p

LIMIT = 150
def scroll_case(name):
    import app, capture
    L(f'=== scroll case {name}  screen', u.GetSystemMetrics(0), u.GetSystemMetrics(1))
    p = edge((OUT.parent / 'pages' / f'{name}.html').as_uri(), OUT.parent / f'prof-{name}')
    shot(f'{name}-before')
    real = capture.wheel_scroll
    def logged(amount, pg): L(f'  t={time.monotonic()-t0:.2f} wheel {amount}'); real(amount, pg)
    capture.wheel_scroll = logged
    finish, pause = threading.Event(), threading.Event()
    msgs = []
    def watchdog():
        if not finish.wait(90): pass
    region = [60, 220, 900, 700]
    t0 = time.monotonic()
    app.stop.clear(); app.job.clear(); app.job.update(state='running')
    data = {'mode': 'scroll', 'region': region, 'steps': 1, 'limit': 150, 'delay': 0, 'all_screens': True, 'manual': False, '_finish': finish, '_pause': pause}
    t = threading.Thread(target=app.run, args=(data,)); t.start()
    last = None
    while t.is_alive():
        m = (app.job.get('message'), pause.is_set())
        if m != last: L(f'  t={time.monotonic()-t0:.2f} status {m}'); last = m
        if time.monotonic() - t0 > LIMIT and not finish.is_set(): L('  WATCHDOG: still running after 120s, pressing finish'); finish.set()
        time.sleep(.05)
    L('  result', json.dumps({k: v for k, v in app.job.items() if k != 'preview'}))
    shot(f'{name}-after')
    capture.wheel_scroll = real
    if app.job.get('file'):
        import shutil; shutil.copy(app.OUT / app.job['file'], OUT / f'{name}-result.png')
    p.terminate(); time.sleep(2)

def windows_of(pid):
    found = []
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _):
        pp = wintypes.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(pp))
        if pp.value == pid:
            r = wintypes.RECT(); u.GetWindowRect(h, ctypes.byref(r)); buf = ctypes.create_unicode_buffer(256); cls = ctypes.create_unicode_buffer(256)
            u.GetWindowTextW(h, buf, 256); u.GetClassNameW(h, cls, 256)
            found.append(dict(hwnd=h, cls=cls.value, title=buf.value, visible=bool(u.IsWindowVisible(h)), rect=(r.left, r.top, r.right, r.bottom), exstyle=hex(u.GetWindowLongW(h, -20))))
        return True
    u.EnumWindows(cb, 0); return found

def key(vk, up=False): u.keybd_event(vk, 0, 2 if up else 0, 0)
def hotkey(n):
    key(0x11); key(0x30 + n); time.sleep(.05); key(0x30 + n, True); key(0x11, True)
def drag(a, b):
    u.SetCursorPos(*a); time.sleep(.2); u.mouse_event(2, 0, 0, 0, 0); time.sleep(.2)
    for i in range(1, 11): u.SetCursorPos(a[0] + (b[0]-a[0])*i//10, a[1] + (b[1]-a[1])*i//10); time.sleep(.05)
    time.sleep(.2); u.mouse_event(4, 0, 0, 0, 0)
def click(x, y):
    u.SetCursorPos(x, y); time.sleep(.15); u.mouse_event(2, 0, 0, 0, 0); time.sleep(.08); u.mouse_event(4, 0, 0, 0, 0)
def menu(pid, key_name):
    """Use the floating button like a person: hover it, wait for the menu, click a row."""
    import native
    wins = [w for w in windows_of(pid) if w['cls'] == 'TkTopLevel' and w['visible']]
    bub = [w for w in wins if w['rect'][2]-w['rect'][0] < 80]
    if not bub: L('   MENU: bubble not visible!'); return False
    r = bub[0]['rect']; u.SetCursorPos(r[0]+5, r[1]+5); time.sleep(.1); u.SetCursorPos((r[0]+r[2])//2, (r[1]+r[3])//2); time.sleep(1.2)
    pan = [w for w in windows_of(pid) if w['cls'] == 'TkTopLevel' and w['visible'] and w['rect'][2]-w['rect'][0] >= 80]
    if not pan: L('   MENU: panel did not open'); return False
    pr = pan[0]['rect']; W, H, rows, close, hm = native.panel_layout(0.8)
    ox = (pr[2]-pr[0]) - W if pr[0] > r[0] else 0
    y0, y1 = [(a, b) for k, a, b in rows if k == key_name][0]
    u.SetCursorPos(pr[0]+ox+W//2, pr[1]+(y0+y1)//2); time.sleep(.3); click(pr[0]+ox+W//2, pr[1]+(y0+y1)//2); return True
def status():
    try: return json.loads(urllib.request.urlopen('http://127.0.0.1:2121/status', timeout=3).read())
    except Exception as e: return {'err': str(e)}

def app_case():
    L('=== floating app case')
    env = dict(os.environ, PYTHONUNBUFFERED='1')
    err = open(OUT / 'app-stderr.txt', 'w')
    proc = subprocess.Popen([sys.executable, str(pathlib.Path(__file__).resolve().parents[1] / 'app.py'), '--no-open'], stdout=err, stderr=err, env=env)
    for _ in range(40):
        time.sleep(1)
        if 'err' not in status(): break
    time.sleep(3)
    def report(tag):
        L(f'  [{tag}] alive={proc.poll() is None} status={status()}')
        for w in windows_of(proc.pid): L('     ', w)
        shot(f'app-{tag}')
    report('start')
    menu(proc.pid, 'screen')  # full screenshot
    time.sleep(6); report('after-screen')
    hotkey(3); time.sleep(6); report('after-ctrl3-hotkey')
    key(0x1b); key(0x1b, True); time.sleep(1); report('after-esc-preview')
    menu(proc.pid, 'region'); time.sleep(1.5); drag((100, 150), (500, 450)); time.sleep(6); report('after-ctrl2-region')
    # Scrolling capture over Edge, automatic
    pe = edge((OUT.parent / 'pages' / 'plain.html').as_uri(), OUT.parent / 'prof-app')
    u.SetCursorPos(500, 400); time.sleep(.3)
    menu(proc.pid, 'scroll'); time.sleep(2); report('scroll-question')
    key(0x0d); key(0x0d, True)  # Yes, capture this full page
    for i in range(90):
        time.sleep(2); s = status(); L('   scroll status', s.get('state'), s.get('message'))
        if s.get('state') != 'running': break
    time.sleep(2); report('after-fullpage-scroll')
    import shutil
    menu(proc.pid, 'web'); time.sleep(2); report('web-box')
    for ch in 'EXAMPLE.COM'.replace('.', '\xbe'): key(ord(ch)); key(ord(ch), True); time.sleep(.03)
    key(0x0d); key(0x0d, True)
    for i in range(60):
        time.sleep(2); s = status(); L('   web status', s.get('state'), s.get('message'))
        if s.get('state') != 'running': break
    time.sleep(2); report('after-web')
    shot('app-final')
    pe.terminate(); proc.terminate(); time.sleep(1)

if __name__ == '__main__':
    which = sys.argv[2] if len(sys.argv) > 2 else 'all'
    if which in ('all', 'scroll'):
        for n in (sys.argv[3].split(',') if len(sys.argv) > 3 else ('plain', 'sticky', 'anim', 'real')):
            try: scroll_case(n)
            except Exception as e: L('  ERROR', repr(e))
    if which in ('all', 'app'): app_case()
