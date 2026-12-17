# SmartQP 10-minute demo script

## Before the demo (5 minutes earlier)

1. Start the app with OTP switched off (no code screens, no email sent). This sets the flag for this window only; `backend\.env` is not changed.

   ```
   powershell -ExecutionPolicy Bypass -File scripts\demo_start.ps1
   ```

   `run.bat`, `run_app.bat` and `run_dev.bat` also start with OTP off.
2. Open http://localhost:8000.
3. Demo logins (created by `scripts\seed_demo.py`; password in that file, or set `SMARTQP_DEMO_PASSWORD` before seeding):
   - Faculty: `demo.faculty` (both course plans already saved and confirmed)
   - Moderator: `demo.moderator` (use the Moderator tab on the login page)
   - Admin: your existing administrator account
4. Optional safety check without a browser: `venv\Scripts\python.exe scripts\rehearse.py` should print `PASS`.

## Walkthrough

| Minute | Click | Say |
|---|---|---|
| 0-1 | Log in as `demo.faculty` | "Faculty sign in. OTP is switched off for this demo; it stays on in normal use." |
| 1-3 | Create Paper, upload `tests\fixtures\course_plans\CAI3400_Image_Processing.docx` | "SmartQP reads the document's structure, not a flat text dump." |
| 3-5 | Step 2: show Validation, then "Original document", "Section map", "Extracted fields" | "Course code, credits, in-charge, 5 COs and 5 modules come from the right tables. Lesson plan, assessments and references are never used as modules. It flags that Module 3's title does not match its topics, and that the prerequisite says NILL. The 15 lab experiments are kept separate." |
| 5-6 | Edit one topic in the topic tree, tick the confirmation box, Confirm | "Generation is blocked until faculty confirm the syllabus. The confirmed structure becomes the source for questions." |
| 6-8 | Configure Part A 2 marks, Part B 5 marks, Part C 10 marks, 3 sets, Generate | "Each question is tied to a module, topic, CO and a Bloom code L1 to L6, with numericals computed and checked in Python." |
| 8-9 | Review: open a question, change Bloom to L4, move a question up, export PDF and DOCX | "Faculty keep full control: edit, regenerate, reorder, export." |
| 9-10 | Submit to Moderator; log in as `demo.moderator`, approve (the code is shown on screen in demo mode); admin sees it under approved papers | "Three-level workflow: faculty, moderator, admin." |

## If something fails

- No Gemini key or no network: nothing changes. The demo already runs in offline mode (`SMARTQP_LLM_MODE=mock`).
- Upload problem: use the saved plans (Create Paper, choose a saved course plan).
- App will not start: run `venv\Scripts\python.exe scripts\first_run_check.py` and follow the fixes it prints.
