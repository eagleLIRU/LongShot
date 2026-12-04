"""Write test pages: a long article-like page, optionally with a sticky header and an animated element."""
import sys, pathlib
def page(sticky=False, anim=False):
    css = "body{margin:0;font:18px/1.5 Segoe UI,sans-serif;background:#fff;color:#222}section{padding:24px 40px;border-bottom:1px solid #ddd}h2{color:#b00}"
    head = ''
    if sticky: head = '<header style="position:sticky;top:0;background:#D71920;color:#fff;padding:18px 40px;font-size:22px;z-index:9">Sticky header</header>'
    if anim: head += '<div style="position:fixed;left:300px;top:300px;width:40px;height:40px;background:#08f;animation:s 1s linear infinite"></div><style>@keyframes s{to{transform:rotate(360deg)}}</style>'
    body = ''.join(f'<section><h2>Section {i}</h2><p>' + ' '.join(f'word{i}-{j}' for j in range(60)) + '</p></section>' for i in range(60))
    return f'<!doctype html><html><head><style>{css}</style></head><body>{head}{body}<p id=end style="padding:40px;font-size:30px">THE END</p></body></html>'
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
real = page(sticky=True, anim=True).replace('</body>', '<script>addEventListener("scroll",()=>{document.querySelector("header").style.padding=scrollY>60?"6px 40px":"18px 40px"})</script></body>')
(out / 'real.html').write_text(real, encoding='utf-8')
for name, kw in {'plain': {}, 'sticky': {'sticky': True}, 'anim': {'anim': True}}.items():
    (out / f'{name}.html').write_text(page(**kw), encoding='utf-8')
