from fastembed import TextEmbedding

class EmbeddingEngine:
    def __init__(self):
        # Small, fast, CPU-safe embedding model
        self.model = TextEmbedding(
            model_name="BAAI/bge-small-en-v1.5"
        )

    def embed_documents(self, texts):
        """
        Input: list[str]
        Output: list[list[float]]
        """
        embeddings = []
        for emb in self.model.embed(texts):
            embeddings.append(emb.tolist())
        return embeddings

    def embed_query(self, text):
        return next(self.model.embed([text])).tolist()
