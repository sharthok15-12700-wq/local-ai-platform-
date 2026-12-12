'''
# backend/app/api/query.py

from typing import Optional, List
from fastapi import APIRouter
from pydantic import BaseModel
from app.rag.rag_pipeline import RAGPipeline
from app.db.sqlite_store import SQLiteStore


router = APIRouter()
store = SQLiteStore()
rag = RAGPipeline()


class QueryRequest(BaseModel):
    question: str
    top_k: int = 3  # default


class Citation(BaseModel):
    source: Optional[str] = None
    chunk_id: Optional[int] = None
    start: Optional[int] = None
    end: Optional[int] = None
    score: Optional[float] = None
    text_preview: Optional[str] = None

class CorrectionInfo(BaseModel):
    id: int
    created_at: str
    note: Optional[str] = None
    corrected_answer: str
    is_supported: Optional[bool] = None
    support_note: Optional[str] = None

class QueryResponse(BaseModel):
    answer: str
    citations: List[Citation]
    retrieved_context: List[str]
    corrected: bool = False
    correction: Optional[CorrectionInfo] = None
    

@router.post("/query", response_model=QueryResponse)
def query_rag(request: QueryRequest):
    result = rag.query(request.question, top_k=request.top_k)
    
    # Save to history
    
    store.save_chat(
        question=request.question,
        answer=result.get("answer", ""),
        citations=result.get("citations", []),
    )

    # Keep strict, predictable response keys
    return {
        "answer": result.get("answer", ""),
        "citations": result.get("citations", []),
        "retrieved_context": result.get("retrieved_context", []),
        "corrected": result.get("corrected", False),
        "correction": result.get("correction", None),
    }
    
'''

'''


# backend/app/api/query.py

from typing import Optional, List, Literal
from fastapi import APIRouter
from pydantic import BaseModel
from app.rag.rag_pipeline import RAGPipeline
from app.db.sqlite_store import SQLiteStore



router = APIRouter()
store = SQLiteStore()
rag = RAGPipeline()


# ------------------------
# Request Model
# ------------------------

class QueryRequest(BaseModel):
    question: str
    top_k: int = 3
    mode: Literal["normal", "quotes_only"] = "normal"  # NEW
    model: Literal["fast", "smart"] = "fast"

# ------------------------
# Response Models
# ------------------------

class Citation(BaseModel):
    source: Optional[str] = None
    chunk_id: Optional[int] = None
    start: Optional[int] = None
    end: Optional[int] = None
    score: Optional[float] = None
    text_preview: Optional[str] = None


class CorrectionInfo(BaseModel):
    id: int
    created_at: str
    note: Optional[str] = None
    corrected_answer: str
    is_supported: Optional[bool] = None
    support_note: Optional[str] = None


class QuoteItem(BaseModel):
    source: Optional[str] = None
    chunk_id: Optional[int] = None
    text: str
    start: Optional[int] = None
    end: Optional[int] = None


class QueryResponse(BaseModel):
    answer: str
    citations: List[Citation]
    retrieved_context: List[str]
    corrected: bool = False
    correction: Optional[CorrectionInfo] = None
    quotes: List[QuoteItem] = []  # NEW


# ------------------------
# Endpoint
# ------------------------

@router.post("/query", response_model=QueryResponse)
def query_rag(request: QueryRequest):

    result = rag.query(
        question=request.question,
        top_k=request.top_k,
        mode=request.mode,  # NEW
        model=request.model,
    )

    # Save to history (we still save even in quotes_only mode)
    store.save_chat(
        question=request.question,
        answer=result.get("answer", ""),
        citations=result.get("citations", []),
    )

    return {
        "answer": result.get("answer", ""),
        "citations": result.get("citations", []),
        "retrieved_context": result.get("retrieved_context", []),
        "corrected": result.get("corrected", False),
        "correction": result.get("correction", None),
        "quotes": result.get("quotes", []),  # NEW
    }
    

'''

