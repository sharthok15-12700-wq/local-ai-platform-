'''

# backend/app/ingestion/chunker.py

import re
from typing import List, Dict, Optional


class TextChunker:
    def __init__(self, chunk_size: int = 1200, overlap: int = 150):
        self.chunk_size = chunk_size
        self.overlap = overlap

    def _detect_heading(self, paragraph: str) -> bool:
        text = (paragraph or "").strip()
        if not text:
            return False

        # Common paper-style headings
        if len(text) <= 120 and (
            text.isupper()
            or re.match(r"^\d+(\.\d+)*\s+[A-Z].*", text)
            or text.lower() in {
                "abstract", "introduction", "related work", "background",
                "methods", "methodology", "materials and methods",
                "experiments", "experimental setup", "results",
                "discussion", "conclusion", "limitations", "references"
            }
        ):
            return True

        return False

    def _split_paragraphs(self, text: str) -> List[str]:
        raw_parts = re.split(r"\n\s*\n+", text)
        return [p.strip() for p in raw_parts if p.strip()]

    def chunk(
        self,
        text: str,
        source: str,
        page: Optional[int] = None,
    ) -> List[Dict]:
        paragraphs = self._split_paragraphs(text)

        chunks: List[Dict] = []
        current_parts: List[str] = []
        current_len = 0
        chunk_id = 0
        current_section = "unknown"

        def flush_chunk():
            nonlocal current_parts, current_len, chunk_id
            if not current_parts:
                return

            chunk_text = "\n\n".join(current_parts).strip()
            if not chunk_text:
                return

            chunks.append({
                "text": chunk_text,
                "metadata": {
                    "source": source,
                    "chunk_id": chunk_id,
                    "page": page if page is not None else -1,
                    "section": current_section or "unknown",
                    "start": 0,
                    "end": len(chunk_text),
                }
            })
            chunk_id += 1

            # overlap by tail text, not by raw fixed slicing
            if self.overlap > 0 and len(chunk_text) > self.overlap:
                tail = chunk_text[-self.overlap:].strip()
                current_parts = [tail] if tail else []
                current_len = len(tail)
            else:
                current_parts = []
                current_len = 0

        for para in paragraphs:
            if self._detect_heading(para):
                flush_chunk()
                current_section = para.strip()

                # keep heading as first part of next chunk
                current_parts = [para.strip()]
                current_len = len(para.strip())
                continue

            para_len = len(para)

            if current_len + para_len + 2 > self.chunk_size:
                flush_chunk()

            current_parts.append(para)
            current_len += para_len + 2

        flush_chunk()
        return chunks
        
'''

import re
from typing import List, Dict, Optional


class TextChunker:
    def __init__(self, chunk_size: int = 1200, overlap: int = 150):
        self.chunk_size = chunk_size
        self.overlap = overlap

    def _detect_heading(self, paragraph: str) -> bool:
        text = (paragraph or "").strip()
        if not text:
            return False

        return len(text) <= 140 and (
            text.isupper()
            or re.match(r"^\d+(\.\d+)*\s+[A-Z].*", text) is not None
            or text.lower() in {
                "abstract",
                "introduction",
                "related work",
                "background",
                "methods",
                "methodology",
                "materials and methods",
                "experiments",
                "experimental setup",
                "results",
                "discussion",
                "limitations",
                "conclusion",
                "conclusions",
                "references",
                "data",
                "model architecture",
                "pretraining method",
                "downstream tasks",
            }
        )

    def _split_paragraphs(self, text: str) -> List[str]:
        parts = re.split(r"\n\s*\n+", text)
        cleaned = []
        for p in parts:
            p = p.strip()
            if p:
                cleaned.append(p)
        return cleaned

    def chunk(
        self,
        text: str,
        source: str,
        page: Optional[int] = None,
    ) -> List[Dict]:
        paragraphs = self._split_paragraphs(text)

        chunks: List[Dict] = []
        current_parts: List[str] = []
        current_len = 0
        chunk_id = 0
        current_section = "unknown"

        def flush_chunk():
            nonlocal current_parts, current_len, chunk_id
            if not current_parts:
                return

            chunk_text = "\n\n".join(current_parts).strip()
            if not chunk_text:
                return

            chunks.append(
                {
                    "text": chunk_text,
                    "metadata": {
                        "source": source,
                        "chunk_id": chunk_id,
                        "page": int(page) if page is not None else -1,
                        "section": str(current_section or "unknown"),
                        "start": 0,
                        "end": len(chunk_text),
                    },
                }
            )
            chunk_id += 1

            if self.overlap > 0 and len(chunk_text) > self.overlap:
                tail = chunk_text[-self.overlap :].strip()
                current_parts = [tail] if tail else []
                current_len = len(tail)
            else:
                current_parts = []
                current_len = 0

        for para in paragraphs:
            if self._detect_heading(para):
                flush_chunk()
                current_section = para.strip()
                current_parts = [para.strip()]
                current_len = len(para.strip())
                continue

            para_len = len(para)

            if current_len + para_len + 2 > self.chunk_size:
                flush_chunk()

            current_parts.append(para)
            current_len += para_len + 2

        flush_chunk()
        return chunks