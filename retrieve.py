from extract import extract_pages, chunk_pages
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

pdf_path = "sample_contracts/example.pdf"

pages = extract_pages(pdf_path)
chunks = chunk_pages(pages)

model = SentenceTransformer("all-MiniLM-L6-v2")

# Convert every chunk into a vector
chunk_texts = [chunk["text"] for chunk in chunks]
embeddings = model.encode(chunk_texts)

# Convert the risk question into a vector
query = "Does this contract contain an automatic renewal clause?"
query_embedding = model.encode([query])

# Compare the query against every chunk
similarities = cosine_similarity(query_embedding, embeddings)[0]

# Get the four highest-scoring chunks
top_indices = similarities.argsort()[::-1][:4]

for index in top_indices:
    chunk = chunks[index]
    print(f"\nSimilarity: {similarities[index]:.4f}")
    print(f"Page: {chunk['page']}")
    print(f"Pages: {chunk['pages']}")
    print(f"Text: {chunk['text'][:500]}")