'''
# backend/app/api/query.py

from typing import Optional, List, Literal
from fastapi import APIRouter
from pydantic import BaseModel
from app.rag.rag_pipeline import RAGPipeline
from app.db.sqlite_store import SQLiteStore


router = APIRouter()
store = SQLiteStore()
rag = RAGPipeline()


class QueryRequest(BaseModel):
    question: str
    top_k: int = 3
    mode: Literal["normal", "quotes_only"] = "normal"
    model: Literal["fast", "smart"] = "fast"
    sources: Optional[List[str]] = None   # NEW


class Citation(BaseModel):
    source: Optional[str] = None
    chunk_id: Optional[int] = None
    start: Optional[int] = None
    end: Optional[int] = None
    score: Optional[float] = None
    text_preview: Optional[str] = None


class CorrectionInfo(BaseModel):
    id: int
    created_at: str
    note: Optional[str] = None
    corrected_answer: str
    is_supported: Optional[bool] = None
    support_note: Optional[str] = None


class QuoteItem(BaseModel):
    source: Optional[str] = None
    chunk_id: Optional[int] = None
    text: str
    start: Optional[int] = None
    end: Optional[int] = None


class QueryResponse(BaseModel):
    answer: str
    citations: List[Citation]
    retrieved_context: List[str]
    corrected: bool = False
    correction: Optional[CorrectionInfo] = None
    quotes: List[QuoteItem] = []


@router.post("/query", response_model=QueryResponse)
def query_rag(request: QueryRequest):
    result = rag.query(
        question=request.question,
        top_k=request.top_k,
        mode=request.mode,
        model=request.model,
        sources=request.sources,   # NEW
    )

    store.save_chat(
        question=request.question,
        answer=result.get("answer", ""),
        citations=result.get("citations", []),
    )

    return {
        "answer": result.get("answer", ""),
        "citations": result.get("citations", []),
        "retrieved_context": result.get("retrieved_context", []),
        "corrected": result.get("corrected", False),
        "correction": result.get("correction", None),
        "quotes": result.get("quotes", []),
    }

'''

'''
# backend/app/api/query.py
# Demo Only

from typing import Optional, List, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.rag.rag_pipeline import RAGPipeline
from app.db.sqlite_store import SQLiteStore


router = APIRouter()

store = SQLiteStore()
rag = RAGPipeline()


# =========================================================
# Request models
# =========================================================

class QueryRequest(BaseModel):
    question: str
    top_k: int = 3
    mode: Literal["normal", "quotes_only"] = "normal"
    model: Literal["fast", "smart"] = "fast"
    sources: Optional[List[str]] = None

    # When supplied, this question belongs to a persistent
    # Research Expert conversation.
    expert_id: Optional[int] = None


# =========================================================
# Response models
# =========================================================

class Citation(BaseModel):
    source: Optional[str] = None
    chunk_id: Optional[int] = None
    start: Optional[int] = None
    end: Optional[int] = None
    page: Optional[int] = None
    section: Optional[str] = None
    score: Optional[float] = None
    text_preview: Optional[str] = None


class CorrectionInfo(BaseModel):
    id: int
    created_at: str
    note: Optional[str] = None
    corrected_answer: str
    is_supported: Optional[bool] = None
    support_note: Optional[str] = None

    # May be null for normal Assistant corrections.
    expert_message_id: Optional[int] = None


class QuoteItem(BaseModel):
    source: Optional[str] = None
    chunk_id: Optional[int] = None
    text: str
    start: Optional[int] = None
    end: Optional[int] = None
    page: Optional[int] = None
    section: Optional[str] = None


class QueryResponse(BaseModel):
    answer: str
    citations: List[Citation]
    retrieved_context: List[str]

    corrected: bool = False
    correction: Optional[CorrectionInfo] = None

    quotes: List[QuoteItem] = []

    # Exact saved Expert conversation message.
    # Null when using the normal Assistant.
    expert_message_id: Optional[int] = None


# =========================================================
# Query endpoint
# =========================================================

@router.post(
    "/query",
    response_model=QueryResponse,
)
def query_rag(
    request: QueryRequest,
):
    question = (
        request.question
        or ""
    ).strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question is required",
        )

    # -----------------------------------------------------
    # Research Expert validation
    # -----------------------------------------------------

    expert = None
    effective_sources = request.sources

    if request.expert_id is not None:

        expert = store.get_research_expert(
            request.expert_id
        )

        if expert is None:
            raise HTTPException(
                status_code=404,
                detail="Research Expert not found",
            )

        # Important:
        # When an Expert is active, use the Expert's SAVED
        # sources as the authoritative knowledge boundary.
        #
        # Do not trust an arbitrary source list supplied by
        # the browser.
        expert_sources = (
            expert.get("sources")
            or []
        )

        if not expert_sources:
            raise HTTPException(
                status_code=400,
                detail=(
                    "This Research Expert has "
                    "no saved research sources"
                ),
            )

        effective_sources = expert_sources

    # -----------------------------------------------------
    # Run the existing RAG pipeline
    # -----------------------------------------------------

    result = rag.query(
        question=question,
        top_k=request.top_k,
        mode=request.mode,
        model=request.model,
        sources=effective_sources,
        expert_id=request.expert_id,
    )

    answer = result.get(
        "answer",
        "",
    )

    citations = result.get(
        "citations",
        [],
    )

    # -----------------------------------------------------
    # Preserve normal/global history
    # -----------------------------------------------------

    store.save_chat(
        question=question,
        answer=answer,
        citations=citations,
    )

    # -----------------------------------------------------
    # Save persistent Expert conversation
    # -----------------------------------------------------

    expert_message_id = None

    if expert is not None:

        # If this answer came from an existing human correction,
        # keep using the original Expert message that owns that
        # correction instead of creating another detached message.
        if (
            result.get("corrected")
            and result.get("correction")
            and result["correction"].get("expert_message_id") is not None
        ):
            expert_message_id = result["correction"]["expert_message_id"]

        else:
            expert_message_id = store.save_expert_message(
                expert_id=request.expert_id,
                question=question,
                answer=answer,
                citations=citations,
            )

    # -----------------------------------------------------
    # Return answer
    # -----------------------------------------------------

    correction = result.get(
        "correction",
        None,
    )

    return {
        "answer": answer,

        "citations": citations,

        "retrieved_context": result.get(
            "retrieved_context",
            [],
        ),

        "corrected": result.get(
            "corrected",
            False,
        ),

        "correction": correction,

        "quotes": result.get(
            "quotes",
            [],
        ),

        # This is the critical new value.
        "expert_message_id": (
            expert_message_id
        ),
    }
'''

