"""
Reusable retrieval function for querying the bank circulars collection.
Import `retrieve_policy(query, top_k)` directly in the Report Agent later.
"""
import os
from qdrant_client import QdrantClient
from sentence_transformers import SentenceTransformer

COLLECTION_NAME = "bank_circulars"
QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
MODEL_NAME = "all-MiniLM-L6-v2"

_model = None
_client = None


def _get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def _get_client():
    global _client
    if _client is None:
        _client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
    return _client


def retrieve_policy(query: str, top_k: int = 3):
    """
    Returns top_k most relevant policy chunks for a natural-language query.
    Each result: {doc_id, doc_title, section_heading, text, score}
    """
    model = _get_model()
    client = _get_client()
    query_vector = model.encode([query])[0].tolist()
    results = client.search(collection_name=COLLECTION_NAME, query_vector=query_vector, limit=top_k)
    return [
        {
            "doc_id": r.payload["doc_id"],
            "doc_title": r.payload["doc_title"],
            "section_heading": r.payload["section_heading"],
            "text": r.payload["text"],
            "score": round(r.score, 3),
        }
        for r in results
    ]


if __name__ == "__main__":
    # quick manual test
    for q in [
        "why did settlement fail for merchants on Bank_C",
        "when should provisional credit be issued",
        "what is the SLA for settlement",
    ]:
        print(f"\nQuery: {q}")
        for r in retrieve_policy(q, top_k=2):
            print(f"  [{r['score']}] {r['doc_id']} - {r['section_heading']}")
