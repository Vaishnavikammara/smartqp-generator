# Decisions log (demo sprint)

Format: decision, reason, consequence.

1. **Work in `W:\SmartQP_Work`; `W:\SmartQP_Complete_Project` left untouched.** Per the brief. The working copy was made with robocopy, and both course plans were copied into `tests/fixtures/course_plans/` with simpler names.
2. **No git repo existed.** Ran `git init`, extended `.gitignore` (node_modules, .env, *.db, backups, papers, uploads, dist, non-product research files), committed the untouched code on `baseline`, and branched `demo-sprint`. Repo-local identity only; no remote is configured and nothing is pushed.
3. **Python 3.10 venv instead of the default 3.15 beta.** The 3.15 interpreter is a beta, and several pinned packages have no wheels for it. `setup.bat` will be updated to prefer 3.10 to 3.12 (see D4).
4. **New extraction package `backend/app/services/extraction/` instead of rewriting `doc_parser.py`.** The old parser stays as the last-resort fallback (rule E1). The new pipeline is: typed blocks (`blocks.py`), then the section classifier (`sections.py`), then field, CO, module and topic extraction plus validation (`course_plan.py`, `topics.py`), then a compatibility adapter (`adapter.py`) that keeps the response shape the frontend already uses.
5. **Course content table is the only source of modules.** The lesson plan is read only to cross-check titles and to take per-module CO tags. Rows that look like assessments are skipped when collecting those tags, so a Mid-Term row does not map CO1 onto Module 2.
6. **Topic splitting rules** (documented in `topics.py`): a strong delimiter (line break, `;`, bullet, ` ,`, `,` followed by 2+ spaces) separates topics; `Topic: a, b` gives subtopics; a bare `Label:` line makes the following lines its subtopics; a comma list without a colon stays one topic unless every piece is a capitalised multi-word phrase; `smoothing and sharpening filters` expands to two subtopics. A missing line break such as "color models Image acquisition" is split and reported as a layout note.
7. **Module title vs content mismatch (CAI3400 Module 3)** is detected generically: distinctive title keywords (generic words such as image, analysis and introduction are ignored) must appear in the module's topics. It becomes a warning for faculty review. Nothing is renamed or merged.
8. **"NILL" prerequisite is kept as written** and flagged `needs_review` with a note.
9. **University name is `Not Found` for both real plans.** The documents name the school and department only (the university appears in an image logo). `institute_name` (used on paper headers) falls back to the school name. Faculty can type the university in the confirm step.
10. **Missing numeric fields (credits, L-T-P) are 0 and listed in `missing_fields`**, not defaulted to 3-0-0-3. Field-level status `not_found` is shown to faculty.
11. **Legacy parser fabrication removed.** Invented COs (from module names or generic) and default academic values are gone. Legacy per-module `CO{n}` tags remain in the fallback path only (documented in KNOWN_LIMITATIONS).
12. **Confirmation gate.** New nullable column `subject_course_plans.syllabus_confirmed`. Saving from the upload flow without `confirmed: true` stores `False`, and `/api/papers/generate` then returns 409. `NULL` (legacy records and subjects created through `POST /api/subjects`) is treated as confirmed, so existing saved plans and the existing API keep working.
13. **All schema changes are additive** (new nullable columns added with `ALTER TABLE ADD COLUMN` in the existing `run_db_migrations`). No drops or renames.
14. **LLM wrapper `app/services/llm.py`.** `SMARTQP_LLM_MODE=mock` makes `GeminiClient.is_configured()` return False everywhere, so no network call happens and all paths use deterministic logic. `live` or unset uses Gemini when a key exists; malformed or failed replies return None and are logged.
15. **Tests never send email.** `tests/conftest.py` blanks every mail and SMS key before the app is imported, blocks `smtplib` and the gateway senders, and fixes the OTP to a known value by patching `otp_service.generate_otp`. This is test-only.
16. **Stale e2e test repaired, not weakened.** `test_e2e_flow.py` now logs in through admin-created account plus OTP (the current flow) instead of the removed `/api/auth/register`. All its original assertions remain.
17. **Restored `POST /api/subjects/{id}/modules/manual` and `/modules/upload`.** The frontend client still calls them and the e2e test needs them; they were missing from the router.
18. **Scanned PDF:** Tesseract is not installed on this laptop, so the OCR path cannot be proven here. The scanned fixture is skipped by the golden test, and a separate test checks that a scanned PDF without OCR fails cleanly (HTTP 422) rather than crashing.
19. **Baseline measured from a git worktree of `baseline`** (`backups/baseline_src`) so the "before" numbers come from untouched code.

## Milestone 2 (questions)

