'''
#Demo Only 

import re
from typing import Literal, Optional

from app.vectorstore.chroma_store import ChromaStore
from app.rag.prompt_builder import (
    build_prompt,
    build_paper_summary_prompt,
    build_compare_prompt,
)
from app.models.llm_loader import LLMRouter
from app.db.sqlite_store import SQLiteStore


def clean_llm_answer(answer: str) -> str:
    if not answer:
        return ""

    text = answer.strip()
    text = (
        text.replace("<|assistant|>", "")
        .replace("<|user|>", "")
        .replace("<|system|>", "")
        .strip()
    )

    cut_markers = [
        "\nQuestion:",
        "\nUser question:",
        "\nAnswer:",
        "\nResponse:",
        "\nContext:",
        "\nSupport=",
        "\n---",
        "\n===",
        "===",
    ]
    for marker in cut_markers:
        if marker in text:
            text = text.split(marker)[0].strip()

    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    parts = [p.strip() for p in text.split("\n\n") if p.strip()]

    filtered = []
    for p in parts:
        low = p.lower().strip()
        if low in {
            "i don't know.",
            "i don't know",
            "i don't know based on the provided documents.",
        }:
            continue
        if low.startswith("support="):
            continue
        filtered.append(p)

    if filtered:
        answer = filtered[0].strip()
        if "===" in answer:
            answer = answer.split("===")[0].strip()
        return answer

    return text or "I don't know based on the provided documents."

def trim_chunks_to_char_budget(chunks: list[str], max_total_chars: int) -> list[str]:
    trimmed = []
    used = 0

    for chunk in chunks:
        if not isinstance(chunk, str):
            continue

        text = " ".join(chunk.split()).strip()
        if not text:
            continue

        remaining = max_total_chars - used
        if remaining <= 0:
            break

        if len(text) > remaining:
            text = text[:remaining].strip()

        if text:
            trimmed.append(text)
            used += len(text)

    return trimmed



def is_summary_request(question: str) -> bool:
    q = question.lower().strip()
    return any(p in q for p in ["summarize", "summary", "summarise", "main summary", "overview"])


def is_compare_request(question: str) -> bool:
    q = question.lower()
    return any(
        p in q
        for p in [
            "compare",
            "difference",
            "different",
            "vs",
            "versus",
            "both",
            "which one",
            "better",
        ]
    )


def detect_question_type(question: str) -> str:
    q = question.lower()

    if is_compare_request(question):
        return "compare"
    if any(x in q for x in ["dataset", "datasets", "data", "cohort"]):
        return "datasets"
    if any(x in q for x in ["architecture", "model architecture", "backbone"]):
        return "architecture"
    if any(x in q for x in ["method", "methodology", "procedure", "training", "pretraining"]):
        return "methodology"
    if any(x in q for x in ["result", "results", "performance", "metric", "ablation"]):
        return "results"
    if any(x in q for x in ["related work", "prior work", "previous work"]):
        return "related_work"
    if any(x in q for x in ["limitation", "limitations"]):
        return "limitations"
    if any(x in q for x in ["conclusion", "summary"]):
        return "summary"
    return "general"


def _clean_passage(text: str) -> str:
    if not text:
        return ""

    t = " ".join(text.split())
    low = t.lower()

    bad_starts = [
        "research and applications",
        "jamia open",
        "toronto general hospital",
        "corresponding author",
        "department of",
        "university of toronto",
        "vector institute",
    ]
    for bad in bad_starts:
        if low.startswith(bad):
            return ""

    if sum(1 for x in ["canada", "university", "department", "toronto", "email"] if x in low) >= 3:
        return ""

    return t.strip()


def _split_sentences(text: str) -> list[str]:
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [p.strip() for p in parts if p.strip()]


def extractive_answer(question: str, quotes: list[dict], qtype: str) -> str:
    if not quotes:
        return ""

    q = question.lower()

    grouped = {}
    for qitem in quotes:
        src = str(qitem.get("source", "unknown"))
        txt = _clean_passage(qitem.get("text", ""))
        if txt:
            grouped.setdefault(src, []).append(txt)

    if not grouped:
        return ""

    all_sentences = []
    keywords = [w for w in re.findall(r"[a-zA-Z]{4,}", q) if w not in {"model", "paper", "their", "they"}]

    for _, texts in grouped.items():
        for t in texts:
            for s in _split_sentences(t):
                s_low = s.lower()
                score = sum(1 for kw in keywords if kw in s_low)

                if qtype == "related_work" and any(x in s_low for x in ["prior", "previous", "related work", "ssl", "multimodal"]):
                    score += 3
                if qtype == "datasets" and any(x in s_low for x in ["dataset", "cohort", "mimic", "physionet", "ptb", "cpsc"]):
                    score += 3
                if qtype == "architecture" and any(x in s_low for x in ["architecture", "encoder", "transformer", "fusion", "network"]):
                    score += 3

                all_sentences.append((score, s))

    all_sentences.sort(key=lambda x: x[0], reverse=True)

    chosen = []
    seen = set()
    for _, sent in all_sentences:
        norm = sent.lower().strip()
        if norm in seen:
            continue
        seen.add(norm)
        if len(sent) < 40:
            continue
        chosen.append(sent)
        if len(chosen) >= 3:
            break

    return " ".join(chosen).strip()


def build_document_summary_chunks(chunks: list[dict], max_chunks: int = 8) -> list[str]:
    if not chunks:
        return []

    preferred_sections = [
        "abstract",
        "introduction",
        "methodology",
        "methods",
        "results",
        "discussion",
        "conclusion",
        "conclusions",
    ]

    scored = []
    for item in chunks:
        text = item.get("text", "")
        meta = item.get("metadata", {}) or {}
        section = str(meta.get("section", "unknown")).lower()

        score = 0
        for i, sec in enumerate(preferred_sections):
            if sec in section:
                score = 100 - i
                break

        if score == 0:
            score = 10

        cleaned = _clean_passage(text)
        if cleaned:
            scored.append((score, cleaned[:1200]))

    scored.sort(key=lambda x: x[0], reverse=True)

    chosen = []
    seen = set()
    for _, txt in scored:
        if txt in seen:
            continue
        seen.add(txt)
        chosen.append(txt)
        if len(chosen) >= max_chunks:
            break

    return chosen


def build_compare_chunks(chunks: list[dict], max_chunks: int = 5) -> list[str]:
    preferred_sections = [
        "abstract",
        "methodology",
        "methods",
        "results",
        "discussion",
        "conclusion",
        "conclusions",
    ]

    scored = []
    for item in chunks:
        text = item.get("text", "")
        meta = item.get("metadata", {}) or {}
        section = str(meta.get("section", "unknown")).lower()

        score = 0
        for i, sec in enumerate(preferred_sections):
            if sec in section:
                score = 100 - i
                break

        if score == 0:
            score = 8

        cleaned = _clean_passage(text)
        if cleaned:
            scored.append((score, cleaned[:950]))

    scored.sort(key=lambda x: x[0], reverse=True)

    chosen = []
    seen = set()
    for _, txt in scored:
        if txt in seen:
            continue
        seen.add(txt)
        chosen.append(txt)
        if len(chosen) >= max_chunks:
            break

    return chosen


class RAGPipeline:
    def __init__(self):
        self.store = ChromaStore()
        self.llm_router = LLMRouter()
        self.db = SQLiteStore()
        self._demo_cache: dict[str, dict] = {}

    def _make_demo_key(self, prefix: str, model: str, sources: list[str], question: str) -> str:
        src_key = "||".join(sorted(sources))
        return f"{prefix}::{model}::{src_key}::{question.strip().lower()}"

    def query(
        self,
        question: str,
        top_k: int = 3,
        mode: Literal["normal", "quotes_only"] = "normal",
        model: Literal["fast", "smart"] = "fast",
        sources: Optional[list[str]] = None,
        expert_id: Optional[int] = None,
    ) -> dict:
        try:
            if expert_id is not None:
                correction = self.db.get_latest_correction_for_expert(
                    expert_id=expert_id,
                    question=question,
                )
            else:
                correction = self.db.get_latest_correction(
                    question
                )
            qtype = detect_question_type(question)
            summary_request = is_summary_request(question)
            compare_request = is_compare_request(question)
            sources = sources or []

            if correction:
                return {
                    "answer": correction["corrected_answer"],
                    "retrieved_context": [],
                    "citations": [],
                    "quotes": [],
                    "corrected": True,
                    "correction": {
                        "id": correction["id"],
                        "created_at": correction["created_at"],
                        "note": correction["note"],
                        "corrected_answer": correction["corrected_answer"],
                        "is_supported": correction.get("is_supported"),
                        "support_note": correction.get("support_note"),
                        "expert_message_id": correction.get("expert_message_id"),
                    },
                }

            # Demo path 1: summarize one selected paper directly
            if summary_request and len(sources) == 1:
                cache_key = self._make_demo_key("summary", model, sources, question)
                if cache_key in self._demo_cache:
                    return self._demo_cache[cache_key]

                source = sources[0]
                source_chunks = self.store.get_chunks_by_source(source, limit=80)
                summary_chunks = build_document_summary_chunks(source_chunks, max_chunks=6)
                summary_chunks = trim_chunks_to_char_budget(summary_chunks, max_total_chars=4200)

                if summary_chunks:
                    prompt = build_paper_summary_prompt(source, summary_chunks)
                    answer = self.llm_router.generate(
                        prompt,
                        model_key=model,
                        max_tokens=240 if model == "fast" else 320,
                    )
                    answer = clean_llm_answer(answer)

                    if not answer.strip():
                        answer = "I could not generate a good summary from the selected document."

                    citations = []
                    quotes = []
                    for item in source_chunks[:top_k]:
                        meta = item.get("metadata", {}) or {}
                        text = item.get("text", "")
                        citations.append({
                            "source": meta.get("source"),
                            "chunk_id": meta.get("chunk_id"),
                            "start": meta.get("start"),
                            "end": meta.get("end"),
                            "page": meta.get("page"),
                            "section": meta.get("section"),
                            "score": None,
                            "text_preview": (text[:260] + "...") if len(text) > 260 else text,
                        })
                        quotes.append({
                            "source": meta.get("source"),
                            "chunk_id": meta.get("chunk_id"),
                            "start": meta.get("start"),
                            "end": meta.get("end"),
                            "page": meta.get("page"),
                            "section": meta.get("section"),
                            "text": text,
                        })

                    result = {
                        "answer": answer,
                        "retrieved_context": summary_chunks,
                        "citations": citations[:top_k],
                        "quotes": quotes[:top_k],
                        "corrected": False,
                        "correction": None,
                    }
                    self._demo_cache[cache_key] = result
                    return result

            # Demo path 2: compare exactly two selected papers directly
            if compare_request and len(sources) == 2:
                cache_key = self._make_demo_key("compare", model, sources, question)
                if cache_key in self._demo_cache:
                    return self._demo_cache[cache_key]

                source_a, source_b = sources[0], sources[1]
                

                chunks_a = self.store.get_chunks_by_source(source_a, limit=80)
                chunks_b = self.store.get_chunks_by_source(source_b, limit=80)

                compare_a = build_compare_chunks(chunks_a, max_chunks=4)
                compare_b = build_compare_chunks(chunks_b, max_chunks=4)
                
                compare_a = trim_chunks_to_char_budget(compare_a, max_total_chars=1800)
                compare_b = trim_chunks_to_char_budget(compare_b, max_total_chars=1800)

                if compare_a and compare_b:
                    prompt = build_compare_prompt(source_a, source_b, compare_a, compare_b)
                    answer = self.llm_router.generate(
                        prompt,
                        model_key=model,
                        max_tokens= 220 if model == "fast" else 320,
                    )
                    answer = clean_llm_answer(answer)

                    if not answer.strip():
                        answer = "I could not generate a grounded comparison from the selected papers."

                    citations = []
                    quotes = []

                    merged = []
                    for item in chunks_a[:2]:
                        merged.append(item)
                    for item in chunks_b[:2]:
                        merged.append(item)

                    for item in merged[:top_k]:
                        meta = item.get("metadata", {}) or {}
                        text = item.get("text", "")
                        citations.append({
                            "source": meta.get("source"),
                            "chunk_id": meta.get("chunk_id"),
                            "start": meta.get("start"),
                            "end": meta.get("end"),
                            "page": meta.get("page"),
                            "section": meta.get("section"),
                            "score": None,
                            "text_preview": (text[:260] + "...") if len(text) > 260 else text,
                        })
                        quotes.append({
                            "source": meta.get("source"),
                            "chunk_id": meta.get("chunk_id"),
                            "start": meta.get("start"),
                            "end": meta.get("end"),
                            "page": meta.get("page"),
                            "section": meta.get("section"),
                            "text": text,
                        })

                    result = {
                        "answer": answer,
                        "retrieved_context": compare_a + compare_b,
                        "citations": citations[:top_k],
                        "quotes": quotes[:top_k],
                        "corrected": False,
                        "correction": None,
                    }
                    self._demo_cache[cache_key] = result
                    return result

            candidate_k = max(top_k * 2, 4)

            results = self.store.query_with_rerank(
                question,
                n_results=candidate_k,
                sources=sources or None,
            )

            documents = results.get("documents") or [[]]
            metadatas = results.get("metadatas") or [[]]
            distances = results.get("distances") or [[]]

            retrieved_chunks = (documents[0] if documents else [])[:top_k]
            retrieved_metas = (metadatas[0] if metadatas else [])[:top_k]
            retrieved_dists = (distances[0] if distances else [])[:top_k]

            citations = []
            quotes = []

            for i in range(len(retrieved_chunks)):
                meta = retrieved_metas[i] if i < len(retrieved_metas) else {}
                dist = retrieved_dists[i] if i < len(retrieved_dists) else None
                text = retrieved_chunks[i]

                if not isinstance(text, str):
                    continue

                preview = (text[:260] + "...") if len(text) > 260 else text

                citations.append({
                    "source": meta.get("source"),
                    "chunk_id": meta.get("chunk_id"),
                    "start": meta.get("start"),
                    "end": meta.get("end"),
                    "page": meta.get("page"),
                    "section": meta.get("section"),
                    "score": dist,
                    "text_preview": preview,
                })

                quotes.append({
                    "source": meta.get("source"),
                    "chunk_id": meta.get("chunk_id"),
                    "start": meta.get("start"),
                    "end": meta.get("end"),
                    "page": meta.get("page"),
                    "section": meta.get("section"),
                    "text": text,
                })

            if not retrieved_chunks:
                return {
                    "answer": "I could not find relevant information in the selected documents."
                    if sources
                    else "I could not find relevant information in the documents.",
                    "retrieved_context": [],
                    "citations": [],
                    "quotes": [],
                    "corrected": False,
                    "correction": None,
                }

            if mode == "quotes_only":
                return {
                    "answer": "Here are the most relevant quotes from your documents:",
                    "retrieved_context": retrieved_chunks,
                    "citations": citations,
                    "quotes": quotes,
                    "corrected": False,
                    "correction": None,
                }

            if qtype in {"datasets", "architecture", "related_work"}:
                answer = extractive_answer(question, quotes, qtype)
                if answer.strip():
                    return {
                        "answer": answer,
                        "retrieved_context": retrieved_chunks,
                        "citations": citations,
                        "quotes": quotes,
                        "corrected": False,
                        "correction": None,
                    }

            prompt_chunks = []
            for i, text in enumerate(retrieved_chunks[:2]):
                if not isinstance(text, str) or not text.strip():
                    continue

                meta = retrieved_metas[i] if i < len(retrieved_metas) else {}
                source = meta.get("source", "unknown")
                section = meta.get("section", "unknown")
                page = meta.get("page", -1)

                cleaned = " ".join(text.split())
                header = f"[Source: {source} | Section: {section} | Page: {page}]"
                prompt_chunks.append(f"{header}\n{cleaned[:800]}")

            prompt = build_prompt(
                context_chunks=prompt_chunks,
                question=question,
            )

            if qtype in {"compare", "methodology", "results", "summary", "limitations"}:
                max_tokens = 110 if model == "fast" else 170
            else:
                max_tokens = 80 if model == "fast" else 130

            answer = self.llm_router.generate(
                prompt,
                model_key=model,
                max_tokens=max_tokens,
            )

            answer = clean_llm_answer(answer)

            if not answer.strip():
                answer = "I could not generate a grounded answer from the retrieved document text."

            return {
                "answer": answer,
                "retrieved_context": retrieved_chunks,
                "citations": citations,
                "quotes": quotes,
                "corrected": False,
                "correction": None,
            }

        except Exception as e:
            print("[RAG ERROR]", str(e))
            return {
                "answer": "An internal error occurred while processing your question.",
                "retrieved_context": [],
                "citations": [],
                "quotes": [],
                "corrected": False,
                "correction": None,
            }

'''

