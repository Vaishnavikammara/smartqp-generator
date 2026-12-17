import os
import shutil
import uuid
import json
from pathlib import Path
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Body, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User, SubjectCoursePlan, Module, ModuleChunk
from app.schemas import SubjectCreate, SubjectOut, ModuleOut, ModuleUpdate
from app.auth import get_current_user, get_current_user_optional
from app.config import UPLOAD_DIR, ALLOWED_EXTENSIONS, MAX_FILE_SIZE_MB
from app.services.doc_parser import (
    extract_text_from_file, chunk_text, parse_course_plan_metadata, sanitize_technical_topic, DocumentProcessingError
)

DEFAULT_ASSESSMENT_COLUMNS = ["CA1", "Mid Term", "CA2", "CA3", "End Term"]

DEFAULT_ASSESSMENT_MODULE_MAPPING = {
    "CA1": [1],
    "Mid Term": [1, 2],
    "CA2": [3],
    "CA3": [4],
    "End Term": "all"
}

def get_permitted_module_numbers(
    assessment_type: Optional[str],
    mapping: Optional[Dict[str, Any]] = None,
    all_module_numbers: Optional[List[int]] = None
) -> List[int]:
    all_nums = all_module_numbers or [1, 2, 3, 4, 5, 6]
    if not assessment_type:
        return all_nums
    
    current_map = dict(DEFAULT_ASSESSMENT_MODULE_MAPPING)
    if mapping and isinstance(mapping, dict):
        for k, v in mapping.items():
            current_map[k] = v
            
    matched_key = None
    for k in current_map.keys():
        if k.lower() in assessment_type.lower() or assessment_type.lower() in k.lower():
            matched_key = k
            break
            
    if not matched_key:
        at_lower = assessment_type.lower()
        if "ca1" in at_lower:
            matched_key = "CA1"
        elif "mid" in at_lower:
            matched_key = "Mid Term"
        elif "ca2" in at_lower:
            matched_key = "CA2"
        elif "ca3" in at_lower:
            matched_key = "CA3"
        elif "end" in at_lower:
            matched_key = "End Term"
            
    val = current_map.get(matched_key, "all") if matched_key else "all"
    if val == "all" or val == ["all"] or not val:
        return all_nums
    if isinstance(val, list):
        filtered = [int(x) for x in val if str(x).isdigit()]
        return filtered if filtered else all_nums
    return all_nums

DEFAULT_CO_MARKS_5 = {
    "CO1": {"CA1": 15, "Mid Term": 25, "CA2": 0, "CA3": 0, "End Term": 0},
    "CO2": {"CA1": 0, "Mid Term": 25, "CA2": 0, "CA3": 0, "End Term": 15},
    "CO3": {"CA1": 0, "Mid Term": 0, "CA2": 15, "CA3": 0, "End Term": 25},
    "CO4": {"CA1": 0, "Mid Term": 0, "CA2": 0, "CA3": 20, "End Term": 20},
    "CO5": {"CA1": 0, "Mid Term": 0, "CA2": 0, "CA3": 0, "End Term": 40},
}

DEFAULT_CO_MARKS_4 = {
    "CO1": {"CA1": 15, "Mid Term": 25, "CA2": 0, "CA3": 0, "End Term": 15},
    "CO2": {"CA1": 0, "Mid Term": 25, "CA2": 0, "CA3": 0, "End Term": 25},
    "CO3": {"CA1": 0, "Mid Term": 0, "CA2": 15, "CA3": 0, "End Term": 35},
    "CO4": {"CA1": 0, "Mid Term": 0, "CA2": 0, "CA3": 20, "End Term": 30},
}

DEFAULT_CO_MARKS = DEFAULT_CO_MARKS_5

DEFAULT_CO_DESCRIPTIONS = [
    "Demonstrate fundamental principles and theoretical concepts.",
    "Apply computational methods and system architectures to solve problems.",
    "Analyze system constraints and evaluate technical solutions.",
    "Design and synthesize optimized components meeting institutional standards.",
    "Evaluate complex problems and formulate innovative engineering solutions.",
    "Synthesize advanced methodologies and produce novel implementations.",
    "Assess strategic impacts and drive continuous process improvements."
]