20. **New package `app/services/questions/`** (engine, examiner library, numericals, Bloom, quality report) instead of rewriting `generator.py`. The generator keeps its loops, sets, choice pairs and persistence; its Gemini and fallback calls now go through `QuestionEngine`. The old template functions remain in the file, unused, for rollback.
21. **Mock-mode quality comes from an examiner library**, not string templates: about 100 topic patterns for deep learning and image processing, written as an examiner would set them (original examples, since no faculty papers were supplied). A library question is used only when it shares a distinctive term with the confirmed topic (grounding check), so "CNN" in "CNN Architectures overview" does not pull in a pooling question.
22. **Numericals are generated with data and answers computed in Python** and checked by an independent recomputation: convolution and pooling sizes, CNN pipeline shapes and parameters, gradient descent, momentum, Adam, backprop, batch normalisation, RNN steps, cross-entropy, histogram equalisation, Otsu, median filter, Sobel, GLCM, rotation, IoU, storage and compression ratio. Convolution data is drawn only from integer-output combinations with padding at most F/2.
23. **Bloom is classified by cognitive demand** from the command words (highest demand wins) with marks taken into account ("differentiate briefly" at 2 marks is L2, at 5 or more marks L4). Numericals are L3 unless they also ask for evaluation or design. Code, name and a one-line reason are stored per question. The category's Bloom level is the target; actual vs target is reported, not forced.
24. **Set equivalence is enforced per slot**: the first set fixes a signature for each slot and later sets must stay in the same Bloom band (L1-L2, L3-L4, L5-L6); exact codes are reported as well. Banding was chosen because forcing identical codes pushed the engine onto generic templates. When a module's syllabus cannot supply another distinct concept in that band, the engine keeps the concept unique and the validation reports a warning instead of repeating a concept.
25. **Course Outcome per question** comes from the module's confirmed CO mapping (taken from the lesson plan), otherwise the CO whose wording best matches the topic, otherwise the category's CO. The wizard's default category CO (Part A = CO1) no longer overrides the module; previously every Part A question was tagged CO1.
26. **Banned stems** include the old generator's repeated openings ("Explain the importance of", "Explain the working principle and underlying concepts", "State its primary significance", "Critically analyze", "Describe the architectural workflow", "Write a note on", "Discuss in detail", "What do you mean by").
27. **Reorder** is a new endpoint `POST /api/papers/questions/{id}/move` that swaps question numbers, so either/or alternatives move together.
28. **Bloom codes in exports and UI**: exports print L1 to L6 (previously the first four letters of the name, such as "Reme"); dropdowns show "L3 Apply" while still sending the names the backend has always accepted.
29. **Line endings**: Python edits on Windows had turned LF files into CRLF. All touched files were normalised back to LF and `.gitattributes` now pins endings.

### Question quality, before and after (mock mode, same confirmed syllabus)

| Measure | Old fallback generator | New engine |
|---|---|---|
| Banned or filler stems | 15 of 30 sampled (DL), 15 of 30 (IP) | 0 of 63 (DL), 0 of 63 (IP) |
| Distinct 4-word openings | 10 of 30 (DL), 16 of 30 (IP) | 61 of 63 (DL) at the latest run |
| Most repeated opening | "list any four key" x5; "explain the working principle" x5 | "what is the purpose" x2 |
| Near-duplicate pairs across 3 sets | not measured | 0 |
| Module and CO coverage per set | not enforced | 5/5 and 5/5 in every set |
| Bloom tags | names only, often not matching the question | L1 to L6 code, name and reason from the question text |

### Generic or wrong questions found by reading the output, and what changed

Read in full: all 126 questions of the latest run (both courses, three sets each) plus earlier runs.
- "Define Weight Initialization Strategies: Xavier. State its primary significance in Deep Learning." (old generator): replaced by the engine; stems banned.
- "Define use Cases in Image Classification as used in ...": topic-shape rules; "Use cases in X" and "Applications of X" now become application questions.
- "Why is batch Normalization needed in optimization, Regularization & Model Improvement?": casing fixed (acronyms and proper nouns kept, other words lower case) and the module-name filler removed.
- "Compare vanilla, denoising and sparse ...": single-word subtopics now get the head noun ("vanilla autoencoders").
- "List any two applications of biomedical imaging, satellite image analysis, and industrial automation.": list-shaped topics now produce "Give one example of a task in each of ...".
- "Define image generation using GANs ...": "X using Y" topics now ask about the role of Y in X.
- A pooling-layer question under IP Module 5 and a convolution numerical under IP Module 1 were off-topic: fixed by the topic grounding check (17 such candidates rejected in one run).
- "Explain how AI-based super-resolution differs from CNN architectures": sibling comparisons are now only made between related topics.
- "Analyse the underlying assumptions of ..." appeared four times: added a stem-variety penalty and authentic L3-L4 long answers (architecture and detector comparisons, learning-curve analysis, Adam and backprop numericals).
- "Define attention mechanism." (3-word fallback): short-answer templates now meet the 2-mark length rule.
Remaining items to review are listed in `docs/QUESTION_QUALITY_REPORT.md` under "Questions matching generic patterns".