#Demo Only 

import re
from typing import Literal, Optional

from app.vectorstore.chroma_store import ChromaStore
from app.rag.prompt_builder import (
    build_prompt,
    build_paper_summary_prompt,
    build_compare_prompt,
)
from app.models.llm_loader import LLMRouter
from app.db.sqlite_store import SQLiteStore


def clean_llm_answer(answer: str) -> str:
    if not answer:
        return ""

    text = answer.strip()
    text = (
        text.replace("<|assistant|>", "")
        .replace("<|user|>", "")
        .replace("<|system|>", "")
        .strip()
    )

    cut_markers = [
        "\nQuestion:",
        "\nUser question:",
        "\nAnswer:",
        "\nResponse:",
        "\nContext:",
        "\nSupport=",
        "\n---",
        "\n===",
        "===",
    ]
    for marker in cut_markers:
        if marker in text:
            text = text.split(marker)[0].strip()

    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    parts = [p.strip() for p in text.split("\n\n") if p.strip()]

    filtered = []
    for p in parts:
        low = p.lower().strip()
        if low in {
            "i don't know.",
            "i don't know",
            "i don't know based on the provided documents.",
        }:
            continue
        if low.startswith("support="):
            continue
        filtered.append(p)

    if filtered:
        answer = filtered[0].strip()
        if "===" in answer:
            answer = answer.split("===")[0].strip()
        return answer

    return text or "I don't know based on the provided documents."

