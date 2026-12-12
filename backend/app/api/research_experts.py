# backend/app/api/research_experts.py

from typing import Any, Dict, List, Optional
from pathlib import Path
import re

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db.sqlite_store import SQLiteStore
from app.vectorstore.chroma_store import ChromaStore

# Reuse the existing Paper Map engine.
# This means Research Expert and Paper Map use the same
# structured research knowledge instead of creating two
# competing extraction systems.
from app.api.kb_mindmap import (
    MindmapRequest,
    kb_mindmap,
)


router = APIRouter()

store = SQLiteStore()
chroma = ChromaStore()


# =========================================================
# Pydantic models
# =========================================================

class ResearchExpertCreate(BaseModel):
    name: str
    research_focus: Optional[str] = None
    sources: List[str]


class ResearchExpertItem(BaseModel):
    id: int
    created_at: str
    name: str
    research_focus: Optional[str] = None
    sources: List[str]
    profile: Optional[Dict[str, Any]] = None

class ExpertHistoryCorrection(BaseModel):
    id: int
    created_at: str
    question: str
    original_answer: str
    corrected_answer: str
    note: Optional[str] = None
    is_supported: Optional[bool] = None
    support_note: Optional[str] = None
    support_score: Optional[float] = None
    expert_message_id: Optional[int] = None


class ResearchExpertHistoryItem(BaseModel):
    id: int
    expert_id: int
    created_at: str
    question: str
    answer: str
    citations: List[Dict[str, Any]]

    corrected: bool = False
    correction: Optional[ExpertHistoryCorrection] = None

# =========================================================
# Helpers
# =========================================================

def clean_source_name(source: str) -> str:
    """
    Convert stored filenames into cleaner research-paper names.

    Example:
    1_ECG-FM an open electrocardiogram foundation model.pdf

    becomes:

    ECG-FM an open electrocardiogram foundation model
    """

    if not source:
        return "Research source"

    name = Path(source).stem

    # Remove leading numbering such as:
    # 1_
    # 2-
    # 11.
    name = re.sub(
        r"^\s*\d+\s*[_\-.]\s*",
        "",
        name,
    )

    name = name.replace("_", " ")
    name = re.sub(r"\s+", " ", name).strip()

    return name


def normalize_section_key(title: str) -> str:
    """
    Convert Paper Map section titles into stable keys
    for the Research Expert profile.
    """

    title = (title or "").strip().lower()

    mapping = {
        "overview": "research_context",
        "data / datasets": "datasets_evidence",
        "model / architecture": "model_architecture",
        "method / training": "methods_training",
        "results": "results_performance",
        "conclusion / usefulness": "conclusion_usefulness",
    }

    return mapping.get(
        title,
        re.sub(
            r"[^a-z0-9]+",
            "_",
            title,
        ).strip("_")
        or "other",
    )


