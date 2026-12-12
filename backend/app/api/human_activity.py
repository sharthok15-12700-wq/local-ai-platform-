'''
# backend/app/api/human_activity.py

from fastapi import APIRouter
from typing import Any, Dict, List

from app.db.sqlite_store import SQLiteStore


router = APIRouter()
store = SQLiteStore()


@router.get(
    "/human-activity",
    response_model=dict,
)
def human_activity(
    limit: int = 50,
) -> Dict[str, Any]:

    # Keep limit sensible.
    limit = max(
        1,
        min(limit, 500),
    )

    corrections = store.list_corrections(
        limit=limit
    )

    # =====================================================
    # Summary statistics
    # =====================================================

    total_corrections = len(
        corrections
    )

    supported = sum(
        1
        for item in corrections
        if item.get("is_supported") is True
    )

    review_required = (
        total_corrections - supported
    )

    history = store.list_chat(
        limit=100000
    )

    total_questions = len(
        history
    )

    # Optional useful conference metrics.
    expert_corrections = 0
    assistant_corrections = 0

    # =====================================================
    # Recent human activity
    # =====================================================

    recent: List[Dict[str, Any]] = []

    for item in corrections:

        expert_message_id = item.get(
            "expert_message_id"
        )

        context_type = "assistant"
        expert_id = None
        expert_name = None

        # -------------------------------------------------
        # Resolve Research Expert context
        # -------------------------------------------------

        if expert_message_id is not None:

            expert_message = (
                store.get_expert_message(
                    expert_message_id
                )
            )

            if expert_message is not None:

                expert_id = (
                    expert_message.get(
                        "expert_id"
                    )
                )

                if expert_id is not None:

                    expert = (
                        store.get_research_expert(
                            expert_id
                        )
                    )

                    if expert is not None:

                        context_type = (
                            "research_expert"
                        )

                        expert_name = (
                            expert.get("name")
                        )

        # -------------------------------------------------
        # Context counters
        # -------------------------------------------------

        if context_type == "research_expert":
            expert_corrections += 1
        else:
            assistant_corrections += 1

        # -------------------------------------------------
        # Activity item
        # -------------------------------------------------

        recent.append(
            {
                "id": item["id"],

                "created_at": (
                    item["created_at"]
                ),

                "question": (
                    item["question"]
                ),

                "original_answer": (
                    item["original_answer"]
                ),

                "corrected_answer": (
                    item["corrected_answer"]
                ),

                "rationale": (
                    item.get("note")
                ),

                "is_supported": (
                    item.get(
                        "is_supported",
                        True,
                    )
                ),

                "support_note": (
                    item.get(
                        "support_note"
                    )
                ),

                "support_score": (
                    float(item.get("support_score")) if item.get("support_score") is not None else None
                ),

                # -----------------------------------------
                # Human activity provenance
                # -----------------------------------------

                "context_type": (
                    context_type
                ),

                "expert_message_id": (
                    expert_message_id
                ),

                "expert_id": (
                    expert_id
                ),

                "expert_name": (
                    expert_name
                ),
            }
        )

    # =====================================================
    # Response
    # =====================================================

    return {
        "summary": {
            "total_questions": (
                total_questions
            ),

            "total_corrections": (
                total_corrections
            ),

            "supported_corrections": (
                supported
            ),

            "review_required": (
                review_required
            ),

            "expert_corrections": (
                expert_corrections
            ),

            "assistant_corrections": (
                assistant_corrections
            ),
        },

        "recent_corrections": (
            recent
        ),
    }
'''

# backend/app/api/human_activity.py

from fastapi import APIRouter
from typing import Any, Dict, List

from app.db.sqlite_store import SQLiteStore


router = APIRouter()
store = SQLiteStore()


@router.get(
    "/human-activity",
    response_model=dict,
)
def human_activity(
    limit: int = 50,
) -> Dict[str, Any]:

    # Keep limit sensible.
    limit = max(
        1,
        min(limit, 500),
    )

    corrections = store.list_corrections(
        limit=limit
    )

    # =====================================================
    # Summary statistics
    # =====================================================

    total_corrections = len(
        corrections
    )

    supported = sum(
        1
        for item in corrections
        if (
            float(item.get("support_score")) >= 0.40
            if item.get("support_score") is not None
            else item.get("is_supported") is True
        )
    )

    review_required = (
        total_corrections - supported
    )

    history = store.list_chat(
        limit=100000
    )

    total_questions = len(
        history
    )

    # Optional useful conference metrics.
    expert_corrections = 0
    assistant_corrections = 0

    # =====================================================
    # Recent human activity
    # =====================================================

    recent: List[Dict[str, Any]] = []

    for item in corrections:

        expert_message_id = item.get(
            "expert_message_id"
        )

        context_type = "assistant"
        expert_id = None
        expert_name = None

        # -------------------------------------------------
        # Resolve Research Expert context
        # -------------------------------------------------

        if expert_message_id is not None:

            expert_message = (
                store.get_expert_message(
                    expert_message_id
                )
            )

            if expert_message is not None:

                expert_id = (
                    expert_message.get(
                        "expert_id"
                    )
                )

                if expert_id is not None:

                    expert = (
                        store.get_research_expert(
                            expert_id
                        )
                    )

                    if expert is not None:

                        context_type = (
                            "research_expert"
                        )

                        expert_name = (
                            expert.get("name")
                        )

        # -------------------------------------------------
        # Context counters
        # -------------------------------------------------

        if context_type == "research_expert":
            expert_corrections += 1
        else:
            assistant_corrections += 1

        # -------------------------------------------------
        # Activity item
        # -------------------------------------------------

        recent.append(
            {
                "id": item["id"],

                "created_at": (
                    item["created_at"]
                ),

                "question": (
                    item["question"]
                ),

                "original_answer": (
                    item["original_answer"]
                ),

                "corrected_answer": (
                    item["corrected_answer"]
                ),

                "rationale": (
                    item.get("note")
                ),

                "is_supported": (
                    float(item.get("support_score")) >= 0.40
                    if item.get("support_score") is not None
                    else item.get("is_supported", True)
                ),

                "support_note": (
                    item.get(
                        "support_note"
                    )
                ),

                "support_score": (
                    float(item.get("support_score")) if item.get("support_score") is not None else None
                ),

                # -----------------------------------------
                # Human activity provenance
                # -----------------------------------------

                "context_type": (
                    context_type
                ),

                "expert_message_id": (
                    expert_message_id
                ),

                "expert_id": (
                    expert_id
                ),

                "expert_name": (
                    expert_name
                ),
            }
        )

    # =====================================================
    # Response
    # =====================================================

    return {
        "summary": {
            "total_questions": (
                total_questions
            ),

            "total_corrections": (
                total_corrections
            ),

            "supported_corrections": (
                supported
            ),

            "review_required": (
                review_required
            ),

            "expert_corrections": (
                expert_corrections
            ),

            "assistant_corrections": (
                assistant_corrections
            ),
        },

        "recent_corrections": (
            recent
        ),
    }