# SHAP analysis in the Moderator Portal

## What the moderator sees

Pending Submissions has a **Generate SHAP Analysis** button beside every paper. It analyses that paper's current content (the latest revision) and opens the report at `/moderator/shap-reports/<id>`. The report contains:

* the predicted quality score, the rubric score, the base value and a grade
* SHAP feature importance for the paper (blue raises the score, orange lowers it), with a table view
* recommendations: missing modules, topics and COs, CO-Bloom violations, Bloom and difficulty imbalance, marks problems, near-duplicate questions, weakly grounded questions, low diversity
* coverage and distribution charts (Bloom, CO, module, difficulty, kind, marks)
* a SHAP summary plot across all questions
* a SHAP explanation for each question
* model cards and earlier reports for the same paper
* PDF download

Every report is stored in `shap_analysis_reports`, linked to `paper_id` and `revision_id`.

## What SHAP explains (and what it does not)

SHAP explains two models that SmartQP itself runs. It does **not** explain Gemini, and it does not interpret how questions were generated. The scores are AI evaluation estimates, not verified measurements.

| Model | Input | Output |
|---|---|---|
| Paper Quality Model | 13 features measured on the paper: module, topic and CO coverage; CO-Bloom alignment; L3-L4 marks share; questions above L4; difficulty balance; marks totals; marks-Bloom fit; highest similarity; near-duplicate rate; question-type diversity; syllabus relevance | 0-100 |
| Question Quality Model | 10 features per question: syllabus term overlap; Bloom level; within the CO's level; marks-Bloom fit; length fit; clear command verb; similarity within the set and to other sets; numerical data given; figure consistency | 0-100 |

Both are scikit-learn `GradientBoostingRegressor`s (350 trees, depth 3) trained on 4,000 seeded samples of the feature space. The labels come from the published rubric in `backend/app/services/shap_analysis.py` (`RUBRIC_PAPER`, `RUBRIC_QUESTION`), which gives each feature a weight and an ideal range. Hold-out R² and MAE appear on the model card. Trained models are cached in `backend/app/ml_models/`. The cache file name contains a hash of the rubric, so changing the rubric retrains the models automatically.

SHAP values come from `shap.TreeExplainer` with interventional perturbation over 150 background rows. For every report, the code checks that base value + Σ SHAP = prediction and stores the error. If the `shap` package is missing, the same values are computed by exact Shapley enumeration. `tests/test_shap_analysis.py` checks that both methods agree to 1e-6.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/moderator/papers/{paper_id}/shap-analysis` | Analyse the paper and store a report |
| GET | `/api/moderator/papers/{paper_id}/shap-analysis` | List the reports for a paper |
| GET | `/api/moderator/shap-reports/{report_id}` | Full report JSON |
| GET | `/api/moderator/shap-reports/{report_id}/pdf` | Report as a PDF |
| GET | `/api/moderator/shap-model` | Model cards |

All of these endpoints require the moderator role.