def trim_chunks_to_char_budget(chunks: list[str], max_total_chars: int) -> list[str]:
    trimmed = []
    used = 0

    for chunk in chunks:
        if not isinstance(chunk, str):
            continue

        text = " ".join(chunk.split()).strip()
        if not text:
            continue

        remaining = max_total_chars - used
        if remaining <= 0:
            break

        if len(text) > remaining:
            text = text[:remaining].strip()

        if text:
            trimmed.append(text)
            used += len(text)

    return trimmed



def is_summary_request(question: str) -> bool:
    q = question.lower().strip()
    return any(p in q for p in ["summarize", "summary", "summarise", "main summary", "overview"])


def is_compare_request(question: str) -> bool:
    q = question.lower()
    return any(
        p in q
        for p in [
            "compare",
            "difference",
            "different",
            "vs",
            "versus",
            "both",
            "which one",
            "better",
        ]
    )


def detect_question_type(question: str) -> str:
    q = question.lower()

    if is_compare_request(question):
        return "compare"
    if any(x in q for x in ["dataset", "datasets", "data", "cohort"]):
        return "datasets"
    if any(x in q for x in ["architecture", "model architecture", "backbone"]):
        return "architecture"
    if any(x in q for x in ["method", "methodology", "procedure", "training", "pretraining"]):
        return "methodology"
    if any(x in q for x in ["result", "results", "performance", "metric", "ablation"]):
        return "results"
    if any(x in q for x in ["related work", "prior work", "previous work"]):
        return "related_work"
    if any(x in q for x in ["limitation", "limitations"]):
        return "limitations"
    if any(x in q for x in ["conclusion", "summary"]):
        return "summary"
    return "general"


