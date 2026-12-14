# LongShot changelog

Latest release first. Notes from earlier source packages follow in their original order.

## 1.4.3

Capture engine:
- Desktop scrolling has no step-count limit any more. A capture ends when the page has really stopped (checked again after longer waits, so a slow render is not taken for the end), when you finish or stop it, or after a 20-minute safety limit that is reported as a partial capture.
- Scrolling keeps only the first and latest full viewports plus the new strip from each step, instead of every full viewport. Output pixels are unchanged; peak memory is lower on long pages.
- The website capture stops its lazy-load pass after 120 seconds so it always answers, and reports a capture as cut when that happens.

## 1.4.2

Reliability: a problem with the live preview no longer ends a capture (the preview is written to a unique file and retried while busy, and skipped with a log entry if it still fails). Copying to the clipboard retries while another program holds it. Failed captures are written to longshot.log in the LongShot data folder.

Recent captures have a Delete button; it asks first and removes only that PNG from the Screenshots folder.

## 1.4.1

The update download shows its progress live: the update row fills a thin line and shows the percentage while the installer downloads.

## 1.4.0

Three capture directions in the floating menu, tray and stitched top to bottom: Full capture (top of the page to the footer, Ctrl + 1), Capture downwards (from the current view to the bottom) and Capture upwards (from the current view to the top).

Dynamic pages are captured in full: each scroll step waits for scroll reveals, fades, transitions and lazy images to finish, instead of a fixed short delay. Sections that were blank in long website captures now render. Pages that keep growing while you scroll are followed until their height stops changing. Long-screenshot scrolling no longer stops early when content loads late; it confirms the end over several longer waits first.

## 1.3.1

Long screenshots now go all the way down. Click the page you want, press the LongShot button (or Ctrl + 1) and answer "Capture this full page?": LongShot jumps to the top and scrolls to the footer by itself. It no longer gives up on pages with a sticky header, a spinner or other moving bits (before, it scrolled once, scrolled back a little and then waited silently with the button hidden). It also scrolls about half the page height per step instead of one wheel notch and stays fast on long pages. Manual scrolling and F8 pause are gone; F9 finishes early and Esc stops.

The red button always comes back after a capture and stays until you hide or exit it.

Website capture (Ctrl + 4) is back to the simple version: type the address in the small LongShot box and it loads the site out of sight and captures the whole page, top to bottom. No extra browser window opens. Pages that need a login are captured as a visitor would see them.

## 1.3.0

Website capture is back in the floating menu (Ctrl + 4, also in the tray menu). Type a website address and LongShot opens it in a browser window with a LongShot toolbar on top. Scroll to the part you want, then choose Full page, Visible area or Select area. Select area shows a red box you can move and resize; hold an edge near the top or bottom of the window (or scroll while dragging) to stretch it past the screen. The capture then opens in the usual preview with Copy, Save as, Edit and Delete. Nothing on the page is hidden or blurred. Closing the browser or pressing Cancel stops the capture.

## 1.2.9

Fixed "Could not register Ctrl + 1, Ctrl + 2, Ctrl + 3": only one LongShot runs at a time now, so a second copy can no longer start without its shortcuts. Shortcut registration also retries briefly after a restart.

## 1.2.8

Updates show up almost immediately: LongShot now checks for a new release every minute (a tiny request) instead of every 3 hours.

## 1.2.7

Scrolling capture now keeps going until the page really stops moving, and lets you choose automatic or manual scrolling. Press F8 to pause or resume and F9 to finish. The floating red button glows on hover, opens its menu, and hides the menu again when the pointer moves away. Removed unused imports and variables.

## 1.2.6

Simpler capture flow: pick a mode, LongShot captures automatically, then a preview window offers Copy, Save as, Edit and Delete. Scrolling capture retries with smaller scroll steps when frames don't line up, and keeps the verified part (clearly labelled) instead of failing. Copy puts the image straight on the Windows clipboard.

## 1.2.5

Automatic updates: LongShot checks GitHub for new releases while it runs. A green dot on the floating button, an "Update to …" item in its menu and a Windows notification show when one is ready. One click downloads it in the background, installs it quietly and reopens LongShot within seconds.

## 1.2.4

Floating controller: smaller button and more compact menu, the menu opens when you hover over the button, and clicking anywhere outside closes it.

## 1.2.3

Chrome and Edge companion now connects to the desktop app through native messaging: captures go straight into LongShot history and open in Studio. Code signing through SignPath Foundation is prepared and switches on once approved.

## 1.2.2

Every screen now follows the new LongShot design: website, local dashboard, Studio, floating controller and Chrome companion. Back and next arrows on every page. Releases are published in the public LongShot repository.

## 1.2.1

Redesigned website and floating controller. Installed builds now serve the local dashboard correctly (fixed empty replies in windowed builds). Installers are built, tested and published automatically by GitHub Actions.

## 1.0.1 — startup update

