'''

# backend/app/api/corrections.py

from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Optional

from app.db.sqlite_store import SQLiteStore

router = APIRouter()
store = SQLiteStore()


class CorrectionRequest(BaseModel):
    question: str
    original_answer: str
    corrected_answer: str
    note: Optional[str] = None


class CorrectionItem(BaseModel):
    id: int
    created_at: str
    question: str
    original_answer: str
    corrected_answer: str
    note: Optional[str] = None


@router.post("/corrections", response_model=dict)
def save_correction(req: CorrectionRequest):
    new_id = store.save_correction(
        question=req.question,
        original_answer=req.original_answer,
        corrected_answer=req.corrected_answer,
        note=req.note,
    )
    return {"status": "ok", "id": new_id}


@router.get("/corrections", response_model=List[CorrectionItem])
def list_corrections(limit: int = 50):
    return store.list_corrections(limit=limit)

'''

'''
# backend/app/api/corrections.py

from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Optional

from app.db.sqlite_store import SQLiteStore
from app.vectorstore.chroma_store import ChromaStore
from app.rag.support_check import support_check

router = APIRouter()
store = SQLiteStore()
chroma = ChromaStore()


class CorrectionRequest(BaseModel):
    question: str
    original_answer: str
    corrected_answer: str
    note: Optional[str] = None


class CorrectionItem(BaseModel):
    id: int
    created_at: str
    question: str
    original_answer: str
    corrected_answer: str
    note: Optional[str] = None

    # NEW (Trust layer)
    is_supported: Optional[bool] = True
    support_note: Optional[str] = None


@router.post("/corrections", response_model=dict)
def save_correction(req: CorrectionRequest):
    # 1) Retrieve context to validate the correction (trust layer)
    results = chroma.query(req.question, n_results=3)

    docs = results.get("documents") or [[]]
    retrieved_chunks = docs[0] if len(docs) > 0 else []

    is_supported, note = support_check(req.corrected_answer, retrieved_chunks)

    # 2) Save correction with flags
    new_id = store.save_correction(
        question=req.question,
        original_answer=req.original_answer,
        corrected_answer=req.corrected_answer,
        note=req.note,
        is_supported=1 if is_supported else 0,
        support_note=note,
    )

    return {
        "status": "ok",
        "id": new_id,
        "is_supported": is_supported,
        "support_note": note,
    }


@router.get("/corrections", response_model=List[CorrectionItem])
def list_corrections(limit: int = 50):
    return store.list_corrections(limit=limit)
'''

