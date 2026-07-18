"""
Embeds our RAG chunks locally (sentence-transformers, no API calls) and
stores them in Qdrant. Run this AFTER extract_chunks.py and after
`docker-compose up -d qdrant`.

Usage:
    python3 embed_and_store.py
"""
import json
import os
from pathlib import Path
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from sentence_transformers import SentenceTransformer

CHUNKS_FILE = Path(__file__).parent.parent / "data" / "rag_chunks.json"
COLLECTION_NAME = "bank_circulars"
QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))

# all-MiniLM-L6-v2: 384-dim, fast, free, runs on CPU fine for a corpus this size
MODEL_NAME = "all-MiniLM-L6-v2"


def main():
    print(f"Loading embedding model '{MODEL_NAME}' (first run downloads ~90MB, then cached)...")
    model = SentenceTransformer(MODEL_NAME)

    chunks = json.load(open(CHUNKS_FILE))
    print(f"Embedding {len(chunks)} chunks...")

    # embed the section heading + text together - improves retrieval since
    # queries often echo the heading's topic ("firmware", "retry", "chargeback")
    texts_to_embed = [f"{c['section_heading']}\n{c['text']}" for c in chunks]
    vectors = model.encode(texts_to_embed, show_progress_bar=True)

    client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
    client.recreate_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(size=vectors.shape[1], distance=Distance.COSINE),
    )

    points = [
        PointStruct(
            id=i,
            vector=vectors[i].tolist(),
            payload=chunks[i],
        )
        for i in range(len(chunks))
    ]
    client.upsert(collection_name=COLLECTION_NAME, points=points)
    print(f"Stored {len(points)} chunks in Qdrant collection '{COLLECTION_NAME}'.")

    # --- sanity check: does the retriever actually find the right document? ---
    test_query = "why did settlement fail for merchants on Bank_C"
    query_vector = model.encode([test_query])[0].tolist()
    results = client.search(collection_name=COLLECTION_NAME, query_vector=query_vector, limit=3)

    print(f"\nSanity check -> query: '{test_query}'")
    for r in results:
        print(f"  score={r.score:.3f}  doc={r.payload['doc_id']}  section='{r.payload['section_heading']}'")


if __name__ == "__main__":
    main()
