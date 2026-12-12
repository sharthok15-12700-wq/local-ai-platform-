from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
import json
import re

from app.vectorstore.chroma_store import ChromaStore

router = APIRouter()
store = ChromaStore()

DEMO_MAP_DIR = Path(__file__).resolve().parents[2] / "demo_maps"


class MindmapRequest(BaseModel):
    sources: Optional[List[str]] = None
    max_chunks_per_source: int = 70
    max_chars_per_chunk: int = 900
    max_chars_total_per_doc: int = 22000
    max_sections: int = 6
    bullets_per_section: int = 3
    detail_mode: str = "fast"  # "fast" | "detailed"


CANONICAL_SECTIONS = [
    "Overview",
    "Data / Datasets",
    "Model / Architecture",
    "Method / Training",
    "Results",
    "Conclusion / Usefulness",
]

SECTION_ALIASES = {
    "abstract": "Overview",
    "overview": "Overview",
    "introduction": "Overview",
    "background": "Overview",
    "motivation": "Overview",
    "objective": "Overview",
    "objectives": "Overview",

    "dataset": "Data / Datasets",
    "datasets": "Data / Datasets",
    "data": "Data / Datasets",
    "cohort": "Data / Datasets",
    "population": "Data / Datasets",

    "model": "Model / Architecture",
    "architecture": "Model / Architecture",
    "backbone": "Model / Architecture",
    "network": "Model / Architecture",
    "encoder": "Model / Architecture",
    "framework": "Model / Architecture",

    "method": "Method / Training",
    "methods": "Method / Training",
    "methodology": "Method / Training",
    "pretraining": "Method / Training",
    "training": "Method / Training",
    "optimization": "Method / Training",
    "procedure": "Method / Training",

    "results": "Results",
    "evaluation": "Results",
    "performance": "Results",
    "ablation": "Results",
    "discussion": "Results",

    "conclusion": "Conclusion / Usefulness",
    "conclusions": "Conclusion / Usefulness",
    "limitations": "Conclusion / Usefulness",
    "implications": "Conclusion / Usefulness",
    "future work": "Conclusion / Usefulness",
}

NOISE_PATTERNS = [
    r"^journal of\b",
    r"^research and applications\b",
    r"^original paper\b",
    r"^downloaded from\b",
    r"^corresponding author\b",
    r"^department of\b",
    r"^university of\b",
    r"^institute of\b",
    r"^copyright\b",
    r"^medrxiv preprint\b",
    r"^this preprint\b",
    r"^doi[:\s]",
    r"https?://",
]

DATASET_HINTS = [
    "dataset", "datasets", "cohort", "cohorts", "physionet", "mimic", "ptb", "cpsc",
    "chapman", "ecg", "patients", "recordings", "sample", "samples"
]

ARCH_HINTS = [
    "architecture", "encoder", "transformer", "convolution", "network", "backbone",
    "fusion", "latent", "feature extractor", "representation", "model"
]

METHOD_HINTS = [
    "pretraining", "training", "trained", "contrastive", "masked", "supervised",
    "self-supervised", "optimization", "objective", "lead masking", "fine-tuning"
]

RESULT_HINTS = [
    "performance", "outperform", "robust", "accuracy", "auc", "auroc", "f1",
    "precision", "recall", "zero-shot", "low-label", "efficient", "baseline",
    "generalization", "improvement"
]

CONCLUSION_HINTS = [
    "clinical", "practical", "useful", "deployment", "generalizable", "limitation",
    "limitations", "application", "future", "interpretability"
]


def clean_phrase(s: str, max_words: int = 14, max_chars: int = 110) -> str:
    s = re.sub(r"\s+", " ", (s or "").strip())
    s = s.strip("-•—:;,.()[]{}\"' ")
    if not s:
        return ""

    words = s.split()
    if len(words) > max_words:
        s = " ".join(words[:max_words])

    if len(s) > max_chars:
        s = s[: max_chars - 1].rstrip(" -,:;") + "…"

    return s


