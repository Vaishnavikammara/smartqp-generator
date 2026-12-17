import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, Query
from app.services.uniqueness import UniquenessEngine
from app.auth import get_current_user_optional
from app.models import User

router = APIRouter(prefix="/api/evaluation", tags=["Evaluation & Benchmarks"])

DATASET_PATH = Path(__file__).resolve().parent.parent.parent / "evaluation_dataset.json"


def _pair_scores(data: Dict[str, Any], engine: UniquenessEngine) -> Dict[str, float]:
    """Similarity of every labelled pair, scored the way generation scores a candidate against its pool:
    all labelled questions are compared together, so word weights come from the whole question set."""
    questions = data.get("labeled_questions", [])
    ids = [q["id"] for q in questions]
    texts = [q["question_text"] for q in questions]
    S = engine.similarity_matrix(texts)
    out = {}
    for p in data.get("labeled_pairs", []):
        if p["q1_id"] not in ids or p["q2_id"] not in ids:
            continue
        i, j = ids.index(p["q1_id"]), ids.index(p["q2_id"])
        out[p["pair_id"]] = 1.0 if i == j else round(float(S[i, j]), 4)
    return out


@router.get("/dataset")
def get_evaluation_dataset(current_user: Optional[User] = Depends(get_current_user_optional)):
    """Returns the evaluation dataset with labeled syllabus and question pairs."""
    if not DATASET_PATH.exists():
        return {"error": "Evaluation dataset not found"}
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


@router.get("/run-similarity-benchmark")
def run_similarity_benchmark(
    threshold: float = Query(0.80, ge=0.5, le=0.99),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    Evaluates duplicate detection performance across the labeled question pairs
    using the configured cosine similarity threshold.
    """
    if not DATASET_PATH.exists():
        return {"error": "Evaluation dataset not found"}

    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    questions_map = {q["id"]: q for q in data.get("labeled_questions", [])}
    pairs = data.get("labeled_pairs", [])

    engine = UniquenessEngine(threshold=threshold)
    scores = _pair_scores(data, engine)
    results = []
    correct_predictions = 0
    duplicates_found = 0
    tp = fp = tn = fn = 0

    for p in pairs:
        q1 = questions_map.get(p["q1_id"])
        q2 = questions_map.get(p["q2_id"])
        if not q1 or not q2:
            continue

        score = scores[p["pair_id"]]
        predicted_dup = score >= threshold
        expected_dup = p["expected_duplicate"]
        is_correct = (predicted_dup == expected_dup)

        if predicted_dup:
            duplicates_found += 1

        if is_correct:
            correct_predictions += 1

        if predicted_dup and expected_dup:
            tp += 1
        elif predicted_dup and not expected_dup:
            fp += 1
        elif not predicted_dup and not expected_dup:
            tn += 1
        else:
            fn += 1

        results.append({
            "pair_id": p["pair_id"],
            "q1": q1["question_text"],
            "q2": q2["question_text"],
            "similarity_score": score,
            "threshold": threshold,
            "predicted_duplicate": predicted_dup,
            "expected_duplicate": expected_dup,
            "is_correct": is_correct,
            "reason": p.get("reason", "")
        })

    total_pairs = len(pairs)
    accuracy = (correct_predictions / total_pairs) * 100 if total_pairs else 0.0
    precision = (tp / (tp + fp)) * 100 if (tp + fp) > 0 else 0.0
    recall = (tp / (tp + fn)) * 100 if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0

    return {
        "tested_threshold": threshold,
        "total_pairs": total_pairs,
        "correct_predictions": correct_predictions,
        "duplicates_found": duplicates_found,
        "accuracy_percent": round(accuracy, 2),
        "precision_percent": round(precision, 2),
        "recall_percent": round(recall, 2),
        "f1_score": round(f1 / 100.0, 4),
        "benchmark_results": results
    }


@router.get("/threshold-matrix")
def get_threshold_matrix(current_user: Optional[User] = Depends(get_current_user_optional)):
    """
    Evaluates duplicate detection across standard thresholds:
    [0.50, 0.60, 0.70, 0.80, 0.85, 0.90, 0.95] for Table 5.3.
    """
    if not DATASET_PATH.exists():
        return {"error": "Evaluation dataset not found"}

    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    questions_map = {q["id"]: q for q in data.get("labeled_questions", [])}
    pairs = data.get("labeled_pairs", [])

    thresholds = [0.50, 0.60, 0.70, 0.78, 0.80, 0.85, 0.90, 0.95]   # 0.78 = threshold used during generation
    matrix = []

    # Precompute pairwise similarity scores
    engine = UniquenessEngine(threshold=0.80)
    scores = _pair_scores(data, engine)
    pair_scores = [(p["pair_id"], scores[p["pair_id"]], p["expected_duplicate"]) for p in pairs if p["pair_id"] in scores]

    total = len(pair_scores)

    for th in thresholds:
        correct = 0
        dups_found = 0
        tp = fp = tn = fn = 0
        for pid, score, exp in pair_scores:
            pred = (score >= th)
            if pred:
                dups_found += 1
            if pred == exp:
                correct += 1
            if pred and exp:
                tp += 1
            elif pred and not exp:
                fp += 1
            elif not pred and not exp:
                tn += 1
            else:
                fn += 1

        acc = (correct / total) * 100 if total else 0.0
        prec = (tp / (tp + fp)) * 100 if (tp + fp) > 0 else 0.0
        rec = (tp / (tp + fn)) * 100 if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec) / (prec + rec) if (prec + rec) > 0 else 0.0

        matrix.append({
            "threshold": th,
            "accuracy_percent": round(acc, 1),
            "duplicates_found": dups_found,
            "precision_percent": round(prec, 1),
            "recall_percent": round(rec, 1),
            "f1_score": round(f1 / 100.0, 2)
        })

    return {
        "total_pairs": total,
        "table_5_3": matrix
    }
