#startup_ingest.py

from app.ingestion.file_loader import FileLoader
from app.ingestion.chunker import TextChunker
from app.vectorstore.chroma_store import ChromaStore


def ingest_on_startup():
    loader = FileLoader("../data")
    chunker = TextChunker()
    store = ChromaStore()
    print("Chroma persist dir:", store.persist_dir)


    #docs = loader.load_text_files()
    docs = loader.load_files()

    if not docs:
        print("No documents found for ingestion")
        return

    total_chunks = 0

    for doc in docs:
        # Keep filename source flowing into chunk metadata
        chunks = chunker.chunk(text=doc["text"], source=doc["source"])
        store.add_documents(chunks)
        total_chunks += len(chunks)

    print(f"Ingested documents. Total chunks added this run: {total_chunks}")
    print(f"Chroma collection count (may include previous runs): {store.collection.count()}")


if __name__ == "__main__":
    ingest_on_startup()