def _clean_passage(text: str) -> str:
    if not text:
        return ""

    t = " ".join(text.split())
    low = t.lower()

    bad_starts = [
        "research and applications",
        "jamia open",
        "toronto general hospital",
        "corresponding author",
        "department of",
        "university of toronto",
        "vector institute",
    ]
    for bad in bad_starts:
        if low.startswith(bad):
            return ""

    if sum(1 for x in ["canada", "university", "department", "toronto", "email"] if x in low) >= 3:
        return ""

    return t.strip()


def _split_sentences(text: str) -> list[str]:
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [p.strip() for p in parts if p.strip()]


def extractive_answer(question: str, quotes: list[dict], qtype: str) -> str:
    if not quotes:
        return ""

    q = question.lower()

    grouped = {}
    for qitem in quotes:
        src = str(qitem.get("source", "unknown"))
        txt = _clean_passage(qitem.get("text", ""))
        if txt:
            grouped.setdefault(src, []).append(txt)

    if not grouped:
        return ""

    all_sentences = []
    keywords = [w for w in re.findall(r"[a-zA-Z]{4,}", q) if w not in {"model", "paper", "their", "they"}]

    for _, texts in grouped.items():
        for t in texts:
            for s in _split_sentences(t):
                s_low = s.lower()
                score = sum(1 for kw in keywords if kw in s_low)

                if qtype == "related_work" and any(x in s_low for x in ["prior", "previous", "related work", "ssl", "multimodal"]):
                    score += 3
                if qtype == "datasets" and any(x in s_low for x in ["dataset", "cohort", "mimic", "physionet", "ptb", "cpsc"]):
                    score += 3
                if qtype == "architecture" and any(x in s_low for x in ["architecture", "encoder", "transformer", "fusion", "network"]):
                    score += 3

                all_sentences.append((score, s))

    all_sentences.sort(key=lambda x: x[0], reverse=True)

    chosen = []
    seen = set()
    for _, sent in all_sentences:
        norm = sent.lower().strip()
        if norm in seen:
            continue
        seen.add(norm)
        if len(sent) < 40:
            continue
        chosen.append(sent)
        if len(chosen) >= 3:
            break

    return " ".join(chosen).strip()


