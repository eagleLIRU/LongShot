"""LongShot native messaging host: lets the Chrome extension hand captures to the desktop app.

Protocol (Chrome native messaging): each message is a 4-byte little-endian length followed by UTF-8 JSON.
Requests:  {"type":"ping"} | {"type":"save","name":"example.com","png":"<base64>"} | {"type":"open","file":"<name>.png"}
Replies:   {"ok":true,...} or {"ok":false,"error":"..."}
"""
import base64, json, os, re, struct, sys, time, uuid, webbrowser
from pathlib import Path

VERSION='1.2.9'
DATA=Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.local/share')))/'LongShot'
OUT=DATA/'Screenshots'
MAX_PNG=60*1024*1024

def read(stream):
    raw=stream.read(4)
    if len(raw)<4: return None
    n=struct.unpack('<I',raw)[0]
    if n>80*1024*1024: raise ValueError('Message too large')
    return json.loads(stream.read(n).decode('utf-8'))

def write(stream,obj):
    data=json.dumps(obj).encode('utf-8'); stream.write(struct.pack('<I',len(data))+data); stream.flush()

def handle(msg):
    kind=msg.get('type')
    if kind=='ping': return {'ok':True,'app':'LongShot','version':VERSION}
    if kind=='save':
        png=base64.b64decode(msg.get('png',''),validate=True)
        if not png.startswith(b'\x89PNG\r\n\x1a\n') or len(png)>MAX_PNG: raise ValueError('Not a PNG capture')
        label=re.sub(r'[^a-zA-Z0-9_-]','-',str(msg.get('name') or 'chrome'))[:65] or 'chrome'
        OUT.mkdir(parents=True,exist_ok=True)
        p=OUT/(label+'-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:5]+'.png')
        tmp=p.with_suffix('.tmp'); tmp.write_bytes(png); os.replace(tmp,p)
        return {'ok':True,'file':p.name,'bytes':len(png)}
    if kind=='open':
        name=str(msg.get('file',''))
        if not re.fullmatch(r'[\w-]+\.png',name) or not (OUT/name).is_file(): raise ValueError('Capture not found')
        webbrowser.open('http://127.0.0.1:2121/editor.html?file='+name)
        return {'ok':True}
    raise ValueError('Unknown request')

def main():
    inp,out=sys.stdin.buffer,sys.stdout.buffer
    while True:
        try: msg=read(inp)
        except Exception as e: write(out,{'ok':False,'error':str(e)}); return
        if msg is None: return
        try: write(out,handle(msg))
        except Exception as e: write(out,{'ok':False,'error':str(e)})

if __name__=='__main__': main()
