# Blockers and needs

## Needs from client

- **Sample faculty-written question papers** for Deep Learning and Image Processing (put them in `tests/fixtures/faculty_papers/`). None were supplied, so few-shot examples are original ones written for this sprint, and style agreement against real papers cannot be measured yet.
- **Gemini API key** for the live-mode quality run. Live mode is wired up and falls back safely, but tonight's measured results are mock mode only unless a key is added to `backend/.env`.
- **University name** for the two plans (the documents carry it only in an image logo).
- Confirmation that the CAI3400 Module 3 title ("Image Compression and Representation for Analysis") is a copy error, since its content is segmentation and morphology.

## Environment

- **Tesseract OCR is not installed** on this machine. Scanned-PDF extraction is implemented (PyMuPDF render plus pytesseract) but not verified here. Install from https://github.com/UB-Mannheim/tesseract/wiki and re-run `scripts/eval_extraction.py`; the scanned fixture will be included automatically.

## Open failures

- None.
