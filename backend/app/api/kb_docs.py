#kb_docs.py

'''

from fastapi import APIRouter
from pydantic import BaseModel

from app.vectorstore.chroma_store import ChromaStore

router = APIRouter()
store = ChromaStore()


class DeleteSourceRequest(BaseModel):
    source: str


@router.get("/kb/sources")
def kb_sources():
    return {"sources": store.list_sources()}


@router.post("/kb/delete-source")
def kb_delete_source(req: DeleteSourceRequest):
    deleted = store.delete_by_source(req.source)
    return {
        "status": "ok",
        "deleted_chunks": deleted,
        "kb": store.status()
    }


@router.post("/kb/delete-all")
def kb_delete_all():
    store.delete_all()
    return {"status": "ok", "kb": store.status()}
'''


# backend/app/api/kb_docs.py

from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.vectorstore.chroma_store import ChromaStore
from app.ingestion.file_loader import FileLoader

router = APIRouter()
store = ChromaStore()


def data_dir() -> Path:
    backend_dir = Path(__file__).resolve().parents[2]  # .../backend
    project_root = backend_dir.parent
    d = project_root / "data"
    d.mkdir(parents=True, exist_ok=True)
    return d


def resolve_source_path(source: str) -> Path:
    if not source or "/" in source or "\\" in source:
        raise HTTPException(status_code=400, detail="Invalid source name")

    path = data_dir() / source
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="Document not found")
    return path


class DeleteSourceRequest(BaseModel):
    source: str


@router.get("/kb/sources")
def kb_sources():
    sources = store.list_sources()
    root = data_dir()

    def sort_key(name: str):
        path = root / name
        try:
            return path.stat().st_mtime
        except Exception:
            return 0

    sources = sorted(sources, key=sort_key, reverse=True)
    return {"sources": sources}


@router.post("/kb/delete-source")
def kb_delete_source(req: DeleteSourceRequest):
    deleted = store.delete_by_source(req.source)
    return {
        "status": "ok",
        "deleted_chunks": deleted,
        "kb": store.status()
    }


@router.post("/kb/delete-all")
def kb_delete_all():
    store.delete_all()
    return {"status": "ok", "kb": store.status()}


@router.get("/kb/document")
def kb_document(source: str = Query(...)):
    path = resolve_source_path(source)
    suffix = path.suffix.lower()

    media_type = {
        ".pdf": "application/pdf",
        ".txt": "text/plain; charset=utf-8",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }.get(suffix, "application/octet-stream")

   
    response = FileResponse(
        path=str(path),
        media_type=media_type,
    )

    if suffix == ".pdf":
        response.headers["Content-Disposition"] = f'inline; filename="{path.name}"'
    else:
        response.headers["Content-Disposition"] = f'inline; filename="{path.name}"'

    return response




@router.get("/kb/document-text")
def kb_document_text(source: str = Query(...)):
    path = resolve_source_path(source)
    loader = FileLoader(str(data_dir()))
    suffix = path.suffix.lower()

    try:
        if suffix == ".txt":
            text = path.read_text(encoding="utf-8")
        elif suffix == ".pdf":
            text = loader._load_pdf(str(path))
        elif suffix == ".docx":
            text = loader._load_docx(str(path))
        else:
            raise HTTPException(status_code=400, detail="Unsupported preview type")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read document: {e}")

    return {
        "source": path.name,
        "type": suffix.lstrip("."),
        "text": text,
    }

