import base64, io, json, struct
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import native_host

def frame(obj):
    d=json.dumps(obj).encode(); return struct.pack('<I',len(d))+d

def replies(buf):
    buf.seek(0); out=[]
    while (h:=buf.read(4)): out.append(json.loads(buf.read(struct.unpack('<I',h)[0])))
    return out

def test_ping_save_and_reject(tmp_path):
    png=io.BytesIO(); Image.new('RGB',(4,3),'red').save(png,format='PNG')
    msgs=frame({'type':'ping'})+frame({'type':'save','name':'example.com','png':base64.b64encode(png.getvalue()).decode()})+frame({'type':'save','png':base64.b64encode(b'not png').decode()})+frame({'type':'open','file':'../x.png'})
    out=io.BytesIO()
    with patch.object(native_host,'OUT',tmp_path), patch('sys.stdin',type('S',(),{'buffer':io.BytesIO(msgs)})()), patch('sys.stdout',type('S',(),{'buffer':out})()):
        native_host.main()
    r=replies(out)
    assert r[0]['ok'] and r[0]['version']==native_host.VERSION
    assert r[1]['ok'] and (tmp_path/r[1]['file']).is_file() and Image.open(tmp_path/r[1]['file']).size==(4,3)
    assert not r[2]['ok'] and not r[3]['ok']