'''
#previous
# backend/app/api/corrections.py

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional

from app.db.sqlite_store import SQLiteStore
from app.vectorstore.chroma_store import ChromaStore
from app.rag.support_check import support_check


router = APIRouter()

store = SQLiteStore()
chroma = ChromaStore()


# =========================================================
# Request / response models
# =========================================================

class CorrectionRequest(BaseModel):
    question: str
    original_answer: str
    corrected_answer: str
    note: Optional[str] = None

    # Present only when this correction belongs to a saved
    # Research Expert conversation.
    expert_message_id: Optional[int] = None


class RevertRequest(BaseModel):
    question: str

    # If provided, revert the correction attached to this
    # exact Research Expert conversation message.
    expert_message_id: Optional[int] = None


class CorrectionItem(BaseModel):
    id: int
    created_at: str
    question: str
    original_answer: str
    corrected_answer: str
    note: Optional[str] = None

    is_supported: Optional[bool] = True
    support_note: Optional[str] = None

    # Null for normal Assistant corrections.
    expert_message_id: Optional[int] = None


# =========================================================
# Helpers
# =========================================================

def get_support_context(
    question: str,
    expert_message_id: Optional[int] = None,
) -> List[str]:
    """
    Retrieve evidence for correction validation.

    For an Expert correction:
    - verify the exact Expert message exists
    - prefer retrieval restricted to the Expert's saved sources

    For a normal Assistant correction:
    - use normal KB retrieval
    """

    # -----------------------------------------------------
    # Research Expert correction
    # -----------------------------------------------------

    if expert_message_id is not None:

        expert_message = store.get_expert_message(
            expert_message_id
        )

        if expert_message is None:
            raise HTTPException(
                status_code=404,
                detail="Research Expert conversation message not found",
            )

        expert_id = expert_message.get(
            "expert_id"
        )

        expert = store.get_research_expert(
            expert_id
        )

        if expert is None:
            raise HTTPException(
                status_code=404,
                detail="Research Expert not found",
            )

        expert_sources = (
            expert.get("sources")
            or []
        )

        # Restrict support validation to the Expert's
        # saved research boundary.
        results = chroma.query(
            question,
            n_results=3,
            sources=expert_sources or None,
        )

    # -----------------------------------------------------
    # Normal Assistant correction
    # -----------------------------------------------------

    else:

        results = chroma.query(
            question,
            n_results=3,
        )

    documents = (
        results.get("documents")
        or [[]]
    )

    if not documents:
        return []

    return (
        documents[0]
        if len(documents) > 0
        else []
    )


# =========================================================
# Save correction
# =========================================================

@router.post(
    "/corrections/assess",
    response_model=dict,
)
def assess_correction(
    req: CorrectionRequest,
):
    """
    Assess the corrected answer against retrieved context without persisting.
    Returns is_supported, support_note, support_score for the frontend to display prior to saving.
    """
    question = (req.question or "").strip()
    corrected_answer = (req.corrected_answer or "").strip()

    if not question or not corrected_answer:
        raise HTTPException(status_code=400, detail="question and corrected_answer are required")

    retrieved_chunks = get_support_context(question=question, expert_message_id=req.expert_message_id)
    is_supported, support_note, support_score = support_check(corrected_answer, retrieved_chunks)

    return {
        "is_supported": is_supported,
        "support_note": support_note,
        "support_score": float(support_score),
    }


@router.post(
    "/corrections",
    response_model=dict,
)
def save_correction(
    req: CorrectionRequest,
):
    question = (
        req.question
        or ""
    ).strip()

    original_answer = (
        req.original_answer
        or ""
    ).strip()

    corrected_answer = (
        req.corrected_answer
        or ""
    ).strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question is required",
        )

    if not original_answer:
        raise HTTPException(
            status_code=400,
            detail="Original answer is required",
        )

    if not corrected_answer:
        raise HTTPException(
            status_code=400,
            detail="Corrected answer is required",
        )

    # -----------------------------------------------------
    # Validate Expert-message relationship
    # -----------------------------------------------------

    if req.expert_message_id is not None:

        expert_message = store.get_expert_message(
            req.expert_message_id
        )

        if expert_message is None:
            raise HTTPException(
                status_code=404,
                detail="Research Expert conversation message not found",
            )

        # Ensure the correction is being attached to the
        # same question stored in that Expert message.
        saved_question = (
            expert_message.get("question")
            or ""
        ).strip()

        if saved_question != question:
            raise HTTPException(
                status_code=400,
                detail=(
                    "The correction question does not match "
                    "the selected Research Expert message."
                ),
            )

    # -----------------------------------------------------
    # Retrieve evidence for trust-layer validation
    # -----------------------------------------------------

    retrieved_chunks = get_support_context(
        question=question,
        expert_message_id=req.expert_message_id,
    )

    # -----------------------------------------------------
    # Trust-layer support check
    # -----------------------------------------------------

    is_supported, support_note, support_score = support_check(
        corrected_answer,
        retrieved_chunks,
    )

    # -----------------------------------------------------
    # Persist correction
    # -----------------------------------------------------

    new_id = store.save_correction(
        question=question,
        original_answer=original_answer,
        corrected_answer=corrected_answer,
        note=(
            req.note.strip()
            if req.note and req.note.strip()
            else None
        ),
        is_supported=(
            1
            if is_supported
            else 0
        ),
        support_note=support_note,
        support_score=float(support_score),
        expert_message_id=req.expert_message_id,
    )

    return {
        "status": "ok",
        "id": new_id,
        "is_supported": is_supported,
        "support_note": support_note,
        "support_score": float(support_score),
        "expert_message_id": req.expert_message_id,
    }


# =========================================================
# List corrections
# =========================================================

@router.get(
    "/corrections",
    response_model=List[CorrectionItem],
)
def list_corrections(
    limit: int = 50,
):
    limit = max(
        1,
        min(limit, 500),
    )

    return store.list_corrections(
        limit=limit
    )


# =========================================================
# Revert latest correction
# =========================================================

@router.post(
    "/corrections/revert",
    response_model=dict,
)
def revert_latest(
    req: RevertRequest,
):
    # -----------------------------------------------------
    # Research Expert correction
    # -----------------------------------------------------

    if req.expert_message_id is not None:

        expert_message = store.get_expert_message(
            req.expert_message_id
        )

        if expert_message is None:
            raise HTTPException(
                status_code=404,
                detail="Research Expert conversation message not found",
            )

        deleted_id = (
            store.revert_latest_expert_correction(
                req.expert_message_id
            )
        )

    # -----------------------------------------------------
    # Normal Assistant correction
    # -----------------------------------------------------

    else:

        deleted_id = (
            store.revert_latest_correction(
                req.question
            )
        )

    if deleted_id is None:
        return {
            "status": "ok",
            "reverted": False,
            "deleted_id": None,
        }

    return {
        "status": "ok",
        "reverted": True,
        "deleted_id": deleted_id,
    }


# =========================================================
# Delete correction by ID
# =========================================================

@router.delete(
    "/corrections/{correction_id}",
    response_model=dict,
)
def delete_correction(
    correction_id: int,
):
    deleted = store.delete_correction_by_id(
        correction_id
    )

    if deleted == 0:
        raise HTTPException(
            status_code=404,
            detail="Correction not found",
        )

    return {
        "status": "ok",
        "deleted": deleted,
    }
    
'''

