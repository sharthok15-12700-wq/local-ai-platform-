from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import re

from app.vectorstore.chroma_store import ChromaStore

router = APIRouter()
store = ChromaStore()

# Expanded stopword set (still lightweight, no external libs)
STOPWORDS = {
    # articles / pronouns / helpers
    "the","a","an","and","or","but","if","then","else","when","while","of","to","in","on","at",
    "for","from","by","with","as","is","are","was","were","be","been","being","it","its","this",
    "that","these","those","we","you","they","he","she","i","me","my","your","their","our","us",
    "them","his","her","hers","him","who","whom","which","what","where","why","how",

    # common verbs / auxiliaries
    "do","does","did","done","doing","have","has","had","having","make","makes","made","making",
    "get","gets","got","getting","use","uses","used","using","go","goes","went","going",
    "can","could","should","would","may","might","will","shall","must",

    # adverbs / glue words
    "just","also","about","into","over","under","between","within","without","across","around",
    "more","most","less","least","very","really","quite","much","many","some","any","all",
    "each","every","both","either","neither","other","others","same","different",
    "there","here","such","than","too","only","own","new","old","today","now",

    # common doc filler
    "introduction","conclusion","abstract","reference","references","figure","figures",
    "table","tables","section","sections","chapter","chapters","page","pages",
}

def _looks_like_noise(tok: str) -> bool:
    """
    Filters out:
    - tokens with digits (often IDs, years, etc.)
    - tokens that are too short
    - stopwords
    - very repetitive characters
    """
    if not tok:
        return True
    if tok in STOPWORDS:
        return True
    if len(tok) < 4:  # stricter than before (reduces junk a lot)
        return True
    if any(ch.isdigit() for ch in tok):
        return True
    if len(set(tok)) <= 2 and len(tok) >= 6:  # e.g., "aaaaaa", "111111" (rare but safe)
        return True
    return False

def tokenize(text: str) -> List[str]:
    # letters only (skip numbers), lowercase
    tokens = re.findall(r"[a-z]+", (text or "").lower())
    return [t for t in tokens if not _looks_like_noise(t)]

def top_terms_from_text(text: str, top_terms: int = 12) -> Dict[str, int]:
    toks = tokenize(text)
    counts: Dict[str, int] = {}

    # unigrams
    for t in toks:
        counts[t] = counts.get(t, 0) + 1

    # bigrams (keep, but downweight a bit by requiring both tokens to be "good")
    for i in range(len(toks) - 1):
        t1, t2 = toks[i], toks[i + 1]
        # Skip bigrams if either looks too generic (already filtered, but extra safety)
        if _looks_like_noise(t1) or _looks_like_noise(t2):
            continue
        bg = f"{t1} {t2}"
        counts[bg] = counts.get(bg, 0) + 1

    # sort by count desc
    items = sorted(counts.items(), key=lambda x: x[1], reverse=True)
    items = items[:top_terms]
    return dict(items)

def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 0.0
    inter = len(a.intersection(b))
    uni = len(a.union(b))
    return inter / uni if uni else 0.0


class GraphRequest(BaseModel):
    sources: Optional[List[str]] = None
    top_terms: int = 12
    max_chunks_per_source: int = 80
    include_doc_doc_links: bool = True
    doc_doc_threshold: float = 0.18  # tune later

    # NEW: drop terms that appear in too many docs (keeps graph clean)
    max_df_ratio: float = 0.60  # if a term appears in >60% docs, remove it


@router.post("/kb/graph")
def kb_graph(req: GraphRequest) -> Dict[str, Any]:
    sources = req.sources or store.list_sources()

    # Per-doc extracted terms
    doc_terms: Dict[str, Dict[str, int]] = {}

    for src in sources:
        chunks = store.get_chunks_by_source(src, limit=req.max_chunks_per_source)
        full_text = "\n\n".join(
            [c["text"] for c in chunks if isinstance(c.get("text"), str)]
        )

        terms = top_terms_from_text(full_text, top_terms=req.top_terms)
        doc_terms[src] = terms

    # --------------------------
    # Global term cleanup by DF
    # --------------------------
    if len(sources) >= 2:
        df: Dict[str, int] = {}
        for src in sources:
            for term in doc_terms.get(src, {}).keys():
                df[term] = df.get(term, 0) + 1

        max_df = max(1, int(len(sources) * float(req.max_df_ratio)))

        # remove terms that appear in too many docs
        for src in sources:
            filtered = {}
            for term, w in doc_terms.get(src, {}).items():
                if df.get(term, 0) > max_df:
                    continue
                filtered[term] = w
            doc_terms[src] = filtered

    # Build nodes/edges for a combined graph
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []

    # doc nodes
    for src in sources:
        nodes.append({"id": f"doc:{src}", "label": src, "type": "doc"})

    # term nodes + edges (doc -> term)
    seen_terms = set()
    for src, terms in doc_terms.items():
        for term, weight in terms.items():
            tid = f"term:{term}"
            if tid not in seen_terms:
                nodes.append({"id": tid, "label": term, "type": "term"})
                seen_terms.add(tid)

            edges.append({
                "source": f"doc:{src}",
                "target": tid,
                "weight": weight,
                "type": "doc_term"
            })

    # doc-doc similarity edges (optional)
    docdoc_edges = []
    if req.include_doc_doc_links and len(sources) >= 2:
        term_sets = {src: set(doc_terms[src].keys()) for src in sources}

        for i in range(len(sources)):
            for j in range(i + 1, len(sources)):
                s1, s2 = sources[i], sources[j]
                sim = jaccard(term_sets[s1], term_sets[s2])
                if sim >= req.doc_doc_threshold:
                    docdoc_edges.append({
                        "source": f"doc:{s1}",
                        "target": f"doc:{s2}",
                        "weight": round(sim, 4),
                        "type": "doc_doc"
                    })

    edges.extend(docdoc_edges)

    # Also return per-doc graphs
    per_doc_graphs = {}
    for src, terms in doc_terms.items():
        per_nodes = [{"id": f"doc:{src}", "label": src, "type": "doc"}]
        per_edges = []

        for term, weight in terms.items():
            per_nodes.append({"id": f"term:{term}", "label": term, "type": "term"})
            per_edges.append({
                "source": f"doc:{src}",
                "target": f"term:{term}",
                "weight": weight,
                "type": "doc_term"
            })

        per_doc_graphs[src] = {"nodes": per_nodes, "edges": per_edges}

    return {
        "status": "ok",
        "sources": sources,
        "combined": {"nodes": nodes, "edges": edges},
        "per_doc": per_doc_graphs,
        "doc_terms": doc_terms,
    }