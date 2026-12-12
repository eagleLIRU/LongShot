"""Reliability regressions: a live-preview problem must never end a capture, and a busy preview file is retried."""
import sys, threading, types, os
import numpy as np, pytest
from PIL import Image
import capture
import app

def tiny(): return Image.new('RGB',(40,30),(215,25,32))

def test_preview_write_retries_busy_file(tmp_path, monkeypatch):
    real=os.replace; calls={'n':0}
    def flaky(a,b):
        calls['n']+=1
        if calls['n']<3: raise PermissionError('busy')
        return real(a,b)
    monkeypatch.setattr(app.os,'replace',flaky)
    assert app.write_live_preview(tiny(), tmp_path/'live.png') is True
    assert Image.open(tmp_path/'live.png').size==(40,30)
    assert list(tmp_path.glob('*.tmp'))==[]

def test_preview_write_gives_up_without_raising(tmp_path, monkeypatch):
    def always(a,b): raise PermissionError('busy')
    monkeypatch.setattr(app.os,'replace',always)
    assert app.write_live_preview(tiny(), tmp_path/'live.png') is False
    assert list(tmp_path.glob('*.tmp'))==[]

def test_failing_preview_does_not_end_scroll_capture(tmp_path, monkeypatch):
    rng=np.random.default_rng(5); src=Image.fromarray(rng.integers(0,255,(1800,160,3),dtype=np.uint8))
    state={'t':0,'y':0}
    def grab(bbox=None,all_screens=False):
        state['t']+=1; return src.crop((0,state['y'],160,state['y']+300))
    def scroll_by(amount):
        state['y']=max(0,min(1500,state['y']+int(-amount/120*90)))
    import PIL.ImageGrab
    monkeypatch.setitem(sys.modules,'pyautogui',types.SimpleNamespace(scroll=lambda n:None,moveTo=lambda *a:None))
    monkeypatch.setattr(PIL.ImageGrab,'grab',grab)
    monkeypatch.setattr(capture,'wheel_scroll',lambda amount,pg:scroll_by(amount))
    def broken_preview(im): raise OSError('preview disk problem')
    out=tmp_path/'shot.png'
    msg=capture.desktop_capture('scroll',out,lambda *a:None,threading.Event(),(0,0,160,300),2,60,delay=0,preview=broken_preview)
    assert msg is None
    assert np.array_equal(np.asarray(Image.open(out)),np.asarray(src)[:Image.open(out).height])

def test_delete_only_removes_plain_captures(tmp_path, monkeypatch):
    monkeypatch.setattr(app,'OUT',tmp_path)
    (tmp_path/'shot-1.png').write_bytes(b'x'); outside=tmp_path.parent/'keep.png'; outside.write_bytes(b'y')
    assert app.delete_capture('shot-1.png') is True and not (tmp_path/'shot-1.png').exists()
    assert app.delete_capture('../keep.png') is False and outside.exists()
    assert app.delete_capture('missing.png') is False
    assert app.delete_capture('notes.txt') is False
    outside.unlink()
