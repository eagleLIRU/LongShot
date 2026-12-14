import threading, unittest
import numpy as np
from PIL import Image
import capture
from scroll_session import capture_scroll

class Stop(threading.Event):
    def wait(self, timeout=None): return self.is_set()

def page(h=3000, w=160, seed=5):
    return Image.fromarray(np.random.default_rng(seed).integers(0, 255, (h, w, 3), dtype=np.uint8))

def session(src, start, up, *, view=300, px=40, max_seconds=60, finish=None, manual=False):
    """Fake screen: one wheel notch scrolls `px` pixels. Saves the result to a temp file and returns (partial, image)."""
    import tempfile, os
    st = {'y': start}
    def grab():
        if manual: st['y'] = min(src.height - view, st['y'] + px)  # a person scrolling by hand
        return src.crop((0, st['y'], src.width, st['y'] + view))
    def wheel(w): st['y'] = max(0, min(src.height - view, st['y'] - int(w / 120 * px)))
    def scroll(a): wheel(-a if up else a)
    path = os.path.join(tempfile.mkdtemp(), 'out.png')
    first = src.crop((0, start, src.width, start + view))  # the screen as it is before capture starts
    partial = capture_scroll(first, grab, grab, scroll, 120, path, lambda *a: None, Stop(), None,
                             capture.join_frames, capture.assemble, manual, finish, None, reverse=up,
                             max_seconds=max_seconds)
    return partial, Image.open(path)

class SessionTests(unittest.TestCase):
    def test_down_from_top_exact(self):
        src = page(); partial, img = session(src, 0, up=False)
        self.assertIsNone(partial); self.assertEqual(img.size, src.size)
        self.assertTrue(np.array_equal(np.asarray(img), np.asarray(src)))

    def test_up_from_bottom_exact(self):
        src = page(); partial, img = session(src, src.height - 300, up=True)
        self.assertIsNone(partial)
        self.assertTrue(np.array_equal(np.asarray(img), np.asarray(src)))

    def test_up_from_middle_covers_top_to_start(self):
        src = page(); start = 1500
        partial, img = session(src, start, up=True)
        self.assertIsNone(partial)
        self.assertTrue(np.array_equal(np.asarray(img), np.asarray(src.crop((0, 0, src.width, start + 300)))))

    def test_safety_time_limit_is_labelled(self):
        src = page(); partial, img = session(src, 0, up=False, max_seconds=-1)
        self.assertIn('safety time limit', partial)
        self.assertTrue(np.array_equal(np.asarray(img), np.asarray(src.crop((0, 0, src.width, img.height)))))

    def test_manual_finish_keeps_all_viewports(self):
        src = page(900)
        calls = [0]
        class Finish:
            def is_set(self):
                calls[0] += 1; return calls[0] > 6
        partial, img = session(src, 0, up=False, finish=Finish(), manual=True)
        self.assertIsNone(partial)
        self.assertGreater(img.height, 300)
        self.assertTrue(np.array_equal(np.asarray(img), np.asarray(src.crop((0, 0, src.width, img.height)))))

if __name__ == '__main__': unittest.main()
