"""Scrolling capture regression tests with a simulated screen: exact stitching, overlap recovery, partial results, cancellation."""
import sys, threading, types
import pytest
import numpy as np
from PIL import Image
import capture

def page(height=1800,width=160,seed=3):
    rng=np.random.default_rng(seed)
    return Image.fromarray(rng.integers(0,255,(height,width,3),dtype=np.uint8))

class Screen:
    """Viewport over a tall page; one wheel notch (120) moves `px_per_notch` pixels; jumps beyond `max_jump` land wrong (simulating apps that skip)."""
    def __init__(self,img,view=300,px_per_notch=90,max_jump=None,moving=False):
        self.img,self.view,self.ppn,self.max_jump,self.moving=img,view,px_per_notch,max_jump,moving; self.y=0; self.t=0; self.last=None
    def scroll_by(self,amount):
        dy=int(-amount/120*self.ppn)
        if amount>0 and self.last and self.last[0]==-amount:  # scrolling back by the same wheel amount returns exactly
            self.y=self.last[1]; self.last=None; return
        before=self.y
        if self.max_jump and abs(dy)>self.max_jump: dy=dy*3  # overshoot: lands too far, so no reliable overlap
        self.y=max(0,min(self.img.height-self.view,self.y+dy)); self.last=(amount,before)
    def grab(self,bbox=None,all_screens=False):
        self.t+=1
        im=self.img.crop((0,self.y,self.img.width,self.y+self.view))
        if self.moving and self.t>3: im=Image.effect_noise(im.size,80).convert('RGB')
        return im

@pytest.fixture
def run(monkeypatch,tmp_path):
    def go(screen,steps=2,stop=None,direction=None):
        import PIL.ImageGrab
        monkeypatch.setitem(sys.modules,'pyautogui',types.SimpleNamespace(scroll=lambda n:None,moveTo=lambda *a:None))
        monkeypatch.setattr(PIL.ImageGrab,'grab',screen.grab)
        monkeypatch.setattr(capture,'wheel_scroll',lambda amount,pg:screen.scroll_by(amount))
        out=tmp_path/'shot.png'
        msg=capture.desktop_capture('scroll',out,lambda *a:None,stop or threading.Event(),(0,0,screen.img.width,screen.view),steps,delay=0,direction=direction)
        return msg,Image.open(out)
    return go

def test_scroll_stitches_exact_pixels(run):
    src=page(); msg,img=run(Screen(src))
    assert msg is None and img.size==src.size and np.array_equal(np.asarray(img),np.asarray(src))

def test_overlap_recovery_retries_smaller_scroll(run):
    src=page(); screen=Screen(src,px_per_notch=150,max_jump=200)  # 2 notches = 300px jump overshoots; 1 notch works
    msg,img=run(screen,steps=2)
    assert msg is None and np.array_equal(np.asarray(img),np.asarray(src))

def test_unmatchable_content_keeps_verified_part(run):
    src=page(); msg,img=run(Screen(src,moving=True))
    assert msg and 'verified portion saved' in msg
    assert img.width==src.width and 300<=img.height<src.height
    assert np.array_equal(np.asarray(img),np.asarray(src.crop((0,0,src.width,img.height))))

def test_long_page_has_no_step_limit(run):
    src=page(6000); msg,img=run(Screen(src),steps=2)
    assert msg is None and img.size==src.size and np.array_equal(np.asarray(img),np.asarray(src))

class LagScreen(Screen):
    """Rendering delay: after each scroll the new content appears only after a few grabs."""
    def __init__(self,img,lag=4,**kw):
        super().__init__(img,**kw); self.lag=lag; self.pending=0; self.seen=0
    def scroll_by(self,amount):
        super().scroll_by(amount); self.pending=self.lag
    def grab(self,bbox=None,all_screens=False):
        self.t+=1
        if self.pending>0:
            self.pending-=1
        else:
            self.seen=self.y
        return self.img.crop((0,self.seen,self.img.width,self.seen+self.view))

def test_slow_render_is_not_mistaken_for_end(run):
    src=page(2400); msg,img=run(LagScreen(src,lag=3))
    assert msg is None and np.array_equal(np.asarray(img),np.asarray(src))

def test_cancel_keeps_partial(run):
    stop=threading.Event(); screen=Screen(page(4000)); grab=screen.grab
    def grab_then_stop(*a,**k):
        im=grab(*a,**k)
        if screen.t>=6: stop.set()
        return im
    screen.grab=grab_then_stop
    msg,img=run(screen,stop=stop)
    assert msg=='Stopped early' and 300<=img.height<4000

def test_upward_capture_stitches_top_to_bottom(run):
    # Start in the middle of the page and capture up to the top: output is rows 0..start+view, in order.
    src=page(1800); screen=Screen(src); screen.y=900
    msg,img=run(screen,steps=2,direction='up')
    assert msg is None
    expect=np.asarray(src)[:900+screen.view]
    assert np.array_equal(np.asarray(img),expect)

def test_downward_capture_starts_at_current_viewport(run):
    src=page(1800); screen=Screen(src); screen.y=600
    msg,img=run(screen,steps=2,direction='down')
    assert msg is None
    assert np.array_equal(np.asarray(img),np.asarray(src)[600:])