def build_expert_profile_from_maps(
    expert: Dict[str, Any],
    map_result: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Convert the existing Paper Map structures into a persistent
    Research Expert knowledge profile.

    No LLM generation occurs here.

    All knowledge comes directly from the structured source maps.
    """

    saved_sources = expert.get("sources") or []

    per_doc = map_result.get("per_doc") or {}

    source_profiles: List[Dict[str, Any]] = []

    # Aggregated knowledge across the whole Expert.
    knowledge = {
        "research_context": [],
        "datasets_evidence": [],
        "model_architecture": [],
        "methods_training": [],
        "results_performance": [],
        "conclusion_usefulness": [],
    }

    source_modes = {}

    for source in saved_sources:

        doc_data = per_doc.get(source)

        if not isinstance(doc_data, dict):
            continue

        sections = doc_data.get("sections") or []
        mode = doc_data.get("mode") or "unknown"

        source_label = clean_source_name(source)

        source_modes[source] = mode

        clean_sections = []

        for section in sections:

            if not isinstance(section, dict):
                continue

            title = str(
                section.get("title") or ""
            ).strip()

            bullets = section.get("bullets") or []

            clean_bullets = []

            for bullet in bullets:

                if not isinstance(bullet, str):
                    continue

                text = re.sub(
                    r"\s+",
                    " ",
                    bullet,
                ).strip()

                if not text:
                    continue

                clean_bullets.append(text)

            if not title or not clean_bullets:
                continue

            clean_sections.append(
                {
                    "title": title,
                    "bullets": clean_bullets,
                }
            )

            section_key = normalize_section_key(
                title
            )

            if section_key not in knowledge:
                knowledge[section_key] = []

            for bullet in clean_bullets:

                knowledge[section_key].append(
                    {
                        "source": source,
                        "source_label": source_label,
                        "text": bullet,
                    }
                )

        source_profiles.append(
            {
                "source": source,
                "source_label": source_label,
                "knowledge_mode": mode,
                "sections": clean_sections,
            }
        )

    # -----------------------------------------------------
    # Remove duplicate aggregated knowledge
    # -----------------------------------------------------

    for key, items in knowledge.items():

        seen = set()
        deduped = []

        for item in items:

            fingerprint = (
                item.get("text", "")
                .strip()
                .lower()
            )

            if not fingerprint:
                continue

            if fingerprint in seen:
                continue

            seen.add(fingerprint)
            deduped.append(item)

        knowledge[key] = deduped

    # -----------------------------------------------------
    # Determine unavailable sources
    # -----------------------------------------------------

    available_sources = [
        source
        for source in saved_sources
        if source in per_doc
    ]

    missing_sources = [
        source
        for source in saved_sources
        if source not in per_doc
    ]

    # -----------------------------------------------------
    # Persistent Expert profile
    # -----------------------------------------------------

    profile = {
        "profile_version": 1,

        "profile_type": "structured_research_expert",

        "research_focus": (
            expert.get("research_focus")
            or "Not specified"
        ),

        "source_count": len(
            available_sources
        ),

        "sources": available_sources,

        "source_labels": [
            clean_source_name(source)
            for source in available_sources
        ],

        "missing_sources": missing_sources,

        # Full paper-by-paper knowledge.
        "source_profiles": source_profiles,

        # Combined knowledge areas across all selected papers.
        "knowledge": knowledge,

        # Useful provenance.
        "source_modes": source_modes,

        "generation_method": (
            "Structured knowledge extraction "
            "from indexed research documents"
        ),
    }

    return profile


# =========================================================
# POST - Create Research Expert
# =========================================================

@router.post(
    "/research-experts",
    response_model=ResearchExpertItem,
)
def create_research_expert(
    req: ResearchExpertCreate,
):

    name = (
        req.name
        or ""
    ).strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Expert name is required",
        )

    sources = [
        source.strip()
        for source in req.sources
        if isinstance(source, str)
        and source.strip()
    ]

    # Remove duplicate filenames while preserving order.
    sources = list(
        dict.fromkeys(sources)
    )

    if not sources:
        raise HTTPException(
            status_code=400,
            detail="Select at least one research source",
        )

    # -----------------------------------------------------
    # Validate that sources genuinely exist in Chroma
    # -----------------------------------------------------

    indexed_sources = set(
        chroma.list_sources()
    )

    missing_sources = [
        source
        for source in sources
        if source not in indexed_sources
    ]

    if missing_sources:
        raise HTTPException(
            status_code=400,
            detail={
                "message": (
                    "One or more selected sources "
                    "are not indexed."
                ),
                "missing_sources": missing_sources,
            },
        )

    research_focus = (
        req.research_focus.strip()
        if (
            req.research_focus
            and req.research_focus.strip()
        )
        else None
    )

    # -----------------------------------------------------
    # Save persistent Expert
    # -----------------------------------------------------

    expert_id = (
        store.save_research_expert(
            name=name,
            research_focus=research_focus,
            sources=sources,
            profile=None,
        )
    )

    expert = (
        store.get_research_expert(
            expert_id
        )
    )

    if expert is None:
        raise HTTPException(
            status_code=500,
            detail=(
                "Research Expert was created "
                "but could not be loaded"
            ),
        )

    return expert


# =========================================================
# GET - List Research Experts
# =========================================================

@router.get(
    "/research-experts",
    response_model=List[ResearchExpertItem],
)
def list_research_experts(
    limit: int = 50,
):

    limit = max(
        1,
        min(limit, 200),
    )

    return (
        store.list_research_experts(
            limit=limit
        )
    )


# =========================================================
# GET - One Research Expert
# =========================================================

@router.get(
    "/research-experts/{expert_id}",
    response_model=ResearchExpertItem,
)
def get_research_expert(
    expert_id: int,
):

    expert = (
        store.get_research_expert(
            expert_id
        )
    )

    if expert is None:
        raise HTTPException(
            status_code=404,
            detail="Research Expert not found",
        )

    return expert


# =========================================================
# POST - Build / Regenerate Expert Profile
# =========================================================

@router.post(
    "/research-experts/{expert_id}/generate-profile",
    response_model=ResearchExpertItem,
)
def generate_research_expert_profile(
    expert_id: int,
):
    """
    Build a persistent Research Expert profile from the same
    structured knowledge used by Paper Map.

    Important:
    This does NOT invoke the local LLM.

    Therefore:
    - no prompt-context overflow
    - no unfinished generated sections
    - no hallucinated structure
    - much faster profile creation
    """

    # -----------------------------------------------------
    # Load saved Expert
    # -----------------------------------------------------

    expert = (
        store.get_research_expert(
            expert_id
        )
    )

    if expert is None:
        raise HTTPException(
            status_code=404,
            detail="Research Expert not found",
        )

    saved_sources = (
        expert.get("sources")
        or []
    )

    if not saved_sources:
        raise HTTPException(
            status_code=400,
            detail=(
                "This Research Expert has "
                "no research sources"
            ),
        )

    # -----------------------------------------------------
    # Check which sources are still indexed
    # -----------------------------------------------------

    indexed_sources = set(
        chroma.list_sources()
    )

    available_sources = [
        source
        for source in saved_sources
        if source in indexed_sources
    ]

    missing_sources = [
        source
        for source in saved_sources
        if source not in indexed_sources
    ]

    if not available_sources:
        raise HTTPException(
            status_code=400,
            detail={
                "message": (
                    "None of this Research Expert's "
                    "sources are currently indexed."
                ),
                "missing_sources": missing_sources,
            },
        )

    # -----------------------------------------------------
    # Reuse Paper Map structured knowledge
    # -----------------------------------------------------

    try:

        map_request = MindmapRequest(
            sources=available_sources,

            # Same conservative settings already used
            # by the working Paper Map system.
            max_chunks_per_source=70,
            max_chars_per_chunk=900,
            max_chars_total_per_doc=22000,
            max_sections=6,
            bullets_per_section=3,
            detail_mode="fast",
        )

        map_result = kb_mindmap(
            map_request
        )

    except Exception as exc:

        print(
            "[RESEARCH EXPERT MAP ERROR]",
            str(exc),
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "Could not build structured "
                "research knowledge for this Expert"
            ),
        )

    # -----------------------------------------------------
    # Validate Paper Map output
    # -----------------------------------------------------

    per_doc = (
        map_result.get("per_doc")
        if isinstance(map_result, dict)
        else None
    )

    if not per_doc:
        raise HTTPException(
            status_code=500,
            detail=(
                "No structured research knowledge "
                "was produced for the selected sources"
            ),
        )

    # -----------------------------------------------------
    # Build Expert artifact
    # -----------------------------------------------------

    profile = build_expert_profile_from_maps(
        expert=expert,
        map_result=map_result,
    )

    source_profiles = (
        profile.get("source_profiles")
        or []
    )

    if not source_profiles:
        raise HTTPException(
            status_code=500,
            detail=(
                "The selected documents did not "
                "produce a usable Research Expert profile"
            ),
        )

    # -----------------------------------------------------
    # Persist Expert profile
    # -----------------------------------------------------

    updated = (
        store.update_research_expert_profile(
            expert_id=expert_id,
            profile=profile,
        )
    )

    if updated == 0:
        raise HTTPException(
            status_code=404,
            detail=(
                "Research Expert could "
                "not be updated"
            ),
        )

    refreshed = (
        store.get_research_expert(
            expert_id
        )
    )

    if refreshed is None:
        raise HTTPException(
            status_code=500,
            detail=(
                "Research Expert profile was saved "
                "but could not be reloaded"
            ),
        )

    return refreshed

@router.get(
    "/research-experts/{expert_id}/history",
    response_model=List[ResearchExpertHistoryItem],
)
def get_research_expert_history(
    expert_id: int,
    limit: int = 100,
):
    expert = store.get_research_expert(
        expert_id
    )

    if expert is None:
        raise HTTPException(
            status_code=404,
            detail="Research Expert not found",
        )

    limit = max(
        1,
        min(limit, 500),
    )

    return store.list_expert_messages(
        expert_id=expert_id,
        limit=limit,
    )


# =========================================================
# DELETE - Research Expert
# =========================================================

@router.delete(
    "/research-experts/{expert_id}",
    response_model=dict,
)
def delete_research_expert(
    expert_id: int,
):

    store.delete_expert_messages(
        expert_id
    )
    deleted = (
        store.delete_research_expert(
            expert_id
        )
    )

    if deleted == 0:
        raise HTTPException(
            status_code=404,
            detail="Research Expert not found",
        )

    return {
        "status": "ok",
        "deleted": True,
        "expert_id": expert_id,
    }