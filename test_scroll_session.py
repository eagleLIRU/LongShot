import threading, unittest
from scroll_session import capture_scroll

class Stop(threading.Event):
    def wait(self, timeout=None): return self.is_set()

class SessionTests(unittest.TestCase):
    def run_session(self, positions, *, manual=False, finish=None, pause=None, limit=30):
        pos=iter(positions); current=[0]; saved=[]; scrolls=[]
        def scroll(amount):
            scrolls.append(amount); current[0]=next(pos,current[0])
        def grab():
            if manual: current[0]=next(pos,current[0])
            return current[0]
        def join(a,b):
            if not 0<=b-a<100: raise ValueError('no overlap')
            return b-a
        class Output:
            def __init__(self,frames,deltas=None): self.frames=frames[:]
            def save(self,path): saved.extend(self.frames)
        result=capture_scroll([0],grab,grab,scroll,120,limit,'unused',lambda *x:None,Stop(),None,join,Output,manual,finish,pause)
        return result,saved,scrolls
    def test_delayed_scroll_does_not_end_early(self):
        result,frames,scrolls=self.run_session([0,0,0,40,80,120,120,120,120,120])
        self.assertEqual(frames,[0,40,80,120]); self.assertIn('bottom inferred',result); self.assertGreater(len(scrolls),3)
    def test_no_scroll_not_success(self):
        result,frames,_=self.run_session([0]*10)
        self.assertIn('No scrolling detected',result); self.assertEqual(frames,[0])
    def test_limit(self):
        result,frames,_=self.run_session([30,60,90],limit=2)
        self.assertIn('limit',result); self.assertEqual(frames,[0,30,60])
    def test_manual_finish(self):
        finish=threading.Event(); calls=[0]
        class ManualFinish:
            def is_set(self):
                calls[0]+=1; return calls[0]>=3
        result,frames,scrolls=self.run_session([25,50,75],manual=True,finish=ManualFinish())
        self.assertEqual(frames,[0,25,50,75]); self.assertEqual(scrolls,[]); self.assertIsNone(result)

if __name__=='__main__': unittest.main()
