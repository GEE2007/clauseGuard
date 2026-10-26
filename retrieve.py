from extract import extract_pages, chunk_pages
import threading
from sentence_transformers import SentenceTransformer
import faiss
import numpy as np

_embedding_model: SentenceTransformer | None = None
_model_lock = threading.Lock()


def get_embedding_model() -> SentenceTransformer:
    """Return the cached SentenceTransformer model, initializing lazily with thread safety."""
    global _embedding_model
    if _embedding_model is None:
        with _model_lock:
            if _embedding_model is None:
                _embedding_model = SentenceTransformer("all-MiniLM-L6-v2")
    return _embedding_model


def retrieve_chunks(
    chunks: list[dict],
    queries: list[str],
    top_k: int = 4,
) -> dict[str, list[dict]]:
    """Return the top matching contract chunks for each query."""
    if not chunks:
        return {query: [] for query in queries}

    model = get_embedding_model()

    # Embed the contract chunks once
    chunk_texts = [chunk["text"] for chunk in chunks]
    embeddings = model.encode(
        chunk_texts,
        batch_size=8,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    embeddings = np.asarray(embeddings, dtype="float32")
    faiss.normalize_L2(embeddings)

    # Build the FAISS index
    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)

    results = {}

    for query in queries:
        query_embedding = model.encode([query])
        query_embedding = np.asarray(query_embedding, dtype="float32")
        faiss.normalize_L2(query_embedding)

        k = min(top_k, len(chunks))
        scores, indices = index.search(query_embedding, k)

        results[query] = [
            {
                **chunks[int(idx)],
                "similarity": float(score),
            }
            for score, idx in zip(scores[0], indices[0])
            if idx >= 0
        ]

    return results


if __name__ == "__main__":
    pdf_path = "sample_contracts/example.pdf"
    pages = extract_pages(pdf_path)
    chunks = chunk_pages(pages)

    risk_queries = [
        "Does this contract contain an automatic renewal clause?",
        "What happens if either party terminates or cancels the contract?",
        "Are there any limits on liability or damages?",
        "What are the payment terms and late payment penalties?",
    ]

    results = retrieve_chunks(chunks, risk_queries)

    for query, matches in results.items():
        print(f"\n{'=' * 70}")
        print(f"Risk query: {query}")
        print("=" * 70)

        for chunk in matches:
            print(f"\nSimilarity: {chunk['similarity']:.4f}")
            print(f"Page: {chunk['page']}")
            print(f"Pages: {chunk['pages']}")
            print(f"Text: {chunk['text'][:500]}")
