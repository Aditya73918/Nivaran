"""
One-time (or re-run-on-new-PDF) pipeline:
    PDF files in data/raw_pdfs/
        -> extract text per page
        -> clean + chunk with overlap
        -> embed each chunk
        -> upsert into local Chroma collection

Run directly:  python -m src.ingest
"""

import re
import uuid

import chromadb
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer

from src import config


def extract_pages(pdf_path):
    """Yield (page_number, raw_text) for every page in a PDF."""
    reader = PdfReader(str(pdf_path))
    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        yield i + 1, text


def clean_text(text: str) -> str:
    """Light cleanup: collapse whitespace, drop stray page-number artifacts."""
    text = re.sub(r"\s+", " ", text)
    text = text.strip()
    return text


def chunk_text(text: str, chunk_size: int, overlap: int):
    """
    Naive word-based chunking (good enough for a hackathon demo; swap for a
    tokenizer-aware splitter if answer quality suffers on long chunks).
    """
    words = text.split(" ")
    if not words:
        return []

    chunks = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunk_words = words[start:end]
        if chunk_words:
            chunks.append(" ".join(chunk_words))
        start += chunk_size - overlap
    return chunks


def build_index():
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    config.CHROMA_DIR.mkdir(parents=True, exist_ok=True)

    pdf_files = sorted(config.RAW_PDF_DIR.glob("*.pdf"))
    if not pdf_files:
        print(f"No PDFs found in {config.RAW_PDF_DIR}. Add NCERT chapter PDFs and re-run.")
        return

    print(f"Loading embedding model: {config.EMBEDDING_MODEL} ...")
    embedder = SentenceTransformer(config.EMBEDDING_MODEL)

    client = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
    collection = client.get_or_create_collection(name=config.COLLECTION_NAME)

    total_chunks = 0

    for pdf_path in pdf_files:
        print(f"\nProcessing {pdf_path.name} ...")
        chapter_name = pdf_path.stem  # use filename as chapter label; rename files meaningfully

        ids, docs, metadatas = [], [], []

        for page_num, raw_text in extract_pages(pdf_path):
            cleaned = clean_text(raw_text)
            if not cleaned:
                continue

            chunks = chunk_text(
                cleaned,
                chunk_size=config.CHUNK_SIZE_TOKENS,
                overlap=config.CHUNK_OVERLAP_TOKENS,
            )

            for chunk in chunks:
                if len(chunk.strip()) < 30:
                    continue  # skip near-empty noise chunks
                chunk_id = str(uuid.uuid4())
                ids.append(chunk_id)
                docs.append(chunk)
                metadatas.append(
                    {
                        "chapter": chapter_name,
                        "page": page_num,
                        "source_file": pdf_path.name,
                    }
                )

        if not docs:
            print(f"  No usable text extracted from {pdf_path.name} (scanned/image PDF?).")
            continue

        print(f"  Embedding {len(docs)} chunks ...")
        embeddings = embedder.encode(docs, show_progress_bar=False).tolist()

        collection.upsert(
            ids=ids,
            documents=docs,
            metadatas=metadatas,
            embeddings=embeddings,
        )
        total_chunks += len(docs)
        print(f"  Indexed {len(docs)} chunks from {pdf_path.name}.")

    print(f"\nDone. Total chunks indexed this run: {total_chunks}")
    print(f"Collection '{config.COLLECTION_NAME}' now has {collection.count()} chunks total.")


if __name__ == "__main__":
    build_index()
