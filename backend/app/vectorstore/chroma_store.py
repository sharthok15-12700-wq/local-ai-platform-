'''
#chroma_store.py

from pathlib import Path
import chromadb
from fastembed import TextEmbedding

class ChromaStore:
    def __init__(self):
        self.embedder = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")

        backend_dir = Path(__file__).resolve().parents[2]  # .../backend
        persist_dir = backend_dir / "chroma_db"
        persist_dir.mkdir(parents=True, exist_ok=True)

        self.persist_dir = str(persist_dir)

        # Persistent storage (confirmed working for you)
        self.client = chromadb.PersistentClient(path=self.persist_dir)

        self.collection = self.client.get_or_create_collection(name="documents")

    def _make_id(self, meta: dict) -> str:
        # Stable and unique per chunk
        src = meta.get("source", "unknown")
        cid = meta.get("chunk_id", 0)
        start = meta.get("start", 0)
        end = meta.get("end", 0)
        return f"{src}::chunk_{cid}::[{start}-{end}]"

    def add_documents(self, chunks: list[dict]):
        if not chunks:
            return

        texts = [c["text"] for c in chunks]
        metadatas = [c["metadata"] for c in chunks]
        ids = [self._make_id(m) for m in metadatas]

        embeddings = [emb.tolist() for emb in self.embedder.embed(texts)]

        # ✅ Prefer upsert (no duplicates; updates if same ID)
        if hasattr(self.collection, "upsert"):
            self.collection.upsert(
                documents=texts,
                embeddings=embeddings,
                metadatas=metadatas,
                ids=ids
            )
            return

        # ✅ Fallback: skip IDs that already exist
        existing = set()
        try:
            got = self.collection.get(ids=ids)
            for eid in got.get("ids", []):
                existing.add(eid)
        except Exception:
            # If get(ids=...) fails, just attempt add and rely on Chroma error
            existing = set()

        new_texts, new_embeddings, new_metas, new_ids = [], [], [], []
        for i in range(len(ids)):
            if ids[i] in existing:
                continue
            new_texts.append(texts[i])
            new_embeddings.append(embeddings[i])
            new_metas.append(metadatas[i])
            new_ids.append(ids[i])

        if new_ids:
            self.collection.add(
                documents=new_texts,
                embeddings=new_embeddings,
                metadatas=new_metas,
                ids=new_ids
            )

    def query(self, query: str, n_results: int = 3) -> dict:
        query_embedding = list(self.embedder.embed([query]))[0].tolist()
        return self.collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results
        )
        
    #new_update
    
    def status(self) -> dict:
        return {
            "persist_dir": self.persist_dir,
            "collection_name": "documents",
            "count": self.collection.count(),
        }

    def reset_collection(self) -> None:
        # Delete + recreate collection safely
        try:
            self.client.delete_collection(name="documents")
        except Exception:
            pass
        self.collection = self.client.get_or_create_collection(name="documents")

    def list_sources(self) -> list[str]:
        """
        Returns unique sources found in metadatas.
        For small/medium KB this is fine. For very large KB we’ll optimize later.
        """
        sources = set()

        # Fetch all metadatas (Chroma returns in batches)
        offset = 0
        limit = 1000

        while True:
            batch = self.collection.get(
                include=["metadatas"],
                limit=limit,
                offset=offset
            )
            metas = batch.get("metadatas") or []
            if not metas:
                break

            for m in metas:
                if isinstance(m, dict):
                    src = m.get("source")
                    if src:
                        sources.add(src)

            if len(metas) < limit:
                break

            offset += limit

        return sorted(list(sources))

    def delete_by_source(self, source: str) -> int:
        """
        Deletes all chunks whose metadata.source == source.
        Returns how many were found (approx) before delete.
        """
        # In Chroma 0.4.x, IDs are returned by default; do NOT use include=["ids"]
        
        batch = self.collection.get(
            where={"source": source},
            limit=100000
        )
        ids = batch.get("ids") or []
        if not ids:
            return 0

        # Delete by metadata filter
        self.collection.delete(where={"source": source})
        return len(ids)

    def delete_all(self) -> None:
        """Delete entire collection contents without reindexing."""
        # easiest is recreate collection
        self.reset_collection()
'''
'''
#chroma_store.py

from pathlib import Path
import chromadb
import re
from fastembed import TextEmbedding

class ChromaStore:
    def __init__(self):
        self.embedder = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")

        backend_dir = Path(__file__).resolve().parents[2]  # .../backend
        persist_dir = backend_dir / "chroma_db"
        persist_dir.mkdir(parents=True, exist_ok=True)

        self.persist_dir = str(persist_dir)

        # Persistent storage (confirmed working for you)
        self.client = chromadb.PersistentClient(path=self.persist_dir)

        self.collection = self.client.get_or_create_collection(name="documents")

    def _make_id(self, meta: dict) -> str:
        # Stable and unique per chunk
        src = meta.get("source", "unknown")
        cid = meta.get("chunk_id", 0)
        start = meta.get("start", 0)
        end = meta.get("end", 0)
        return f"{src}::chunk_{cid}::[{start}-{end}]"

    def add_documents(self, chunks: list[dict]):
        if not chunks:
            return

        texts = [c["text"] for c in chunks]
        metadatas = [c["metadata"] for c in chunks]
        ids = [self._make_id(m) for m in metadatas]

        embeddings = [emb.tolist() for emb in self.embedder.embed(texts)]

        # ✅ Prefer upsert (no duplicates; updates if same ID)
        if hasattr(self.collection, "upsert"):
            self.collection.upsert(
                documents=texts,
                embeddings=embeddings,
                metadatas=metadatas,
                ids=ids
            )
            return

        # ✅ Fallback: skip IDs that already exist
        existing = set()
        try:
            got = self.collection.get(ids=ids)
            for eid in got.get("ids", []):
                existing.add(eid)
        except Exception:
            # If get(ids=...) fails, just attempt add and rely on Chroma error
            existing = set()

        new_texts, new_embeddings, new_metas, new_ids = [], [], [], []
        for i in range(len(ids)):
            if ids[i] in existing:
                continue
            new_texts.append(texts[i])
            new_embeddings.append(embeddings[i])
            new_metas.append(metadatas[i])
            new_ids.append(ids[i])

        if new_ids:
            self.collection.add(
                documents=new_texts,
                embeddings=new_embeddings,
                metadatas=new_metas,
                ids=new_ids
            )

    
    def query(self, query: str, n_results: int = 3, sources: list[str] | None = None) -> dict:
        query_embedding = list(self.embedder.embed([query]))[0].tolist()

        where = None
        if sources:
            cleaned = [s for s in sources if isinstance(s, str) and s.strip()]
            if len(cleaned) == 1:
                where = {"source": cleaned[0]}
            elif len(cleaned) > 1:
                where = {"source": {"$in": cleaned}}

        kwargs = {
            "query_embeddings": [query_embedding],
            "n_results": n_results,
        }
        if where is not None:
            kwargs["where"] = where

        return self.collection.query(**kwargs)


        
    #new_update
    
    def status(self) -> dict:
        return {
            "persist_dir": self.persist_dir,
            "collection_name": "documents",
            "count": self.collection.count(),
        }

    def reset_collection(self) -> None:
        # Delete + recreate collection safely
        try:
            self.client.delete_collection(name="documents")
        except Exception:
            pass
        self.collection = self.client.get_or_create_collection(name="documents")

    def list_sources(self) -> list[str]:
        """
        Returns unique sources found in metadatas.
        For small/medium KB this is fine. For very large KB we’ll optimize later.
        """
        sources = set()

        # Fetch all metadatas (Chroma returns in batches)
        offset = 0
        limit = 1000

        while True:
            batch = self.collection.get(
                include=["metadatas"],
                limit=limit,
                offset=offset
            )
            metas = batch.get("metadatas") or []
            if not metas:
                break

            for m in metas:
                if isinstance(m, dict):
                    src = m.get("source")
                    if src:
                        sources.add(src)

            if len(metas) < limit:
                break

            offset += limit

        return sorted(list(sources))

    def delete_by_source(self, source: str) -> int:
        """
        Deletes all chunks whose metadata.source == source.
        Returns how many were found (approx) before delete.
        """
        # In Chroma 0.4.x, IDs are returned by default; do NOT use include=["ids"]
        
        batch = self.collection.get(
            where={"source": source},
            limit=100000
        )
        ids = batch.get("ids") or []
        if not ids:
            return 0

        # Delete by metadata filter
        self.collection.delete(where={"source": source})
        return len(ids)

    def delete_all(self) -> None:
        """Delete entire collection contents without reindexing."""
        # easiest is recreate collection
        self.reset_collection()
        
    def get_chunks_by_source(self, source: str, limit: int = 200) -> list[dict]:
        """
        Returns chunks for a given source from Chroma.
        Output format:
          [{"text": "...", "metadata": {...}}, ...]
        """
        batch = self.collection.get(
            where={"source": source},
            include=["documents", "metadatas"],
            limit=limit
        )

        docs = batch.get("documents") or []
        metas = batch.get("metadatas") or []

        out = []
        for i in range(min(len(docs), len(metas))):
            out.append({"text": docs[i], "metadata": metas[i]})
        return out
    
    def query_with_rerank(
        self,
        query: str,
        n_results: int = 3,
        sources: list[str] | None = None,
    ) -> dict:
        initial = self.query(query=query, n_results=max(n_results * 3, 8), sources=sources)

        docs = (initial.get("documents") or [[]])[0]
        metas = (initial.get("metadatas") or [[]])[0]
        dists = (initial.get("distances") or [[]])[0]

        # lightweight lexical rerank for research questions
        q = query.lower()
        keywords = [w for w in re.findall(r"[a-zA-Z]{4,}", q)]

        rescored = []
        for i in range(len(docs)):
            text = docs[i] if i < len(docs) else ""
            meta = metas[i] if i < len(metas) else {}
            dist = dists[i] if i < len(dists) else 999.0

            text_low = (text or "").lower()
            section_low = str(meta.get("section", "")).lower()

            lexical_hits = sum(1 for kw in keywords if kw in text_low)
            section_bonus = 0

            if "result" in q and "result" in section_low:
                section_bonus += 3
            if "method" in q and ("method" in section_low or "experiment" in section_low):
                section_bonus += 3
            if "related work" in q and "related work" in section_low:
                section_bonus += 4
            if "architecture" in q and ("method" in section_low or "model" in section_low):
                section_bonus += 2
            if "dataset" in q and ("data" in section_low or "method" in section_low):
                section_bonus += 2

            score = (-float(dist)) + (0.25 * lexical_hits) + section_bonus
            rescored.append((score, text, meta, dist))

        rescored.sort(key=lambda x: x[0], reverse=True)
        rescored = rescored[:n_results]

        return {
            "documents": [[x[1] for x in rescored]],
            "metadatas": [[x[2] for x in rescored]],
            "distances": [[x[3] for x in rescored]],
        }
        
'''

