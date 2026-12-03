<p align="center">
  <img src="docs/longshot-mark.svg" width="72" alt="LongShot logo">
</p>

<h1 align="center">LongShot</h1>

<p align="center"><strong>Capture the entire story.</strong><br>
Long screenshots, original pixels and a clean workspace for Windows. Your images stay on your device.</p>

<p align="center">
  <a href="https://github.com/eagleLIRU/LongShot/releases/latest/download/LongShot-Setup.exe"><strong>Download for Windows</strong></a>
  ·
  <a href="https://github.com/eagleLIRU/LongShot/releases">All releases</a>
  ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

---

## Features

- **Scrolling capture.** Capture a full webpage or a scrolling desktop region and stitch it into one image.
- **Every pixel.** Output is lossless PNG at the captured resolution, never artificially upscaled.
- **Floating controller.** A small red capture button stays on top of your windows. Drag it anywhere and click it to open the menu.
- **Global shortcuts.** Start a capture from any app without opening LongShot first.
- **Studio editor.** Crop, pixelate (manual redaction), highlight, add arrows and text, then export PNG, JPG, WebP or PDF (through print).
- **Local only.** No account, no cloud upload. The optional dashboard listens only on your own computer (`127.0.0.1:2121`).
- **System tray and sign-in launch.** Hide LongShot to the tray, and choose whether it starts when you sign in to Windows.
- **Chrome companion (optional).** An unpacked Chrome extension that captures the active tab, including signed-in pages.

## Install

1. Download **[LongShot-Setup.exe](https://github.com/eagleLIRU/LongShot/releases/latest/download/LongShot-Setup.exe)**. No GitHub account is needed.
2. Run it. LongShot installs for your user only, so administrator rights aren't needed.
3. The installer isn't code-signed yet, so Windows SmartScreen may warn you. Select **More info**, then **Run anyway**.
4. LongShot starts with the red floating button. Click it to open the menu.

**Requirements:** Windows 10 or 11 (64-bit). To capture webpages by URL, Google Chrome or Microsoft Edge must be installed.

**Where your files go:** captures and settings are saved in `%LOCALAPPDATA%\LongShot`. Uninstall from **Settings → Apps** at any time.

## Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| <kbd>Ctrl</kbd> + <kbd>1</kbd> | Scrolling capture: select a region, then LongShot scrolls and stitches it |
| <kbd>Ctrl</kbd> + <kbd>2</kbd> | Draw capture area: capture a still region |
| <kbd>Ctrl</kbd> + <kbd>3</kbd> | Full screenshot |
| <kbd>Esc</kbd> | Cancel the current selection or capture |

If another app already uses one of these shortcuts, LongShot tells you and you can use the floating menu instead.

**Tips for scrolling capture:** leave sticky headers and footers out of the region, and pick an area whose content scrolls smoothly. LongShot stops when the page stops changing, and it refuses to guess pixels it can't match.

## Web studio

The website includes the Studio editor, which runs entirely in your browser. Images you open there aren't uploaded anywhere. The site is a static folder (`web/`) and is configured for Vercel through `vercel.json`.

## Build from source

LongShot is a Python 3.10+ application.

```powershell
git clone https://github.com/eagleLIRU/LongShot.git
cd LongShot
.\Start.bat
```

`Start.bat` checks Python, installs the dependencies from `requirements.txt` into a separate runtime, and opens the dashboard at http://127.0.0.1:2121.

Run the tests:

```powershell
python -m pip install -r requirements.txt pytest
python -m pytest test_capture.py test_logic.py -q
```

### How releases are made

Every push to `main` that changes the app runs the **Windows build** workflow on GitHub Actions. It:

1. installs the dependencies and runs the tests,
2. builds the app with PyInstaller and the installer with Inno Setup,
3. installs it silently, launches it, checks that it responds, and uninstalls it,
4. publishes `LongShot-Setup.exe` as a GitHub Release if that version hasn't been released yet.

To release a new version, change `AppVersion` in `installer/LongShot.iss` and the version in `app.py`, update `test_logic.py`, and push to `main`. The website's download button always points to the latest release.

## Project layout

| Path | What it is |
| --- | --- |
| `app.py` | Local server, capture jobs and dashboard API |
| `capture.py` | Browser and desktop capture and frame stitching |
| `native.py` | Windows floating controller, hotkeys and tray |
| `index.html`, `editor.html`, `editor.js` | Local dashboard and Studio |
| `web/` | Public website (download page and online Studio) |
| `extension/` | Optional Chrome companion extension |
| `installer/LongShot.iss` | Inno Setup installer script |
| `.github/workflows/windows.yml` | Build, test and release workflow |

## Contributing

Contributions are welcome.

1. **Report bugs and ideas** in [Issues](https://github.com/eagleLIRU/LongShot/issues). For bugs, include your Windows version, display scaling, monitor setup and the steps to reproduce.
2. **Send changes** as pull requests against `main`. Keep each pull request focused on one change.
3. **Run the tests** before opening a pull request. The Windows build workflow must pass.
4. **Keep LongShot local-first.** Don't add cloud uploads, accounts, analytics or telemetry.
5. **Respect the brand.** Keep LongShot red (`#D71920`) and the existing visual style.

## Known limitations

- The installer isn't code-signed yet.
- Multi-monitor setups and display scaling need more real-world testing.
- Automatic sticky-header removal, a selection magnifier and automatic updates aren't available yet.
- The Chrome companion isn't on the Chrome Web Store and doesn't yet connect to the desktop app.

## License

LongShot is free software under the [MIT License](LICENSE). By contributing, you agree that your contributions are licensed under the same terms.
