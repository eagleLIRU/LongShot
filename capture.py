from PIL import Image
import numpy as np
import time, os, shutil

def join_frames(a,b,min_overlap=48):
    # Match a suffix of the previous viewport to a prefix of the next.
    aa=np.asarray(a.convert('RGB')); bb=np.asarray(b.convert('RGB'))
    if aa.shape!=bb.shape: raise ValueError('Capture dimensions changed')
    if np.array_equal(aa,bb): return 0
    h,w,_=aa.shape
    # Sample horizontal pixels, find candidate overlap using a short textured strip.
    step=max(1,w//240); x=slice(0,w,step)
    p=bb[:min_overlap,x].astype(np.int16)
    scores=[]
    for n in range(min_overlap,h):
        q=aa[h-n:h-n+min_overlap,x].astype(np.int16)
        scores.append((float(np.abs(p-q).mean()),n))
    for _,n in sorted(scores)[:20]:
        d=float(np.abs(aa[-n:,x].astype(np.int16)-bb[:n,x].astype(np.int16)).mean())
        if d<1.5: return h-n
    raise ValueError('Could not find a reliable overlap. Use a smaller scroll step and avoid moving content or sticky bars.')

def stitch(frames):
    parts=[frames[0]]; prev=frames[0]
    for frame in frames[1:]:
        delta=join_frames(prev,frame)
        if delta: parts.append(frame.crop((0,frame.height-delta,frame.width,frame.height)))
        prev=frame
    out=Image.new('RGB',(parts[0].width,sum(p.height for p in parts)))
    y=0
    for p in parts: out.paste(p,(0,y)); y+=p.height
    return out

def launch_browser(p):
    candidates = [shutil.which('chromium'), shutil.which('chrome'), shutil.which('msedge')]
    for base in (os.environ.get('PROGRAMFILES'), os.environ.get('PROGRAMFILES(X86)'), os.environ.get('LOCALAPPDATA')):
        if base:
            candidates.extend(os.path.join(base, rel) for rel in ('Google/Chrome/Application/chrome.exe','Microsoft/Edge/Application/msedge.exe'))
    errors=[]
    for exe in dict.fromkeys([x for x in candidates if x and os.path.isfile(x)] + [None]):
        try: return p.chromium.launch(**({'executable_path':exe} if exe else {}))
        except Exception as e: errors.append(str(e))
    raise RuntimeError('No compatible browser could launch: ' + errors[-1])

def check_browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser=launch_browser(p)
        browser.close()

def browser_capture(url,path,progress,stop,width=1440,height=900):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser=launch_browser(p)
        try:
            page=browser.new_page(viewport={'width':width,'height':height},device_scale_factor=1)
            progress('Opening page',15); page.goto(url,wait_until='domcontentloaded',timeout=45000)
            page.evaluate('document.fonts.ready'); page.wait_for_timeout(700)
            progress('Loading content while scrolling',35)
            for i in range(200):
                if stop.is_set(): raise RuntimeError('Cancelled')
                done=page.evaluate('''() => { window.scrollBy(0, Math.max(300, innerHeight*.8)); return scrollY+innerHeight >= document.documentElement.scrollHeight-2 }''')
                page.wait_for_timeout(130)
                if done: break
            page.evaluate('window.scrollTo(0,0)'); page.wait_for_timeout(350)
            if stop.is_set(): raise RuntimeError('Cancelled')
            progress('Capturing original pixels',80); page.screenshot(path=str(path),full_page=True,animations='disabled',timeout=60000)
        finally: browser.close()

def wheel_scroll(amount,pg):
    """Scroll the window under the cursor by `amount` wheel units (120 = one notch; negative scrolls down)."""
    if os.name=='nt':
        import ctypes
        ctypes.windll.user32.mouse_event(0x0800,0,0,amount,0)
    else: pg.scroll(round(amount/120))

def desktop_capture(mode,path,progress,stop,region,steps,limit,delay=5,all_screens=False,preview=None):
    if os.name == "nt":
        import ctypes
        try: ctypes.windll.user32.SetProcessDPIAware()
        except Exception: pass
    import pyautogui as pg
    from PIL import ImageGrab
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
    frames=[first]; unchanged=0
    wheel=max(1,steps)*120
    def scroll(amount): wheel_scroll(amount,pg)
    def stable_grab():
        previous=grab()
        for _ in range(12):
            if stop.wait(.15): return previous
            current=grab()
            if np.array_equal(np.asarray(previous),np.asarray(current)): return current
            previous=current
        return previous
    partial=None
    for i in range(limit):
        if stop.is_set():
            partial='Stopped early'; break
        amount=wheel; delta=None
        while amount >= (15 if os.name=='nt' else 120):
            scroll(-amount)
            if stop.wait(.35): break
            frame=stable_grab()
            if stop.is_set(): break
            try:
                delta=join_frames(frames[-1],frame)
                break
            except ValueError:
                # Never append unverified pixels. Restore before retrying.
                scroll(amount)
                if stop.wait(.35): break
                restored=stable_grab()
                if not np.array_equal(np.asarray(restored),np.asarray(frames[-1])): break
                amount//=2
        if stop.is_set():
            partial='Stopped early'; break
        if delta is None:
            partial='Could not match further scrolling; verified portion saved'; break
        if not delta:
            unchanged+=1
            if unchanged>=3: break
        else: frames.append(frame); unchanged=0
        if delta and preview:
            image=stitch(frames); image.thumbnail((720,16000)); preview(image)
        progress(f'Captured {len(frames)} viewports',min(90,10+int(80*(i+1)/limit)))
    else:
        partial='Capture limit reached; verified portion saved'
    stitch(frames).save(path)
    return partial
