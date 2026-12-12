'''
#backend/app/rag/support_check.py

import re

STOPWORDS = {
    "the","a","an","and","or","to","of","in","on","for","with","is","are","was","were",
    "it","this","that","as","by","from","at","be","been","being","i","you","he","she",
    "they","we","them","us","my","your","his","her","their","our"
}

def _tokens(text: str):
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    parts = [p for p in text.split() if p and p not in STOPWORDS and len(p) > 2]
    return parts

def support_check(corrected_answer: str, retrieved_chunks: list[str]) -> tuple[bool, str, float]:
    """
    Heuristic trust check:
    - Extract keywords from corrected answer
    - Compare overlap with retrieved context
    - Return (is_supported, support_note, score)
    """
    if not corrected_answer:
        return False, "Empty corrected answer.", 0.0

    if not retrieved_chunks:
        return False, "No retrieved context available to verify correction.", 0.0

    ans_tokens = _tokens(corrected_answer)
    if not ans_tokens:
        return False, "Could not extract meaningful keywords from corrected answer.", 0.0

    ctx_text = "\n".join(retrieved_chunks)
    ctx_tokens = set(_tokens(ctx_text))

    overlap = sum(1 for t in ans_tokens if t in ctx_tokens)
    ratio = overlap / max(1, len(ans_tokens))

    # Conservative threshold
    if ratio >= 0.40:
        return True, f"Supported by retrieved context (support score {ratio:.2f}).", ratio

    return False, f"Low support from retrieved context (support score {ratio:.2f}).", ratio
'''


#backend/app/rag/support_check.py

import re

SUPPORT_THRESHOLD = 0.40

STOPWORDS = {
    "the","a","an","and","or","to","of","in","on","for","with","is","are","was","were",
    "it","this","that","as","by","from","at","be","been","being","i","you","he","she",
    "they","we","them","us","my","your","his","her","their","our"
}

def _tokens(text: str):
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    parts = [p for p in text.split() if p and p not in STOPWORDS and len(p) > 2]
    return parts

def support_check(corrected_answer: str, retrieved_chunks: list[str]) -> tuple[bool, str, float]:
    """
    Heuristic trust check:
    - Extract keywords from corrected answer
    - Compare overlap with retrieved context
    - Return (is_supported, support_note, score)
    """
    if not corrected_answer:
        return False, "Empty corrected answer.", 0.0

    if not retrieved_chunks:
        return False, "No retrieved context available to verify correction.", 0.0

    ans_tokens = _tokens(corrected_answer)
    if not ans_tokens:
        return False, "Could not extract meaningful keywords from corrected answer.", 0.0

    ctx_text = "\n".join(retrieved_chunks)
    ctx_tokens = set(_tokens(ctx_text))

    overlap = sum(1 for t in ans_tokens if t in ctx_tokens)
    ratio = overlap / max(1, len(ans_tokens))

    # Conservative threshold
    if ratio >= SUPPORT_THRESHOLD:
        return True, f"Supported by retrieved context (support score {ratio:.2f}).", ratio

    return False, f"Low support from retrieved context (support score {ratio:.2f}).", ratio
