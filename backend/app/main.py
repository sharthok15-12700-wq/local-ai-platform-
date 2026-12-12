# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from app.models.llm_loader import LLMEngine
from app.api.query import router as query_router
from app.ingestion.startup_ingest import ingest_on_startup
from app.db.sqlite_store import SQLiteStore
from app.api.history import router as history_router
from app.api.corrections import router as corrections_router
from app.api.kb import router as kb_router
from app.api.kb_docs import router as kb_docs_router
from app.api.kb_upload import router as kb_upload_router
from app.api.kb_graph import router as kb_graph_router
from app.api.kb_mindmap import router as kb_mindmap_router
from app.api.human_activity import router as human_activity_router
from app.api.research_experts import router as research_experts_router

app = FastAPI(title="Local AI Platform")

# Initialize local SQLite storage (creates db + tables if missing)
store = SQLiteStore()
print("SQLite DB:", store.db_path)

llm_engine = LLMEngine()

app.include_router(query_router)
app.include_router(history_router)
app.include_router(corrections_router)
app.include_router(kb_router)
app.include_router(kb_docs_router)
app.include_router(kb_upload_router)
app.include_router(kb_graph_router)
app.include_router(kb_mindmap_router)
app.include_router(human_activity_router)
app.include_router(research_experts_router)

# CORS for frontend dev server (Vite/Electron)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "file://"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health():
    return {"status": "ok"}

# Simple test endpoint
@app.get("/config")
def get_config():
    return {
        "model_path": settings.model_path,
        "vectorstore_path": settings.vectorstore_path,
        "chroma_db_impl": settings.chroma_db_impl,
    }

@app.post("/test-llm")
def test_llm(prompt: str):
    output = llm_engine.generate(prompt)
    return {"response": output}

@app.on_event("startup")
def startup_event():
    ingest_on_startup()
