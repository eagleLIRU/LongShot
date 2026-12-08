"""End-to-end web capture on a local dynamic page: scroll reveals, lazy images, a feed that grows
while scrolling, a fixed header and a very long page. Every section must be fully rendered in the
screenshot (no blank bands), and the capture must reach the real bottom of the growing page."""
import base64, io, threading, http.server, socketserver
import numpy as np, pytest
from PIL import Image
import capture

SECTIONS, SECTION_H = 12, 900

def _noise_png(seed):
    rng = np.random.default_rng(seed)
    buf = io.BytesIO(); Image.fromarray(rng.integers(0, 255, (300, 400, 3), dtype=np.uint8)).save(buf, 'PNG')
    return base64.b64encode(buf.getvalue()).decode()

def _page():
    sections = ''.join(
        f'<section class="sec reveal" style="background-image:url(data:image/png;base64,{_noise_png(i)})">'
        f'<h2>Section {i}</h2><img data-src="data:image/png;base64,{_noise_png(100+i)}" width="200" height="150"></section>'
        for i in range(SECTIONS))
    return f'''<!doctype html><html><head><meta charset="utf-8"><style>
    body{{margin:0;background:#fff;font:16px sans-serif}}
    header{{position:fixed;top:0;left:0;right:0;height:60px;background:#222;color:#fff;z-index:9}}
    main{{padding-top:60px}}
    .sec{{height:{SECTION_H}px;box-sizing:border-box;padding:120px 40px 0;background-size:400px 300px;background-color:#fff}}
    .reveal{{opacity:0;transform:translateY(40px);transition:opacity .9s ease,transform .9s ease}}
    .reveal.in{{opacity:1;transform:none}}
    </style></head><body><header>Fixed header</header><main id="feed">{sections}</main>
    <script>
    const io = new IntersectionObserver(es => es.forEach(e => {{
      if (!e.isIntersecting) return; e.target.classList.add('in');
      const img = e.target.querySelector('img[data-src]'); if (img) setTimeout(() => {{ img.src = img.dataset.src; img.removeAttribute('data-src'); }}, 400);
      io.unobserve(e.target); }}), {{threshold: .2}});
    const observe = () => document.querySelectorAll('.reveal:not(.in)').forEach(el => io.observe(el));
    observe();
    // Infinite feed: two extra sections appear after the reader reaches the bottom (with a short delay).
    let extra = 0;
    addEventListener('scroll', () => {{
      if (extra >= 2 || innerHeight + scrollY < document.documentElement.scrollHeight - 300) return;
      extra++; setTimeout(() => {{
        const s = document.createElement('section'); s.className = 'sec reveal';
        s.style.backgroundImage = 'url(data:image/png;base64,{_noise_png(900)})'; s.innerHTML = '<h2>Loaded later</h2>';
        document.getElementById('feed').appendChild(s); observe();
      }}, 700);
    }}, {{passive: true}});
    </script></body></html>'''

@pytest.fixture
def site(tmp_path):
    html = _page().encode()
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Content-Length', str(len(html))); self.end_headers(); self.wfile.write(html)
        def log_message(self, *a): pass
    srv = socketserver.TCPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{srv.server_address[1]}/'
    srv.shutdown(); srv.server_close()

def _blank_sections(img):
    """Sections whose middle band is one flat colour: content never rendered (blank)."""
    a = np.asarray(img.convert('L')).astype(float); blank = []
    for i in range(SECTIONS):
        top = i * SECTION_H + 380  # below the heading, inside the section, clear of the fixed header
        band = a[top:top + 150]
        if band.std() < 8: blank.append(i)
    return blank

def test_dynamic_page_is_fully_rendered_and_reaches_bottom(site, tmp_path):
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            capture.launch_browser(p).close()
    except Exception as e:
        pytest.skip(f'Chromium not available: {e}')
    out = tmp_path / 'dynamic.png'; msgs = []
    capture.browser_capture(site, out, lambda m, n: msgs.append(m), threading.Event(), width=1000, height=800)
    img = Image.open(out)
    assert img.height >= SECTIONS * SECTION_H + SECTION_H  # the feed's late sections are included
    assert _blank_sections(img) == [], 'some sections were captured blank'
