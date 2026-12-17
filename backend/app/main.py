from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.database import engine, Base
from app.config import GEMINI_MODEL, GEMINI_API_KEY
from app.routers import (
    auth_router,
    admin_router,
    modules_router,
    papers_router,
    export_router,
    evaluation_router,
    template_router,
    moderator_router,
    shap_router
)

# Initialize database tables
Base.metadata.create_all(bind=engine)

def run_db_migrations():
    """Applies schema migrations for dynamic internal choice, moderator portal, and workflow fields to existing databases."""
    from sqlalchemy import text
    try:
        with engine.connect() as conn:
            # 1. Check questions table
            res = conn.execute(text("PRAGMA table_info(questions)")).fetchall()
            q_cols = [r[1] for r in res]
            if q_cols:
                if "choice_group" not in q_cols:
                    conn.execute(text("ALTER TABLE questions ADD COLUMN choice_group INTEGER"))
                if "sub_question_label" not in q_cols:
                    conn.execute(text("ALTER TABLE questions ADD COLUMN sub_question_label VARCHAR(10)"))
                if "is_internal_choice" not in q_cols:
                    conn.execute(text("ALTER TABLE questions ADD COLUMN is_internal_choice BOOLEAN DEFAULT 0"))

            # 2. Check users table
            res = conn.execute(text("PRAGMA table_info(users)")).fetchall()
            u_cols = [r[1] for r in res]
            if u_cols:
                if "roles" not in u_cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN roles VARCHAR(255) DEFAULT 'faculty'"))
                if "moderator_enabled" not in u_cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN moderator_enabled BOOLEAN DEFAULT 1"))

            # 3. Check question_papers table
            res = conn.execute(text("PRAGMA table_info(question_papers)")).fetchall()
            qp_cols = [r[1] for r in res]
            if qp_cols:
                if "current_status" not in qp_cols:
                    conn.execute(text("ALTER TABLE question_papers ADD COLUMN current_status VARCHAR(50) DEFAULT 'DRAFT'"))
                if "submitted_at" not in qp_cols:
                    conn.execute(text("ALTER TABLE question_papers ADD COLUMN submitted_at DATETIME"))
                if "approved_at" not in qp_cols:
                    conn.execute(text("ALTER TABLE question_papers ADD COLUMN approved_at DATETIME"))
                if "approved_by" not in qp_cols:
                    conn.execute(text("ALTER TABLE question_papers ADD COLUMN approved_by INTEGER"))
                if "approved_by_name" not in qp_cols:
                    conn.execute(text("ALTER TABLE question_papers ADD COLUMN approved_by_name VARCHAR(255)"))
                if "moderator_comments" not in qp_cols:
                    conn.execute(text("ALTER TABLE question_papers ADD COLUMN moderator_comments TEXT"))
                if "rejection_reason" not in qp_cols:
                    conn.execute(text("ALTER TABLE question_papers ADD COLUMN rejection_reason TEXT"))

            # 4. Check otp_verifications table
            res = conn.execute(text("PRAGMA table_info(otp_verifications)")).fetchall()
            otp_cols = [r[1] for r in res]
            if otp_cols:
                if "otp_hash" not in otp_cols:
                    conn.execute(text("ALTER TABLE otp_verifications ADD COLUMN otp_hash VARCHAR(255)"))
                if "related_resource_id" not in otp_cols:
                    conn.execute(text("ALTER TABLE otp_verifications ADD COLUMN related_resource_id VARCHAR(100)"))

            # 5. Demo sprint additive columns (never drops or renames)
            additive = {
                "subject_course_plans": [
                    ("syllabus_confirmed", "BOOLEAN"), ("confirmed_at", "DATETIME"),
                    ("confirmed_structure_json", "TEXT"), ("extraction_report_json", "TEXT"),
                ],
                "modules": [("topic_tree_json", "TEXT"), ("co_mapping", "VARCHAR(255)")],
                "questions": [
                    ("bloom_code", "VARCHAR(10)"), ("bloom_reason", "TEXT"), ("diagram_required", "BOOLEAN DEFAULT 0"),
                    ("diagram_svg", "TEXT"), ("diagram_caption", "VARCHAR(255)"),
                    ("topic", "VARCHAR(255)"), ("question_kind", "VARCHAR(50)"), ("answer_points", "TEXT"),
                    ("keywords", "TEXT"), ("figure_json", "TEXT"), ("sub_parts_json", "TEXT"),
                ],
            }
            for table, cols in additive.items():
                existing = [r[1] for r in conn.execute(text(f"PRAGMA table_info({table})")).fetchall()]
                if not existing:
                    continue
                for col, ddl in cols:
                    if col not in existing:
                        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}"))

            conn.commit()
    except Exception as e:
        print(f"DB migration check note: {e}")

run_db_migrations()

app = FastAPI(
    title="SmartQP – AI-Based Intelligent Question Paper Generator",
    description="Intelligent Question Paper Generation with Multi-Set Uniqueness, RAG, and Rule Validation",
    version="1.0.0"
)

# Enable CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

import os
from pathlib import Path
from fastapi.staticfiles import StaticFiles

static_dir = Path(__file__).resolve().parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# Register Routers
app.include_router(auth_router.router)
app.include_router(admin_router.router)
app.include_router(modules_router.router)
app.include_router(papers_router.router)
app.include_router(export_router.router)
app.include_router(evaluation_router.router)
app.include_router(template_router.router)
app.include_router(moderator_router.router)
app.include_router(shap_router.router)


@app.on_event("startup")
def _warm_up_models():
    """Load Sentence-BERT, the cached syllabus embeddings and the question engine in the background when the
    server starts, so the first paper does not wait for them. Skipped under tests."""
    if os.getenv("SMARTQP_TEST_DB") or os.getenv("SMARTQP_DISABLE_WARMUP", "").lower() in ("1", "true", "yes"):
        return
    import logging
    import threading

    def _work():
        try:
            from app.services.uniqueness import get_text_embedding
            from app.services import rag_engine
            from app.services.questions import engine as _engine  # noqa: F401  (imports the template banks)
            get_text_embedding("warm up")
            rag_engine._load_chunk_cache()
        except Exception as e:  # warm-up is only an optimisation
            logging.getLogger(__name__).debug(f"model warm-up skipped: {e}")

    threading.Thread(target=_work, name="smartqp-warmup", daemon=True).start()

@app.get("/api/health")
def health_check():
    has_api_key = bool(GEMINI_API_KEY and GEMINI_API_KEY.strip())
    return {
        "status": "healthy",
        "database": "connected",
        "gemini_api_configured": has_api_key,
        "active_gemini_model": GEMINI_MODEL,
        "service": "SmartQP Backend API",
        "features": {"shap_analysis": shap_router.shap_enabled()},
    }

from fastapi.responses import FileResponse, JSONResponse
from fastapi import HTTPException

# Mount Frontend Build if available
frontend_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
assets_dir = frontend_dist / "assets"

if assets_dir.exists():
    app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

@app.get("/{full_path:path}")
async def serve_spa(full_path: str):
    # Do not intercept API routes
    if full_path.startswith("api"):
        raise HTTPException(status_code=404, detail="API endpoint not found")
    file_path = frontend_dist / full_path
    if file_path.exists() and file_path.is_file():
        return FileResponse(file_path)
    index_file = frontend_dist / "index.html"
    if index_file.exists():
        response = FileResponse(index_file)
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response
    return {
        "app": "SmartQP – AI-Based Intelligent Question Paper Generator",
        "status": "online",
        "docs_url": "/docs",
        "api_health": "/api/health"
    }
