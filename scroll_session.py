"""Desktop scrolling session; no new third-party dependencies."""


def capture_scroll(frames, grab, stable_grab, scroll, wheel, limit, path,
                   progress, stop, preview, join_frames, stitch,
                   manual=False, finish=None, pause=None):
    partial = None
    unchanged = 0
    attempts = 0
    last_notice = None
    def requested(event):
        return event is not None and event.is_set()
    def append(frame):
        delta = join_frames(frames[-1], frame)
        if delta:
            frames.append(frame)
            if preview:
                image = stitch(frames)
                image.thumbnail((720,16000))
                preview(image)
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
        amount = wheel
        # A single notch can be ignored by some apps. Probe larger whole notches
        # on subsequent unchanged frames, then settle before calling it a stall.
        if unchanged: amount = min(max(wheel, 120)*3, wheel+120*min(unchanged,2))
        delta = None
        frame = None
        while amount >= 120:
            if requested(pause) or requested(finish): break
            scroll(-amount)
            if stop.wait(.35): break
            frame = stable_grab()
            if stop.is_set(): break
            try:
                delta = join_frames(frames[-1],frame)
                break
            except ValueError:
                scroll(amount)
                if stop.wait(.35): break
                restored=stable_grab()
                try: same = join_frames(frames[-1],restored)==0
                except ValueError: same=False
                if not same: break
                amount=(amount//240)*120
        if stop.is_set(): partial='Stopped early'; break
        if delta is None:
            if requested(finish) or requested(pause): continue
            if pause is not None:
                pause.set(); progress('Overlap lost · scroll back slowly · F8 retry or F9 finish', 10); continue
            partial='Could not match further scrolling; verified portion saved'; break
        attempts += 1
        if delta:
            append(frame); unchanged=0
        else:
            unchanged+=1
            if unchanged>=5:
                # Wait for lazy-loaded content, then make one more deliberate probe.
                if stop.wait(1.2): partial='Stopped early'; break
                scroll(-max(120,wheel))
                if stop.wait(.4): partial='Stopped early'; break
                try: extra=append(stable_grab())
                except ValueError:
                    partial='Final scroll could not be matched; verified portion saved'; break
                if extra: unchanged=0; attempts += 1
                elif len(frames)==1:
                    partial='No scrolling detected; select the scrollable content or use manual mode'; break
                else:
                    # Screen pixels cannot distinguish a real bottom from a blocked scroll.
                    partial='Scrolling stopped; bottom inferred, not independently verified'; break
        progress(f'Captured {len(frames)} viewports',min(90,10+int(80*attempts/limit)))
    else: partial='Capture limit reached; verified portion saved'
    stitch(frames).save(path)
    return partial