from pathlib import Path
import re
import chromadb
from fastembed import TextEmbedding


class ChromaStore:
    def __init__(self):
        self.embedder = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")

        backend_dir = Path(__file__).resolve().parents[2]
        persist_dir = backend_dir / "chroma_db"
        persist_dir.mkdir(parents=True, exist_ok=True)

        self.persist_dir = str(persist_dir)
        self.client = chromadb.PersistentClient(path=self.persist_dir)
        self.collection = self.client.get_or_create_collection(name="documents")

    def _make_id(self, meta: dict) -> str:
        src = str(meta.get("source", "unknown"))
        cid = int(meta.get("chunk_id", 0))
        page = int(meta.get("page", -1))
        start = int(meta.get("start", 0))
        end = int(meta.get("end", 0))
        return f"{src}::page_{page}::chunk_{cid}::[{start}-{end}]"

    def _sanitize_metadata(self, meta: dict) -> dict:
        clean = {}
        for k, v in meta.items():
            if v is None:
                if k == "page":
                    clean[k] = -1
                elif k == "section":
                    clean[k] = "unknown"
                elif k == "source":
                    clean[k] = "unknown"
                else:
                    clean[k] = ""
            elif isinstance(v, (str, int, float, bool)):
                clean[k] = v
            else:
                clean[k] = str(v)
        return clean

    def add_documents(self, chunks: list[dict]):
        if not chunks:
            return

        texts = [c["text"] for c in chunks]
        metadatas = [self._sanitize_metadata(c["metadata"]) for c in chunks]
        ids = [self._make_id(m) for m in metadatas]
        embeddings = [emb.tolist() for emb in self.embedder.embed(texts)]

        if hasattr(self.collection, "upsert"):
            self.collection.upsert(
                documents=texts,
                embeddings=embeddings,
                metadatas=metadatas,
                ids=ids,
            )
            return

        existing = set()
        try:
            got = self.collection.get(ids=ids)
            for eid in got.get("ids", []):
                existing.add(eid)
        except Exception:
            existing = set()

        new_texts, new_embeddings, new_metas, new_ids = [], [], [], []
        for i in range(len(ids)):
            if ids[i] in existing:
                continue
            new_texts.append(texts[i])
            new_embeddings.append(embeddings[i])
            new_metas.append(metadatas[i])
            new_ids.append(ids[i])

        if new_ids:
            self.collection.add(
                documents=new_texts,
                embeddings=new_embeddings,
                metadatas=new_metas,
                ids=new_ids,
            )

    def query(self, query: str, n_results: int = 3, sources: list[str] | None = None) -> dict:
        query_embedding = list(self.embedder.embed([query]))[0].tolist()

        where = None
        if sources:
            cleaned = [s for s in sources if isinstance(s, str) and s.strip()]
            if len(cleaned) == 1:
                where = {"source": cleaned[0]}
            elif len(cleaned) > 1:
                where = {"source": {"$in": cleaned}}

        kwargs = {
            "query_embeddings": [query_embedding],
            "n_results": n_results,
        }
        if where is not None:
            kwargs["where"] = where

        return self.collection.query(**kwargs)

    def query_with_rerank(
        self,
        query: str,
        n_results: int = 3,
        sources: list[str] | None = None,
    ) -> dict:
        initial = self.query(query=query, n_results=max(n_results * 4, 10), sources=sources)

        docs = (initial.get("documents") or [[]])[0]
        metas = (initial.get("metadatas") or [[]])[0]
        dists = (initial.get("distances") or [[]])[0]

        q = query.lower()
        keywords = [w for w in re.findall(r"[a-zA-Z]{4,}", q)]

        rescored = []
        for i in range(len(docs)):
            text = docs[i] if i < len(docs) else ""
            meta = metas[i] if i < len(metas) else {}
            dist = dists[i] if i < len(dists) else 999.0

            text_low = (text or "").lower()
            section_low = str(meta.get("section", "")).lower()

            lexical_hits = sum(1 for kw in keywords if kw in text_low)
            section_bonus = 0.0

            if any(x in q for x in ["result", "performance", "metric", "ablation"]) and any(
                x in section_low for x in ["result", "experiment", "evaluation", "ablation"]
            ):
                section_bonus += 4.0

            if any(x in q for x in ["method", "methodology", "procedure", "training"]) and any(
                x in section_low for x in ["method", "experiment", "pretraining"]
            ):
                section_bonus += 4.0

            if "related work" in q and "related work" in section_low:
                section_bonus += 5.0

            if any(x in q for x in ["architecture", "model"]) and any(
                x in section_low for x in ["architecture", "method", "model"]
            ):
                section_bonus += 3.0

            if any(x in q for x in ["dataset", "data", "cohort"]) and "data" in section_low:
                section_bonus += 3.0

            if any(x in q for x in ["limitation", "limitations"]) and "limitation" in section_low:
                section_bonus += 4.0

            if any(x in q for x in ["conclusion", "summary"]) and "conclusion" in section_low:
                section_bonus += 3.0

            score = (-float(dist)) + (0.22 * lexical_hits) + section_bonus
            rescored.append((score, text, meta, dist))

        rescored.sort(key=lambda x: x[0], reverse=True)
        rescored = rescored[:n_results]

        return {
            "documents": [[x[1] for x in rescored]],
            "metadatas": [[x[2] for x in rescored]],
            "distances": [[x[3] for x in rescored]],
        }

    def status(self) -> dict:
        return {
            "persist_dir": self.persist_dir,
            "collection_name": "documents",
            "count": self.collection.count(),
        }

    def reset_collection(self) -> None:
        try:
            self.client.delete_collection(name="documents")
        except Exception:
            pass
        self.collection = self.client.get_or_create_collection(name="documents")

    def list_sources(self) -> list[str]:
        sources = set()
        offset = 0
        limit = 1000

        while True:
            batch = self.collection.get(include=["metadatas"], limit=limit, offset=offset)
            metas = batch.get("metadatas") or []
            if not metas:
                break

            for m in metas:
                if isinstance(m, dict):
                    src = m.get("source")
                    if src:
                        sources.add(src)

            if len(metas) < limit:
                break

            offset += limit

        return sorted(list(sources))

    def delete_by_source(self, source: str) -> int:
        batch = self.collection.get(where={"source": source}, limit=100000)
        ids = batch.get("ids") or []
        if not ids:
            return 0

        self.collection.delete(where={"source": source})
        return len(ids)

    def delete_all(self) -> None:
        self.reset_collection()

    def get_chunks_by_source(self, source: str, limit: int = 200) -> list[dict]:
        batch = self.collection.get(
            where={"source": source},
            include=["documents", "metadatas"],
            limit=limit,
        )

        docs = batch.get("documents") or []
        metas = batch.get("metadatas") or []

        out = []
        for i in range(min(len(docs), len(metas))):
            out.append({"text": docs[i], "metadata": metas[i]})
        return out