def build_document_summary_chunks(chunks: list[dict], max_chunks: int = 8) -> list[str]:
    if not chunks:
        return []

    preferred_sections = [
        "abstract",
        "introduction",
        "methodology",
        "methods",
        "results",
        "discussion",
        "conclusion",
        "conclusions",
    ]

    scored = []
    for item in chunks:
        text = item.get("text", "")
        meta = item.get("metadata", {}) or {}
        section = str(meta.get("section", "unknown")).lower()

        score = 0
        for i, sec in enumerate(preferred_sections):
            if sec in section:
                score = 100 - i
                break

        if score == 0:
            score = 10

        cleaned = _clean_passage(text)
        if cleaned:
            scored.append((score, cleaned[:1200]))

    scored.sort(key=lambda x: x[0], reverse=True)

    chosen = []
    seen = set()
    for _, txt in scored:
        if txt in seen:
            continue
        seen.add(txt)
        chosen.append(txt)
        if len(chosen) >= max_chunks:
            break

    return chosen


def build_compare_chunks(chunks: list[dict], max_chunks: int = 5) -> list[str]:
    preferred_sections = [
        "abstract",
        "methodology",
        "methods",
        "results",
        "discussion",
        "conclusion",
        "conclusions",
    ]

    scored = []
    for item in chunks:
        text = item.get("text", "")
        meta = item.get("metadata", {}) or {}
        section = str(meta.get("section", "unknown")).lower()

        score = 0
        for i, sec in enumerate(preferred_sections):
            if sec in section:
                score = 100 - i
                break

        if score == 0:
            score = 8

        cleaned = _clean_passage(text)
        if cleaned:
            scored.append((score, cleaned[:950]))

    scored.sort(key=lambda x: x[0], reverse=True)

    chosen = []
    seen = set()
    for _, txt in scored:
        if txt in seen:
            continue
        seen.add(txt)
        chosen.append(txt)
        if len(chosen) >= max_chunks:
            break

    return chosen