def is_noise_line(text: str) -> bool:
    low = (text or "").strip().lower()
    if not low:
        return True

    for pat in NOISE_PATTERNS:
        if re.search(pat, low):
            return True

    if sum(1 for x in ["university", "department", "hospital", "toronto", "canada", "email"] if x in low) >= 3:
        return True

    if len(low.split()) <= 3 and any(x in low for x in ["md", "phd", "hbsc", "mph"]):
        return True

    return False


def normalize_text(text: str) -> str:
    lines = []
    for line in (text or "").splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if not line:
            continue
        if is_noise_line(line):
            continue
        line = re.sub(
            r"^(objectives?|materials and methods?|results?|conclusions?|background|introduction)\s*:\s*",
            "",
            line,
            flags=re.I,
        )
        if line:
            lines.append(line)
    return "\n".join(lines)


def split_sentences(text: str) -> List[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text or "")
    out = []
    for p in parts:
        p = re.sub(r"\s+", " ", p).strip()
        if len(p) >= 40 and not is_noise_line(p):
            p = re.sub(
                r"^(objectives?|materials and methods?|results?|conclusions?|background|introduction)\s*:\s*",
                "",
                p,
                flags=re.I,
            )
            out.append(p)
    return out


def canonical_section_name(title: str) -> str:
    low = title.lower()
    for key, canon in SECTION_ALIASES.items():
        if key in low:
            return canon
    return "Overview"


def extract_headings_and_sections(text: str) -> List[Tuple[str, str]]:
    lines = [l.strip() for l in (text or "").splitlines()]
    sections: List[Tuple[str, List[str]]] = []
    current_heading = None
    current_body: List[str] = []

    def looks_like_heading(line: str) -> bool:
        if not line or len(line) > 90:
            return False
        if is_noise_line(line):
            return False
        if re.match(r"^([IVX]+\.|\d+(\.\d+)*[\.)]?)\s+[\w].+", line):
            return True
        if line.isupper() and 3 <= len(line) <= 60:
            return True
        words = line.split()
        if 1 <= len(words) <= 8:
            cap = sum(1 for w in words if w[:1].isupper())
            if cap / max(1, len(words)) >= 0.7:
                return True
        return False

    for line in lines:
        if not line:
            continue

        if looks_like_heading(line):
            if current_heading is not None:
                sections.append((current_heading, current_body[:]))
            current_heading = clean_phrase(
                re.sub(r"^([IVX]+\.|\d+(\.\d+)*[\.)]?)\s+", "", line),
                max_words=6,
                max_chars=50,
            )
            current_body = []
        else:
            if current_heading is None:
                current_heading = "Overview"
            current_body.append(line)

    if current_heading is not None:
        sections.append((current_heading, current_body[:]))

    cleaned = []
    seen = set()
    for h, body_lines in sections:
        body = normalize_text(" ".join(body_lines))
        if not body.strip():
            continue
        hk = h.lower()
        if hk in seen:
            continue
        seen.add(hk)
        cleaned.append((h, body))

    if len(cleaned) < 3:
        paras = [p.strip() for p in re.split(r"\n\s*\n", text or "") if p.strip()]
        labels = ["Overview", "Method / Training", "Results", "Conclusion / Usefulness"]
        cleaned = []
        for i, p in enumerate(paras[: len(labels)]):
            p = normalize_text(p)
            if p:
                cleaned.append((labels[i], p))

    return cleaned


def score_sentence_for_section(sentence: str, section_name: str) -> int:
    s = sentence.lower()
    score = min(len(re.findall(r"[a-z]+", s)), 10)

    if section_name == "Overview":
        if any(x in s for x in ["develop", "propose", "introduce", "framework", "foundation model", "aim"]):
            score += 10
    elif section_name == "Data / Datasets":
        if any(x in s for x in DATASET_HINTS):
            score += 10
    elif section_name == "Model / Architecture":
        if any(x in s for x in ARCH_HINTS):
            score += 10
    elif section_name == "Method / Training":
        if any(x in s for x in METHOD_HINTS):
            score += 10
    elif section_name == "Results":
        if any(x in s for x in RESULT_HINTS):
            score += 10
    elif section_name == "Conclusion / Usefulness":
        if any(x in s for x in CONCLUSION_HINTS):
            score += 10

    if is_noise_line(sentence):
        score -= 100

    return score