'''
# backend/app/api/query.py

from typing import Optional, List
from fastapi import APIRouter
from pydantic import BaseModel
from app.rag.rag_pipeline import RAGPipeline
from app.db.sqlite_store import SQLiteStore


router = APIRouter()
store = SQLiteStore()
rag = RAGPipeline()


class QueryRequest(BaseModel):
    question: str
    top_k: int = 3  # default


class Citation(BaseModel):
    source: Optional[str] = None
    chunk_id: Optional[int] = None
    start: Optional[int] = None
    end: Optional[int] = None
    score: Optional[float] = None
    text_preview: Optional[str] = None

class CorrectionInfo(BaseModel):
    id: int
    created_at: str
    note: Optional[str] = None
    corrected_answer: str
    is_supported: Optional[bool] = None
    support_note: Optional[str] = None

class QueryResponse(BaseModel):
    answer: str
    citations: List[Citation]
    retrieved_context: List[str]
    corrected: bool = False
    correction: Optional[CorrectionInfo] = None
    

@router.post("/query", response_model=QueryResponse)
def query_rag(request: QueryRequest):
    result = rag.query(request.question, top_k=request.top_k)
    
    # Save to history
    
    store.save_chat(
        question=request.question,
        answer=result.get("answer", ""),
        citations=result.get("citations", []),
    )

    # Keep strict, predictable response keys
    return {
        "answer": result.get("answer", ""),
        "citations": result.get("citations", []),
        "retrieved_context": result.get("retrieved_context", []),
        "corrected": result.get("corrected", False),
        "correction": result.get("correction", None),
    }
    
'''

