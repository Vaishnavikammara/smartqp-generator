# Baseline: how extraction and generation worked before the demo sprint

Recorded 2026-11-15 from the untouched code (git branch `baseline`).

## Extraction (`backend/app/services/doc_parser.py`)

1. `extract_text_from_file` turns every format (DOCX, PDF, PPTX, TXT, DOC) into **one flat string**. DOCX tables are written as `cell | cell | cell` lines, so cell boundaries, merged cells and paragraphs inside a cell are lost.
2. `parse_course_plan_metadata(text)` runs a chain of regex strategies over that string:
   - Tier 1 reads modules from the **lesson-plan table** ("Table 3"), not from the course content.
   - Tiers 2 to 6 try Unit/Module headings, CO-grouped questions, numbered colon lists, a "Course Content" colon match, an LLM pass and finally "dynamic topic chunking".
3. Fabrication paths:
   - If fewer COs than modules were found, it **created COs from module names** ("Understand, analyze, and apply core principles ... in <module>").
   - If no COs were found, it **invented four generic COs**.
   - Defaults were filled in silently: academic year 2025-2026, credits 3, L-T-P 3-0-0, contact hours 45, examination name.
   - Each module was given `CO{n}` by position, whatever the document said.

### Observed failures on the two real plans (`docs/BASELINE_EXTRACTION_REPORT.md`, raw output in `docs/BASELINE_EXTRACTION.json`)

| Plan | COs | Modules | Topics | Main problems |
|---|---|---|---|---|
| CAI2502 Deep Learning | 10 extracted (5 real + 5 duplicates from the attainment table) | 0 of 5 correct | 42% recall, 13% precision | Module names were glued lesson-plan rows ("Foundations of Deep Learning \| Introduction ... \| : Ch. 1 ..."); schedule rows with dates ("01: Foundations ... \| 06-08-2026 \| 02-09-2026 \| 10") became modules; Continuous Assessment, Mid-Term and session rows leaked into topics; in-charge, prerequisite and department missed |
| CAI3400 Image Processing | 5 | 1 of 5 correct | 0% | The table header row "Number \| Module Name \| Number of Sessions" became a module; lesson-plan session rows (S7, S8 ...) became module names; contact hours reported as the 45 default instead of 60; semester read as "SEMESTER"; no lab separation; Module 3 title mismatch not detected |

Synthetic layouts (paragraph modules, Unit I style, dates and references, merged cells, TXT, text PDF) also failed on topics and, for most, on modules.

## Generation (`generator.py`, `gemini_client.py`, `rag_engine.py`, `validator.py`)

- `QuestionGenerator.generate_paper` loops sets, then categories, then modules. With a Gemini key it asks `GeminiClient.generate_questions_for_batch` for a batch; otherwise it uses a large template fallback (`_create_fallback_questions`).
- Grounding context is RAG over module chunks (`RAGEngine`), keyed by module name, built from whatever text the module holds.
- Uniqueness uses TF-IDF, Jaccard and embeddings (`uniqueness.py`), but only against text similarity, so the same concept asked in different words passes.
- Bloom levels are stored as names (Remember, Apply ...) with no L1 to L6 code or reason.
- No quality gate for banned stems, marks fit, off-syllabus content or numerical consistency.
- Generation does not require faculty confirmation of the extracted syllabus.

## Other baseline findings

- Backend tests: 4 passed, 1 failed. `tests/test_e2e_flow.py` called `/api/auth/register` (removed when admin-created accounts and email OTP were introduced) and `/api/subjects/{id}/modules/manual` (removed from the router while the frontend client still calls it).
- Frontend: `tsc --noEmit` clean, `npm run build` succeeds.
- The wizard sent only `modules.slice(0, 5)` when generating, silently dropping modules 6 and above.