def sentence_to_bullet(sentence: str, section_name: str) -> str:
    s = re.sub(r"\s+", " ", sentence).strip()
    s = re.sub(
        r"^(objectives?|materials and methods?|results?|conclusions?|background|introduction)\s*:\s*",
        "",
        s,
        flags=re.I,
    )

    low = s.lower()

    if section_name == "Overview":
        m = re.search(r"\b(develop|propose|introduce|aim to develop|aim to propose)\b(.+?)(?:\.|;|$)", s, flags=re.I)
        if m:
            return clean_phrase(m.group(2), max_words=12, max_chars=96)

    if section_name == "Data / Datasets":
        if re.search(r"\b\d+(\.\d+)?\s*(million|m)\b", low):
            m = re.search(r"\b\d+(\.\d+)?\s*(million|m)\b.*?(ecg|recordings|patients|samples)", s, flags=re.I)
            if m:
                return clean_phrase(m.group(0), max_words=12, max_chars=96)

    if section_name == "Results":
        if "outperform" in low:
            m = re.search(r"\boutperform(?:s|ed)?\b.{0,80}", s, flags=re.I)
            if m:
                return clean_phrase(m.group(0), max_words=14, max_chars=100)

    return clean_phrase(s, max_words=14, max_chars=110)


def dedupe_preserve_order(items: List[str]) -> List[str]:
    out = []
    seen = set()
    for item in items:
        low = item.lower().strip()
        if not low or low in seen:
            continue
        seen.add(low)
        out.append(item)
    return out


def build_section_bullets(section_text: str, section_name: str, max_children: int) -> List[str]:
    sents = split_sentences(section_text)
    if not sents:
        return []

    scored = [(score_sentence_for_section(s, section_name), s) for s in sents]
    scored.sort(key=lambda x: x[0], reverse=True)

    bullets = []
    for _, s in scored:
        bullet = sentence_to_bullet(s, section_name)
        low = bullet.lower()

        if not bullet:
            continue
        if len(bullet) < 6:
            continue
        if any(x in low for x in ["jamia open", "downloaded from", "journal of", "research and applications"]):
            continue

        bullets.append(bullet)

    bullets = dedupe_preserve_order(bullets)
    return bullets[:max_children]


