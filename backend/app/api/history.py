#backend/app/api/history.py

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Any, Dict, List

from app.db.sqlite_store import SQLiteStore

router = APIRouter()
store = SQLiteStore()


class HistoryItem(BaseModel):
    id: int
    created_at: str
    question: str
    answer: str
    citations: List[Dict[str, Any]]


@router.get("/history", response_model=List[HistoryItem])
def get_history(limit: int = 50):
    return store.list_chat(limit=limit)
