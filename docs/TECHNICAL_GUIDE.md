# SmartQP technical guide (demo sprint changes)

Stack: React + TypeScript (Vite) frontend served from `frontend/dist`; FastAPI + SQLAlchemy backend (`backend/app`); SQLite by default.

## Extraction pipeline (`backend/app/services/extraction/`)

1. `blocks.py` reads the document in order into typed blocks: heading, paragraph, list item, table (cells with paragraphs, spans, vertical merges). DOCX via the XML body and page headers; PDF via PyMuPDF text blocks and `find_tables`, with OCR for image-only pages (Tesseract, then RapidOCR); TXT with pipe/tab tables; DOC through the old text reader.
2. `sections.py` labels every block (course info, prerequisites, description, objectives, outcomes, PO/PSO mapping, content, lab, lesson plan, assessment, references, other) from headings, table captions and table headers. Ambiguous headings can go to the LLM wrapper in live mode.
3. `course_plan.py` extracts details (value, source text, location, confidence, status), COs from the outcomes section only, modules from the content section only (table or Module/Unit headings), lab items separately, references, lesson-plan CO tags (assessment rows skipped) and validation issues. `topics.py` splits content into topics and subtopics.
4. `adapter.py` maps the result to the response the frontend already uses and adds `field_meta`, `section_map`, `validation`, `document_blocks`, `lab_content` and per-module `topic_tree`. The old `doc_parser.parse_course_plan_metadata` is the last resort; it no longer invents COs or default credits.

Measured by `scripts/eval_extraction.py` (`docs/EXTRACTION_REPORT.md`): both real plans 100% precision and recall for COs, modules, topics and subtopics, details 9/9; six synthetic layouts pass; the old parser scored 0/5 and 1/5 modules (`docs/BASELINE_EXTRACTION_REPORT.md`).

## Generation pipeline (`backend/app/services/questions/`)

- `engine.py` picks topics from the confirmed `topic_tree_json`, builds candidates (live LLM through `llm.py`, examiner library `library.py`, Python-verified numericals `numericals.py`, templates), scores them by Bloom target, topic use and variety, and passes them through a quality gate (banned stems, length by marks, module and topic grounding, TF-IDF/Jaccard similarity, concept overlap, numerical recomputation). Later sets follow the first set's Bloom band per slot.
- `bloom.py` classifies L1 to L6 with a reason. `quality.py` adds "Set Equivalence" and "Bloom Distribution (L1-L6)" to the paper's validation.
- `generator.py` keeps its set and choice loops and persistence, and calls the engine.

## LLM and switches

- `SMARTQP_LLM_MODE=mock|live` (`app/services/llm.py`): mock never calls the network; live uses Gemini and falls back on any failed or malformed reply.
- `SMARTQP_DISABLE_OTP=true`: login returns the JWT directly for all portals and no email is sent. Default off.

## Data model (additive only)

- `subject_course_plans`: `syllabus_confirmed` (NULL = legacy, treated as confirmed), `confirmed_at`, `confirmed_structure_json`, `extraction_report_json`.
- `modules`: `topic_tree_json`, `co_mapping`.
- `questions`: `bloom_code`, `bloom_reason`, `diagram_required`, `topic`, `question_kind`, `answer_points`.

New endpoints: `POST /api/subjects/{id}/modules/manual` and `/modules/upload` (restored), `POST /api/papers/questions/{id}/move`. `POST /api/papers/generate` returns 409 for an unconfirmed upload.

## Tests

`scripts/verify.ps1` (also `verify.sh`). `scripts/rehearse.py` runs the full demo flow through the API. `scripts/eval_questions.py` writes `docs/QUESTION_QUALITY_REPORT.md`.