def group_chunks_by_section(chunks: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    grouped: Dict[str, List[str]] = {sec: [] for sec in CANONICAL_SECTIONS}

    for c in chunks:
        meta = (c.get("metadata") or {}) if isinstance(c, dict) else {}
        text = c.get("text") if isinstance(c, dict) else None

        if not isinstance(text, str) or not text.strip():
            continue

        text = normalize_text(text)
        if not text:
            continue

        raw_section = str(meta.get("section") or "").strip()
        canon = canonical_section_name(raw_section) if raw_section else "Overview"
        grouped.setdefault(canon, []).append(text)

    return grouped


def build_sections_for_doc(doc_text: str, chunks: List[Dict[str, Any]], max_children: int) -> List[Dict[str, Any]]:
    grouped_from_meta = group_chunks_by_section(chunks)
    heading_sections = extract_headings_and_sections(doc_text)

    grouped_from_headings: Dict[str, str] = {}
    for heading, body in heading_sections:
        canon = canonical_section_name(heading)
        if canon not in grouped_from_headings:
            grouped_from_headings[canon] = body
        else:
            grouped_from_headings[canon] += "\n" + body

    sections_out = []

    for sec in CANONICAL_SECTIONS:
        candidate_texts = []

        if grouped_from_headings.get(sec):
            candidate_texts.append(grouped_from_headings[sec])

        if grouped_from_meta.get(sec):
            candidate_texts.extend(grouped_from_meta[sec][:4])

        merged = "\n\n".join(candidate_texts).strip()
        if not merged:
            continue

        bullets = build_section_bullets(merged, sec, max_children=max_children)
        if not bullets:
            continue

        sections_out.append({
            "title": sec,
            "bullets": bullets
        })

    return sections_out


def sections_to_tree(doc_title: str, sections: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "label": doc_title,
        "children": [
            {
                "label": sec["title"],
                "children": [{"label": b, "children": []} for b in sec["bullets"]]
            }
            for sec in sections
        ],
    }


def tree_to_graph(tree: Dict[str, Any], source: str) -> Dict[str, Any]:
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []

    def walk(node: Dict[str, Any], parent_id: Optional[str], level: int, path: str):
        node_id = f"{source}:{path}"
        label = node.get("label") or "Node"

        if level == 0:
            node_type = "root"
        elif level == 1:
            node_type = "topic"
        else:
            node_type = "detail"

        nodes.append({
            "id": node_id,
            "label": label,
            "type": node_type,
            "level": level,
        })

        if parent_id is not None:
            edges.append({
                "source": parent_id,
                "target": node_id,
                "type": "tree",
                "weight": 1,
            })

        for i, child in enumerate(node.get("children", [])):
            walk(child, node_id, level + 1, f"{path}.{i}")

    walk(tree, None, 0, "0")
    return {"nodes": nodes, "edges": edges}


def slugify_filename(name: str) -> str:
    base = Path(name).stem.lower()
    base = re.sub(r"[^a-z0-9]+", "_", base)
    base = re.sub(r"_+", "_", base).strip("_")
    return base


def load_demo_map_for_source(source_name: str) -> Optional[Dict[str, Any]]:
    if not DEMO_MAP_DIR.exists():
        return None

    candidates = [
        DEMO_MAP_DIR / f"{slugify_filename(source_name)}.json",
    ]

    manual_aliases = {
        "1_ECG-FM an open electrocardiogram foundation model.pdf": "ecg_fm.json",
        "2_SuPreME-A Supervised Pre-training Framework for Multimodal ECG.pdf": "supreme.json",
        "11-PsychoDial- A framework for building a suicide risk dialogue dataset in human-AI conversations.pdf": "psychodial.json",
        
    }
    if source_name in manual_aliases:
        candidates.insert(0, DEMO_MAP_DIR / manual_aliases[source_name])

    for path in candidates:
        if not path.exists():
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and isinstance(data.get("sections"), list):
                return data
        except Exception:
            continue

    return None


@router.post("/kb/mindmap")
def kb_mindmap(req: MindmapRequest) -> Dict[str, Any]:
    sources = req.sources or store.list_sources()
    per_doc: Dict[str, Any] = {}

    for src in sources:
        demo_map = load_demo_map_for_source(src)
        if demo_map is not None:
            sections = demo_map.get("sections", [])
            tree = sections_to_tree(src, sections)
            graph = tree_to_graph(tree, src)

            per_doc[src] = {
                "status": "ok",
                "mode": "demo_saved",
                "sections": sections,
                "tree": tree,
                "graph": graph,
                "meta": {
                    "sections_used": len(sections),
                    "text_chars_used": 0,
                }
            }
            continue

        chunks = store.get_chunks_by_source(src, limit=req.max_chunks_per_source)

        def _sort_key(c):
            m = (c.get("metadata") or {}) if isinstance(c, dict) else {}
            page = int(m.get("page", -1) or -1)
            start = int(m.get("start", 0) or 0)
            return (page, start)

        chunks = sorted(chunks, key=_sort_key)

        parts = []
        total = 0

        for c in chunks:
            t = c.get("text") if isinstance(c, dict) else None
            if not isinstance(t, str) or not t.strip():
                continue

            t = normalize_text(t.strip())
            if not t:
                continue

            if len(t) > req.max_chars_per_chunk:
                t = t[: req.max_chars_per_chunk]

            if total + len(t) > req.max_chars_total_per_doc:
                break

            parts.append(t)
            total += len(t)

        doc_text = "\n\n".join(parts).strip()

        sections = build_sections_for_doc(
            doc_text=doc_text,
            chunks=chunks,
            max_children=req.bullets_per_section,
        )

        tree = sections_to_tree(src, sections)
        graph = tree_to_graph(tree, src)

        per_doc[src] = {
            "status": "ok",
            "mode": "auto_generated",
            "sections": sections,
            "tree": tree,
            "graph": graph,
            "meta": {
                "sections_used": len(sections),
                "text_chars_used": len(doc_text),
            }
        }

    return {
        "status": "ok",
        "sources": sources,
        "per_doc": per_doc,
    }