'''

# backend/app/api/corrections.py

from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Optional

from app.db.sqlite_store import SQLiteStore

router = APIRouter()
store = SQLiteStore()


class CorrectionRequest(BaseModel):
    question: str
    original_answer: str
    corrected_answer: str
    note: Optional[str] = None


class CorrectionItem(BaseModel):
    id: int
    created_at: str
    question: str
    original_answer: str
    corrected_answer: str
    note: Optional[str] = None


@router.post("/corrections", response_model=dict)
def save_correction(req: CorrectionRequest):
    new_id = store.save_correction(
        question=req.question,
        original_answer=req.original_answer,
        corrected_answer=req.corrected_answer,
        note=req.note,
    )
    return {"status": "ok", "id": new_id}


@router.get("/corrections", response_model=List[CorrectionItem])
def list_corrections(limit: int = 50):
    return store.list_corrections(limit=limit)

'''

'''
# backend/app/api/corrections.py

from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Optional

from app.db.sqlite_store import SQLiteStore
from app.vectorstore.chroma_store import ChromaStore
from app.rag.support_check import support_check

router = APIRouter()
store = SQLiteStore()
chroma = ChromaStore()


class CorrectionRequest(BaseModel):
    question: str
    original_answer: str
    corrected_answer: str
    note: Optional[str] = None


class CorrectionItem(BaseModel):
    id: int
    created_at: str
    question: str
    original_answer: str
    corrected_answer: str
    note: Optional[str] = None

    # NEW (Trust layer)
    is_supported: Optional[bool] = True
    support_note: Optional[str] = None


@router.post("/corrections", response_model=dict)
def save_correction(req: CorrectionRequest):
    # 1) Retrieve context to validate the correction (trust layer)
    results = chroma.query(req.question, n_results=3)

    docs = results.get("documents") or [[]]
    retrieved_chunks = docs[0] if len(docs) > 0 else []

    is_supported, note = support_check(req.corrected_answer, retrieved_chunks)

    # 2) Save correction with flags
    new_id = store.save_correction(
        question=req.question,
        original_answer=req.original_answer,
        corrected_answer=req.corrected_answer,
        note=req.note,
        is_supported=1 if is_supported else 0,
        support_note=note,
    )

    return {
        "status": "ok",
        "id": new_id,
        "is_supported": is_supported,
        "support_note": note,
    }


@router.get("/corrections", response_model=List[CorrectionItem])
def list_corrections(limit: int = 50):
    return store.list_corrections(limit=limit)
'''