def generate_dynamic_co_marks(num_cos: int) -> Dict[str, Dict[str, int]]:
    """Generates a balanced, editable mark allocation for N Course Outcomes."""
    if num_cos == 5:
        return DEFAULT_CO_MARKS_5
    if num_cos == 4:
        return DEFAULT_CO_MARKS_4

    # End term marks distributed to sum strictly to 100
    base = 100 // num_cos if num_cos > 0 else 100
    rem = 100 % num_cos if num_cos > 0 else 0
    end_term_vals = [base + (1 if i >= num_cos - rem else 0) for i in range(num_cos)]

    res: Dict[str, Dict[str, int]] = {}
    for i in range(num_cos):
        co_key = f"CO{i + 1}"
        ca1_val = 15 if i == 0 else 0
        mid_val = 25 if (i in (0, 1) and num_cos >= 2) else (50 if (i == 0 and num_cos == 1) else 0)
        ca2_target_idx = min(2, num_cos - 1)
        ca2_val = 15 if i == ca2_target_idx else 0
        ca3_target_idx = min(3, num_cos - 1)
        ca3_val = 20 if i == ca3_target_idx else 0
        end_val = end_term_vals[i]

        res[co_key] = {
            "CA1": ca1_val,
            "Mid Term": mid_val,
            "CA2": ca2_val,
            "CA3": ca3_val,
            "End Term": end_val
        }
    return res


def get_default_examination_pattern(
    cos: Optional[List[Dict[str, Any]]] = None,
    module_count: Optional[int] = None
) -> Dict[str, Any]:
    # Determine the target count
    if module_count is not None and module_count > 0:
        target_count = module_count
    elif cos and len(cos) > 0:
        target_count = len(cos)
    else:
        target_count = 5

    # Build co_list of length target_count
    co_list = []
    for i in range(target_count):
        code = f"CO{i + 1}"
        desc = ""
        if cos and i < len(cos):
            desc = cos[i].get("description") or cos[i].get("co_name") or ""
        if not desc:
            desc = DEFAULT_CO_DESCRIPTIONS[i % len(DEFAULT_CO_DESCRIPTIONS)]
        co_list.append({"code": code, "description": desc})

    marks_lookup = generate_dynamic_co_marks(target_count)

    rows = []
    for co in co_list:
        code = co.get("code") or "CO1"
        desc = co.get("description") or ""
        default_marks = marks_lookup.get(code, {})
        marks = {col: default_marks.get(col, 0) for col in DEFAULT_ASSESSMENT_COLUMNS}
        rows.append({
            "co_code": code,
            "co_name": desc,
            "marks": marks
        })

    # Dynamically adjust assessment_module_mapping for module_count
    mapping = {
        "CA1": [1],
        "Mid Term": [1, 2] if target_count >= 2 else [1],
        "CA2": [3] if target_count >= 3 else [target_count],
        "CA3": [4] if target_count >= 4 else [target_count],
        "End Term": "all"
    }

    return {
        "assessment_columns": DEFAULT_ASSESSMENT_COLUMNS,
        "assessment_module_mapping": mapping,
        "module_count": target_count,
        "rows": rows
    }


router = APIRouter(prefix="/api/subjects", tags=["Subjects & Modules"])


