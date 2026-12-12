"""Windows floating capture controller. UI stays on Tk main thread."""
import ctypes, os, sys, threading, queue, webbrowser, json, time
from pathlib import Path
from ctypes import wintypes
import tkinter as tk
from tkinter import messagebox, filedialog
import shutil
from urllib.parse import quote
from PIL import Image, ImageDraw

RED='#D71920'; ROOT=Path(__file__).resolve().parent
KEY='#010203'; KEY_RGB=(1,2,3)
PANEL_BG=(248,240,241); INK=(36,32,34); ICON=(178,22,30); CHIP=(236,229,230); DIVIDER=(226,215,217); HOVER=(240,226,228); TOGGLE_OFF=(214,207,209)
PANEL_W=360; NOTCH=10; BUBBLE=48; PANEL_SCALE=0.8
ROWS=[('scroll','Full capture','Ctrl + 1'),('down','Capture downwards',None),('up','Capture upwards',None),('region','Draw capture area','Ctrl + 2'),('screen','Full screenshot','Ctrl + 3'),('web','Website capture','Ctrl + 4'),None,('dashboard','Open dashboard',None),None,('launch','Launch at sign-in','toggle'),('tray','Hide to system tray','toggle'),None,('exit','Exit LongShot',None)]

def bounds(x1,y1,x2,y2):
    return (min(x1,x2),min(y1,y2),max(x1,x2),max(y1,y2))

