from extract import extract_pages, chunk_pages
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import faiss
import numpy as np
pdf_path = "sample_contracts/example.pdf"

pages = extract_pages(pdf_path)
chunks = chunk_pages(pages)

model = SentenceTransformer("all-MiniLM-L6-v2")


# Convert every chunk into a vector
chunk_texts = [chunk["text"] for chunk in chunks]
embeddings = model.encode(chunk_texts)

# FAISS expects float32 vectors
embeddings = np.asarray(embeddings, dtype="float32")

# Normalize vectors so inner product equals cosine similarity
faiss.normalize_L2(embeddings)

# Create an index for 384-dimensional vectors
index = faiss.IndexFlatIP(embeddings.shape[1])
index.add(embeddings)

risk_queries = [
    "Does this contract contain an automatic renewal clause?",
    "What happens if either party terminates or cancels the contract?",
    "Are there any limits on liability or damages?",
    "What are the payment terms and late payment penalties?",
]

for query in risk_queries:
    # Encode and normalize the question
    query_embedding = model.encode([query])
    query_embedding = np.asarray(query_embedding, dtype="float32")
    faiss.normalize_L2(query_embedding)

    # Search for the four most similar chunks
    scores, indices = index.search(query_embedding, 4)

    print(f"\n{'=' * 70}")
    print(f"Risk query: {query}")
    print("=" * 70)

    for score, idx in zip(scores[0], indices[0]):
        chunk = chunks[idx]
        print(f"\nSimilarity: {score:.4f}")
        print(f"Page: {chunk['page']}")
        print(f"Pages: {chunk['pages']}")
        print(f"Text: {chunk['text'][:500]}")
