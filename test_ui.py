import threading, time, tempfile
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from playwright.sync_api import sync_playwright
from capture import launch_browser
import app
from PIL import Image
class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        body=b'<html><body style="margin:0"><div style="height:1200px;background:#ff0000"></div><div style="height:1200px;background:#ffffff"></div></body></html>'
        self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(body)
def test_ui():
    with tempfile.TemporaryDirectory() as tmp:
        app.OUT=Path(tmp)
        server=ThreadingHTTPServer(('127.0.0.1',2121),app.Handler)
        fixture=ThreadingHTTPServer(('127.0.0.1',0),Fixture)
        for s in (server,fixture):threading.Thread(target=s.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                b=launch_browser(p); context=b.new_context(permissions=['clipboard-read','clipboard-write']); page=context.new_page();page.goto('http://127.0.0.1:2121',timeout=10000)
                for mode,field in [('scroll','scrollFields'),('region','regionFields'),('screen','start'),('web','webFields')]:
                    page.locator('[data-mode='+mode+']').click();assert page.locator('#'+field).is_visible();assert 'Ready for' in page.locator('#status').inner_text()
                page.locator('#start').click();page.wait_for_timeout(1000);assert 'Enter a URL' in page.locator('#status').inner_text()
                page.locator('#url').fill('http://127.0.0.1:'+str(fixture.server_port));page.locator('#width').fill('800');page.locator('#start').click();page.locator('#preview img').wait_for(timeout=40000);page.wait_for_function("document.querySelector('#preview img').naturalHeight===2400")
                assert '800' in page.locator('#dimensions').inner_text();assert '2,400' in page.locator('#dimensions').inner_text();assert page.locator('#save').is_visible();page.locator('#zoom').click();assert page.locator('#preview img').evaluate("e=>e.classList.contains('actual')")
                with page.expect_download() as d:page.locator('#save').click()
                with Image.open(d.value.path()) as im:assert im.size==(800,2400);assert im.getpixel((100,100))[:3]==(255,0,0);assert im.getpixel((100,2300))[:3]==(255,255,255)
                page.locator('#history button').first.click();page.locator('#copy').click();page.wait_for_function("document.querySelector('#status').textContent==='Copied to clipboard'")
                page.locator('#url').fill('example.com');page.locator('#start').click();assert page.locator('#url').input_value()=='https://example.com/';page.locator('#cancel').wait_for(state='visible');page.locator('#cancel').click();page.wait_for_function("document.querySelector('#status').textContent==='Capture cancelled'",timeout=65000)
                b.close()
        finally:
            server.shutdown();fixture.shutdown();server.server_close();fixture.server_close()
if __name__=='__main__':test_ui()
