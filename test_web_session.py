"""Website capture: a real browser window opens the page, the LongShot toolbar inside it picks
Full page, Visible area or Select area (box extended by dragging past the bottom edge)."""
import threading, os
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import pytest
from PIL import Image
import capture

PAGE=(b'<!doctype html><html><head><meta http-equiv="Content-Security-Policy" content="style-src \'self\'; script-src \'self\'">'
      b'</head><body style="margin:0"><div style="height:1000px;background:#ff0000"></div>'
      b'<div style="height:1000px;background:#00ff00"></div><div style="height:1000px;background:#0000ff"></div></body></html>')
class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header('Content-Type','text/html'); self.end_headers(); self.wfile.write(PAGE)
    def log_message(self,*a): pass

@pytest.fixture(scope='module')
def site():
    s=ThreadingHTTPServer(('127.0.0.1',0),Fixture); threading.Thread(target=s.serve_forever,daemon=True).start()
    yield f'http://127.0.0.1:{s.server_port}/'
    s.shutdown(); s.server_close()

def run(site,tmp_path,act):
    out=tmp_path/'web.png'; msgs=[]
    capture.web_session(site,out,lambda m,n:msgs.append(m),threading.Event(),headless=os.environ.get('LONGSHOT_HEADLESS')=='1',on_page=act)
    im=Image.open(out).convert('RGB'); dpr=[1]
    return im,msgs

def click(page,name):
    page.locator(f'longshot-ui >> [data-ls={name}]').click()

def test_full_page(site,tmp_path):
    seen={}
    def act(page):
        seen['dpr']=page.evaluate('devicePixelRatio'); page.mouse.wheel(0,1200); page.wait_for_timeout(300); click(page,'full')
    im,msgs=run(site,tmp_path,act); d=seen['dpr']
    assert abs(im.height-3000*d)<=2, im.size
    assert im.getpixel((20,int(500*d)))==(255,0,0) and im.getpixel((20,int(1500*d)))==(0,255,0) and im.getpixel((20,int(2500*d)))==(0,0,255)
    assert 'Capturing full page' in msgs

def test_visible_area_keeps_scroll_position(site,tmp_path):
    seen={}
    def act(page):
        page.evaluate('scrollTo(0,1100)'); page.wait_for_timeout(300); seen['h']=page.evaluate('innerHeight'); seen['dpr']=page.evaluate('devicePixelRatio'); click(page,'visible')
    im,_=run(site,tmp_path,act); d=seen['dpr']
    assert abs(im.height-seen['h']*d)<=2, im.size
    assert im.getpixel((20,10))==(0,255,0)  # scrolled into the green band, toolbar hidden

def test_selected_area_extends_while_dragging(site,tmp_path):
    seen={}
    def act(page):
        seen['dpr']=page.evaluate('devicePixelRatio'); click(page,'select')
        box=page.locator('longshot-ui >> .box'); b=box.bounding_box()
        h=page.locator('longshot-ui >> [data-d=s]').bounding_box(); vh=page.evaluate('innerHeight')
        page.mouse.move(h['x']+8,h['y']+8); page.mouse.down(); page.mouse.move(h['x']+8,vh-10,steps=5)
        page.wait_for_timeout(1500)  # hold near the bottom edge: page scrolls and the box grows
        page.mouse.up(); seen['rect']=page.evaluate("(()=>{const s=document.querySelector('longshot-ui').shadowRoot.querySelector('.box').style;return [parseFloat(s.left),parseFloat(s.top),parseFloat(s.width),parseFloat(s.height)]})()")
        seen['vh']=vh; click(page,'area')
    im,_=run(site,tmp_path,act); x,y,w,h=seen['rect']; d=seen['dpr']
    assert h>seen['vh'], (h,seen['vh'])  # bigger than one screen
    assert abs(im.width-w*d)<=2 and abs(im.height-h*d)<=2, (im.size,seen['rect'])
    # colours at known document positions inside the box
    for doc_y,col in ((500,(255,0,0)),(1500,(0,255,0))):
        if y+2<doc_y<y+h-2: assert im.getpixel((5,int((doc_y-y)*d)))==col

def test_cancel_and_closing_browser_cancel(site,tmp_path):
    for act in (lambda page:click(page,'cancel'), lambda page:page.context.browser.close()):
        stop=threading.Event()
        with pytest.raises(RuntimeError,match='Cancelled'):
            capture.web_session(site,tmp_path/'x.png',lambda *a:None,stop,headless=os.environ.get('LONGSHOT_HEADLESS')=='1',on_page=act)
        assert stop.is_set() and not (tmp_path/'x.png').exists()
