# Note: This script profiles local memory (RSS) using FastEmbed and ONNX Runtime.
# Dependencies (fastembed, faiss-cpu, psutil) are included in requirements.txt.

import os
import psutil

process = psutil.Process(os.getpid())

def show_memory(label):
    memory_mb = process.memory_info().rss / (1024 ** 2)
    print(f"{label}: {memory_mb:.1f} MB")


show_memory("After basic imports")

import numpy as np
import faiss

show_memory("After NumPy + FAISS")

from fastembed import TextEmbedding

show_memory("After fastembed import")

model = TextEmbedding(
    model_name="sentence-transformers/all-MiniLM-L6-v2"
)

show_memory("After model load")

list(model.embed([
    "This is a short contract clause about termination."
]))

show_memory("After one embedding")
