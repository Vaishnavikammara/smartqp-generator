# Setup on Windows

1. Install Python 3.10, 3.11 or 3.12 (python.org, tick "Add to PATH") and Node.js 18 or later (optional; the built UI is included).
2. Double-click `setup.bat`. It picks Python 3.12, 3.11 or 3.10 through the `py` launcher, creates `venv\`, installs `requirements.txt` (including RapidOCR for scanned PDFs) and builds the UI.
3. Copy `backend\.env.example` to `backend\.env` and fill in what you need. A Gemini key is optional.
4. Check everything: `venv\Scripts\python.exe scripts\first_run_check.py`.
5. Optional demo data: `venv\Scripts\python.exe scripts\seed_demo.py`.
6. Start: `run.bat` (OTP off, see below) or `scripts\demo_start.ps1`. Open http://localhost:8000.

## Scanned PDFs (optional, faster OCR)

```
winget install UB-Mannheim.TesseractOCR
```

Without Tesseract, SmartQP uses RapidOCR (installed by `setup.bat`); if neither can read a file the upload shows a clear message.

## OTP

`SMARTQP_DISABLE_OTP` defaults to off in code. `run.bat`, `run_app.bat`, `run_dev.bat` and `scripts\demo_start.ps1` set it to `true` for their own process only, so logins skip OTP and no email is sent. To use OTP, start the server another way (for example `start.ps1`).

## Tests

`powershell -ExecutionPolicy Bypass -File scripts\verify.ps1` runs the backend tests offline, the frontend type check and build, and a startup smoke test, then prints `VERIFY: PASS` or `VERIFY: FAIL <reason>`.
