import os
import chromadb
from chromadb.api.types import Documents, Embeddings
from config.settings import settings


class LangChainEmbeddingFunction(chromadb.EmbeddingFunction):
    """
    Adapter class to bridge LangChain's Embeddings interface (like VertexAIEmbeddings
    or HuggingFaceEmbeddings) into ChromaDB's native EmbeddingFunction framework.
    """
    def __init__(self, embeddings_model):
        self.embeddings_model = embeddings_model

    def __call__(self, input: Documents) -> Embeddings:
        # Translate Chroma's list of document texts to embeddings
        try:
            return self.embeddings_model.embed_documents(input)
        except Exception as e:
            print(f"[Embedding Error] Failed to generate embeddings: {e}")
            # Return zero-vectors as a fallback to avoid crashing
            # Check dimensions (e.g. gemini-embedding-001 is 768 or 3072, default to 768)
            # Let's inspect active embedding name. If vertex/google, assume 768 or 3072
            dim = 3072 if "embedding" in settings.get_embedding_model_name().lower() else 384
            return [[0.0] * dim for _ in input]


# Persistent client instance cache
_client = None


def get_chroma_client() -> chromadb.PersistentClient:
    """Returns the globally shared persistent ChromaDB client."""
    global _client
    if _client is None:
        db_path = os.path.abspath(settings.CHROMA_DB_PATH)
        os.makedirs(db_path, exist_ok=True)
        _client = chromadb.PersistentClient(path=db_path)
    return _client


def get_research_collection():
    """
    Retrieves or creates the collection for storing long-term research document
    snippets, filings, and compiled reports.
    """
    client = get_chroma_client()
    embeddings_model = settings.get_embeddings()
    emb_func = LangChainEmbeddingFunction(embeddings_model)
    return client.get_or_create_collection(
        name="financial_research_memory",
        embedding_function=emb_func
    )


def get_episodic_collection():
    """
    Retrieves or creates the collection for storing episodic logs of historical
    research queries and executed paths.
    """
    client = get_chroma_client()
    embeddings_model = settings.get_embeddings()
    emb_func = LangChainEmbeddingFunction(embeddings_model)
    return client.get_or_create_collection(
        name="financial_episodic_memory",
        embedding_function=emb_func
    )