'''


# backend/app/api/query.py

from typing import Optional, List, Literal
from fastapi import APIRouter
from pydantic import BaseModel
from app.rag.rag_pipeline import RAGPipeline
from app.db.sqlite_store import SQLiteStore



router = APIRouter()
store = SQLiteStore()
rag = RAGPipeline()


# ------------------------
# Request Model
# ------------------------

class QueryRequest(BaseModel):
    question: str
    top_k: int = 3
    mode: Literal["normal", "quotes_only"] = "normal"  # NEW
    model: Literal["fast", "smart"] = "fast"

# ------------------------
# Response Models
# ------------------------

class Citation(BaseModel):
    source: Optional[str] = None
    chunk_id: Optional[int] = None
    start: Optional[int] = None
    end: Optional[int] = None
    score: Optional[float] = None
    text_preview: Optional[str] = None


class CorrectionInfo(BaseModel):
    id: int
    created_at: str
    note: Optional[str] = None
    corrected_answer: str
    is_supported: Optional[bool] = None
    support_note: Optional[str] = None


class QuoteItem(BaseModel):
    source: Optional[str] = None
    chunk_id: Optional[int] = None
    text: str
    start: Optional[int] = None
    end: Optional[int] = None


class QueryResponse(BaseModel):
    answer: str
    citations: List[Citation]
    retrieved_context: List[str]
    corrected: bool = False
    correction: Optional[CorrectionInfo] = None
    quotes: List[QuoteItem] = []  # NEW


# ------------------------
# Endpoint
# ------------------------

@router.post("/query", response_model=QueryResponse)
def query_rag(request: QueryRequest):

    result = rag.query(
        question=request.question,
        top_k=request.top_k,
        mode=request.mode,  # NEW
        model=request.model,
    )

    # Save to history (we still save even in quotes_only mode)
    store.save_chat(
        question=request.question,
        answer=result.get("answer", ""),
        citations=result.get("citations", []),
    )

    return {
        "answer": result.get("answer", ""),
        "citations": result.get("citations", []),
        "retrieved_context": result.get("retrieved_context", []),
        "corrected": result.get("corrected", False),
        "correction": result.get("correction", None),
        "quotes": result.get("quotes", []),  # NEW
    }
    

'''

'''
# backend/app/api/query.py

from typing import Optional, List, Literal
from fastapi import APIRouter
from pydantic import BaseModel
from app.rag.rag_pipeline import RAGPipeline
from app.db.sqlite_store import SQLiteStore


router = APIRouter()
store = SQLiteStore()
rag = RAGPipeline()


class QueryRequest(BaseModel):
    question: str
    top_k: int = 3
    mode: Literal["normal", "quotes_only"] = "normal"
    model: Literal["fast", "smart"] = "fast"
    sources: Optional[List[str]] = None   # NEW


class Citation(BaseModel):
    source: Optional[str] = None
    chunk_id: Optional[int] = None
    start: Optional[int] = None
    end: Optional[int] = None
    score: Optional[float] = None
    text_preview: Optional[str] = None


class CorrectionInfo(BaseModel):
    id: int
    created_at: str
    note: Optional[str] = None
    corrected_answer: str
    is_supported: Optional[bool] = None
    support_note: Optional[str] = None


class QuoteItem(BaseModel):
    source: Optional[str] = None
    chunk_id: Optional[int] = None
    text: str
    start: Optional[int] = None
    end: Optional[int] = None


class QueryResponse(BaseModel):
    answer: str
    citations: List[Citation]
    retrieved_context: List[str]
    corrected: bool = False
    correction: Optional[CorrectionInfo] = None
    quotes: List[QuoteItem] = []


@router.post("/query", response_model=QueryResponse)
def query_rag(request: QueryRequest):
    result = rag.query(
        question=request.question,
        top_k=request.top_k,
        mode=request.mode,
        model=request.model,
        sources=request.sources,   # NEW
    )

    store.save_chat(
        question=request.question,
        answer=result.get("answer", ""),
        citations=result.get("citations", []),
    )

    return {
        "answer": result.get("answer", ""),
        "citations": result.get("citations", []),
        "retrieved_context": result.get("retrieved_context", []),
        "corrected": result.get("corrected", False),
        "correction": result.get("correction", None),
        "quotes": result.get("quotes", []),
    }

'''

# backend/app/api/query.py
# Demo Only

from typing import Optional, List, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.rag.rag_pipeline import RAGPipeline
from app.db.sqlite_store import SQLiteStore


router = APIRouter()

store = SQLiteStore()
rag = RAGPipeline()


# =========================================================
# Request models
# =========================================================