@router.post("/parse-course-plan")
async def parse_course_plan_file(
    file: UploadFile = File(...),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    Step 1: Faculty uploads official course plan (PDF, DOC, DOCX, PPT, PPTX).
    Extracts text using PyMuPDF / python-docx / python-pptx / OCR and automatically
    identifies academic metadata, Course Outcomes (COs), L-T-P-C, and Module syllabus chunks.
    """
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Supported formats: PDF, DOCX, DOC, PPTX, PPT, TXT."
        )

    temp_path = UPLOAD_DIR / f"cplan_{uuid.uuid4()}_{file.filename}"
    try:
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Structure-preserving extraction (typed blocks -> sections -> fields); legacy flat text is a fallback only
        from app.services.extraction.adapter import parse_course_plan_document
        parsed_data = parse_course_plan_document(str(temp_path), file.filename)
        try:
            extracted_text, _ = extract_text_from_file(str(temp_path), file.filename)
        except Exception:
            extracted_text = "\n".join(b.get("text", "") for b in parsed_data.get("document_blocks", []))
        parsed_data["filename"] = file.filename
        parsed_data["word_count"] = len(extracted_text.split())
        parsed_data["raw_text"] = extracted_text

        return parsed_data
    except DocumentProcessingError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error parsing course plan: {str(e)}")
    finally:
        if temp_path.exists():
            try:
                os.remove(temp_path)
            except Exception:
                pass


@router.post("/save-confirmed-plan")
async def save_confirmed_plan(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Step 2 -> Step 3: Saves confirmed course plan and its extracted modules in a single atomic transaction.
    When payload["confirmed"] is true the structure becomes the authoritative syllabus for generation.
    """
    from datetime import datetime as _dt

    def _int(v, default=0):
        try:
            return int(str(v).strip())
        except Exception:
            return default

    course_name = payload.get("course_name") or payload.get("subject_name") or "Course Plan"
    institute_name = payload.get("institute_name") or current_user.institute_name or "University"
    dept_name = payload.get("department_name") or current_user.department or "Department"

    co_defs = payload.get("course_outcomes") or []
    if isinstance(co_defs, list):
        co_json = json.dumps(co_defs)
    else:
        co_json = str(co_defs)

    subj_id = payload.get("id") or payload.get("subject_id")
    subject = None
    if subj_id:
        subject = db.query(SubjectCoursePlan).filter(
            SubjectCoursePlan.id == subj_id,
            SubjectCoursePlan.user_id == current_user.id
        ).first()

    if subject:
        subject.institute_name = institute_name
        subject.school_name = payload.get("school_name", "")
        subject.department_name = dept_name
        subject.program_name = payload.get("program_name", "")
        subject.course_name = course_name
        subject.subject_name = course_name
        subject.subject_code = payload.get("course_code") or payload.get("subject_code") or ""
        subject.semester = payload.get("semester") or ""
        subject.academic_year = payload.get("academic_year") or ""
        subject.examination_name = payload.get("examination_name") or "End Semester Examination"
        subject.lecture_hours = _int(payload.get("lecture_hours", 3), 0)
        subject.tutorial_hours = _int(payload.get("tutorial_hours", 0), 0)
        subject.practical_hours = _int(payload.get("practical_hours", 0), 0)
        subject.credits = _int(payload.get("credits", 3), 0)
        subject.weightage = payload.get("weightage", "100%")
        subject.co_definitions = co_json
        subject.raw_extracted_json = json.dumps(payload)
        # Clear existing modules to re-populate with latest module items
        db.query(Module).filter(Module.subject_id == subject.id).delete()
    else:
        subject = SubjectCoursePlan(
            user_id=current_user.id,
            institute_name=institute_name,
            school_name=payload.get("school_name", ""),
            department_name=dept_name,
            program_name=payload.get("program_name", ""),
            course_name=course_name,
            subject_name=course_name,
            subject_code=payload.get("course_code") or payload.get("subject_code") or "",
            semester=payload.get("semester") or "",
            academic_year=payload.get("academic_year") or "",
            examination_name=payload.get("examination_name") or "End Semester Examination",
            lecture_hours=_int(payload.get("lecture_hours", 3), 0),
            tutorial_hours=_int(payload.get("tutorial_hours", 0), 0),
            practical_hours=_int(payload.get("practical_hours", 0), 0),
            credits=_int(payload.get("credits", 3), 0),
            weightage=payload.get("weightage", "100%"),
            co_definitions=co_json,
            raw_extracted_json=json.dumps(payload)
        )
        db.add(subject)
    db.flush()

    # Faculty confirmation (additive fields). Upload-flow saves without confirmation cannot be generated from.
    from app.services.extraction.adapter import topic_tree_to_text, module_extracted_text
    confirmed = bool(payload.get("confirmed"))
    subject.syllabus_confirmed = confirmed
    subject.confirmed_at = _dt.utcnow() if confirmed else None
    report = {k: payload.get(k) for k in ("validation", "section_map", "field_meta", "lab_content", "extraction_method") if payload.get(k) is not None}
    if report:
        subject.extraction_report_json = json.dumps(report)
    # Do not keep the full document text twice in raw_extracted_json
    slim = {k: v for k, v in payload.items() if k not in ("document_blocks", "raw_text")}
    subject.raw_extracted_json = json.dumps(slim)

    # Save extracted modules (supporting variable module counts)
    modules_in = payload.get("modules") or []
    confirmed_modules = []
    for idx, m in enumerate(modules_in, 1):
        mod_num = _int(m.get("module_number", idx), idx)
        mod_name = (m.get("module_name") or f"Module {mod_num}").strip()
        tree = m.get("topic_tree")
        if isinstance(tree, list) and tree:
            tree = [{"topic": str(t.get("topic", "")).strip(), "subtopics": [str(x).strip() for x in (t.get("subtopics") or []) if str(x).strip()]}
                    for t in tree if isinstance(t, dict) and str(t.get("topic", "")).strip()]
        else:
            tree = None
        if tree:
            topics_str = topic_tree_to_text(tree)
            mod_text = module_extracted_text(idx, mod_name, tree)
        else:
            mod_text = m.get("extracted_text") or m.get("topics") or f"Module {mod_num} content"
            topics_str = m.get("topics", "")
        # keep every uploaded course material's TEXT with the module (older saves kept only the file names;
        # those are re-read from the uploaded files)
        from app.services import material_store
        mod_text = material_store.with_materials(mod_text, m.get("extracted_text") or "", m.get("additional_materials"))
        co_map = m.get("co_mapping") or []
        confirmed_modules.append({"module_number": idx, "module_name": mod_name, "topic_tree": tree or [],
                                  "co_mapping": co_map, "is_included": m.get("is_included", True)})
        if topics_str and not tree:
            import re
            raw_parts = re.split(r"(?:[;\n•\r\t]+|,(?![^\(]*\)))", str(topics_str))
            clean_parts = []
            for rp in raw_parts:
                crp = sanitize_technical_topic(rp)
                if crp and not any(t.lower() == crp.lower() for t in clean_parts):
                    clean_parts.append(crp)
            if clean_parts:
                topics_str = "; ".join(clean_parts)
        materials = m.get("additional_materials")
        mat_json = json.dumps(materials) if isinstance(materials, list) else (str(materials) if materials else None)

        mod_obj = Module(
            subject_id=subject.id,
            module_number=idx,
            module_name=mod_name,
            original_filename=payload.get("filename", "course_plan"),
            file_path=None,
            extracted_text=mod_text,
            topics=topics_str,
            additional_materials=mat_json,
            is_included=m.get("is_included", True),
            topic_tree_json=json.dumps(tree) if tree else None,
            co_mapping=",".join(co_map) if isinstance(co_map, list) else str(co_map or "")
        )
        db.add(mod_obj)
        db.flush()

        # Chunk module text for RAG retrieval
        chunks = chunk_text(mod_text)
        for c_idx, c_text in enumerate(chunks):
            chunk_obj = ModuleChunk(
                module_id=mod_obj.id,
                chunk_index=c_idx,
                chunk_text=c_text,
                token_count=len(c_text.split())
            )
            db.add(chunk_obj)

    subject.confirmed_structure_json = json.dumps({
        "course_code": subject.subject_code, "course_name": course_name,
        "course_outcomes": co_defs if isinstance(co_defs, list) else [],
        "modules": confirmed_modules,
    }) if confirmed else None

    if payload.get("examination_pattern"):
        ep = payload["examination_pattern"]
        subject.examination_pattern_json = json.dumps(ep) if isinstance(ep, (dict, list)) else ep
    elif not subject.examination_pattern_json:
        subject.examination_pattern_json = json.dumps(get_default_examination_pattern(co_defs if isinstance(co_defs, list) else None))

    db.commit()
    db.refresh(subject)
    return subject


@router.post("/parse-module-file")
async def parse_module_file(
    file: UploadFile = File(...),
    module_id: Optional[int] = Form(None),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Parses a module document (PDF, DOCX, DOC, PPTX, PPT, TXT) uploaded in Step 3.
    Extracts text, identifies technical topics, and if module_id is provided, updates database record and re-chunks for RAG.
    """
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported format '{ext}'. Supported formats: PDF, DOCX, DOC, PPTX, PPT, TXT."
        )

    save_path = UPLOAD_DIR / f"mod_{uuid.uuid4()}_{file.filename}"
    try:
        with open(save_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        text, used_ocr = extract_text_from_file(str(save_path), file.filename)
        if not text or len(text.strip()) < 10:
            raise HTTPException(status_code=422, detail="No readable text found in the uploaded file.")

        import re
        stopwords = {
            'purpose', 'input', 'output', 'goal', 'example', 'step-by-step process',
            'components', 'working', 'common variants', 'uses', 'agenda', 'conclusion',
            'thank you', 'thanks', 'questions?', 'table of contents', 'outline', 'overview',
            'module', 'hours', 'sessions', 'lecture', 'practical', 'table', 'content', 'syllabus',
            'introduction', 'summary', 'slide', 'presented'
        }
        segments = re.split(r"(?:[;\n•\r\t]+|,(?![^\(]*\))|\b(?:LO\d+|CO\d+|PO\d+)\b[:\-–]?)", text)
        extracted_topics = []
        for seg in segments:
            clean_s = sanitize_technical_topic(seg)
            if not clean_s or len(clean_s) < 3 or len(clean_s) > 85:
                continue
            if re.search(r"\b20\d{2}[A-Za-z0-9_]{3,}\b", clean_s) or re.search(r"\b[0-9]{5,}[A-Za-z0-9_]+\b", clean_s):
                continue
            if any(term in clean_s.lower() for term in ['slide ', 'presented', 'submitted', 'author', 'thank you', 'roll no', 'usn', 'page ']):
                continue
            if clean_s.lower() in stopwords:
                continue
            words = clean_s.split()
            if 1 <= len(words) <= 12:
                if len(words) == 1 and not (clean_s.isupper() or len(clean_s) >= 4):
                    continue
                if not any(t.lower() == clean_s.lower() for t in extracted_topics):
                    extracted_topics.append(clean_s)

        topics_summary = "; ".join(extracted_topics[:15]) if extracted_topics else text[:300]

        # If module_id is provided and valid, update DB
        if module_id:
            mod = db.query(Module).filter(Module.id == module_id).first()
            if mod:
                mod.extracted_text = f"{mod.extracted_text}\n\n--- Uploaded Document: {file.filename} ---\n{text}" if mod.extracted_text else text
                if extracted_topics:
                    curr_topics = mod.topics or ""
                    mod.topics = f"{curr_topics}; {topics_summary}" if curr_topics else topics_summary

                materials = []
                if mod.additional_materials:
                    try:
                        materials = json.loads(mod.additional_materials)
                    except Exception:
                        materials = [mod.additional_materials]
                if file.filename not in materials:
                    materials.append(file.filename)
                mod.additional_materials = json.dumps(materials)

                # Re-chunk for RAG
                db.query(ModuleChunk).filter(ModuleChunk.module_id == mod.id).delete()
                chunks = chunk_text(mod.extracted_text)
                for c_idx, c_text in enumerate(chunks):
                    db.add(ModuleChunk(
                        module_id=mod.id,
                        chunk_index=c_idx,
                        chunk_text=c_text,
                        token_count=len(c_text.split())
                    ))
                db.commit()
                db.refresh(mod)

        return {
            "filename": file.filename,
            "extracted_text": text,
            "topics": topics_summary,
            "topics_list": extracted_topics[:15],
            "word_count": len(text.split())
        }
    finally:
        pass


@router.post("/modules/{module_id}/additional-material")
async def upload_additional_module_material(
    module_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Step 3 (Option B): Upload supporting material for a specific module (PDF, DOCX, PPTX).
    Associates the supporting document only with this module.
    """
    mod = db.query(Module).join(SubjectCoursePlan).filter(
        Module.id == module_id,
        SubjectCoursePlan.user_id == current_user.id
    ).first()
    if not mod:
        raise HTTPException(status_code=404, detail="Module not found.")

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported format '{ext}'.")

    save_path = UPLOAD_DIR / f"mod_{mod.id}_{uuid.uuid4()}_{file.filename}"
    with open(save_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    supp_text, _ = extract_text_from_file(str(save_path), file.filename)

    # Append supporting text to module syllabus content
    mod.extracted_text = f"{mod.extracted_text}\n\n--- Supporting Document: {file.filename} ---\n{supp_text}"

    # Track uploaded filename
    materials = []
    if mod.additional_materials:
        try:
            materials = json.loads(mod.additional_materials)
        except Exception:
            materials = [mod.additional_materials]
    materials.append(file.filename)
    mod.additional_materials = json.dumps(materials)

    # Re-chunk module text for RAG
    db.query(ModuleChunk).filter(ModuleChunk.module_id == mod.id).delete()
    chunks = chunk_text(mod.extracted_text)
    for c_idx, c_text in enumerate(chunks):
        db.add(ModuleChunk(
            module_id=mod.id,
            chunk_index=c_idx,
            chunk_text=c_text,
            token_count=len(c_text.split())
        ))

    db.commit()
    db.refresh(mod)
    return {
        "message": f"Supporting material '{file.filename}' attached to {mod.module_name}.",
        "additional_materials": materials,
        "word_count": len(mod.extracted_text.split())
    }


@router.post("", response_model=SubjectOut)
def create_subject(
    subject_in: SubjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    subject = SubjectCoursePlan(
        user_id=current_user.id,
        institute_name=subject_in.institute_name,
        school_name=subject_in.school_name,
        department_name=subject_in.department_name,
        program_name=subject_in.program_name,
        course_name=subject_in.course_name,
        subject_name=subject_in.subject_name,
        subject_code=subject_in.subject_code,
        semester=subject_in.semester,
        academic_year=subject_in.academic_year,
        examination_name=subject_in.examination_name,
        lecture_hours=subject_in.lecture_hours or 3,
        tutorial_hours=subject_in.tutorial_hours or 0,
        practical_hours=subject_in.practical_hours or 0,
        credits=subject_in.credits or 3,
        weightage=subject_in.weightage or "100%",
        co_definitions=subject_in.co_definitions,
        raw_extracted_json=subject_in.raw_extracted_json
    )
    db.add(subject)
    db.commit()
    db.refresh(subject)
    return subject


def _owned_subject(db: Session, subject_id: int, user: User) -> SubjectCoursePlan:
    subject = db.query(SubjectCoursePlan).filter(
        SubjectCoursePlan.id == subject_id, SubjectCoursePlan.user_id == user.id
    ).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")
    return subject


def _add_module(db: Session, subject: SubjectCoursePlan, number: int, name: str, text: str, filename=None, path=None) -> Module:
    mod = Module(subject_id=subject.id, module_number=number, module_name=name.strip() or f"Module {number}",
                 original_filename=filename, file_path=path, extracted_text=text, topics="", is_included=True)
    db.add(mod)
    db.flush()
    for c_idx, c_text in enumerate(chunk_text(text)):
        db.add(ModuleChunk(module_id=mod.id, chunk_index=c_idx, chunk_text=c_text, token_count=len(c_text.split())))
    db.commit()
    db.refresh(mod)
    return mod


@router.post("/{subject_id}/modules/manual", response_model=ModuleOut)
def create_module_manual(
    subject_id: int,
    module_number: int = Form(...),
    module_name: str = Form(...),
    content_text: str = Form(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Restored in the demo sprint: the frontend client and tests call this endpoint."""
    subject = _owned_subject(db, subject_id, current_user)
    if not content_text.strip():
        raise HTTPException(status_code=400, detail="Module content cannot be empty.")
    return _add_module(db, subject, module_number, module_name, content_text.strip())


@router.post("/{subject_id}/modules/upload", response_model=ModuleOut)
async def upload_module_file(
    subject_id: int,
    module_number: int = Form(...),
    module_name: str = Form(""),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Restored in the demo sprint: uploads one module document (PDF, DOCX, PPTX, TXT ...)."""
    subject = _owned_subject(db, subject_id, current_user)
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported format '{ext}'.")
    save_path = UPLOAD_DIR / f"module_{uuid.uuid4().hex}_{Path(file.filename).name}"
    with open(save_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    try:
        text, _ = extract_text_from_file(str(save_path), file.filename)
    except DocumentProcessingError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return _add_module(db, subject, module_number, module_name or Path(file.filename).stem, text, file.filename, str(save_path))


@router.get("", response_model=List[SubjectOut])
def list_subjects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve subjects created by current logged-in faculty member."""
    subjects = db.query(SubjectCoursePlan).filter(
        SubjectCoursePlan.user_id == current_user.id
    ).order_by(SubjectCoursePlan.created_at.desc()).all()
    return subjects


@router.post("/extract-preview")
async def extract_preview(
    file: UploadFile = File(...),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Extracts syllabus text from any uploaded module document for live preview."""
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed types: PPT, PPTX, PDF, DOCX, DOC, TXT."
        )

    temp_path = UPLOAD_DIR / f"temp_{uuid.uuid4()}_{file.filename}"
    try:
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        extracted_text, used_ocr = extract_text_from_file(str(temp_path), file.filename)
        return {
            "filename": file.filename,
            "extracted_text": extracted_text,
            "word_count": len(extracted_text.split()),
            "used_ocr": used_ocr
        }
    except DocumentProcessingError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error extracting text: {str(e)}")
    finally:
        if temp_path.exists():
            try:
                os.remove(temp_path)
            except Exception:
                pass


@router.get("/{subject_id}", response_model=SubjectOut)
def get_subject(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    subject = db.query(SubjectCoursePlan).filter(
        SubjectCoursePlan.id == subject_id,
        SubjectCoursePlan.user_id == current_user.id
    ).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")
    return subject


@router.delete("/{subject_id}")
def delete_subject(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    subject = db.query(SubjectCoursePlan).filter(
        SubjectCoursePlan.id == subject_id,
        SubjectCoursePlan.user_id == current_user.id
    ).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")
    db.delete(subject)
    db.commit()
    return {"message": "Subject and all associated modules deleted successfully"}


@router.put("/modules/{module_id}", response_model=ModuleOut)
def update_module(
    module_id: int,
    mod_update: ModuleUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    mod = db.query(Module).join(SubjectCoursePlan).filter(
        Module.id == module_id,
        SubjectCoursePlan.user_id == current_user.id
    ).first()
    if not mod:
        raise HTTPException(status_code=404, detail="Module not found")

    if mod_update.module_name is not None:
        mod.module_name = mod_update.module_name
    if mod_update.is_included is not None:
        mod.is_included = mod_update.is_included
    if mod_update.topics is not None:
        mod.topics = mod_update.topics
    if mod_update.extracted_text is not None:
        mod.extracted_text = mod_update.extracted_text
        # Re-chunk
        db.query(ModuleChunk).filter(ModuleChunk.module_id == mod.id).delete()
        chunks = chunk_text(mod.extracted_text)
        for c_idx, c_text in enumerate(chunks):
            db.add(ModuleChunk(
                module_id=mod.id,
                chunk_index=c_idx,
                chunk_text=c_text,
                token_count=len(c_text.split())
            ))

    db.commit()
    db.refresh(mod)
    return mod


@router.delete("/modules/{module_id}")
def delete_module(
    module_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    mod = db.query(Module).join(SubjectCoursePlan).filter(
        Module.id == module_id,
        SubjectCoursePlan.user_id == current_user.id
    ).first()
    if not mod:
        raise HTTPException(status_code=404, detail="Module not found")

    if mod.file_path and os.path.exists(mod.file_path):
        try:
            os.remove(mod.file_path)
        except Exception:
            pass

    db.delete(mod)
    db.commit()
    return {"message": "Module deleted successfully"}


@router.get("/{subject_id}/examination-pattern")
def get_subject_examination_pattern(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Retrieves the saved Examination Pattern Matrix (COs x Assessments) for a subject.
    If none is yet configured, returns the default pattern with initial continuous assessment values.
    """
    subject = db.query(SubjectCoursePlan).filter(
        SubjectCoursePlan.id == subject_id,
        SubjectCoursePlan.user_id == current_user.id
    ).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")

    mod_count = len(subject.modules) if subject.modules else 5

    cos = None
    if subject.co_definitions:
        try:
            cos = json.loads(subject.co_definitions)
        except Exception:
            cos = None

    pattern = None
    if subject.examination_pattern_json:
        try:
            pattern = json.loads(subject.examination_pattern_json)
        except Exception:
            pattern = None

    # Automatic validation: If pattern has rows mismatched with actual module count
    # or if a 4-module subject has old pattern with End Term != 100, regenerate default
    needs_refresh = False
    if not pattern or not isinstance(pattern, dict) or "rows" not in pattern:
        needs_refresh = True
    else:
        rows = pattern.get("rows", [])
        if len(rows) != mod_count:
            needs_refresh = True
        else:
            end_term_total = sum(int(r.get("marks", {}).get("End Term", 0)) for r in rows)
            if mod_count == 4 and (end_term_total == 60 or end_term_total == 100):
                needs_refresh = True
            elif mod_count == 5 and end_term_total != 100:
                needs_refresh = True

    if needs_refresh:
        pattern = get_default_examination_pattern(cos=cos, module_count=mod_count)
        subject.examination_pattern_json = json.dumps(pattern)
        db.commit()

    return {"status": "success", "subject_id": subject.id, "module_count": mod_count, "examination_pattern": pattern}


@router.post("/{subject_id}/examination-pattern")
def save_subject_examination_pattern(
    subject_id: int,
    payload: Dict[str, Any] = Body(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Persists the updated Examination Pattern Matrix and synchronizes Course Outcomes (COs).
    """
    subject = db.query(SubjectCoursePlan).filter(
        SubjectCoursePlan.id == subject_id,
        SubjectCoursePlan.user_id == current_user.id
    ).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")

    pattern = payload.get("examination_pattern", payload)
    subject.examination_pattern_json = json.dumps(pattern)

    # Sync COs into co_definitions if rows are provided
    rows = pattern.get("rows") if isinstance(pattern, dict) else None
    if rows and isinstance(rows, list):
        current_cos = []
        if subject.co_definitions:
            try:
                current_cos = json.loads(subject.co_definitions)
            except Exception:
                current_cos = []
        co_map = {c.get("code"): c for c in current_cos if isinstance(c, dict)}
        updated_cos = []
        for r in rows:
            c_code = r.get("co_code", "").strip().upper()
            if not c_code:
                continue
            existing = co_map.get(c_code, {})
            updated_cos.append({
                "code": c_code,
                "description": r.get("co_name") or existing.get("description", f"Course Outcome {c_code}"),
                "bloom_level": existing.get("bloom_level", "Understand")
            })
        subject.co_definitions = json.dumps(updated_cos)

    db.commit()
    return {"status": "success", "subject_id": subject.id, "examination_pattern": pattern}
