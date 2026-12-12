import json, threading, uuid, os, webbrowser, re, time
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit
from PIL import Image
from capture import browser_capture,desktop_capture,web_session
ROOT=Path(__file__).parent; DATA=Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.local/share')))/'LongShot' if getattr(__import__('sys'),'frozen',False) else ROOT; DATA.mkdir(parents=True,exist_ok=True); OUT=DATA/'Screenshots'; OUT.mkdir(exist_ok=True); LIVE=DATA/'live-preview.png'
VERSION='1.4.2'
lock=threading.Lock(); job={'state':'idle','message':'Ready to capture','progress':0}; stop=threading.Event()
LOG=DATA/'longshot.log'
def log(message):
    """Diagnostic log for failed captures and skipped previews (kept small: the file restarts past 1 MB)."""
    try:
        if LOG.exists() and LOG.stat().st_size>1_000_000: LOG.unlink()
        with open(LOG,'a',encoding='utf-8') as f: f.write(time.strftime('%Y-%m-%d %H:%M:%S ')+message+'\n')
    except Exception: pass
def write_live_preview(im,target=None):
    """Write the live preview without ever failing the capture. Windows can refuse os.replace while the
    preview is being read, so use a unique temp file and retry briefly. Returns True when written."""
    target=target or LIVE
    tmp=target.with_name(f'{target.stem}-{uuid.uuid4().hex[:8]}.tmp')
    try:
        im.save(tmp,format='PNG')
        for attempt in range(10):
            try:
                os.replace(tmp,target); return True
            except PermissionError:
                time.sleep(0.03*(attempt+1))
        log('Live preview skipped: file was busy')
    except Exception as e:
        log('Live preview skipped: '+repr(e))
    finally:
        try: tmp.unlink(missing_ok=True)
        except Exception: pass
    return False
