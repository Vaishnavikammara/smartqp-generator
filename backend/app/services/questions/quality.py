"""Set-equivalence and Bloom-distribution reporting added to the paper validation result."""
from __future__ import annotations

import json
from collections import Counter
from typing import Any, Dict, List

from . import bloom


def _set_profile(questions) -> Dict[str, Any]:
    return {
        "marks": sum(q.marks for q in questions),
        "count": len(questions),
        "modules": dict(Counter(q.module_name for q in questions)),
        "cos": dict(Counter(q.co_level or "-" for q in questions)),
        "bloom": dict(Counter((q.bloom_code or bloom.to_code(q.bloom_level) or "-") for q in questions)),
        "bloom_band": dict(Counter(bloom.band(q.bloom_code or bloom.to_code(q.bloom_level)) for q in questions)),
        "difficulty": dict(Counter(q.difficulty or "-" for q in questions)),
        "topics": [q.topic or q.syllabus_reference or "" for q in questions],
        "diagram_questions": sum(1 for q in questions if q.diagram_required),
    }


def equivalence_and_bloom_logs(db, created_sets, categories) -> List[Dict[str, Any]]:
    from app.models import Question

    profiles = {}
    for s in created_sets:
        qs = db.query(Question).filter(Question.set_id == s.id).all()
        profiles[s.set_label] = _set_profile(qs)
    logs: List[Dict[str, Any]] = []
    if not profiles:
        return logs

    labels = list(profiles)
    ref = profiles[labels[0]]
    mismatches = []
    for lab in labels[1:]:
        p = profiles[lab]
        for key in ("marks", "count", "modules", "cos", "bloom_band", "difficulty"):
            if p[key] != ref[key]:
                mismatches.append(f"{lab} differs from {labels[0]} on {key}: {p[key]} vs {ref[key]}")
    topic_sets = {lab: Counter(t for t in p["topics"] if t) for lab, p in profiles.items()}
    repeated = []
    for i, a in enumerate(labels):
        for b in labels[i + 1:]:
            common = set(topic_sets[a]) & set(topic_sets[b])
            if common:
                repeated.append(f"{a}/{b}: {len(common)} shared topic(s)")
    status = "passed" if not mismatches else "warning"
    msg = (f"{len(labels)} set(s) compared on marks, question count, module coverage, CO spread, Bloom band spread "
           f"(L1-L2, L3-L4, L5-L6) and "
           f"difficulty: {'all match' if not mismatches else str(len(mismatches)) + ' difference(s)'}. "
           f"Topic overlap across sets: {'; '.join(repeated) if repeated else 'none'}.")
    logs.append({"rule_name": "Set Equivalence", "status": status, "message": msg,
                 "details_json": json.dumps({"profiles": profiles, "mismatches": mismatches, "topic_overlap": repeated})})

    # Bloom target vs actual (per set, by question count)
    target = Counter()
    for c in categories:
        code = bloom.to_code(c.get("bloom_level"))
        if code:
            target[code] += int(c.get("num_questions") or 0)
    actual = Counter(ref["bloom"])
    total_t = sum(target.values()) or 1
    total_a = sum(actual.values()) or 1
    rows = []
    for code in bloom.LEVELS:
        if target.get(code) or actual.get(code):
            rows.append(f"{code}: target {100 * target.get(code, 0) / total_t:.0f}% / actual {100 * actual.get(code, 0) / total_a:.0f}%")
    drift = sum(abs(target.get(c, 0) / total_t - actual.get(c, 0) / total_a) for c in bloom.LEVELS) / 2
    logs.append({"rule_name": "Bloom Distribution (L1-L6)", "status": "passed" if drift <= 0.35 else "warning",
                 "message": "; ".join(rows) + f". Distribution difference {drift * 100:.0f}%.",
                 "details_json": json.dumps({"target": dict(target), "actual": dict(actual), "difference": round(drift, 3)})})
    return logs