# backend/app/api/corrections.py

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional

from app.db.sqlite_store import SQLiteStore
from app.vectorstore.chroma_store import ChromaStore
from app.rag.support_check import support_check


router = APIRouter()

store = SQLiteStore()
chroma = ChromaStore()


# =========================================================
# Request / response models
# =========================================================

class CorrectionRequest(BaseModel):
    question: str
    original_answer: str
    corrected_answer: str
    note: Optional[str] = None

    # Present only when this correction belongs to a saved
    # Research Expert conversation.
    expert_message_id: Optional[int] = None


class CorrectionAssessRequest(BaseModel):
    question: str
    corrected_answer: str
    expert_message_id: Optional[int] = None


class RevertRequest(BaseModel):
    question: str

    # If provided, revert the correction attached to this
    # exact Research Expert conversation message.
    expert_message_id: Optional[int] = None


class CorrectionItem(BaseModel):
    id: int
    created_at: str
    question: str
    original_answer: str
    corrected_answer: str
    note: Optional[str] = None

    is_supported: Optional[bool] = True
    support_note: Optional[str] = None
    support_score: Optional[float] = None

    # Null for normal Assistant corrections.
    expert_message_id: Optional[int] = None


# =========================================================
# Helpers
# =========================================================

def get_support_context(
    question: str,
    expert_message_id: Optional[int] = None,
) -> List[str]:
    """
    Retrieve evidence for correction validation.

    For an Expert correction:
    - verify the exact Expert message exists
    - prefer retrieval restricted to the Expert's saved sources

    For a normal Assistant correction:
    - use normal KB retrieval
    """

    # -----------------------------------------------------
    # Research Expert correction
    # -----------------------------------------------------

    if expert_message_id is not None:

        expert_message = store.get_expert_message(
            expert_message_id
        )

        if expert_message is None:
            raise HTTPException(
                status_code=404,
                detail="Research Expert conversation message not found",
            )

        expert_id = expert_message.get(
            "expert_id"
        )

        expert = store.get_research_expert(
            expert_id
        )

        if expert is None:
            raise HTTPException(
                status_code=404,
                detail="Research Expert not found",
            )

        expert_sources = (
            expert.get("sources")
            or []
        )

        # Restrict support validation to the Expert's
        # saved research boundary.
        results = chroma.query(
            question,
            n_results=3,
            sources=expert_sources or None,
        )

    # -----------------------------------------------------
    # Normal Assistant correction
    # -----------------------------------------------------

    else:

        results = chroma.query(
            question,
            n_results=3,
        )

    documents = (
        results.get("documents")
        or [[]]
    )

    if not documents:
        return []

    return (
        documents[0]
        if len(documents) > 0
        else []
    )


# =========================================================
# Save correction
# =========================================================

@router.post(
    "/corrections/assess",
    response_model=dict,
)
def assess_correction(
    req: CorrectionAssessRequest,
):
    """
    Assess the corrected answer against retrieved context without persisting.
    Returns is_supported, support_note, support_score for the frontend to display prior to saving.
    """
    question = (req.question or "").strip()
    corrected_answer = (req.corrected_answer or "").strip()

    if not question or not corrected_answer:
        raise HTTPException(status_code=400, detail="question and corrected_answer are required")

    retrieved_chunks = get_support_context(question=question, expert_message_id=req.expert_message_id)
    is_supported, support_note, support_score = support_check(corrected_answer, retrieved_chunks)

    return {
        "is_supported": is_supported,
        "support_note": support_note,
        "support_score": float(support_score),
    }


