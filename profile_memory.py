# Note: Running this historical profiling script requires installing the optional dependency:
# pip install sentence-transformers

import os
import psutil

process = psutil.Process(os.getpid())

def show_memory(label):
    rss_mb = process.memory_info().rss / (1024 ** 2)
    print(f"{label}: {rss_mb:.1f} MB")

show_memory("After basic imports")

import numpy as np
import faiss
show_memory("After NumPy + FAISS")

from sentence_transformers import SentenceTransformer
show_memory("After SentenceTransformer import")

model = SentenceTransformer("all-MiniLM-L6-v2")
show_memory("After model load")

model.encode(
    ["This is a short contract clause about termination."],
    batch_size=1,
    convert_to_numpy=True,
    show_progress_bar=False,
)
show_memory("After one embedding")
