"""Desktop scrolling session; no new third-party dependencies.

Directions (all share this engine):
  full  - start at the top of the page and capture down to the footer
  down  - start at the current viewport and capture down to the bottom
  up    - start at the current viewport and capture up to the top (stitched top to bottom)
"""
import time


def capture_scroll(frames, grab, stable_grab, scroll, wheel, limit, path,
                   progress, stop, preview, join_frames, stitch,
                   manual=False, finish=None, pause=None, reverse=False):
    partial = None
    deltas = []  # deltas[k] = new rows frames[k+1] adds (relative to frames[k] in visual order)
    step, cap = wheel, 1200  # wheel units per scroll; set to about half the area once one scroll is measured
    unchanged = 0
    lost = False
    shown = [0.0]
    attempts = 0
    last_notice = None
    # Upward capture: each new frame sits ABOVE the previous one, so the overlap is matched the other way round.
    def J(prev, cur):
        return join_frames(cur, prev) if reverse else join_frames(prev, cur)
    def view(fs, ds):
        return stitch(fs[::-1], ds[::-1]) if reverse else stitch(fs, ds)
    def requested(event):
        return event is not None and event.is_set()
    def append(frame, delta=None):
        if delta is None: delta = J(frames[-1], frame)
        if delta:
            frames.append(frame); deltas.append(delta)
            if preview and time.monotonic() - shown[0] > 3:  # live preview every few seconds keeps steps fast
                shown[0] = time.monotonic()
                image = view(frames, deltas)
                image.thumbnail((720,16000))
                try: preview(image)
                except Exception: pass  # a preview problem must never end the capture
        return delta
    while attempts < limit:
        if stop.is_set():
            partial = 'Stopped early'; break
        if requested(finish):
            # Include the last visible viewport when it has a verified overlap.
            try: append(stable_grab())
            except ValueError: partial = 'Final viewport could not be matched; verified portion saved'
            if not partial and len(frames)==1: partial = 'No scrolling captured; only the selected viewport was saved'
            elif not partial: partial = None
            break
        if manual or requested(pause):
            try:
                delta = append(grab())
                if delta: attempts += 1; unchanged = 0
                notice = 'Manual scroll slowly · F9 finish' if manual else 'Paused · scroll slowly or F8 resume · F9 finish'
            except ValueError:
                notice = 'No overlap: scroll back slowly to last captured section'
            if notice != last_notice:
                progress(notice, min(90,10+int(80*attempts/limit))); last_notice=notice
            stop.wait(.15)
            continue
        last_notice=None
        amount = step
        # A single notch can be ignored by some apps. Probe larger whole notches
        # on subsequent unchanged frames, then settle before calling it a stall.
        if unchanged: amount = min(max(step, 120)*3, step+120*min(unchanged,2))
        delta = None
        frame = None
        while amount >= 120:
            if requested(pause) or requested(finish): break
            scroll(-amount)
            if stop.wait(.35): break
            frame = stable_grab()
            if stop.is_set(): break
            try:
                delta = J(frames[-1],frame)
                break
            except ValueError:
                scroll(amount)
                if stop.wait(.35): break
                restored=stable_grab()
                try: same = J(frames[-1],restored)==0
                except ValueError: same=False
                if not same: break
                amount=(amount//240)*120; cap=max(120,amount)
        if stop.is_set(): partial='Stopped early'; break
        if delta is None:
            if requested(finish) or requested(pause): continue
            # Never wait silently: the button is hidden during capture, so a hidden pause looked like
            # "one scroll, then nothing". Give moving content a moment, try once more, else save.
            if not lost:
                lost=True; step=120
                if stop.wait(.8): partial='Stopped early'; break
                continue
            partial='Could not match further scrolling; verified portion saved'; break
        attempts += 1
        if delta:
            append(frame, delta); unchanged=0; lost=False
            height = getattr(frame, 'height', 0)
            if height:
                # Measured pixels per wheel unit: scroll about half the area per step (fast, safe overlap).
                step = max(120, min(cap, int(.5*height*amount/delta/120)*120))
        else:
            unchanged+=1
            if unchanged>=5:
                # The page looks stopped. Lazy-loaded sections and scroll reveals can take a few seconds
                # to appear, so confirm the end with longer waits before declaring it the top or bottom.
                confirmed = False
                for wait_s in (1.0, 1.6, 2.4):
                    if stop.wait(wait_s): partial='Stopped early'; break
                    scroll(-max(120,wheel))
                    if stop.wait(.4): partial='Stopped early'; break
                    try: extra=append(stable_grab())
                    except ValueError:
                        partial='Final scroll could not be matched; verified portion saved'; break
                    if extra: confirmed=True; break
                if partial: break
                if confirmed:
                    unchanged=0; attempts += 1
                elif len(frames)==1:
                    partial='No scrolling detected; select the scrollable content or use manual mode'; break
                else:
                    # Still no movement after several larger scrolls and waits: that is the end of the page.
                    partial=None; break
        progress(f'Captured {len(frames)} viewports',min(90,10+int(80*attempts/limit)))
    else: partial='Capture limit reached; verified portion saved'
    view(frames, deltas).save(path)
    return partial
