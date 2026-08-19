# Nivaran — Grounded Doubt-Solving & Adaptive Learning Agent

*Nivaran* (निवारण) — "resolution" / "doubt-clearing" — a working scaffold for the
"Education, Language Access and Personalized Learning" hackathon track. It implements:

1. **Grounded Doubt-Solving Agent** — RAG over NCERT (or any) textbook PDFs, with citations.
2. **Manual + Auto-Detected Flagging** — students can flag any question for review, and
   the system also auto-detects topics they keep struggling with.
3. **Adaptive Practice Generator** — generates targeted practice questions, grounded in
   the same textbook content, for any flagged question or auto-detected gap.
4. **Teacher-Facing Insight Dashboard** — aggregates student logs to flag who needs attention.
5. **Streamlit UI** — student chat view + teacher dashboard view, in one app.

## Project layout

```
nivaran/
├── data/
│   ├── raw_pdfs/          # drop NCERT (or other open) textbook PDFs here
│   └── processed/         # chunked text + vector index get written here
├── src/
│   ├── config.py          # all tunables in one place (chunk size, model names, paths)
│   ├── ingest.py          # PDF -> cleaned chunks -> embeddings -> vector store
│   ├── retriever.py       # thin wrapper around the vector store for top-k retrieval
│   ├── llm_client.py      # single place that calls the LLM API (swap providers here)
│   ├── doubt_agent.py     # core RAG query + "explain simpler" re-explanation loop
│   ai
│   ├── gap_tracker.py     # logs interactions, computes per-student topic gaps
│   ├── practice_gen.py    # generates grounded practice questions for a flagged gap
│   └── app.py             # Streamlit app: student chat + teacher dashboard
├── logs/
│   └── interactions.jsonl # append-only log of every student interaction (demo "DB")
├── requirements.txt
└── README.md
```

## Setup

```bash
pip install -r requirements.txt --break-system-packages

# Get a free Gemini API key at https://aistudio.google.com/apikey
export GEMINI_API_KEY=your_key_here

# 1. Put 1-2 NCERT chapter PDFs in data/raw_pdfs/
# 2. Build the index (one-time, or whenever you add new PDFs)
python -m src.ingest

# 3. Run the app
streamlit run src/app.py
```

## Design notes / what to customize first

- **`config.py`** is the only file you should need to touch to change subject,
  chunk size, or swap the LLM model — keep tunables out of the logic files.
- **`llm_client.py`** isolates the API call. Currently wired to Gemini
  (`gemini-2.5-flash`) via the `google-genai` SDK. If you swap to another
  provider or model later, this is the only file that changes.
- **Gap detection in `gap_tracker.py` starts as a simple rule** (repeated questions on
  the same topic, or explicit "still confused" flags). Upgrade to something smarter
  (e.g., LLM-classified topic tagging) only after the simple version demos well.
- **The vector store is local (Chroma)** — no external DB needed, keeps the demo
  self-contained and offline-friendly after the initial index build.
- **`interactions.jsonl`** is a flat file standing in for a real database — fine for
  a hackathon demo, swap for Postgres/SQLite later if the project continues.