@router.post(
    "/corrections",
    response_model=dict,
)
def save_correction(
    req: CorrectionRequest,
):
    question = (
        req.question
        or ""
    ).strip()

    original_answer = (
        req.original_answer
        or ""
    ).strip()

    corrected_answer = (
        req.corrected_answer
        or ""
    ).strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question is required",
        )

    if not original_answer:
        raise HTTPException(
            status_code=400,
            detail="Original answer is required",
        )

    if not corrected_answer:
        raise HTTPException(
            status_code=400,
            detail="Corrected answer is required",
        )

    # -----------------------------------------------------
    # Validate Expert-message relationship
    # -----------------------------------------------------

    if req.expert_message_id is not None:

        expert_message = store.get_expert_message(
            req.expert_message_id
        )

        if expert_message is None:
            raise HTTPException(
                status_code=404,
                detail="Research Expert conversation message not found",
            )

        # Ensure the correction is being attached to the
        # same question stored in that Expert message.
        saved_question = (
            expert_message.get("question")
            or ""
        ).strip()

        if saved_question != question:
            raise HTTPException(
                status_code=400,
                detail=(
                    "The correction question does not match "
                    "the selected Research Expert message."
                ),
            )

    # -----------------------------------------------------
    # Retrieve evidence for trust-layer validation
    # -----------------------------------------------------

    retrieved_chunks = get_support_context(
        question=question,
        expert_message_id=req.expert_message_id,
    )

    # -----------------------------------------------------
    # Trust-layer support check
    # -----------------------------------------------------

    is_supported, support_note, support_score = support_check(
        corrected_answer,
        retrieved_chunks,
    )

    # -----------------------------------------------------
    # Persist correction
    # -----------------------------------------------------

    new_id = store.save_correction(
        question=question,
        original_answer=original_answer,
        corrected_answer=corrected_answer,
        note=(
            req.note.strip()
            if req.note and req.note.strip()
            else None
        ),
        is_supported=(
            1
            if is_supported
            else 0
        ),
        support_note=support_note,
        support_score=float(support_score),
        expert_message_id=req.expert_message_id,
    )

    return {
        "status": "ok",
        "id": new_id,
        "is_supported": is_supported,
        "support_note": support_note,
        "support_score": float(support_score),
        "expert_message_id": req.expert_message_id,
    }


# =========================================================
# List corrections
# =========================================================

@router.get(
    "/corrections",
    response_model=List[CorrectionItem],
)
def list_corrections(
    limit: int = 50,
):
    limit = max(
        1,
        min(limit, 500),
    )

    return store.list_corrections(
        limit=limit
    )


# =========================================================
# Revert latest correction
# =========================================================

@router.post(
    "/corrections/revert",
    response_model=dict,
)
def revert_latest(
    req: RevertRequest,
):
    # -----------------------------------------------------
    # Research Expert correction
    # -----------------------------------------------------

    if req.expert_message_id is not None:

        expert_message = store.get_expert_message(
            req.expert_message_id
        )

        if expert_message is None:
            raise HTTPException(
                status_code=404,
                detail="Research Expert conversation message not found",
            )

        deleted_id = (
            store.revert_latest_expert_correction(
                req.expert_message_id
            )
        )

    # -----------------------------------------------------
    # Normal Assistant correction
    # -----------------------------------------------------

    else:

        deleted_id = (
            store.revert_latest_correction(
                req.question
            )
        )

    if deleted_id is None:
        return {
            "status": "ok",
            "reverted": False,
            "deleted_id": None,
        }

    return {
        "status": "ok",
        "reverted": True,
        "deleted_id": deleted_id,
    }


# =========================================================
# Delete correction by ID
# =========================================================

@router.delete(
    "/corrections/{correction_id}",
    response_model=dict,
)
def delete_correction(
    correction_id: int,
):
    deleted = store.delete_correction_by_id(
        correction_id
    )

    if deleted == 0:
        raise HTTPException(
            status_code=404,
            detail="Correction not found",
        )

    return {
        "status": "ok",
        "deleted": deleted,
    }