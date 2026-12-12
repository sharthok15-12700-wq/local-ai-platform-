'''

# kb_upload.py

from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException

from app.ingestion.file_loader import FileLoader
from app.ingestion.chunker import TextChunker
from app.vectorstore.chroma_store import ChromaStore

router = APIRouter()


def data_dir() -> Path:
    # project_root/data
    backend_dir = Path(__file__).resolve().parents[2]  # .../backend
    project_root = backend_dir.parent
    d = project_root / "data"
    d.mkdir(parents=True, exist_ok=True)
    return d


@router.get("/kb/files")
def kb_files():
    d = data_dir()
    files = [p.name for p in d.glob("*") if p.is_file() and p.suffix.lower() in [".txt", ".pdf"]]
    return {"data_dir": str(d), "files": sorted(files)}


@router.post("/kb/upload")
async def kb_upload(file: UploadFile = File(...)):
    name = (file.filename or "").lower()

    if not (name.endswith(".txt") or name.endswith(".pdf")):
        raise HTTPException(status_code=400, detail="Only .txt and .pdf files are supported in Phase 6 Step 4A")

    d = data_dir()
    dest = d / file.filename

    content = await file.read()

    # Save file
    if name.endswith(".txt"):
        try:
            text = content.decode("utf-8")
        except Exception:
            raise HTTPException(status_code=400, detail="TXT file must be UTF-8 text")
        dest.write_text(text, encoding="utf-8")
    else:
        # PDF saved as bytes
        dest.write_bytes(content)

    # Ingest just this one file
    loader = FileLoader(str(d))
    chunker = TextChunker()
    store = ChromaStore()

    docs = [doc for doc in loader.load_files() if doc["source"] == file.filename]
    if not docs:
        raise HTTPException(status_code=500, detail="Upload saved but loader could not read the file")

    total_chunks = 0
    for doc in docs:
        chunks = chunker.chunk(text=doc["text"], source=doc["source"])
        store.add_documents(chunks)
        total_chunks += len(chunks)

    return {
        "status": "ok",
        "saved_as": str(dest),
        "chunks_indexed": total_chunks,
        "kb": store.status(),
    }

'''

# kb_upload.py

from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException

from app.ingestion.file_loader import FileLoader
from app.ingestion.chunker import TextChunker
from app.vectorstore.chroma_store import ChromaStore

router = APIRouter()


def data_dir() -> Path:
    backend_dir = Path(__file__).resolve().parents[2]  # .../backend
    project_root = backend_dir.parent
    d = project_root / "data"
    d.mkdir(parents=True, exist_ok=True)
    return d


@router.get("/kb/files")
def kb_files():
    d = data_dir()
    allowed = {".txt", ".pdf", ".docx"}
    files = [p.name for p in d.glob("*") if p.is_file() and p.suffix.lower() in allowed]
    return {"data_dir": str(d), "files": sorted(files)}


@router.post("/kb/upload")
async def kb_upload(file: UploadFile = File(...)):
    filename = file.filename or ""
    name = filename.lower()

    if not (name.endswith(".txt") or name.endswith(".pdf") or name.endswith(".docx")):
        raise HTTPException(status_code=400, detail="Only .txt, .pdf, .docx files are supported now")

    d = data_dir()
    dest = d / filename

    content = await file.read()

    # Save file
    if name.endswith(".txt"):
        try:
            text = content.decode("utf-8")
        except Exception:
            raise HTTPException(status_code=400, detail="TXT file must be UTF-8 text")
        dest.write_text(text, encoding="utf-8")
    else:
        # PDF/DOCX saved as bytes
        dest.write_bytes(content)

    # Ingest just this one file
    loader = FileLoader(str(d))
    chunker = TextChunker()
    store = ChromaStore()

    docs = [doc for doc in loader.load_files() if doc["source"] == filename]
    if not docs:
        raise HTTPException(status_code=500, detail="Upload saved but loader could not read the file")

    total_chunks = 0
    for doc in docs:
        chunks = chunker.chunk(text=doc["text"], source=doc["source"])
        store.add_documents(chunks)
        total_chunks += len(chunks)

    return {
        "status": "ok",
        "saved_as": str(dest),
        "chunks_indexed": total_chunks,
        "kb": store.status(),
    }