Close the previous LongShot console. Extract this ZIP into the parent of your existing LongShot folder and approve replacement of the matching files. If you renamed that folder, copy the files inside the ZIP's LongShot folder directly into your renamed folder. Existing Screenshots are not replaced. Double-click Start.bat. The launcher checks Python, reuses compatible installed packages, installs missing dependencies into the persistent Eagle Tools runtime, checks existing Chrome/Edge or Playwright Chromium, and installs Chromium only if no compatible browser launches. The local server opens automatically at http://127.0.0.1:2121. Keep the console open. Python 3.10+ is required; npm is not used. First setup may need internet. If startup fails, startup.log records the error. If an older server occupies port 2121, close it before restarting.

## 1.0.0 — Windows local prototype
Extract the ZIP. Double-click Start.bat. Python 3.10+ is required. The launcher uses existing Python packages when available, otherwise installs missing dependencies in a persistent Eagle Tools runtime in LocalAppData. Internet may be needed for first setup. Close the console to stop the server. Port 2121 must be free. Chrome or Edge is used when detected; otherwise install a Playwright Chromium browser with the chosen Python runtime's `-m playwright install chromium` command.

Full webpage: enter a URL and viewport width. It opens a separate browser session, not your signed-in browser. The page is pre-scrolled to load lazy content; infinite pages are bounded. Browser rendering and screenshot dimension limits apply. Desktop modes: switch to the target app during the countdown. Region coordinates are left/top/right/bottom in screen pixels; exclude sticky headers/footers and use a small scroll step. Scrolling stops after two unchanged frames, the specified maximum steps, or an unreliable overlap. The tool fails rather than silently inventing missing pixels. On Windows display scaling/multiple monitors can affect coordinates; test on the primary monitor first. Preview can fit or show actual pixels. PNG output is lossless at the captured resolution, not artificially upscaled. Files are stored in Screenshots. No cloud upload. Local browser access only. No phone app, editor, PDF/JPG export, native region picker, automatic window selection or automatic sticky-header removal in this version. Cancellation during an individual browser screenshot is not immediate.

Testing: browser capture and stitching tested in Linux; actual Windows desktop scroll capture and launcher require testing on Windows. No Windows executable is included.

## v1.0.2 update
Close the running LongShot console before extracting this archive into the parent directory of LongShot. Replace existing files; Screenshots is not included. Restart Start.bat. Bare website domains now receive https:// automatically; mode selection and feedback persist. Full-page preview appears after capture finishes; progress is shown during capture. Windows desktop capture and real URL browser navigation require local verification. Automated checks: python -m pytest -q test_capture.py test_logic.py. The full browser integration test (test_ui.py) requires a browser permitted to navigate to localhost.

## v1.1.0 — floating Windows controller
Close the old application, extract the update into the parent of LongShot and replace files. Run Start.bat once. A red floating icon appears on Windows; drag to move, click to expand. Ctrl+1 selects a scrolling region, Ctrl+2 selects a still region, Ctrl+3 captures the screen, Esc cancels. Select Launch at sign-in in the menu to explicitly permit automatic startup; select again to disable it. Hide to system tray and restore from the tray menu. Captures remain PNG files in Screenshots. The dashboard remains on port 2121. Scrolling requires a stable overlapping region; exclude fixed headers and moving content. Windows UI, global shortcuts and registry startup require actual Windows verification; Linux tests cover only backend and stitching.

## 1.2.0 Web distribution preview

Keep the repository root on GitHub. Import that repository into Vercel using the included vercel.json (static output: web). No database is required. The website is a download page and a client-side image editor, not a remote desktop capture service. To activate the download link, after publishing a GitHub Release add web/release.json with an `installer` property containing the actual HTTPS GitHub release asset URL. Do not publish a guessed link.

Windows build: run the Windows build workflow from GitHub Actions, download the installer artifact; pushing a v-prefixed tag also publishes a GitHub Release. The installer bundles the Python runtime and dependencies. On installed versions, captures/settings live under LOCALAPPDATA/LongShot, not the installation directory. Installed mode starts the floating utility without opening the dashboard. The optional dashboard stays loopback-only on port 2121. Installed Chrome or Edge is required for URL capture if Playwright's browser is unavailable. The installer is not code-signed; review the release before distributing. The workflow is not run in this environment.

Chrome companion: load the extension directory as an unpacked extension in chrome://extensions (developer mode). Click the extension and Capture full page to capture an active tab (including authenticated pages). Chrome debugger permission is required. Restricted browser pages and very large pages may fail. This companion is not a published Chrome Web Store extension. It does not yet integrate with the desktop hotkey or history.

Studio: open from a completed desktop capture or use the online Studio with an image file. Crop, pixelate (manual privacy redaction, not guaranteed irreversible), highlight, arrows, text, one-step undo, actual pixels, PNG/JPG/WebP and PDF through browser print. Large images may exceed browser canvas limits; retain the original file. Live preview is downscaled for display during desktop scrolling only; original captures remain unchanged. No automatic sensitive-information detection, auto clipboard, auto-update delivery, or advanced sticky-header handling implemented. Multi-monitor and DPI handling remain inherited and require real Windows tests. Native selection does not yet have a magnifier. No claims of complete Windows verification.
