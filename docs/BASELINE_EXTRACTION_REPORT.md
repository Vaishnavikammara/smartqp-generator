# Baseline (legacy parser) report

Generated 2026-11-15 17:46 by `scripts/eval_extraction.py --legacy`.

Targets: COs and modules 100% precision and recall on both real plans, topics recall at least 90%.

| Fixture | COs P/R | Modules P/R | Topics P/R | Subtopics P/R | Details | Forbidden hits | Result |
|---|---|---|---|---|---|---|---|
| CAI2502_Deep_Learning.docx | 50.0% / 100.0% | 0.0% / 0.0% | 12.8% / 42.4% | 0.0% / 0.0% | 5/9 | Continuous Assessment, Mid-Term, Midterm, Session, Program Integration | FAIL |
| CAI3400_Image_Processing.docx | 100.0% / 100.0% | 20.0% / 20.0% | 0.0% / 0.0% | 0.0% / 0.0% | 3/9 | Number of Sessions, Experiment | FAIL |
| syn_dates_refs.docx | 100.0% / 100.0% | 0.0% / 0.0% | 0.0% / 0.0% | 0.0% / 0.0% | 4/5 | 05-08-2026, Continuous Assessment, Mid-Term, End-Term, Sedgewick, Knuth | FAIL |
| syn_merged_cells.docx | 100.0% / 100.0% | 0.0% / 0.0% | 5.6% / 9.1% | 0.0% / 0.0% | 3/4 | none | FAIL |
| syn_paragraph_modules.docx | 100.0% / 100.0% | 100.0% / 100.0% | 0.0% / 0.0% | 0.0% / 0.0% | 4/5 | none | FAIL |
| syn_plain.txt | 100.0% / 100.0% | 100.0% / 100.0% | 45.5% / 45.5% | 0.0% / 0.0% | 3/4 | none | FAIL |
| syn_scanned.pdf | - | - | - | - | - | - | SKIPPED: Tesseract OCR not installed on this machine |
| syn_text.pdf | 100.0% / 100.0% | 100.0% / 100.0% | 45.5% / 45.5% | 0.0% / 0.0% | 3/4 | none | FAIL |
| syn_unit_roman.docx | 100.0% / 100.0% | 100.0% / 75.0% | 36.4% / 36.4% | 0.0% / 0.0% | 4/5 | Weiss, Pearson | FAIL |

## Notes

- CAI2502_Deep_Learning.docx: detail mismatch, course_in_charge: expected 'Ms. Priyanki Dutta', got 'None'
- CAI2502_Deep_Learning.docx: detail mismatch, prerequisites: expected 'CAI2500', got 'None'
- CAI2502_Deep_Learning.docx: detail mismatch, academic_year: expected '2026-27 ODD', got '2026-27'
- CAI2502_Deep_Learning.docx: detail mismatch, department: expected 'Department of Artificial Intelligence and Robotics', got 'None'
- CAI3400_Image_Processing.docx: detail mismatch, contact_hours: expected '60', got '45'
- CAI3400_Image_Processing.docx: detail mismatch, course_in_charge: expected 'Dr. Yamanappa', got 'None'
- CAI3400_Image_Processing.docx: detail mismatch, prerequisites: expected 'NILL', got 'None'
- CAI3400_Image_Processing.docx: detail mismatch, semester: expected 'V/III', got 'SEMESTER'
- CAI3400_Image_Processing.docx: detail mismatch, academic_year: expected '2026-27 ODD', got '2026-27'
- CAI3400_Image_Processing.docx: detail mismatch, department: expected 'Department of Artificial Intelligence and Robotics', got 'None'
- CAI3400_Image_Processing.docx: expected validation warning not raised: title_content_mismatch:module_3
- CAI3400_Image_Processing.docx: expected validation warning not raised: possible_typo:prerequisites
- CAI3400_Image_Processing.docx: expected validation warning not raised: lab_content_present:lab
- CAI3400_Image_Processing.docx: lab item count differs from golden
- syn_dates_refs.docx: detail mismatch, course_in_charge: expected 'Dr. A. Example', got 'None'
- syn_merged_cells.docx: detail mismatch, credits: expected '3-1-0-4', got '3-0-0-3'
- syn_paragraph_modules.docx: detail mismatch, course_in_charge: expected 'Dr. A. Example', got 'None'
- syn_plain.txt: detail mismatch, credits: expected '3-1-0-4', got '3-0-0-3'
- syn_text.pdf: detail mismatch, credits: expected '3-1-0-4', got '3-0-0-3'
- syn_unit_roman.docx: detail mismatch, course_in_charge: expected 'Dr. A. Example', got 'None'

Real course plans meet target: **NO**
All evaluated fixtures meet target: **NO**