class RAGPipeline:
    def __init__(self):
        self.store = ChromaStore()
        self.llm_router = LLMRouter()
        self.db = SQLiteStore()
        self._demo_cache: dict[str, dict] = {}

    def _make_demo_key(self, prefix: str, model: str, sources: list[str], question: str) -> str:
        src_key = "||".join(sorted(sources))
        return f"{prefix}::{model}::{src_key}::{question.strip().lower()}"

    def query(
        self,
        question: str,
        top_k: int = 3,
        mode: Literal["normal", "quotes_only"] = "normal",
        model: Literal["fast", "smart"] = "fast",
        sources: Optional[list[str]] = None,
        expert_id: Optional[int] = None,
    ) -> dict:
        try:
            if expert_id is not None:
                correction = self.db.get_latest_correction_for_expert(
                    expert_id=expert_id,
                    question=question,
                )
            else:
                correction = self.db.get_latest_correction(
                    question
                )
            qtype = detect_question_type(question)
            summary_request = is_summary_request(question)
            compare_request = is_compare_request(question)
            sources = sources or []

            if correction:
                return {
                    "answer": correction["corrected_answer"],
                    "retrieved_context": [],
                    "citations": [],
                    "quotes": [],
                    "corrected": True,
                    "correction": {
                        "id": correction["id"],
                        "created_at": correction["created_at"],
                        "note": correction["note"],
                        "corrected_answer": correction["corrected_answer"],
                        "is_supported": correction.get("is_supported"),
                        "support_note": correction.get("support_note"),
                        "support_score": correction.get("support_score"),
                        "expert_message_id": correction.get("expert_message_id"),
                    },
                }

            # Demo path 1: summarize one selected paper directly
            if summary_request and len(sources) == 1:
                cache_key = self._make_demo_key("summary", model, sources, question)
                if cache_key in self._demo_cache:
                    return self._demo_cache[cache_key]

                source = sources[0]
                source_chunks = self.store.get_chunks_by_source(source, limit=80)
                summary_chunks = build_document_summary_chunks(source_chunks, max_chunks=6)
                summary_chunks = trim_chunks_to_char_budget(summary_chunks, max_total_chars=4200)

                if summary_chunks:
                    prompt = build_paper_summary_prompt(source, summary_chunks)
                    answer = self.llm_router.generate(
                        prompt,
                        model_key=model,
                        max_tokens=240 if model == "fast" else 320,
                    )
                    answer = clean_llm_answer(answer)

                    if not answer.strip():
                        answer = "I could not generate a good summary from the selected document."

                    citations = []
                    quotes = []
                    for item in source_chunks[:top_k]:
                        meta = item.get("metadata", {}) or {}
                        text = item.get("text", "")
                        citations.append({
                            "source": meta.get("source"),
                            "chunk_id": meta.get("chunk_id"),
                            "start": meta.get("start"),
                            "end": meta.get("end"),
                            "page": meta.get("page"),
                            "section": meta.get("section"),
                            "score": None,
                            "text_preview": (text[:260] + "...") if len(text) > 260 else text,
                        })
                        quotes.append({
                            "source": meta.get("source"),
                            "chunk_id": meta.get("chunk_id"),
                            "start": meta.get("start"),
                            "end": meta.get("end"),
                            "page": meta.get("page"),
                            "section": meta.get("section"),
                            "text": text,
                        })

                    result = {
                        "answer": answer,
                        "retrieved_context": summary_chunks,
                        "citations": citations[:top_k],
                        "quotes": quotes[:top_k],
                        "corrected": False,
                        "correction": None,
                    }
                    self._demo_cache[cache_key] = result
                    return result

            # Demo path 2: compare exactly two selected papers directly
            if compare_request and len(sources) == 2:
                cache_key = self._make_demo_key("compare", model, sources, question)
                if cache_key in self._demo_cache:
                    return self._demo_cache[cache_key]

                source_a, source_b = sources[0], sources[1]
                

                chunks_a = self.store.get_chunks_by_source(source_a, limit=80)
                chunks_b = self.store.get_chunks_by_source(source_b, limit=80)

                compare_a = build_compare_chunks(chunks_a, max_chunks=4)
                compare_b = build_compare_chunks(chunks_b, max_chunks=4)
                
                compare_a = trim_chunks_to_char_budget(compare_a, max_total_chars=1800)
                compare_b = trim_chunks_to_char_budget(compare_b, max_total_chars=1800)

                if compare_a and compare_b:
                    prompt = build_compare_prompt(source_a, source_b, compare_a, compare_b)
                    answer = self.llm_router.generate(
                        prompt,
                        model_key=model,
                        max_tokens= 220 if model == "fast" else 320,
                    )
                    answer = clean_llm_answer(answer)

                    if not answer.strip():
                        answer = "I could not generate a grounded comparison from the selected papers."

                    citations = []
                    quotes = []

                    merged = []
                    for item in chunks_a[:2]:
                        merged.append(item)
                    for item in chunks_b[:2]:
                        merged.append(item)

                    for item in merged[:top_k]:
                        meta = item.get("metadata", {}) or {}
                        text = item.get("text", "")
                        citations.append({
                            "source": meta.get("source"),
                            "chunk_id": meta.get("chunk_id"),
                            "start": meta.get("start"),
                            "end": meta.get("end"),
                            "page": meta.get("page"),
                            "section": meta.get("section"),
                            "score": None,
                            "text_preview": (text[:260] + "...") if len(text) > 260 else text,
                        })
                        quotes.append({
                            "source": meta.get("source"),
                            "chunk_id": meta.get("chunk_id"),
                            "start": meta.get("start"),
                            "end": meta.get("end"),
                            "page": meta.get("page"),
                            "section": meta.get("section"),
                            "text": text,
                        })

                    result = {
                        "answer": answer,
                        "retrieved_context": compare_a + compare_b,
                        "citations": citations[:top_k],
                        "quotes": quotes[:top_k],
                        "corrected": False,
                        "correction": None,
                    }
                    self._demo_cache[cache_key] = result
                    return result

            candidate_k = max(top_k * 2, 4)

            results = self.store.query_with_rerank(
                question,
                n_results=candidate_k,
                sources=sources or None,
            )

            documents = results.get("documents") or [[]]
            metadatas = results.get("metadatas") or [[]]
            distances = results.get("distances") or [[]]

            retrieved_chunks = (documents[0] if documents else [])[:top_k]
            retrieved_metas = (metadatas[0] if metadatas else [])[:top_k]
            retrieved_dists = (distances[0] if distances else [])[:top_k]

            citations = []
            quotes = []

            for i in range(len(retrieved_chunks)):
                meta = retrieved_metas[i] if i < len(retrieved_metas) else {}
                dist = retrieved_dists[i] if i < len(retrieved_dists) else None
                text = retrieved_chunks[i]

                if not isinstance(text, str):
                    continue

                preview = (text[:260] + "...") if len(text) > 260 else text

                citations.append({
                    "source": meta.get("source"),
                    "chunk_id": meta.get("chunk_id"),
                    "start": meta.get("start"),
                    "end": meta.get("end"),
                    "page": meta.get("page"),
                    "section": meta.get("section"),
                    "score": dist,
                    "text_preview": preview,
                })

                quotes.append({
                    "source": meta.get("source"),
                    "chunk_id": meta.get("chunk_id"),
                    "start": meta.get("start"),
                    "end": meta.get("end"),
                    "page": meta.get("page"),
                    "section": meta.get("section"),
                    "text": text,
                })

            if not retrieved_chunks:
                return {
                    "answer": "I could not find relevant information in the selected documents."
                    if sources
                    else "I could not find relevant information in the documents.",
                    "retrieved_context": [],
                    "citations": [],
                    "quotes": [],
                    "corrected": False,
                    "correction": None,
                }

            if mode == "quotes_only":
                return {
                    "answer": "Here are the most relevant quotes from your documents:",
                    "retrieved_context": retrieved_chunks,
                    "citations": citations,
                    "quotes": quotes,
                    "corrected": False,
                    "correction": None,
                }

            if qtype in {"datasets", "architecture", "related_work"}:
                answer = extractive_answer(question, quotes, qtype)
                if answer.strip():
                    return {
                        "answer": answer,
                        "retrieved_context": retrieved_chunks,
                        "citations": citations,
                        "quotes": quotes,
                        "corrected": False,
                        "correction": None,
                    }

            prompt_chunks = []
            for i, text in enumerate(retrieved_chunks[:2]):
                if not isinstance(text, str) or not text.strip():
                    continue

                meta = retrieved_metas[i] if i < len(retrieved_metas) else {}
                source = meta.get("source", "unknown")
                section = meta.get("section", "unknown")
                page = meta.get("page", -1)

                cleaned = " ".join(text.split())
                header = f"[Source: {source} | Section: {section} | Page: {page}]"
                prompt_chunks.append(f"{header}\n{cleaned[:800]}")

            prompt = build_prompt(
                context_chunks=prompt_chunks,
                question=question,
            )

            if qtype in {"compare", "methodology", "results", "summary", "limitations"}:
                max_tokens = 110 if model == "fast" else 170
            else:
                max_tokens = 80 if model == "fast" else 130

            answer = self.llm_router.generate(
                prompt,
                model_key=model,
                max_tokens=max_tokens,
            )

            answer = clean_llm_answer(answer)

            if not answer.strip():
                answer = "I could not generate a grounded answer from the retrieved document text."

            return {
                "answer": answer,
                "retrieved_context": retrieved_chunks,
                "citations": citations,
                "quotes": quotes,
                "corrected": False,
                "correction": None,
            }

        except Exception as e:
            print("[RAG ERROR]", str(e))
            return {
                "answer": "An internal error occurred while processing your question.",
                "retrieved_context": [],
                "citations": [],
                "quotes": [],
                "corrected": False,
                "correction": None,
            }