def run(data):
    LIVE.unlink(missing_ok=True)
    label=data.get('mode','capture')
    if label=='web':
        raw=str(data.get('url',''))
        try: label=urlsplit(raw if '://' in raw else 'https://'+raw).hostname or 'web'
        except ValueError: label='web'
    label=re.sub(r'[^a-zA-Z0-9_-]','-',label)[:65] or 'capture'
    p=OUT/(label+'-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:5]+'.png')
    def progress(msg,n): job.update(message=msg,progress=n)
    def preview(im):
        if write_live_preview(im): job['preview']=time.time_ns()
    partial=None
    try:
        mode=data['mode']; progress('Preparing capture',2)
        if mode=='web':
            url=data['url'].strip(); url=url if '://' in url else 'https://'+url; u=urlsplit(url)
            if u.scheme not in ('http','https') or not u.hostname: raise ValueError('Enter a valid HTTP or HTTPS URL.')
            if data.get('interactive'): web_session(url,p,progress,stop)
            else: browser_capture(url,p,progress,stop,int(data.get('width',1440)))
        else:
            region=data.get('region') or None
            if region and (len(region)!=4 or region[2]<=region[0] or region[3]<=region[1]): raise ValueError('Invalid capture region.')
            partial=desktop_capture(mode,p,progress,stop,region,max(1,min(10,int(data.get('steps',2)))),max(1,min(150,int(data.get('limit',40)))),delay=int(data.get('delay',5)),all_screens=bool(data.get('all_screens',False)),preview=preview,manual=bool(data.get('manual',False)),finish=data.get('_finish') if isinstance(data.get('_finish'),threading.Event) else None,pause=data.get('_pause') if isinstance(data.get('_pause'),threading.Event) else None,top=bool(data.get('top',False)),direction=data.get('direction') if data.get('direction') in ('full','down','up') else None)
        with Image.open(p) as im: w,h=im.size
        job.update(state='done',message=partial or 'Capture complete',partial=bool(partial),progress=100,file=p.name,width=w,height=h)
    except Exception as e:
        import traceback; log(f'{label} failed: '+traceback.format_exc())
        p.unlink(missing_ok=True); job.update(state='cancelled' if stop.is_set() else 'error',message='Capture cancelled' if stop.is_set() else str(e),progress=0)
def delete_capture(name):
    """Delete one saved capture from the Screenshots folder. Only plain PNG names inside that folder are accepted."""
    if not re.fullmatch(r'[\w.-]+\.png',str(name)): return False
    p=(OUT/str(name)).resolve()
    if p.parent!=OUT.resolve() or not p.is_file(): return False
    p.unlink(); return True
class Handler(BaseHTTPRequestHandler):
    def send(self,data,typ='application/json',code=200,extra=None):
        self.send_response(code); self.send_header('Content-Type',typ); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Cross-Origin-Resource-Policy','same-origin');
        if extra: self.send_header(*extra)
        self.end_headers(); self.wfile.write(data)
    def j(self,obj,code=200): self.send(json.dumps(obj).encode(),code=code)
    def do_GET(self):
        if self.headers.get('Host') not in ('127.0.0.1:2121','localhost:2121'): return self.j({'error':'Local host required'},403)
        path=urlsplit(self.path).path
        if path=='/': self.send((ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
        elif path in ('/editor.html','/editor.js'): self.send((ROOT/path[1:]).read_bytes(),'text/html; charset=utf-8' if path.endswith('.html') else 'text/javascript; charset=utf-8')
        elif path=='/live':
            if LIVE.is_file(): self.send(LIVE.read_bytes(),'image/png')
            else: self.j({'error':'No preview'},404)
        elif path=='/health': self.j({'app':'LongShot','version':VERSION})
        elif path=='/status': self.j(job.copy())
        elif path=='/history': self.j([{'file':p.name,'bytes':p.stat().st_size} for p in sorted(OUT.glob('*.png'),reverse=True)])
        elif re.fullmatch(r'/image/[\w-]+\.png',path):
            p=OUT/Path(path).name
            if p.is_file(): self.send(p.read_bytes(),'image/png')
            else: self.j({'error':'Not found'},404)
        else: self.j({'error':'Not found'},404)
    def do_POST(self):
        if self.headers.get('Host') not in ('127.0.0.1:2121','localhost:2121'): return self.j({'error':'Local host required'},403)
        if self.headers.get('Origin') not in ('http://127.0.0.1:2121','http://localhost:2121'): return self.j({'error':'Local origin required'},403)
        if self.path=='/cancel': stop.set(); return self.j({'ok':True})
        if self.path=='/delete':
            try:
                n=int(self.headers.get('Content-Length',0)); assert 0<n<1000
                if delete_capture(json.loads(self.rfile.read(n)).get('file')): return self.j({'ok':True})
            except Exception: pass
            return self.j({'error':'Could not delete this capture'},400)
        if self.path!='/capture': return self.j({'error':'Not found'},404)
        try:
            n=int(self.headers.get('Content-Length',0)); assert 0<n<10000
            data=json.loads(self.rfile.read(n)); assert data['mode'] in ('web','screen','region','scroll')
            with lock:
                if job['state']=='running': return self.j({'error':'Capture already running'},409)
                stop.clear(); job.clear(); job.update(state='running',progress=0,message='Preparing'); threading.Thread(target=run,args=(data,),daemon=True).start()
            self.j({'ok':True})
        except Exception: self.j({'error':'Invalid request'},400)
if __name__=='__main__':
    # Windowed (installed) builds have no console: stdout/stderr are None, and http.server's request logging would crash every request.
    import sys as _sys
    if _sys.stdout is None: _sys.stdout=open(os.devnull,'w')
    if _sys.stderr is None: _sys.stderr=open(os.devnull,'w')
    if os.name=='nt':
        # One LongShot at a time: a second copy would fail to get Ctrl+1/2/3. Wait briefly (an update relaunch can overlap the old copy closing), then exit.
        import ctypes, time as _t
        _k=ctypes.windll.kernel32; _k.CreateMutexW.restype=ctypes.c_void_p
        _m=_k.CreateMutexW(None,False,'Local\\LongShotSingleInstance')
        for _ in range(40):
            if _k.WaitForSingleObject(ctypes.c_void_p(_m),0) in (0,0x80): break
            _t.sleep(.25)
        else: _sys.exit(0)
    server=ThreadingHTTPServer(('127.0.0.1',2121),Handler)
    print('LongShot: http://127.0.0.1:2121',flush=True)
    if not getattr(__import__('sys'),'frozen',False) and '--no-open' not in __import__('sys').argv: threading.Timer(.7,lambda:webbrowser.open('http://127.0.0.1:2121')).start()
    if os.name == "nt":
        import ctypes
        try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception: ctypes.windll.user32.SetProcessDPIAware()
        import native
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try: native.launch(__import__("__main__"))
        finally: server.shutdown(); server.server_close()
    else: server.serve_forever()
