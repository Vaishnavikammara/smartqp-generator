# Demo sprint progress

Deadline 23:00 (2026-11-15). Branch `demo-sprint`. Verify with `powershell -ExecutionPolicy Bypass -File scripts\verify.ps1`.

## Baseline (17:31)

| Check | Result |
|---|---|
| Backend tests | 4 passed, 1 failed (`test_e2e_flow`: `/api/auth/register` 405, endpoint removed before the sprint) |
| Frontend `tsc --noEmit` | clean |
| Frontend build | passes |
| Old extractor on real plans | Deep Learning modules 0/5, Image Processing modules 1/5 (`docs/BASELINE_EXTRACTION_REPORT.md`) |

## Checklist

| Item | Status | Evidence |
|---|---|---|
| Bootstrap: branch, backups, baseline docs | done | `backups/smartqp.*.db`, `docs/BASELINE.md`, `git log` |
| E1 Structure-preserving reader | done | `extraction/blocks.py` (DOCX body order, cells, spans, vMerge, headers; PDF blocks + `find_tables` + OCR fallback; TXT; DOC) |
| E2 Section classifier + section map | done | `extraction/sections.py`; `section_map` in the parse response |
| E3 Course details with value/source/location/confidence/status | done | `field_meta` in the response; 9/9 details on both real plans |
| E4 COs from outcomes table only | done | 5/5 on both plans; attainment table ignored |
| E5 Modules/topics/subtopics from content only | done | 100% P/R topics and subtopics on both plans |
| E6 Layout robustness fixtures | done (scanned PDF unverified, no Tesseract) | 6 synthetic fixtures pass in `docs/EXTRACTION_REPORT.md` |
| E7 Validation and confidence | done | CAI3400 M3 mismatch, NILL typo, lab content flagged |
| E8 Faculty confirmation UI + generation gate | done | `SyllabusReviewPanel.tsx` (fields/confidence, original document, section map, topic tree editor, lab panel, explicit checkbox); `test_syllabus_confirmation.py` (409 before confirm, 200 after, edited tree stored) |
| E9 Evaluation script and report | done | `scripts/eval_extraction.py` writes `docs/EXTRACTION_REPORT.md` |
| Q1 Syllabus-grounded context | done | engine reads confirmed `topic_tree_json`; module, CO and marks passed explicitly; topic grounding check |
| Q2 Faculty-style prompt | done (live untested: no key) | `engine.build_prompt` (examiner persona, marks guidance, banned stems, few-shots, strict JSON) through `llm.py` |
| Q3 Question types, numericals, diagram flag | done | library kinds; 19 verified numerical generators; `diagram_required` stored |
| Q4 Quality gate | done | `engine.gate`; `test_question_engine.py` (banned stem, off-module, length, similarity, concept, numerical recompute) |
| Q5 Bloom L1-L6 everywhere | done | `bloom.py`, `utils/bloom.ts`; settings, tags, edit, moderator, compare, exports, validator |
| Q6 Multi-set equivalence | done (one honest DL warning in 3-set run) | `quality.py` logs; `docs/QUESTION_QUALITY_REPORT.md` |
| Q7 Faculty review | done | edit (Bloom code), regenerate (engine), delete, reorder endpoint and buttons, export, submit modal; `test_demo_e2e.py` |
| Q8 Quality measurement | done | `scripts/eval_questions.py` writes the report; before/after in `DECISIONS.md` |
| D1 End-to-end test | done | `tests/test_demo_e2e.py::test_full_demo_flow` passes |
| D2 Regression: OTP, roles, tenant isolation, exports | done | `test_demo_e2e.py` (tenant, roles), exports in e2e and `test_smartqp.py` |
| D3 Documents | pending | |
| D4 Setup scripts | pending | |
| D5 Demo kit | pending | |
| D6 Rehearsal | pending | |

## Iteration log

- 17:50 `scripts\verify.ps1` gives `VERIFY: PASS` (16 backend tests passed, 1 skipped for OCR; tsc clean; build ok; health check ok).
- 17:56 verify PASS (18 passed, 1 skipped). Milestone 1 tagged demo-safe-1.
- 18:52 verify PASS (34 passed, 1 skipped). Milestone 2 tagged demo-safe-2.

