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
    assert out.shape[1]==400 and out.shape[0]>=1200, out.shape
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