def _font(px,weight='regular'):
    from PIL import ImageFont
    names={'regular':['segoeui.ttf','DejaVuSans.ttf'],'semibold':['seguisb.ttf','segoeuib.ttf','DejaVuSans-Bold.ttf'],'bold':['segoeuib.ttf','DejaVuSans-Bold.ttf']}[weight]
    dirs=[Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts',Path('/usr/share/fonts/truetype/dejavu')]
    for n in names:
        for d in dirs:
            if (d/n).is_file(): return ImageFont.truetype(str(d/n),max(8,int(px)))
    return ImageFont.load_default()

def _icon(name,size,color=ICON,bg=PANEL_BG,width=1.7):
    """Line icon on a 24-unit grid, supersampled for smooth edges."""
    k=8; S=size*k; im=Image.new('RGB',(S,S),bg); d=ImageDraw.Draw(im); u=S/24; w=max(1,int(width*u))
    P=lambda *pts:[(x*u,y*u) for x,y in pts]
    def brackets(a=4,b=20,l=5):
        for (x,y,dx,dy) in ((a,a,1,1),(b,a,-1,1),(a,b,1,-1),(b,b,-1,-1)):
            d.line(P((x,y+dy*l),(x,y),(x+dx*l,y)),fill=color,width=w,joint='curve')
    if name=='scroll':
        d.line(P((12,3),(12,21)),fill=color,width=w); d.line(P((8,7),(12,3),(16,7)),fill=color,width=w,joint='curve'); d.line(P((8,17),(12,21),(16,17)),fill=color,width=w,joint='curve')
    elif name in ('down','up'):
        y0,y1,tip=(4,19,21) if name=='down' else (20,5,3)
        d.line(P((12,y0),(12,y1)),fill=color,width=w); d.line(P((7.5,y1-4.5*(1 if name=='down' else -1)),(12,tip),(16.5,y1-4.5*(1 if name=='down' else -1))),fill=color,width=w,joint='curve')
        d.line(P((4,20.5 if name=='down' else 3.5),(20,20.5 if name=='down' else 3.5)),fill=color,width=w)
    elif name=='region':
        for a,b in (((3,5),(21,5)),((3,19),(21,19)),((3,5),(3,19)),((21,5),(21,19))):
            n=3
            for i in range(n):
                t0=(i+0.2)/n; t1=t0+0.6/n
                d.line(P((a[0]+(b[0]-a[0])*t0,a[1]+(b[1]-a[1])*t0),(a[0]+(b[0]-a[0])*t1,a[1]+(b[1]-a[1])*t1)),fill=color,width=w)
    elif name in ('screen','brand'): brackets()
    elif name=='web':
        d.rounded_rectangle(P((3,4.5),(21,19.5)),radius=2.2*u,outline=color,width=w); d.line(P((3,9),(21,9)),fill=color,width=w)
        for cx in (6,8.8): d.ellipse(P((cx-.9,6.85-.9),(cx+.9,6.85+.9)),fill=color)
        d.line(P((7,13.5),(17,13.5)),fill=color,width=w); d.line(P((7,16.5),(13,16.5)),fill=color,width=w)
    elif name=='dashboard':
        d.line(P((3,20),(21,20)),fill=color,width=w)
        for x0,y0 in ((5,14),(9.5,9),(14,5),(18.5,11)): d.rectangle(P((x0,y0),(x0+2.6,20)),outline=color,width=w)
    elif name=='launch':
        d.rounded_rectangle(P((5,6),(19,16)),radius=1.2*u,outline=color,width=w); d.line(P((2.5,19),(21.5,19)),fill=color,width=w)
    elif name=='tray':
        d.line(P((12,3),(12,15)),fill=color,width=w); d.line(P((7.5,10.5),(12,15),(16.5,10.5)),fill=color,width=w,joint='curve'); d.line(P((4,15),(4,20),(20,20),(20,15)),fill=color,width=w,joint='curve')
    elif name=='exit':
        d.arc(P((4.5,4.5),(19.5,19.5)),start=-60,end=240,fill=color,width=w); d.line(P((12,2.5),(12,11)),fill=color,width=w)
    elif name=='update':
        d.ellipse(P((3,3),(21,21)),outline=color,width=w); d.line(P((12,16.5),(12,7.5)),fill=color,width=w); d.line(P((8,11),(12,7),(16,11)),fill=color,width=w,joint='curve')
    elif name=='close':
        d.line(P((6,6),(18,18)),fill=color,width=w); d.line(P((18,6),(6,18)),fill=color,width=w)
    return im.resize((size,size),Image.LANCZOS)

def make_bubble(d,badge=False,glow=False):
    """Round red capture button; outside pixels are KEY so the window is transparent there."""
    k=6; S=d*k; im=Image.new('RGBA',(S,S),(0,0,0,0)); dr=ImageDraw.Draw(im)
    dr.ellipse((0,0,S-1,S-1),fill=(255,125,132,255) if glow else (246,222,224,255))
    ring=int(S*.055)
    top,bot=((255,79,83),(205,24,36)) if glow else ((232,58,58),(186,18,26))
    grad=Image.new('RGBA',(S,S)); gd=ImageDraw.Draw(grad)
    for y in range(S):
        t=y/S; gd.line([(0,y),(S,y)],fill=tuple(int(top[i]+(bot[i]-top[i])*t) for i in range(3))+(255,))
    mask=Image.new('L',(S,S),0); ImageDraw.Draw(mask).ellipse((ring,ring,S-1-ring,S-1-ring),fill=255)
    im.paste(grad,(0,0),mask)
    u=S/64; w=int(4.2*u); a,b,l=21*u,43*u,7*u
    for (x,y,dx,dy) in ((a,a,1,1),(b,a,-1,1),(a,b,1,-1),(b,b,-1,-1)):
        dr.line([(x,y+dy*l),(x,y),(x+dx*l,y)],fill='white',width=w,joint='curve')
    im=im.resize((d,d),Image.LANCZOS)
    out=Image.new('RGB',(d,d),KEY_RGB); alpha=im.split()[3].point(lambda v:255 if v>110 else 0)
    flat=Image.new('RGB',(d,d),(246,222,224)); flat.paste(im.convert('RGB'),(0,0),im.split()[3])
    out.paste(flat,(0,0),alpha)
    if badge:
        bd=ImageDraw.Draw(out); r=max(5,d//7); cx=cy=d-r-1; cx=d-r-1; cy=r+1
        bd.ellipse((cx-r-2,cy-r-2,cx+r+2,cy+r+2),fill=(255,255,255)); bd.ellipse((cx-r,cy-r,cx+r,cy+r),fill=(34,149,106))
    return out

DOWNLOAD={'pct':None}  # live download percentage of the update installer (None when not downloading)
def rows_for(update=None):
    if not update: return ROWS
    chip='New' if DOWNLOAD['pct'] is None else f"{DOWNLOAD['pct']}%"
    return [('update','Update to '+update if update.startswith('v') else update,chip),None]+ROWS

RELEASES_API='https://api.github.com/repos/eagleLIRU/LongShot/releases/latest'
def _ver(text):
    import re as _re
    return tuple(int(x) for x in _re.findall(r'\d+',text)[:3])
LATEST_PAGE='https://github.com/eagleLIRU/LongShot/releases/latest'
def latest_tag():
    """Cheap check: read the tag from GitHub's /releases/latest redirect (no API rate limit)."""
    import urllib.request, urllib.error
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*a,**k): return None
    req=urllib.request.Request(LATEST_PAGE,method='HEAD',headers={'User-Agent':'LongShot-updater'})
    try: loc=urllib.request.build_opener(NoRedirect).open(req,timeout=20).geturl()
    except urllib.error.HTTPError as e: loc=e.headers.get('Location','')
    return loc.rstrip('/').rsplit('/',1)[-1]
def latest_release(current):
    """Return (tag, installer_url) when GitHub has a newer LongShot release, else None."""
    import urllib.request
    if _ver(latest_tag() or '0')<=_ver(current): return None
    req=urllib.request.Request(RELEASES_API,headers={'User-Agent':'LongShot-updater','Accept':'application/vnd.github+json'})
    with urllib.request.urlopen(req,timeout=20) as r: rel=json.loads(r.read())
    tag=rel.get('tag_name','')
    asset=next((a['browser_download_url'] for a in rel.get('assets',[]) if a.get('name')=='LongShot-Setup.exe'),None)
    if asset and _ver(tag)>_ver(current): return tag,asset
    return None

def panel_layout(s,update=None):
    """Return (width, height, rows[(key,y0,y1)], close_rect, header_mid) in device pixels for scale s."""
    pad=int(20*s); y=int(16*s); header=int(52*s); header_mid=y+header//2; y+=header+int(4*s); rows=[]
    for r in rows_for(update):
        if r is None: y+=int(13*s); rows.append((None,y-int(7*s),y-int(7*s))); continue
        h=int(46*s); rows.append((r[0],y,y+h)); y+=h
    y+=int(14*s); W=int(PANEL_W*s)
    close=(W-pad-int(30*s),header_mid-int(15*s),W-pad,header_mid+int(15*s))
    return W,y,rows,close,header_mid

def make_panel(s,hover=None,launch=False,tray=False,notch_side='left',notch_y=None,update=None):
    W,H,rows,close,hmid=panel_layout(s,update); ROWS_=rows_for(update); n=int(NOTCH*s); k=3
    full=Image.new('RGB',((W+n)*k,H*k),PANEL_BG); d=ImageDraw.Draw(full)
    mask=Image.new('L',((W+n)*k,H*k),0); md=ImageDraw.Draw(mask)
    ox=n*k if notch_side=='left' else 0; r=int(22*s)*k
    md.rounded_rectangle((ox,0,ox+W*k-1,H*k-1),radius=r,fill=255)
    ny=(notch_y if notch_y is not None else hmid+int(40*s))*k
    if notch_side=='left': md.polygon([(ox+2*k,ny-n*k),(0,ny),(ox+2*k,ny+n*k)],fill=255)
    else: md.polygon([(W*k-2*k,ny-n*k),((W+n)*k-1,ny),(W*k-2*k,ny+n*k)],fill=255)
    pad=int(20*s)
    for key,y0,y1 in rows:
        if key is None: d.line(((ox+pad*k,y0*k),(ox+(W-pad)*k,y0*k)),fill=DIVIDER,width=max(1,int(s*k)))
        elif key==hover: d.rounded_rectangle((ox+int(10*s)*k,y0*k+2*k,ox+(W-int(10*s))*k,y1*k-2*k),radius=int(10*s)*k,fill=HOVER)
    if hover=='close': d.ellipse(tuple(v*k+(ox if i%2==0 else 0) for i,v in enumerate(close)),fill=HOVER)
    def toggle(cx,cy,on):
        tw,th=int(46*s)*k,int(26*s)*k; x0,y0=cx-tw//2,cy-th//2
        d.rounded_rectangle((x0,y0,x0+tw,y0+th),radius=th//2,fill=(RED_RGB if on else TOGGLE_OFF))
        kr=th//2-int(3*s)*k; kx=x0+tw-th//2 if on else x0+th//2
        d.ellipse((kx-kr,cy-kr,kx+kr,cy+kr),fill=(255,255,255))
    # chips & toggles (shapes) at supersample
    fchip=_font(14.5*s); chip_specs=[]
    for (key,y0,y1),r in zip(rows,ROWS_):
        if r is None: continue
        cy=(y0+y1)//2
        if r[2]=='toggle': toggle(ox+(W-pad-int(24*s))*k,cy*k,{'launch':launch,'tray':tray}[key])
        elif r[2]:
            tw=int(fchip.getlength(r[2])); cw=tw+int(26*s); ch=int(30*s); x1=W-pad; x0=x1-cw
            d.rounded_rectangle(((ox//k+x0)*k,(cy-ch//2)*k,(ox//k+x1)*k,(cy+ch//2)*k),radius=int(8*s)*k,fill=RED_RGB if key=='update' else CHIP)
            chip_specs.append((r[2],ox//k+x0+int(13*s),cy,(255,255,255) if key=='update' else INK))
    if update and DOWNLOAD['pct'] is not None:
        # Thin progress line under the update row, filled to the live download percentage.
        for key,y0,y1 in rows:
            if key!='update': continue
            by=(y1-int(9*s))*k; bh=max(k,int(3*s*k)); x0=ox+pad*k; full_w=(W-2*pad)*k
            d.rounded_rectangle((x0,by,x0+full_w,by+bh),radius=bh//2,fill=DIVIDER)
            fw=max(bh,int(full_w*DOWNLOAD['pct']/100))
            d.rounded_rectangle((x0,by,x0+fw,by+bh),radius=bh//2,fill=RED_RGB)
    im=full.resize((W+n,H),Image.LANCZOS)
    shape=mask.resize((W+n,H),Image.LANCZOS).point(lambda v:255 if v>=128 else 0)
    out=Image.new('RGB',(W+n,H),KEY_RGB); out.paste(im,(0,0),shape); im=out
    d=ImageDraw.Draw(im); o=ox//k
    # header
    isz=int(30*s); im.paste(_icon('brand',isz,color=RED_RGB,width=2.3,bg=PANEL_BG),(o+pad+int(4*s),hmid-isz//2))
    d.text((o+pad+int(46*s),hmid),'LongShot',font=_font(23*s,'bold'),fill=INK,anchor='lm')
    csz=int(22*s); im.paste(_icon('close',csz,color=INK,width=1.6,bg=HOVER if hover=='close' else PANEL_BG),(o+(close[0]+close[2])//2-csz//2,hmid-csz//2))
    flabel=_font(16.5*s)
    for (key,y0,y1),r in zip(rows,ROWS_):
        if r is None: continue
        cy=(y0+y1)//2; bg=HOVER if key==hover else PANEL_BG; isz=int(26*s)
        im.paste(_icon(key,isz,bg=bg),(o+pad+int(6*s),cy-isz//2))
        d.text((o+pad+int(50*s),cy),r[1],font=_font(16.5*s,'semibold') if key=='update' else flabel,fill=RED_RGB if key=='update' else INK,anchor='lm')
    for text,x,cy,col in chip_specs: d.text((x,cy),text,font=fchip,fill=col,anchor='lm')
    return im

RED_RGB=(215,25,32)

def page_area(hwnd):
    """Screen rectangle of the page inside a window: the web page area of Chrome/Edge/Electron
    windows (no tabs or address bar), otherwise the window's client area."""
    u=ctypes.windll.user32; best=[None,0]
    @ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    def each(h,_):
        cls=ctypes.create_unicode_buffer(64); u.GetClassNameW(h,cls,64)
        if cls.value=='Chrome_RenderWidgetHostHWND' and u.IsWindowVisible(h):
            r=wintypes.RECT(); u.GetWindowRect(h,ctypes.byref(r)); a=(r.right-r.left)*(r.bottom-r.top)
            if a>best[1]: best[:]=[(r.left,r.top,r.right,r.bottom),a]
        return True
    u.EnumChildWindows(hwnd,each,0)
    if best[0]: return best[0]
    r=wintypes.RECT(); u.GetClientRect(hwnd,ctypes.byref(r)); pt=wintypes.POINT(0,0); u.ClientToScreen(hwnd,ctypes.byref(pt))
    return (pt.x,pt.y,pt.x+r.right,pt.y+r.bottom)

def copy_image_to_clipboard(path):
    """Put a PNG on the Windows clipboard as a device-independent bitmap (pastes into any app)."""
    import io, win32clipboard
    with Image.open(path) as image:
        buf=io.BytesIO(); image.convert('RGB').save(buf,'BMP'); data=buf.getvalue()[14:]
    # Another program may hold the clipboard for a moment; retry instead of failing the copy.
    for attempt in range(20):
        try: win32clipboard.OpenClipboard(); break
        except Exception:
            if attempt==19: raise
            time.sleep(0.05)
    try:
        win32clipboard.EmptyClipboard(); win32clipboard.SetClipboardData(win32clipboard.CF_DIB,data)
    finally: win32clipboard.CloseClipboard()

def launch(app):
    import winreg, pystray
    u=ctypes.windll.user32
    root=tk.Tk(); root.overrideredirect(True); root.attributes('-topmost',True); root.configure(bg=RED)
    cfg=app.DATA/'floating-settings.json'
    try: settings=json.loads(cfg.read_text())
    except Exception: settings={}
    commands=queue.Queue(); active=False; selector=None; expanded=False; drag=None; moved=False; tray=None; own_job=False; quitting=False
    def save():
        settings.update(x=root.winfo_x(),y=root.winfo_y()); cfg.write_text(json.dumps(settings))
    def autostart():
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,REG_RUN) as key:
            try: winreg.QueryValueEx(key,'LongShot'); enabled=True
            except FileNotFoundError: enabled=False
            if enabled:
                if messagebox.askyesno('LongShot','Stop launching LongShot when Windows starts?',parent=root): winreg.DeleteValue(key,'LongShot')
            elif messagebox.askyesno('LongShot','Allow LongShot to start automatically when you sign in to Windows?',parent=root):
                exe=Path(sys.executable).with_name('pythonw.exe'); exe=exe if exe.exists() else Path(sys.executable)
                winreg.SetValueEx(key,'LongShot',0,winreg.REG_SZ,f'"{sys.executable}" --no-open' if getattr(sys,'frozen',False) else f'"{exe}" "{ROOT / "app.py"}" --no-open')
    def show():
        root.deiconify(); root.lift()
        if expanded: place_panel()
    def hide(): panel.withdraw(); root.withdraw()
    def quit_all():
        nonlocal quitting
        quitting=True
        app.stop.set(); save()
        for i in (1,2,3,4): u.UnregisterHotKey(None,i)
        if tray: tray.stop()
        root.destroy()
    scroll_finish=threading.Event(); scroll_running=False
    DIRECTION={'scroll':'full','down':'down','up':'up'}
    def start(mode,region=None,url=None):
        nonlocal scroll_running
        nonlocal active,own_job
        if not active: return
        with app.lock:
            if app.job['state']=='running':
                active=False; show(); messagebox.showinfo('LongShot','A capture is already running.'); return
            app.stop.clear(); app.job.clear(); app.job.update(state='running',progress=0,message='Preparing')
        own_job=True
        scroll_running=mode in ('scroll','down','up'); scroll_finish.clear()
        if mode=='web':
            try: tray.notify('Capturing the whole page. The screenshot opens here when it is ready.','LongShot')
            except Exception: pass
        threading.Thread(target=app.run,args=({'mode':'scroll' if mode in DIRECTION else mode,'url':url,'region':region,'steps':1,'limit':300,'delay':0,'all_screens':True,'direction':DIRECTION.get(mode,'full'),'_finish':scroll_finish},),daemon=True).start()
    def cancel():
        nonlocal selector,active
        if selector is not None:
            selector.destroy(); selector=None; active=False; show()
        elif app.job['state']=='running': app.stop.set()
        elif active: active=False; show()
    def ask_url():
        """LongShot-styled address box. Returns a normalised http(s) URL, or None."""
        from urllib.parse import urlsplit
        win=tk.Toplevel(root); ui['asking']=win; win.title('LongShot — Website capture'); win.attributes('-topmost',True); win.configure(bg='#FCF8F8'); win.resizable(False,False)
        body=tk.Frame(win,bg='#FCF8F8',padx=22,pady=18); body.pack(fill='both',expand=True)
        tk.Label(body,text='Capture a website',font=('Segoe UI',17,'bold'),bg='#FCF8F8',fg='#1D1B1E').pack(anchor='w')
        tk.Label(body,text='Type the address. LongShot loads the website and captures the whole page, from the top to the very bottom.',bg='#FCF8F8',fg='#6B6970',wraplength=420,justify='left').pack(anchor='w',pady=(4,12))
        var=tk.StringVar(value=settings.get('last_url',''))
        box=tk.Frame(body,bg=RED,padx=2,pady=2); box.pack(fill='x')
        entry=tk.Entry(box,textvariable=var,font=('Segoe UI',12),relief='flat',bd=6,bg='white',fg='#1D1B1E',insertbackground=RED); entry.pack(fill='x')
        err=tk.StringVar(); tk.Label(body,textvariable=err,bg='#FCF8F8',fg='#A3141A').pack(anchor='w',pady=(6,4))
        result=[None]
        def ok(e=None):
            raw=var.get().strip(); url=raw if '://' in raw else 'https://'+raw
            try: parts=urlsplit(url); good=parts.scheme in ('http','https') and bool(parts.hostname)
            except ValueError: good=False
            if not raw or not good: err.set('Enter a website address, for example example.com'); return
            result[0]=url; settings['last_url']=raw; win.destroy()
        bar=tk.Frame(body,bg='#FCF8F8'); bar.pack(fill='x')
        for title,fn in [('Capture full page',ok),('Cancel',win.destroy)]:
            tk.Button(bar,text=title,command=fn,font=('Segoe UI Semibold',10),bg=RED if title!='Cancel' else '#F3ECED',fg='white' if title!='Cancel' else '#1D1B1E',activebackground='#B8121A' if title!='Cancel' else '#FDF0F0',activeforeground='white' if title!='Cancel' else '#1D1B1E',relief='flat',bd=0,padx=12,pady=8,cursor='hand2').pack(side='left',padx=(0,6),expand=True,fill='x')
        win.bind('<Return>',ok); win.bind('<Escape>',lambda e:win.destroy())
        win.update_idletasks(); win.geometry(f'+{(win.winfo_screenwidth()-win.winfo_width())//2}+{(win.winfo_screenheight()-win.winfo_height())//3}')
        win.lift(); win.focus_force(); entry.focus_set(); entry.select_range(0,'end'); win.grab_set(); win.wait_window()
        ui.pop('asking',None)
        return result[0]
    def choose(mode):
        nonlocal active
        if ui.get('asking') is not None:
            ui['asking'].lift(); return
        if active or app.job['state']=='running': return
        if preview_window is not None and preview_window.winfo_exists(): preview_window.destroy()
        ui['mode']=mode
        if mode=='web':
            set_expanded(False); url=ask_url()
            if not url or active or app.job['state']=='running': return
            try: save()
            except Exception: pass
            # Loads the site off-screen (no extra browser window) and captures it top to bottom; the button stays.
            active=True; start('web',url=url); return
        if mode in ('scroll','down','up'):
            set_expanded(False); target=ui.get('target')
            if not target or not u.IsWindow(target):
                messagebox.showinfo('LongShot','Click the page you want to capture first, then press the LongShot button again.',parent=root); return
            question={'scroll':'Capture this full page?\n\nLongShot scrolls it from the top to the very bottom by itself.',
                      'down':'Capture downwards?\n\nLongShot starts at the current view and scrolls down to the bottom by itself.',
                      'up':'Capture upwards?\n\nLongShot starts at the current view and scrolls up to the top by itself.'}[mode]
            if not messagebox.askyesno('LongShot',question+'\nEsc stops early.',parent=root): return
            active=True; hide(); root.after(250,lambda:start(mode,page_area(target))); return
        active=True; set_expanded(False); hide(); root.after(250,lambda: select(mode) if mode!='screen' else start(mode))
    def select(mode):
        nonlocal selector
        if not active: return
        x,y,w,h=[u.GetSystemMetrics(i) for i in (76,77,78,79)]
        selector=tk.Toplevel(root); selector.overrideredirect(True); selector.attributes('-topmost',True); selector.attributes('-alpha',.30)
        selector.geometry(f'{w}x{h}{x:+d}{y:+d}'); c=tk.Canvas(selector,bg='#111111',cursor='crosshair',highlightthickness=0); c.pack(fill='both',expand=True)
        c.create_text(w//2,36,text='Draw an area · release to capture',fill='white',font=('Segoe UI Semibold',16))
        origin=[]; rect=[]
        def down(e):
            origin[:]=[e.x_root,e.y_root]; rect[:]=[c.create_rectangle(e.x,e.y,e.x,e.y,outline=RED,width=3)]
        def move(e):
            if origin: c.coords(rect[0],origin[0]-x,origin[1]-y,e.x,e.y)
        def up(e):
            nonlocal selector,active
            if not origin: return
            b=bounds(*origin,e.x_root,e.y_root); selector.destroy(); selector=None
            if b[2]-b[0]<10 or b[3]-b[1]<10: active=False; show(); return
            root.after(250,lambda:start(mode,b))
        c.bind('<ButtonPress-1>',down); c.bind('<B1-Motion>',move); c.bind('<ButtonRelease-1>',up); selector.bind('<Escape>',lambda e:cancel()); selector.focus_force()
    from PIL import ImageTk
    REG_RUN=r'Software\Microsoft\Windows\CurrentVersion\Run'
    sc=max(1.0,root.winfo_fpixels('1i')/96)
    root.configure(bg=KEY)
    for w in (root,):
        try: w.attributes('-transparentcolor',KEY)
        except tk.TclError: pass
    psc=sc*PANEL_SCALE
    B=int(BUBBLE*sc); bubble_img=ImageTk.PhotoImage(make_bubble(B),master=root)
    bub=tk.Canvas(root,width=B,height=B,bg=KEY,highlightthickness=0,bd=0,cursor='hand2'); bub.pack(); bub.create_image(0,0,anchor='nw',image=bubble_img)
    panel=tk.Toplevel(root); panel.overrideredirect(True); panel.attributes('-topmost',True); panel.configure(bg=KEY); panel.withdraw()
    try: panel.attributes('-transparentcolor',KEY)
    except tk.TclError: pass
    pc=tk.Canvas(panel,bg=KEY,highlightthickness=0,bd=0); pc.pack()
    ui={'hover':None,'img':None,'side':'left','notch':None,'launch':False,'tray':False,'update':None,'update_url':None,'busy':False}
    def autostart_enabled():
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,REG_RUN) as key: winreg.QueryValueEx(key,'LongShot'); return True
        except OSError: return False
    def paint():
        img=make_panel(psc,hover=ui['hover'],launch=ui['launch'],tray=ui['tray'],notch_side=ui['side'],notch_y=ui['notch'],update=ui['update'])
        ui['img']=ImageTk.PhotoImage(img,master=panel); pc.config(width=img.width,height=img.height); pc.delete('all'); pc.create_image(0,0,anchor='nw',image=ui['img'])
    def place_panel():
        bx,by=root.winfo_x(),root.winfo_y(); sw,sh=root.winfo_screenwidth(),root.winfo_screenheight()
        W,H,rows,close,hmid=panel_layout(psc,ui['update']); n=int(NOTCH*psc); r=int(22*psc)
        side='left' if bx+B+W+n+8<=sw else 'right'
        py=max(8,min(sh-H-8,by+B//2-(hmid+int(40*psc)))); notch=max(r+n,min(H-r-n,by+B//2-py))
        px=bx+B+2 if side=='left' else bx-(W+n)-2
        ui.update(side=side,notch=notch,launch=autostart_enabled(),tray=False,hover=None); paint()
        panel.geometry(f'{W+n}x{H}{px:+d}{py:+d}'); panel.deiconify(); panel.lift()
    def set_expanded(v):
        nonlocal expanded
        expanded=v
        if v: place_panel()
        else: panel.withdraw()
    def hit(x,y):
        W,H,rows,close,hmid=panel_layout(psc,ui['update']); ox=int(NOTCH*psc) if ui['side']=='left' else 0; x-=ox
        if close[0]-6<=x<=close[2]+6 and close[1]-6<=y<=close[3]+6: return 'close'
        if not int(10*psc)<=x<=W-int(10*psc): return None
        for key,y0,y1 in rows:
            if key and y0<=y<y1: return key
        return None
    def hover(e):
        h=hit(e.x,e.y)
        if h!=ui['hover']: ui['hover']=h; paint(); pc.config(cursor='hand2' if h else '')
    def leave(e):
        if ui['hover']: ui['hover']=None; paint()
    def toggle_launch():
        autostart(); ui['launch']=autostart_enabled(); paint()
    def to_tray():
        ui['tray']=True; paint(); root.after(180,hide)
    def act(e):
        h=hit(e.x,e.y)
        {'scroll':lambda:choose('scroll'),'down':lambda:choose('down'),'up':lambda:choose('up'),'region':lambda:choose('region'),'screen':lambda:choose('screen'),'web':lambda:choose('web'),
         'dashboard':lambda:webbrowser.open('http://127.0.0.1:2121'),'launch':toggle_launch,'tray':to_tray,
         'exit':quit_all,'close':lambda:set_expanded(False),'update':start_update}.get(h,lambda:None)()
    def set_badge(on):
        nonlocal bubble_img
        bubble_img=ImageTk.PhotoImage(make_bubble(B,badge=on,glow=ui.get('glow',False)),master=root); bub.delete('all'); bub.create_image(0,0,anchor='nw',image=bubble_img)
    def on_update(tag,url):
        if ui['busy'] or ui['update']==tag: return
        ui.update(update=tag,update_url=url); set_badge(True)
        if expanded: place_panel()
        try: tray.notify(f'LongShot {tag} is ready. Open the LongShot button and click Update.','Update available')
        except Exception: pass
    def checker():
        time.sleep(15)
        while not quitting:
            try:
                found=latest_release(app.VERSION)
                if found: commands.put(lambda f=found:on_update(*f))
            except Exception: pass
            time.sleep(60)
    def start_update():
        # Download in the background while LongShot keeps working; then install quietly and relaunch (a few seconds).
        if ui['busy'] or not ui['update_url']: return
        if app.job['state']=='running': messagebox.showinfo('LongShot','Finish the current capture first, then click Update.',parent=root); return
        ui.update(busy=True,update='Downloading update…'); paint()
        def work():
            import urllib.request, tempfile, subprocess
            try:
                path=Path(tempfile.gettempdir())/('LongShot-Setup-'+ui_tag+'.exe')
                req=urllib.request.Request(ui['update_url'],headers={'User-Agent':'LongShot-updater'})
                DOWNLOAD['pct']=0; commands.put(paint)
                with urllib.request.urlopen(req,timeout=60) as r, open(path,'wb') as f:
                    total=int(r.headers.get('Content-Length') or 0); got=0; shown=-1
                    while chunk:=r.read(1<<18):
                        f.write(chunk); got+=len(chunk)
                        if total:
                            pct=min(100,got*100//total)
                            if pct!=shown: shown=pct; DOWNLOAD['pct']=pct; commands.put(paint)
                DOWNLOAD['pct']=None
                def install():
                    if app.job['state']=='running': root.after(2000,install); return
                    subprocess.Popen([str(path),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/UPDATE=1'],close_fds=True)
                    quit_all()
                commands.put(install)
            except Exception as e:
                DOWNLOAD['pct']=None
                def failed(msg=str(e)):
                    ui.update(busy=False,update=ui_tag); paint(); messagebox.showerror('LongShot','Update download failed: '+msg,parent=root)
                commands.put(failed)
        ui_tag=ui['update_url'].split('/download/')[1].split('/')[0]
        threading.Thread(target=work,daemon=True).start()
    pc.bind('<Motion>',hover); pc.bind('<Leave>',leave); pc.bind('<ButtonRelease-1>',act)
    def press(e):
        nonlocal drag,moved
        drag=(e.x_root-root.winfo_x(),e.y_root-root.winfo_y()); moved=False
    def motion(e):
        nonlocal moved
        if drag:
            nx,ny=e.x_root-drag[0],e.y_root-drag[1]
            if abs(nx-root.winfo_x())+abs(ny-root.winfo_y())>3: moved=True
            if moved:
                root.geometry(f'{nx:+d}{ny:+d}')
                if expanded: panel.withdraw()
    def release(e):
        if moved:
            save()
            if expanded: root.update_idletasks(); place_panel()
        elif time.monotonic()-ui.get('hover_opened',0)<0.8: set_expanded(True)
        else: set_expanded(not expanded)
    def enter(e):
        ui['glow']=True; set_badge(bool(ui['update']))
        def open_on_hover():
            ui.pop('hover_job',None)
            if not expanded and not drag_active() and not active and root.winfo_viewable():
                ui['hover_opened']=time.monotonic(); set_expanded(True)
        ui['hover_job']=root.after(200,open_on_hover)
    def leave_bubble(e):
        if ui.get('hover_job'): root.after_cancel(ui.pop('hover_job'))
        ui['glow']=False; set_badge(bool(ui['update']))
    def drag_active(): return bool(u.GetAsyncKeyState(0x01)&0x8000)
    bub.bind('<ButtonPress-1>',press); bub.bind('<B1-Motion>',motion); bub.bind('<ButtonRelease-1>',release)
    bub.bind('<Enter>',enter); bub.bind('<Leave>',leave_bubble)
    root.geometry(f"{B}x{B}{int(settings.get('x',root.winfo_screenwidth()-B-24)):+d}{int(settings.get('y',120)):+d}")
    icon=make_bubble(64).convert('RGBA'); icon.putdata([(0,0,0,0) if p[:3]==KEY_RGB else p for p in icon.getdata()])
    tray=pystray.Icon('LongShot',icon,'LongShot',pystray.Menu(pystray.MenuItem('Show LongShot',lambda:commands.put(show),default=True),pystray.MenuItem('Full capture',lambda:commands.put(lambda:choose('scroll'))),pystray.MenuItem('Capture downwards',lambda:commands.put(lambda:choose('down'))),pystray.MenuItem('Capture upwards',lambda:commands.put(lambda:choose('up'))),pystray.MenuItem('Draw area',lambda:commands.put(lambda:choose('region'))),pystray.MenuItem('Full screenshot',lambda:commands.put(lambda:choose('screen'))),pystray.MenuItem('Website capture',lambda:commands.put(lambda:choose('web'))),pystray.MenuItem('Exit',lambda:commands.put(quit_all))))
    threading.Thread(target=tray.run,daemon=True).start()
    if getattr(sys,'frozen',False): threading.Thread(target=checker,daemon=True).start()
    failed=[str(i) for i in (1,2,3,4) if not u.RegisterHotKey(None,i,0x4002,ord(str(i)))]
    for _ in range(12):
        if not failed: break
        time.sleep(.25); failed=[i for i in failed if not u.RegisterHotKey(None,int(i),0x4002,ord(i))]
    if failed: root.after(500,lambda:messagebox.showwarning('LongShot','Could not register Ctrl + '+', Ctrl + '.join(failed)+'. Use the floating menu instead.'))
    preview_window=None
    def capture_preview(result):
        nonlocal preview_window
        path=app.OUT/result['file']
        if preview_window is not None and preview_window.winfo_exists(): preview_window.destroy()
        win=tk.Toplevel(root); preview_window=win
        win.title('LongShot — Screenshot'); win.attributes('-topmost',True)
        win.configure(bg='#FCF8F8')
        body=tk.Frame(win,bg='#FCF8F8',padx=20,pady=16); body.pack(fill='both',expand=True)
        tk.Label(body,text='Partial capture' if result.get('partial') else 'Screenshot captured',font=('Segoe UI',17,'bold'),bg='#FCF8F8',fg='#1D1B1E').pack(anchor='w')
        info=tk.StringVar(value=result['message']+' · '+str(result['width'])+' × '+str(result['height'])+' px')
        tk.Label(body,textvariable=info,bg='#FCF8F8',fg='#6B6970',wraplength=440,justify='left').pack(anchor='w',pady=(4,12))
        with Image.open(path) as original:
            thumb=original.copy(); thumb.thumbnail((440,min(420,max(120,root.winfo_screenheight()-300))))
        photo=ImageTk.PhotoImage(thumb,master=win)
        label=tk.Label(body,image=photo,bg='#F3ECED'); label.image=photo; label.pack(fill='both',expand=True,pady=(0,12))
        bar=tk.Frame(body,bg='#FCF8F8'); bar.pack(fill='x')
        def copy():
            try: copy_image_to_clipboard(path); info.set('Copied to clipboard')
            except Exception as e: info.set('Copy failed: '+str(e))
        def save_as():
            try:
                pictures=Path.home()/'Pictures'/'LongShot'; pictures.mkdir(parents=True,exist_ok=True)
                dest=filedialog.asksaveasfilename(parent=win,initialdir=str(pictures),initialfile=path.name,defaultextension='.png',filetypes=[('PNG image','*.png')])
                if dest:
                    if Path(dest).resolve()!=path.resolve(): shutil.copyfile(path,dest)
                    info.set('Saved: '+dest)
            except Exception as e: info.set('Save failed: '+str(e))
        def edit():
            win.destroy(); webbrowser.open('http://127.0.0.1:2121/editor.html?file='+quote(path.name))
        def discard():
            if messagebox.askyesno('LongShot','Delete this screenshot?',parent=win):
                try: path.unlink(); win.destroy()
                except OSError as e: info.set(str(e))
        for title,fn in [('Copy',copy),('Save as',save_as),('Edit',edit),('Delete',discard)]:
            tk.Button(bar,text=title,command=fn,font=('Segoe UI Semibold',10),bg=RED if title=='Copy' else '#F3ECED',fg='white' if title=='Copy' else '#1D1B1E',activebackground='#B8121A' if title=='Copy' else '#FDF0F0',activeforeground='white' if title=='Copy' else '#1D1B1E',relief='flat',bd=0,padx=10,pady=8,cursor='hand2').pack(side='left',padx=(0,5),expand=True,fill='x')
        tk.Button(body,text='Open screenshot folder',command=lambda:os.startfile(str(app.OUT)),relief='flat',bd=0,bg='#FCF8F8',fg='#A3141A',activebackground='#FCF8F8',cursor='hand2').pack(anchor='w',pady=(10,0))
        win.bind('<Escape>',lambda e:win.destroy()); win.lift()
    def poll():
        try: poll_once()
        finally:
            if not quitting: root.after(60,poll)  # keep the button alive even if one step fails
    def poll_once():
        nonlocal active,own_job,scroll_running
        msg=wintypes.MSG()
        while u.PeekMessageW(ctypes.byref(msg),None,0x312,0x312,1):
            mode={1:'scroll',2:'region',3:'screen',4:'web'}.get(msg.wParam)
            if mode: choose(mode)
        if active and ui.get('mode')!='web' and u.GetAsyncKeyState(0x1b)&0x8000: cancel()
        if scroll_running and active and u.GetAsyncKeyState(0x78)&0x8000: scroll_finish.set()  # F9 finishes now
        fg=u.GetForegroundWindow(); pid=wintypes.DWORD(); u.GetWindowThreadProcessId(fg,ctypes.byref(pid))
        if fg and pid.value!=os.getpid(): ui['target']=fg  # the page the person was last on
        if expanded:
            pt=wintypes.POINT(); u.GetCursorPos(ctypes.byref(pt))
            inside=lambda w:w.winfo_viewable() and w.winfo_rootx()<=pt.x<w.winfo_rootx()+w.winfo_width() and w.winfo_rooty()<=pt.y<w.winfo_rooty()+w.winfo_height()
            if inside(root) or inside(panel): ui.pop('outside_since',None)
            else:
                since=ui.setdefault('outside_since',time.monotonic())
                if time.monotonic()-since>=.30 and not drag_active():
                    set_expanded(False); ui.pop('outside_since',None)
        while not commands.empty():
            commands.get()()
            if quitting: return
        if own_job and app.job['state']!='running':
            own_job=False; active=False; scroll_running=False; show()
            if app.job['state']=='done':
                capture_preview(app.job.copy())
            elif app.job['state']=='error': messagebox.showerror('LongShot',app.job['message'],parent=root)
    root.after(60,poll); root.mainloop()
