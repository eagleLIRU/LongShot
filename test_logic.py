import json, threading, tempfile, time, urllib.request
from pathlib import Path
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from PIL import Image
import app

def test_http_flow():
    with tempfile.TemporaryDirectory() as tmp, patch.object(app,'OUT',Path(tmp)):
        seen=[]
        def capture(url,path,progress,stop,width):
            seen.append(url);progress('Capturing',50)
            if url.endswith('cancel.test'):
                if stop.wait(5):raise RuntimeError('Cancelled')
            Image.new('RGB',(width,2400),'red').save(path)
        s=ThreadingHTTPServer(('127.0.0.1',2121),app.Handler); threading.Thread(target=s.serve_forever,daemon=True).start()
        def get(path):return urllib.request.urlopen('http://127.0.0.1:2121'+path).read()
        def post(path,data):return json.loads(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:2121'+path,json.dumps(data).encode(),{'Content-Type':'application/json','Origin':'http://127.0.0.1:2121'})).read())
        def wait(state):
            for _ in range(100):
                j=json.loads(get('/status'))
                if j['state']==state:return j
                time.sleep(.05)
            raise AssertionError(j)
        try:
            with patch.object(app,'browser_capture',capture):
                assert json.loads(get('/health'))['version']=='1.2.9'
                assert post('/capture',{'mode':'web','url':'morethanorphans.org','width':800})['ok'];j=wait('done');assert seen[-1]=='https://morethanorphans.org';assert j['height']==2400;assert get('/image/'+j['file']).startswith(b'\x89PNG');assert len(json.loads(get('/history')))==1
                post('/capture',{'mode':'web','url':'cancel.test'});wait('running');post('/cancel',{});wait('cancelled')
        finally:s.shutdown();s.server_close()
