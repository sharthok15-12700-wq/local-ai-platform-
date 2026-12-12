from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional

from app.vectorstore.chroma_store import ChromaStore
from app.ingestion.startup_ingest import ingest_on_startup

router = APIRouter()

store = ChromaStore()


class KBReindexRequest(BaseModel):
    data_folder: Optional[str] = None  # default uses startup_ingest default ("../data")


@router.get("/kb/status")
def kb_status():
    return store.status()


@router.post("/kb/reindex")
def kb_reindex(req: KBReindexRequest):
    # Re-run ingest (idempotent because your ChromaStore uses stable IDs + upsert)
    if req.data_folder:
        # If you want to support custom folder later, we can modify ingest_on_startup signature.
        # For now, we keep your stable startup_ingest.py unchanged.
        pass

    ingest_on_startup()
    return {"status": "ok", "kb": store.status()}


@router.post("/kb/reset")
def kb_reset(req: KBReindexRequest):
    # Wipe vector index then ingest again
    store.reset_collection()

    if req.data_folder:
        pass

    ingest_on_startup()
    return {"status": "ok", "kb": store.status()}
