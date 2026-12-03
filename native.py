"""Windows floating capture controller. UI stays on Tk main thread."""
import ctypes, os, sys, threading, queue, webbrowser, json
from pathlib import Path
from ctypes import wintypes
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageDraw, ImageGrab

RED='#D71920'; ROOT=Path(__file__).resolve().parent

def bounds(x1,y1,x2,y2):
    return (min(x1,x2),min(y1,y2),max(x1,x2),max(y1,y2))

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
        keypath=r'Software\Microsoft\Windows\CurrentVersion\Run'
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,keypath) as key:
            try: winreg.QueryValueEx(key,'LongShot'); enabled=True
            except FileNotFoundError: enabled=False
            if enabled:
                if messagebox.askyesno('LongShot','Stop launching LongShot when Windows starts?',parent=root): winreg.DeleteValue(key,'LongShot')
            elif messagebox.askyesno('LongShot','Allow LongShot to start automatically when you sign in to Windows?',parent=root):
                exe=Path(sys.executable).with_name('pythonw.exe'); exe=exe if exe.exists() else Path(sys.executable)
                winreg.SetValueEx(key,'LongShot',0,winreg.REG_SZ,f'"{sys.executable}" --no-open' if getattr(sys,'frozen',False) else f'"{exe}" "{ROOT / "app.py"}" --no-open')
    def show(): root.deiconify(); root.lift()
    def hide(): root.withdraw()
    def quit_all():
        nonlocal quitting
        quitting=True
        app.stop.set(); save()
        for i in (1,2,3,4): u.UnregisterHotKey(None,i)
        if tray: tray.stop()
        root.destroy()
    def start(mode,region=None):
        nonlocal active,own_job
        if not active: return
        with app.lock:
            if app.job['state']=='running':
                active=False; show(); messagebox.showinfo('LongShot','A capture is already running.'); return
            app.stop.clear(); app.job.clear(); app.job.update(state='running',progress=0,message='Preparing')
        own_job=True
        threading.Thread(target=app.run,args=({'mode':mode,'region':region,'steps':1,'limit':150,'delay':0,'all_screens':True},),daemon=True).start()
    def cancel():
        nonlocal selector,active
        if selector is not None:
            selector.destroy(); selector=None; active=False; show()
        elif app.job['state']=='running': app.stop.set()
        elif active: active=False; show()
    def choose(mode):
        nonlocal active,selector
        if active or app.job['state']=='running': return
        active=True; hide(); root.after(250,lambda: select(mode) if mode!='screen' else start(mode))
    def select(mode):
        nonlocal selector
        if not active: return
        x,y,w,h=[u.GetSystemMetrics(i) for i in (76,77,78,79)]
        selector=tk.Toplevel(root); selector.overrideredirect(True); selector.attributes('-topmost',True); selector.attributes('-alpha',.30)
        selector.geometry(f'{w}x{h}{x:+d}{y:+d}'); c=tk.Canvas(selector,bg='#111111',cursor='crosshair',highlightthickness=0); c.pack(fill='both',expand=True)
        c.create_text(w//2,32,text='Drag to select • Esc to cancel',fill='white',font=('Segoe UI',18,'bold'))
        origin=[]; rect=[]
        def down(e):
            origin[:]=[e.x_root,e.y_root]; rect[:]=[c.create_rectangle(e.x,e.y,e.x,e.y,outline='white',width=3)]
        def move(e):
            if origin: c.coords(rect[0],origin[0]-x,origin[1]-y,e.x,e.y)
        def up(e):
            nonlocal selector,active
            if not origin: return
            b=bounds(*origin,e.x_root,e.y_root); selector.destroy(); selector=None
            if b[2]-b[0]<10 or b[3]-b[1]<10: active=False; show(); return
            root.after(250,lambda:start(mode,b))
        c.bind('<ButtonPress-1>',down); c.bind('<B1-Motion>',move); c.bind('<ButtonRelease-1>',up); selector.bind('<Escape>',lambda e:cancel()); selector.focus_force()
    def render():
        for child in root.winfo_children(): child.destroy()
        top=tk.Label(root,text='◉  LongShot' if expanded else '◉',bg=RED,fg='white',font=('Segoe UI',12 if expanded else 20,'bold'),padx=10,pady=6,cursor='hand2'); top.pack(fill='x')
        def press(e):
            nonlocal drag,moved
            drag=(e.x_root-root.winfo_x(),e.y_root-root.winfo_y()); moved=False
        def motion(e):
            nonlocal moved
            if drag:
                nx,ny=e.x_root-drag[0],e.y_root-drag[1]
                if abs(nx-root.winfo_x())+abs(ny-root.winfo_y())>3: moved=True
                if moved: root.geometry(f'{nx:+d}{ny:+d}')
        def release(e):
            nonlocal expanded
            if moved: save()
            else: expanded=not expanded; render()
        top.bind('<ButtonPress-1>',press); top.bind('<B1-Motion>',motion); top.bind('<ButtonRelease-1>',release)
        if expanded:
            panel=tk.Frame(root,bg='white',padx=5,pady=5); panel.pack(fill='both')
            for label,fn in [('Scrolling capture     Ctrl + 1',lambda:choose('scroll')),('Draw capture area    Ctrl + 2',lambda:choose('region')),('Full screenshot         Ctrl + 3',lambda:choose('screen')),('Open dashboard',lambda:webbrowser.open('http://127.0.0.1:2121')),('Launch at sign-in…',autostart),('Hide to system tray',hide),('Exit LongShot',quit_all)]:
                tk.Button(panel,text=label,command=fn,anchor='w',bg='white',fg='#252525',activebackground='#fce8e8',relief='flat',font=('Segoe UI',10),padx=10,pady=7).pack(fill='x')
    render(); root.update_idletasks(); root.geometry(f"{int(settings.get('x',root.winfo_screenwidth()-85)):+d}{int(settings.get('y',120)):+d}")
    icon=Image.new('RGB',(64,64),RED); d=ImageDraw.Draw(icon); d.rounded_rectangle((15,15,49,49),radius=7,outline='white',width=5); d.line((22,32,42,32),fill='white',width=4)
    tray=pystray.Icon('LongShot',icon,'LongShot',pystray.Menu(pystray.MenuItem('Show LongShot',lambda:commands.put(show),default=True),pystray.MenuItem('Scrolling capture',lambda:commands.put(lambda:choose('scroll'))),pystray.MenuItem('Draw area',lambda:commands.put(lambda:choose('region'))),pystray.MenuItem('Full screenshot',lambda:commands.put(lambda:choose('screen'))),pystray.MenuItem('Exit',lambda:commands.put(quit_all))))
    threading.Thread(target=tray.run,daemon=True).start()
    failed=[str(i) for i in (1,2,3) if not u.RegisterHotKey(None,i,0x4002,ord(str(i)))]
    if failed: root.after(500,lambda:messagebox.showwarning('LongShot','Could not register Ctrl + '+', Ctrl + '.join(failed)+'. Use the floating menu instead.'))
    def poll():
        nonlocal active,own_job
        msg=wintypes.MSG()
        while u.PeekMessageW(ctypes.byref(msg),None,0x312,0x312,1):
            mode={1:'scroll',2:'region',3:'screen'}.get(msg.wParam)
            if mode: choose(mode)
        if active and u.GetAsyncKeyState(0x1b)&0x8000: cancel()
        while not commands.empty():
            commands.get()()
            if quitting: return
        if own_job and app.job['state']!='running':
            own_job=False; active=False; show()
            if app.job['state']=='done':
                if messagebox.askyesno('LongShot','Screenshot saved. Open it now?',parent=root): os.startfile(str(app.OUT/app.job['file']))
            elif app.job['state']=='error': messagebox.showerror('LongShot',app.job['message'],parent=root)
        root.after(60,poll)
    root.after(60,poll); root.mainloop()
