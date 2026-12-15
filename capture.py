from PIL import Image
import numpy as np
import time, os, shutil

SEAM_TOLERANCE=3.0  # mean colour difference (0-255) allowed across the overlap

def join_frames(a,b,min_overlap=48):
    """Return how many new rows `b` adds below `a` (0 = page did not move).
    Rows that stay put in both frames (sticky headers, toolbars) and small moving bits
    (spinners, carets) are ignored, so real websites and apps can still be matched."""
    aa=np.asarray(a.convert('RGB')); bb=np.asarray(b.convert('RGB'))
    if aa.shape!=bb.shape: raise ValueError('Capture dimensions changed')
    if np.array_equal(aa,bb): return 0
    h,w,_=aa.shape
    x=slice(0,w,max(1,w//240))
    A=aa[:,x].astype(np.int16); B=bb[:,x].astype(np.int16)
    # A row "matches" when at most 8% of its sampled pixels differ, so a spinner, caret or
    # small animated badge in that row does not break the match.
    def row_ok(P,Q): return (np.abs(P-Q).max(axis=2)>24).mean(axis=1)<=.08
    textured=B.max(axis=(1,2))-B.min(axis=(1,2))>24
    if not textured.any(): raise ValueError('Nothing to match in this area. Select content with text or images.')
    static=row_ok(A,B)
    if static[textured].mean()>=.95: return 0  # nothing scrolled; only small bits changed
    moving=textured&~static  # rows that stay put (sticky headers, toolbars) cannot show the scroll
    if moving.any():
        # Only the columns that actually scroll decide the overlap. A modal or side panel covers part of
        # the width, so static background columns would otherwise outvote the content and reject the match.
        changed=(np.abs(A[moving]-B[moving]).max(axis=2)>24).mean(axis=0)>.5
        if changed.sum()>=8:
            A=A[:,changed]; B=B[:,changed]
    # Coarse row fingerprints (8 column bands) rank the shifts quickly; then verify on pixels.
    k=A.shape[1]; bands=[slice(i*k//8,max(i*k//8+1,(i+1)*k//8)) for i in range(8)]
    fa=np.stack([A[:,c].mean(axis=(1,2)) for c in bands],1); fb=np.stack([B[:,c].mean(axis=(1,2)) for c in bands],1)
    scores=[]
    for s in range(1,h-min_overlap+1):
        m=moving[:h-s]; n=int(m.sum())
        if n<12: continue
        ok=((np.abs(fa[s:]-fb[:h-s])<3).sum(axis=1)>=6)[m].sum()/n
        if ok>=.6: scores.append((-ok,s))
    for _,s in sorted(scores)[:8]:
        if row_ok(A[s:],B[:h-s])[moving[:h-s]].mean()<.8: continue
        # Stitching must be seamless: the overlapping moving rows have to be nearly identical, not just
        # "mostly similar". Near-misses were pasted as visible seams.
        same=np.abs(A[s:][moving[:h-s]]-B[:h-s][moving[:h-s]]).mean()
        if same<=SEAM_TOLERANCE: return s
    raise ValueError('Could not find a reliable overlap. Use a smaller scroll step and avoid moving content.')

def assemble(parts):
    """Stack image parts top to bottom into one RGB image (one allocation, one paste per part)."""
    out=Image.new('RGB',(parts[0].width,sum(p.height for p in parts)))
    y=0
    for p in parts: out.paste(p,(0,y)); y+=p.height
    return out

def launch_browser(p,**options):
    candidates = [shutil.which('chromium'), shutil.which('chrome'), shutil.which('msedge')]
    for base in (os.environ.get('PROGRAMFILES'), os.environ.get('PROGRAMFILES(X86)'), os.environ.get('LOCALAPPDATA')):
        if base:
            candidates.extend(os.path.join(base, rel) for rel in ('Google/Chrome/Application/chrome.exe','Microsoft/Edge/Application/msedge.exe'))
    errors=[]
    for exe in dict.fromkeys([x for x in candidates if x and os.path.isfile(x)] + [None]):
        try: return p.chromium.launch(**options,**({'executable_path':exe} if exe else {}))
        except Exception as e: errors.append(str(e))
    raise RuntimeError('No compatible browser could launch: ' + errors[-1])

def check_browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser=launch_browser(p)
        browser.close()

# Waits until scroll reveals, fades, transitions and images have finished, up to maxMs.
# Infinite animations (spinners) are ignored so they cannot hold the wait open.
SETTLE_JS='''async (maxMs) => {
  const t0 = performance.now(), sleep = ms => new Promise(r => setTimeout(r, ms));
  if (document.fonts) { try { await Promise.race([document.fonts.ready, sleep(1500)]); } catch (e) {} }
  let quietSince = null;
  while (performance.now() - t0 < maxMs) {
    const running = document.getAnimations().some(a => a.playState === 'running' && a.effect && a.effect.getComputedTiming().endTime !== Infinity);
    const loading = [...document.images].some(i => !i.complete && i.currentSrc);
    if (!running && !loading) { if (quietSince === null) quietSince = performance.now(); if (performance.now() - quietSince >= 250) return true; }
    else quietSince = null;
    await sleep(50);
  }
  return false;
}'''
PAGE_H='() => [scrollY+innerHeight, Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0)]'
STEP_JS='(y) => window.scrollTo({top: y, behavior: "instant"})'

def settle(page,max_ms=1500):
    try: return page.evaluate(SETTLE_JS,max_ms)
    except Exception: return False

def browser_capture(url,path,progress,stop,width=1440,height=900):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser=launch_browser(p)
        try:
            page=browser.new_page(viewport={'width':width,'height':height},device_scale_factor=1)
            progress('Opening page',15); page.goto(url,wait_until='domcontentloaded',timeout=45000)
            page.evaluate('document.fonts.ready'); page.wait_for_timeout(700)
            progress('Loading content while scrolling',35)
            # Scroll step by step, let each step settle, and only stop at the real bottom: a page that
            # keeps growing (infinite feeds, late sections) is followed until its height stops changing.
            for i in range(5000):
                if stop.is_set(): raise RuntimeError('Cancelled')
                page.evaluate('(d) => window.scrollTo({top: scrollY + d, behavior: "instant"})', max(300,int(height*.8)))
                settle(page,1200)
                at,total=page.evaluate(PAGE_H)
                if at>=total-2:
                    page.wait_for_timeout(400); settle(page,1500)
                    at2,total2=page.evaluate(PAGE_H)
                    if at2>=total2-2 and total2==total: break
            page.evaluate(STEP_JS,0); settle(page,2000); page.wait_for_timeout(200)
            if stop.is_set(): raise RuntimeError('Cancelled')
            progress('Capturing original pixels',80); page.screenshot(path=str(path),full_page=True,animations='disabled',timeout=60000)
        finally: browser.close()

# Toolbar and resizable capture box shown inside the website browser LongShot opens.
WEB_UI=r"""(() => {
if (window.top !== window || window.__longshot) return;
const host = document.createElement('longshot-ui');
host.style.cssText = 'all:initial;position:absolute;left:0;top:0;width:0;height:0;z-index:2147483647';
const root = host.attachShadow({mode: 'open'});
root.innerHTML = `<style>
.bar{position:fixed;top:14px;left:50%;transform:translateX(-50%);display:flex;align-items:center;gap:8px;padding:8px 8px 8px 12px;background:#fff;border-radius:16px;box-shadow:0 12px 32px rgba(29,27,30,.24),0 0 0 1px rgba(215,25,32,.14);font:14px/1.25 "Segoe UI",system-ui,sans-serif;color:#1d1b1e;white-space:nowrap;cursor:grab;user-select:none}
.mark{width:26px;height:26px;flex:none}
.msg{margin:0 8px 0 4px;color:#6b6970}.msg b{color:#1d1b1e}
button{font:600 13px "Segoe UI",system-ui,sans-serif;border:0;border-radius:10px;padding:9px 14px;cursor:pointer;background:#f3eced;color:#1d1b1e}
button:hover{background:#fdecec}button.primary{background:linear-gradient(#e83a3a,#c3141c);color:#fff}button.primary:hover{background:#b8121a}
button:focus-visible{outline:2px solid #1d1b1e;outline-offset:2px}
.box{position:absolute;border:2px solid #D71920;box-shadow:0 0 0 200000px rgba(29,27,30,.38);cursor:move;box-sizing:border-box;touch-action:none}
.h{position:absolute;width:16px;height:16px;background:#fff;border:3px solid #D71920;border-radius:50%;box-sizing:border-box}
.size{position:absolute;left:6px;top:6px;background:#D71920;color:#fff;font:600 12px "Segoe UI",system-ui,sans-serif;padding:4px 8px;border-radius:7px;white-space:nowrap;pointer-events:none}
[hidden]{display:none!important}
</style>
<div class="box" hidden><div class="size"></div>
<div class="h" data-d="nw" style="left:-9px;top:-9px;cursor:nwse-resize"></div><div class="h" data-d="n" style="left:calc(50% - 8px);top:-9px;cursor:ns-resize"></div><div class="h" data-d="ne" style="right:-9px;top:-9px;cursor:nesw-resize"></div>
<div class="h" data-d="w" style="left:-9px;top:calc(50% - 8px);cursor:ew-resize"></div><div class="h" data-d="e" style="right:-9px;top:calc(50% - 8px);cursor:ew-resize"></div>
<div class="h" data-d="sw" style="left:-9px;bottom:-9px;cursor:nesw-resize"></div><div class="h" data-d="s" style="left:calc(50% - 8px);bottom:-9px;cursor:ns-resize"></div><div class="h" data-d="se" style="right:-9px;bottom:-9px;cursor:nwse-resize"></div></div>
<div class="bar" role="toolbar" aria-label="LongShot"><svg class="mark" viewBox="0 0 64 64" aria-hidden="true"><defs><linearGradient id="lsg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e83a3a"/><stop offset="1" stop-color="#ba121a"/></linearGradient></defs><circle cx="32" cy="32" r="31" fill="#f6dee0"/><circle cx="32" cy="32" r="28" fill="url(#lsg)"/><path d="M21 28v-7h7M43 28v-7h-7M21 36v7h7M43 36v7h-7" fill="none" stroke="#fff" stroke-width="4.2" stroke-linecap="round" stroke-linejoin="round"/></svg><span class="msg"></span>
<button data-ls="full" class="primary">Full page</button><button data-ls="visible">Visible area</button><button data-ls="select">Select area</button>
<button data-ls="area" class="primary" hidden>Capture area</button><button data-ls="back" hidden>Back</button><button data-ls="cancel">Cancel</button></div>`;
const $ = s => root.querySelector(s), box = $('.box'), bar = $('.bar'), msg = $('.msg'), size = $('.size');
const docW = () => Math.max(document.documentElement.scrollWidth, document.body ? document.body.scrollWidth : 0);
const docH = () => Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0);
let rect = null, drag = null, pointer = {x: 0, y: 0}, busy = false;
function state(s) {
  const sel = s === 'select';
  msg.innerHTML = s === 'busy' ? '<b>Capturing…</b>' : sel ? '<b>Drag the box edges.</b> Hold near the top or bottom, or scroll, to extend it.' : '<b>Scroll</b> to the part you want, then choose';
  for (const b of root.querySelectorAll('button')) b.hidden = s === 'busy' || (['area', 'back'].includes(b.dataset.ls) ? !sel : sel && b.dataset.ls !== 'cancel');
  box.hidden = !sel;
}
function draw() {
  Object.assign(box.style, {left: rect.x + 'px', top: rect.y + 'px', width: rect.w + 'px', height: rect.h + 'px'});
  size.textContent = Math.round(rect.w) + ' × ' + Math.round(rect.h);
}
function update() {
  const px = pointer.x + scrollX, py = pointer.y + scrollY, dx = px - drag.x, dy = py - drag.y, d = drag.d, W = docW(), H = docH();
  let {x, y, w, h} = drag.r;
  if (d === 'move') { x = Math.min(Math.max(0, x + dx), Math.max(0, W - w)); y = Math.min(Math.max(0, y + dy), Math.max(0, H - h)); }
  else {
    if (d.includes('w')) { const nx = Math.min(Math.max(0, x + dx), x + w - 20); w += x - nx; x = nx; }
    if (d.includes('e')) w = Math.min(Math.max(20, w + dx), W - x);
    if (d.includes('n')) { const ny = Math.min(Math.max(0, y + dy), y + h - 20); h += y - ny; y = ny; }
    if (d.includes('s')) h = Math.min(Math.max(20, h + dy), H - y);
  }
  rect = {x, y, w, h}; draw();
}
function edgeScroll() {
  if (!drag) return;
  const m = 56, vh = innerHeight, v = pointer.y > vh - m ? Math.min(40, pointer.y - (vh - m)) : pointer.y < m ? -Math.min(40, m - pointer.y) : 0;
  if (v) { scrollBy(0, v); update(); }
  requestAnimationFrame(edgeScroll);
}
box.addEventListener('pointerdown', e => {
  drag = {d: e.target.dataset.d || 'move', x: e.clientX + scrollX, y: e.clientY + scrollY, r: {...rect}}; pointer = {x: e.clientX, y: e.clientY};
  box.setPointerCapture(e.pointerId); e.preventDefault(); requestAnimationFrame(edgeScroll);
});
box.addEventListener('pointermove', e => { if (drag) { pointer = {x: e.clientX, y: e.clientY}; update(); } });
box.addEventListener('pointerup', () => { drag = null; });
addEventListener('scroll', () => { if (drag) update(); }, {passive: true});
let moving = null;
bar.addEventListener('pointerdown', e => { if (e.target.closest('button')) return; const r = bar.getBoundingClientRect(); moving = {dx: e.clientX - r.left, dy: e.clientY - r.top}; bar.setPointerCapture(e.pointerId); });
bar.addEventListener('pointermove', e => { if (moving) Object.assign(bar.style, {left: (e.clientX - moving.dx) + 'px', top: (e.clientY - moving.dy) + 'px', transform: 'none'}); });
bar.addEventListener('pointerup', () => { moving = null; });
function choose(data) { if (busy) return; busy = true; state('busy'); window.__longshotChoose(data); }
bar.addEventListener('click', e => {
  const a = e.target.closest('button') && e.target.closest('button').dataset.ls;
  if (a === 'select') { const vw = document.documentElement.clientWidth, vh = innerHeight; rect = {x: scrollX + vw * .1, y: scrollY + vh * .15, w: vw * .8, h: vh * .7}; draw(); state('select'); }
  else if (a === 'back') state('main');
  else if (a === 'area') choose({mode: 'area', x: rect.x, y: rect.y, width: rect.w, height: rect.h});
  else if (a) choose({mode: a});
});
addEventListener('keydown', e => { if (!box.hidden && e.key === 'Escape') state('main'); else if (!box.hidden && e.key === 'Enter') choose({mode: 'area', x: rect.x, y: rect.y, width: rect.w, height: rect.h}); }, true);
window.__longshot = {hide: on => { host.style.display = on ? 'none' : ''; }};
state('main');
const attach = () => { if (!host.isConnected && document.body) document.documentElement.appendChild(host); };
document.addEventListener('DOMContentLoaded', attach); attach(); setInterval(attach, 1000);
})();"""

def _load_range(page,stop,start,end):
    """Scroll through [start,end) so lazy-loaded images and sections render before the capture."""
    y=start
    for _ in range(5000):
        if stop.is_set(): raise RuntimeError('Cancelled')
        page.evaluate(STEP_JS,y); settle(page,1200)
        view=page.evaluate('innerHeight')
        if y+view>=min(end,page.evaluate('document.documentElement.scrollHeight')): break
        y+=max(300,int(view*.8))

def web_session(url,path,progress,stop,headless=False,on_page=None):
    """Open the website in a real browser window. The person scrolls, then picks Full page,
    Visible area or Select area (a resizable box) in LongShot's toolbar; that choice is captured."""
    from playwright.sync_api import sync_playwright
    choice={}
    with sync_playwright() as p:
        browser=launch_browser(p,headless=headless,args=['--start-maximized'])
        try:
            ctx=browser.new_context(no_viewport=True,bypass_csp=True)
            ctx.expose_binding('__longshotChoose',lambda source,data:choice.update(data=data,page=source['page']))
            ctx.add_init_script(WEB_UI)
            page=ctx.new_page(); progress('Opening website',10)
            page.goto(url,wait_until='domcontentloaded',timeout=45000)
            progress('Scroll the website, then choose Full page, Visible area or Select area',20)
            if on_page: on_page(page)
            while not choice:
                if stop.is_set(): raise RuntimeError('Cancelled')
                live=[pg for pg in ctx.pages if not pg.is_closed()] if browser.is_connected() else []
                if not live: stop.set(); raise RuntimeError('Cancelled')  # the person closed the browser
                try: live[-1].wait_for_timeout(150)
                except Exception:
                    if not choice and not browser.is_connected(): stop.set(); raise RuntimeError('Cancelled')
            data,page=choice['data'],choice['page']; mode=data.get('mode')
            if mode=='cancel': stop.set(); raise RuntimeError('Cancelled')
            page.evaluate('window.__longshot.hide(true)')
            if mode=='visible':
                progress('Capturing visible area',80); page.wait_for_timeout(150)
                page.screenshot(path=str(path))
            elif mode=='full':
                progress('Loading the whole page',40); _load_range(page,stop,0,10**9)
                page.evaluate(STEP_JS,0); settle(page,2000); page.wait_for_timeout(200)
                progress('Capturing full page',80); page.screenshot(path=str(path),full_page=True,timeout=90000)
            elif mode=='area':
                clip={k:float(data[k]) for k in ('x','y','width','height')}
                if clip['width']<1 or clip['height']<1: raise ValueError('The selected area is empty.')
                progress('Loading the selected area',40); _load_range(page,stop,int(clip['y']),int(clip['y']+clip['height']))
                settle(page,1500); progress('Capturing selected area',80)
                page.screenshot(path=str(path),full_page=True,clip=clip,timeout=90000)
            else: raise ValueError('Unknown capture choice.')
        finally:
            try: browser.close()
            except Exception: pass

def wheel_scroll(amount,pg):
    """Scroll the window under the cursor by `amount` wheel units (120 = one notch; negative scrolls down)."""
    if os.name=='nt':
        import ctypes
        ctypes.windll.user32.mouse_event(0x0800,0,0,amount,0)
    else: pg.scroll(round(amount/120))

def desktop_capture(mode,path,progress,stop,region,steps,delay=5,all_screens=False,preview=None,manual=False,finish=None,pause=None,top=False,direction=None):
    if os.name == "nt":
        import ctypes
        try: ctypes.windll.user32.SetProcessDPIAware()
        except Exception: pass
    import pyautogui as pg
    from PIL import ImageGrab
    if preview:
        # The live preview is a convenience: a failure there must never end the capture.
        raw_preview=preview
        def preview(im):
            try: raw_preview(im)
            except Exception: pass
    for i in range(delay,0,-1):
        if stop.is_set(): raise RuntimeError('Cancelled')
        progress(f'Switch to target window • {i}s',5); time.sleep(1)
    box=tuple(region) if region else None
    grab=lambda: ImageGrab.grab(bbox=box,all_screens=all_screens).convert('RGB')
    if stop.is_set(): raise RuntimeError("Cancelled")
    first=grab()
    if preview: preview(first)
    if mode!='scroll': first.save(path); return
    if not box: raise ValueError('Enter a capture region for scrolling mode.')
    pg.moveTo((box[0]+box[2])//2,(box[1]+box[3])//2)
    direction=direction or ('full' if top else 'down')
    if direction=='full':
        # Whole page: start at the very top, so the shot runs from the top to the footer.
        progress('Going to the top of the page',6)
        for _ in range(40):
            wheel_scroll(3600,pg)
            if stop.wait(.3): raise RuntimeError('Cancelled')
            current=grab()
            try: at_top=join_frames(first,current)==0
            except ValueError: at_top=False
            first=current
            if at_top: break
        if stop.wait(.4): raise RuntimeError('Cancelled')
        first=grab()
        if preview: preview(first)
    from scroll_session import capture_scroll
    wheel=max(1,steps)*120
    up=direction=='up'
    # capture_scroll asks for "scroll down" with a negative amount; upward capture flips it.
    def scroll(amount): wheel_scroll(-amount if up else amount,pg)
    def stable_grab():
        # Wait until the screen stops changing (scroll reveals, fades, lazy images), up to about 4 s.
        previous=grab(); started=time.monotonic()
        while time.monotonic()-started<4.0:
            if stop.wait(.2): return previous
            current=grab()
            try: settled=join_frames(previous,current)==0  # ignores spinners, carets and other small motion
            except ValueError: settled=False
            if settled and time.monotonic()-started>=.5: return current
            previous=current
        return previous
    return capture_scroll(first, grab, stable_grab, scroll, wheel, path, progress, stop, preview, join_frames, assemble, manual, finish, pause, reverse=up)
