

import chromadb
from chromadb.config import Settings as ChromaSettings
from sentence_transformers import SentenceTransformer
from app.config import settings

# ── Model ──────────────────────────────────────────────────────────────────────
# BAAI/bge-small-en-v1.5: 33M params, 512 token max, strong retrieval performance
# Fast enough for background tasks, no API cost, runs fully local.
_EMBED_MODEL_NAME = "BAAI/bge-small-en-v1.5"

_model: SentenceTransformer | None = None
_chroma_client: chromadb.ClientAPI | None = None


def get_embed_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(_EMBED_MODEL_NAME)
    return _model


def get_chroma_client() -> chromadb.ClientAPI:
    global _chroma_client
    if _chroma_client is None:
        _chroma_client = chromadb.PersistentClient(
            path=settings.chroma_persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
    return _chroma_client


def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    BGE models benefit from a query/passage prefix.
    For ingestion (passages) we prefix each text.
    """
    model = get_embed_model()
    prefixed = [f"passage: {t}" for t in texts]
    vectors = model.encode(prefixed, normalize_embeddings=True, show_progress_bar=False)
    return vectors.tolist()


def upsert_chunks(
    project_id: str,
    document_id: str,
    section_id: str,
    section_title: str,
    page: int,
    kind: str,
    chunks: list[str],
):
    if not chunks:
        return

    chroma = get_chroma_client()
    collection = chroma.get_or_create_collection(
        name="documents",
        metadata={"hnsw:space": "cosine"},
    )

    ids, embeddings, metadatas, documents = [], [], [], []
    vectors = embed_texts(chunks)

    for i, (text, vector) in enumerate(zip(chunks, vectors)):
        ids.append(f"{section_id}_chunk_{i}")
        embeddings.append(vector)
        documents.append(text)
        metadatas.append({
            "project_id": project_id,
            "document_id": document_id,
            "section_id": section_id,
            "section_title": section_title,
            "page": page,
            "kind": kind,
        })

    collection.upsert(
        ids=ids,
        embeddings=embeddings,
        documents=documents,
        metadatas=metadatas,
    )


def ping_chroma() -> bool:
    try:
        get_chroma_client().heartbeat()
        return True
    except Exception:
        return False