class QueryRequest(BaseModel):
    question: str
    top_k: int = 3
    mode: Literal["normal", "quotes_only"] = "normal"
    model: Literal["fast", "smart"] = "fast"
    sources: Optional[List[str]] = None

    # When supplied, this question belongs to a persistent
    # Research Expert conversation.
    expert_id: Optional[int] = None


# =========================================================
# Response models
# =========================================================

class Citation(BaseModel):
    source: Optional[str] = None
    chunk_id: Optional[int] = None
    start: Optional[int] = None
    end: Optional[int] = None
    page: Optional[int] = None
    section: Optional[str] = None
    score: Optional[float] = None
    text_preview: Optional[str] = None


class CorrectionInfo(BaseModel):
    id: int
    created_at: str
    note: Optional[str] = None
    corrected_answer: str
    is_supported: Optional[bool] = None
    support_note: Optional[str] = None
    support_score: Optional[float] = None

    # May be null for normal Assistant corrections.
    expert_message_id: Optional[int] = None


class QuoteItem(BaseModel):
    source: Optional[str] = None
    chunk_id: Optional[int] = None
    text: str
    start: Optional[int] = None
    end: Optional[int] = None
    page: Optional[int] = None
    section: Optional[str] = None


class QueryResponse(BaseModel):
    answer: str
    citations: List[Citation]
    retrieved_context: List[str]

    corrected: bool = False
    correction: Optional[CorrectionInfo] = None

    quotes: List[QuoteItem] = []

    # Exact saved Expert conversation message.
    # Null when using the normal Assistant.
    expert_message_id: Optional[int] = None


# =========================================================
# Query endpoint
# =========================================================

@router.post(
    "/query",
    response_model=QueryResponse,
)
def query_rag(
    request: QueryRequest,
):
    question = (
        request.question
        or ""
    ).strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question is required",
        )

    # -----------------------------------------------------
    # Research Expert validation
    # -----------------------------------------------------

    expert = None
    effective_sources = request.sources

    if request.expert_id is not None:

        expert = store.get_research_expert(
            request.expert_id
        )

        if expert is None:
            raise HTTPException(
                status_code=404,
                detail="Research Expert not found",
            )

        # Important:
        # When an Expert is active, use the Expert's SAVED
        # sources as the authoritative knowledge boundary.
        #
        # Do not trust an arbitrary source list supplied by
        # the browser.
        expert_sources = (
            expert.get("sources")
            or []
        )

        if not expert_sources:
            raise HTTPException(
                status_code=400,
                detail=(
                    "This Research Expert has "
                    "no saved research sources"
                ),
            )

        effective_sources = expert_sources

    # -----------------------------------------------------
    # Run the existing RAG pipeline
    # -----------------------------------------------------

    result = rag.query(
        question=question,
        top_k=request.top_k,
        mode=request.mode,
        model=request.model,
        sources=effective_sources,
        expert_id=request.expert_id,
    )

    answer = result.get(
        "answer",
        "",
    )

    citations = result.get(
        "citations",
        [],
    )

    # -----------------------------------------------------
    # Preserve normal/global history
    # -----------------------------------------------------

    store.save_chat(
        question=question,
        answer=answer,
        citations=citations,
    )

    # -----------------------------------------------------
    # Save persistent Expert conversation
    # -----------------------------------------------------

    expert_message_id = None

    if expert is not None:

        # If this answer came from an existing human correction,
        # keep using the original Expert message that owns that
        # correction instead of creating another detached message.
        if (
            result.get("corrected")
            and result.get("correction")
            and result["correction"].get("expert_message_id") is not None
        ):
            expert_message_id = result["correction"]["expert_message_id"]

        else:
            expert_message_id = store.save_expert_message(
                expert_id=request.expert_id,
                question=question,
                answer=answer,
                citations=citations,
            )

    # -----------------------------------------------------
    # Return answer
    # -----------------------------------------------------

    correction = result.get(
        "correction",
        None,
    )

    return {
        "answer": answer,

        "citations": citations,

        "retrieved_context": result.get(
            "retrieved_context",
            [],
        ),

        "corrected": result.get(
            "corrected",
            False,
        ),

        "correction": correction,

        "quotes": result.get(
            "quotes",
            [],
        ),

        # This is the critical new value.
        "expert_message_id": (
            expert_message_id
        ),
    }