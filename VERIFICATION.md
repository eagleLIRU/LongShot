# Verification — 1.2.0

Passed in this environment: test_capture.py (2 tests, exact-pixel stitching and rejection of nonmatching frames); test_logic.py (1 test, HTTP flow with mocked browser engine, URL handling, history, cancellation); test_studio.py (1 real Chromium test covering load, crop, undo, redaction and downloaded PNG dimensions/pixels). Python compilation and JavaScript syntax checks passed.

Blocked: test_ui.py fails at browser navigation with ERR_BLOCKED_BY_ADMINISTRATOR. This does not establish that the production interface works. Windows floating controls, DPI/multiple monitors, installer build, active-tab Chrome extension, real website capture and deployment are not verified. Live desktop preview is wired but not tested on Windows.

Pending: reliable automatic sticky-header handling, selection magnifier, automatic sensitive-content detection, automatic clipboard, automatic updates, desktop integration with Chrome extension, direct PDF export (currently uses print), complete Windows verification, and code-signing. Existing capture engine is retained. No Supabase integration or actual hosting/deployment performed. The ZIP is a source package, not an installer.
