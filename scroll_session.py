"""Desktop scrolling session; no new third-party dependencies.

Directions (all share this engine):
  full  - start at the top of the page and capture down to the footer
  down  - start at the current viewport and capture down to the bottom
  up    - start at the current viewport and capture up to the top (stitched top to bottom)

There is no step-count limit. The session ends when the page has really stopped
(confirmed after longer waits, so a slow render is not mistaken for the end), when the
person finishes or stops it, or after MAX_SECONDS as a safety net against a page that never ends.

Memory: only the first frame, the latest frame and the new strip from each step are kept,
not every full viewport.
"""
import time

MAX_SECONDS = 20 * 60          # safety net for endless pages; not a page-length limit
END_WAITS = (1.0, 1.6, 2.4)    # waits before accepting that the page has stopped
UNCHANGED_BEFORE_END = 5       # unchanged steps before the end is checked


def capture_scroll(first, grab, stable_grab, scroll, wheel, path,
                   progress, stop, preview, join_frames, assemble,
                   manual=False, finish=None, pause=None, reverse=False,
                   max_seconds=MAX_SECONDS):
    """Capture from `first` and save the stitched image to `path`. Returns None on success,
    or a short message when the capture ended early (the saved part is still verified)."""
    partial = None
    last = first             # latest full viewport (top-most one when capturing upward)
    strips = []              # new rows per step, in capture order
    started = time.monotonic()
    step, cap = wheel, 1200  # wheel units per scroll; re-measured after each good step
    unchanged = 0
    lost = False
    shown = [0.0]
    count = 0                # accepted steps
    last_notice = None

    def J(prev, cur):
        # Upward capture: each new frame sits ABOVE the previous one, so match the other way round.
        return join_frames(cur, prev) if reverse else join_frames(prev, cur)

    def result():
        # Upward: newest (top-most) frame in full, then the strips from the bottom up.
        # Downward: the first frame in full, then each strip in order.
        if reverse: return assemble([last] + strips[::-1])
        return assemble([first] + strips)

    def requested(event):
        return event is not None and event.is_set()

    def append(frame, delta=None):
        nonlocal last, count
        if delta is None: delta = J(last, frame)
        if delta:
            # Keep only the new rows of the frame that the stitched image needs.
            if reverse: strips.append(last.crop((0, last.height - delta, last.width, last.height)))
            else: strips.append(frame.crop((0, frame.height - delta, frame.width, frame.height)))
            last = frame
            count += 1
            if preview and time.monotonic() - shown[0] > 3:  # a live preview every few seconds
                shown[0] = time.monotonic()
                image = result()
                image.thumbnail((720, 16000))
                try: preview(image)
                except Exception: pass  # a preview problem must never end the capture
        return delta

    def timed_out():
        return time.monotonic() - started > max_seconds

    while True:
        if stop.is_set():
            partial = 'Stopped early'; break
        if timed_out():
            partial = 'Stopped after the safety time limit; verified portion saved'; break
        if requested(finish):
            # Include the last visible viewport when it has a verified overlap.
            try: append(stable_grab())
            except ValueError: partial = 'Final viewport could not be matched; verified portion saved'
            if not partial and count == 0: partial = 'No scrolling captured; only the selected viewport was saved'
            break
        if manual or requested(pause):
            try:
                delta = append(grab())
                if delta: unchanged = 0
                notice = 'Manual scroll slowly · F9 finish' if manual else 'Paused · scroll slowly or F8 resume · F9 finish'
            except ValueError:
                notice = 'No overlap: scroll back slowly to last captured section'
            if notice != last_notice:
                progress(notice, min(90, 10 + 3 * count)); last_notice = notice
            stop.wait(.15)
            continue
        last_notice = None
        amount = step
        # A single notch can be ignored by some apps. Probe larger whole notches on
        # unchanged frames, then settle before calling it a stall.
        if unchanged: amount = min(max(step, 120) * 3, step + 120 * min(unchanged, 2))
        delta = None
        frame = None
        while amount >= 120:
            if requested(pause) or requested(finish): break
            scroll(-amount)
            if stop.wait(.35): break
            frame = stable_grab()
            if stop.is_set(): break
            try:
                delta = J(last, frame)
                break
            except ValueError:
                scroll(amount)
                if stop.wait(.35): break
                restored = stable_grab()
                try: same = J(last, restored) == 0
                except ValueError: same = False
                if not same: break
                amount = (amount // 240) * 120; cap = max(120, amount)
        if stop.is_set(): partial = 'Stopped early'; break
        if delta is None:
            if requested(finish) or requested(pause): continue
            # Never wait silently: a short pause lets moving content settle, then try once more.
            if not lost:
                lost = True; step = 120
                if stop.wait(.8): partial = 'Stopped early'; break
                continue
            partial = 'Could not match further scrolling; verified portion saved'; break
        if delta:
            append(frame, delta); unchanged = 0; lost = False
            height = getattr(frame, 'height', 0)
            if height:
                # Measured pixels per wheel unit: scroll about half the area per step (fast, safe overlap).
                step = max(120, min(cap, int(.5 * height * amount / delta / 120) * 120))
        else:
            unchanged += 1
            if unchanged >= UNCHANGED_BEFORE_END:
                # The page looks stopped. Lazy-loaded sections and scroll reveals can take a few
                # seconds to appear, so confirm the end with longer waits before accepting it.
                confirmed = False
                for wait_s in END_WAITS:
                    if stop.wait(wait_s): partial = 'Stopped early'; break
                    scroll(-max(120, wheel))
                    if stop.wait(.4): partial = 'Stopped early'; break
                    try: extra = append(stable_grab())
                    except ValueError:
                        partial = 'Final scroll could not be matched; verified portion saved'; break
                    if extra: confirmed = True; break
                if partial: break
                if confirmed:
                    unchanged = 0
                elif count == 0:
                    partial = 'No scrolling detected; select the scrollable content or use manual mode'; break
                else:
                    # Still no movement after the longer waits and larger scrolls: the page has ended.
                    partial = None; break
        progress(f'Captured {count + 1} viewports', min(90, 10 + 3 * count))
    assemble_result = result()
    assemble_result.save(path)
    return partial
