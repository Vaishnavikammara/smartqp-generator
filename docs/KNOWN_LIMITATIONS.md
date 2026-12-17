# Known limitations (honest list, 2026-11-15)

- **Next phase, not in this build:** SHAP and LIME explanations, the ethics module, the template engine and the diagram or graph editors. Questions can be flagged "diagram required", but SmartQP does not draw diagrams.
- **Live Gemini needs an API key.** No key is configured on this laptop, so every result in these documents was produced in offline mode (`SMARTQP_LLM_MODE=mock`). The live path is tested only with a fake client that returns valid and malformed JSON.
- **Offline question quality depends on the built-in examiner library**, which covers deep learning and image processing well. Other subjects use careful templates built from the confirmed topics and will read less naturally until faculty papers or a Gemini key are added.
- **No faculty-written sample papers were supplied**, so style agreement with real papers is not measured.
- **Scanned PDFs:** Tesseract is not installed here. The fallback chain is Tesseract, then RapidOCR, then a clear "could not be read" message. RapidOCR reading is tested only when it is installed (`pip install rapidocr-onnxruntime`); otherwise that test is skipped.
- **Set equivalence:** with three sets from a small module (4 topics), one Deep Learning slot can fall into a different Bloom band rather than repeat a concept. The validation shows this as a warning.
- **University name** is `Not Found` for both real plans because it appears only in a logo image. Faculty can type it in.
- **Legacy flat-text parser** is still the last-resort fallback and gives each module a CO by position.
- **OTP switch:** `SMARTQP_DISABLE_OTP=true` (set by the demo start scripts) removes the login OTP. Do not use it in production.
