"""Real Windows checks (run on the GitHub Actions Windows runner): screen, region and scrolling capture of a live window, and clipboard."""
import os, sys, threading, time
import numpy as np, pytest
from PIL import Image
pytestmark=pytest.mark.skipif(os.name!='nt',reason='Windows desktop only')

def test_screen_and_region_capture(tmp_path):
    import capture
    capture.desktop_capture('screen',tmp_path/'s.png',lambda *a:None,threading.Event(),None,1,1,delay=0)
    w,h=Image.open(tmp_path/'s.png').size; assert w>=800 and h>=600
    capture.desktop_capture('region',tmp_path/'r.png',lambda *a:None,threading.Event(),(10,20,310,220),1,1,delay=0)
    assert Image.open(tmp_path/'r.png').size==(300,200)

def test_scrolling_capture_of_live_window(tmp_path):
    import tkinter as tk
    from PIL import ImageTk
    import capture
    rng=np.random.default_rng(7); src=Image.fromarray(rng.integers(0,255,(1600,400,3),dtype=np.uint8))
    root=tk.Tk(); root.overrideredirect(True); root.attributes('-topmost',True); root.geometry('400x300+100+100')
    c=tk.Canvas(root,width=400,height=300,highlightthickness=0,bd=0,yscrollincrement=1,scrollregion=(0,0,400,1600)); c.pack()
    photo=ImageTk.PhotoImage(src,master=root); c.create_image(0,0,anchor='nw',image=photo)
    root.bind_all('<MouseWheel>',lambda e:c.yview_scroll(int(-e.delta/120*60),'units'))
    root.update(); root.focus_force(); root.update(); time.sleep(.5); root.update()
    x,y=root.winfo_rootx(),root.winfo_rooty(); result={}
    def work():
        try: result['msg']=capture.desktop_capture('scroll',tmp_path/'scroll.png',lambda *a:None,threading.Event(),(x,y,x+400,y+300),2,60,delay=0)
        except Exception as e: result['error']=e
    t=threading.Thread(target=work); t.start()
    while t.is_alive(): root.update(); time.sleep(.01)
    root.destroy()
    assert 'error' not in result, result
    out=np.asarray(Image.open(tmp_path/'scroll.png').convert('RGB'))
    assert out.shape==np.asarray(src).shape, out.shape
    assert np.array_equal(out,np.asarray(src)[:out.shape[0]])

def test_clipboard_copy(tmp_path):
    import win32clipboard, native
    p=tmp_path/'c.png'; Image.new('RGB',(37,21),(215,25,32)).save(p)
    native.copy_image_to_clipboard(p)
    win32clipboard.OpenClipboard()
    try: dib=win32clipboard.GetClipboardData(win32clipboard.CF_DIB)
    finally: win32clipboard.CloseClipboard()
    w,h=int.from_bytes(dib[4:8],'little',signed=True),int.from_bytes(dib[8:12],'little',signed=True)
    assert (w,abs(h))==(37,21)

def test_full_page_scroll_in_real_edge(tmp_path):
    """Real Edge page with a sticky header that shrinks on scroll and a spinning badge in view:
    the old matcher scrolled once, scrolled back and stalled here. It must now reach THE END."""
    import subprocess, native, app
    edge=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
    if not os.path.isfile(edge): pytest.skip('Edge not installed')
    body=''.join(f'<section style="padding:20px 40px;border-bottom:1px solid #ddd"><h2 style="color:#b00">Section {i}</h2><p>'+' '.join(f'word{i}-{j}' for j in range(60))+'</p></section>' for i in range(25))
    html=('<!doctype html><body style="margin:0;font:18px/1.5 Segoe UI,sans-serif">'
          '<header style="position:sticky;top:0;background:#D71920;color:#fff;padding:18px 40px;font-size:22px">Sticky header</header>'
          '<div style="position:fixed;left:300px;top:300px;width:40px;height:40px;background:#08f;animation:s 1s linear infinite"></div><style>@keyframes s{to{transform:rotate(360deg)}}</style>'
          f'{body}<p style="padding:40px;font-size:30px;background:#1d1b1e;color:#fff">THE END</p>'
          '<script>addEventListener("scroll",()=>{document.querySelector("header").style.padding=scrollY>60?"6px 40px":"18px 40px"})</script></body>')
    page=tmp_path/'page.html'; page.write_text(html,encoding='utf-8')
    p=subprocess.Popen([edge,'--no-first-run','--no-default-browser-check',f'--user-data-dir={tmp_path/"prof"}','--window-position=0,0','--window-size=1000,760','--new-window',page.as_uri()])
    try:
        time.sleep(8)
        import ctypes; u=ctypes.windll.user32
        hwnd=u.GetForegroundWindow(); area=native.page_area(hwnd)
        u.SetCursorPos((area[0]+area[2])//2,(area[1]+area[3])//2)
        import capture
        out=tmp_path/'full.png'
        msg=capture.desktop_capture('scroll',out,lambda *a:None,threading.Event(),area,1,300,delay=0,top=True)
        img=np.asarray(Image.open(out).convert('RGB'))
        assert msg is None, msg
        assert img.shape[0]>5*(area[3]-area[1]), img.shape
        bottom=img[-120:]; assert (np.abs(bottom.astype(int)-[29,27,30]).sum(axis=2)<30).mean()>.3, 'THE END footer missing'
    finally: p.terminate()
