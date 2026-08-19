"""
Single place for every tunable. Change subject/model/chunking here —
nothing else in the codebase should hardcode these values.
"""

import os
from pathlib import Path

# --- Paths -------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_PDF_DIR = ROOT_DIR / "data" / "raw_pdfs"
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
CHROMA_DIR = PROCESSED_DIR / "chroma_db"
LOGS_DIR = ROOT_DIR / "logs"
INTERACTIONS_LOG = LOGS_DIR / "interactions.jsonl"

# --- Subject / collection identity --------------------------------------
# Change this when you swap subjects. Keeps multiple subjects separable
# in the same Chroma instance if you ever expand.
SUBJECT_NAME = "class10_science"
COLLECTION_NAME = f"textbook_{SUBJECT_NAME}"

# --- Chunking -------------------------------------------------------------
CHUNK_SIZE_TOKENS = 400
CHUNK_OVERLAP_TOKENS = 60

# --- Retrieval -------------------------------------------------------------
TOP_K = 4  # how many chunks to retrieve per query

# --- Embedding model ---------------------------------------------------
# Local sentence-transformers model -> no extra API cost/latency for embeddings.
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# --- LLM ---------------------------------------------------------------
LLM_MODEL = "gemini-2.5-flash"  # fast + cheap, good for a hackathon demo loop
LLM_MAX_TOKENS = 1200

# --- Gap detection ---------------------------------------------------------
# A topic becomes a "flagged gap" once a student hits this many doubts/re-asks on it.
GAP_THRESHOLD = 2

# --- API key ---------------------------------------------------------------
# Set this in your environment: export GEMINI_API_KEY=...
# (Get a free key at https://aistudio.google.com/apikey)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
