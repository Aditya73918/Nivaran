# Nivaran — Grounded Doubt-Solving & Adaptive Learning Agent

*Nivaran* (निवारण) — "resolution" / "doubt-clearing" — a working scaffold for the
"Education, Language Access and Personalized Learning" hackathon track. It implements:

1. **Grounded Doubt-Solving Agent** — RAG over textbook PDFs across **any board,
   grade, and subject**, with citations.
2. **Manual + Auto-Detected Flagging** — students can flag any question for review, and
   the system also auto-detects topics they keep struggling with.
3. **Adaptive Practice Generator** — generates targeted practice questions, grounded in
   the same textbook content, for any flagged question or auto-detected gap.
4. **Teacher-Facing Insight Dashboard** — aggregates student logs to flag who needs attention.
5. **Streamlit UI** — board/grade/subject picker + student chat view + teacher dashboard,
   in one app.

## Multi-board / multi-subject support

The knowledge base isn't tied to one subject. PDFs are organized as:

```
data/raw_pdfs/<Board>/<Grade>/<Subject>/<chapter>.pdf
```

for example:

```
data/raw_pdfs/
├── CBSE/
│   ├── Class10/
│   │   ├── Science/
│   │   │   ├── ch06_life_processes.pdf
│   │   │   └── ch10_light.pdf
│   │   └── Math/
│   │       └── ch01_real_numbers.pdf
│   └── Class9/
│       └── Science/
│           └── ch01_matter.pdf
└── ICSE/
    └── Class10/
        └── Physics/
            └── ch03_light.pdf
```

`ingest.py` walks this structure and automatically tags every chunk with
`board`, `grade`, and `subject` metadata (plus `chapter` from the filename).
Everything lives in **one** Chroma collection — the app filters by
board/grade/subject at query time via dropdowns, so a Class 9 Science
question can never accidentally pull in a Class 10 Math chunk, no matter
how many boards/subjects you add.

Adding a new board or subject is just: drop PDFs in the right folder, re-run
`python -m src.ingest`. No code changes needed.

**Content sourcing note:** NCERT (CBSE) textbooks are freely published and
the easiest source to bulk-populate. Other boards (state SCERTs, ICSE) vary
in what they publish freely — check licensing before adding a board's
content to a public repo.

## Auto-classifying PDFs (no manual sorting needed)

Instead of manually placing PDFs into `<Board>/<Grade>/<Subject>/` folders,
you can drop any PDF — named anything — into `data/unsorted_pdfs/` and let
the LLM classify it automatically:

```bash
python -m src.classify_pdfs
```

This reads the first couple of pages of each PDF, asks Gemini (via a JSON
schema — structured output, not free text) to classify board/grade/subject/
chapter and rate its own confidence, then:

- **High confidence** (≥ 0.6 by default): auto-moves the PDF into the right
  `data/raw_pdfs/<Board>/<Grade>/<Subject>/<chapter>.pdf` location.
- **Low confidence**: moves it to `data/unsorted_pdfs/needs_review/` instead
  of guessing — a wrong classification silently corrupts retrieval metadata
  for everyone searching that subject later, so an honest "unsure" is far
  better than a confident wrong answer here.

Every classification (including low-confidence ones) is logged to
`logs/classification_log.jsonl` with the model's stated reasoning, so you
can audit what it decided and why.

After classifying, review anything in `needs_review/` manually, then run
the usual:
```bash
python -m src.ingest
```

Adjust `CLASSIFY_CONFIDENCE_THRESHOLD` in `src/config.py` if you want it
stricter or more permissive.

## Bulk-downloading NCERT PDFs

`scripts/bulk_download.py` downloads a list of PDFs and sorts them straight
into the `data/raw_pdfs/<Board>/<Grade>/<Subject>/` structure for you.

NCERT's own site (ncert.nic.in) disallows automated crawling in its
robots.txt, so this script pulls from the **Internet Archive's NCERT
mirror** instead (`archive.org/details/ncert-<bookcode>`), which hosts the
same official PDFs and allows direct downloads.

**Steps:**

1. Find the book code for what you want (e.g. `jesc1` = Class 10 Science,
   `jemh1` = Class 10 Math, `iesc1` = Class 9 Science) by searching
   `archive.org ncert class <N> <subject>`, or browse the full index at
   `archive.org/details/ncert-books-class-1-to-12-2020`.
2. Open `archive.org/details/ncert-<bookcode>`, view the file listing, and
   copy the `.pdf` links you want (format:
   `archive.org/download/ncert-<bookcode>/<bookcode><NN>.pdf`).
3. Add them to a text file, one per line:
   ```
   https://archive.org/download/ncert-jesc1/jesc101.pdf,CBSE,Class10,Science,ch01_chemical_reactions
   ```
   See `scripts/download_list.example.txt` for the full format and a few
   verified example rows to start from.
4. Run it:
   ```bash
   python scripts/bulk_download.py scripts/download_list.example.txt
   ```
5. Then build the index as usual: `python -m src.ingest`

The script skips files it's already downloaded, verifies each response is
actually a PDF before saving (so a broken link doesn't silently save an
error page), and rate-limits itself to be polite to the server.

## How to Run

### 1. Clone the repo

```bash
git clone https://github.com/yourusername/nivaran.git
cd nivaran
```

### 2. Create a virtual environment (recommended)

**Windows (PowerShell):**
```powershell
python -m venv venv
venv\Scripts\activate
```

**Mac/Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

**Windows:**
```powershell
pip install -r requirements.txt
```

**Mac/Linux:**
```bash
pip install -r requirements.txt --break-system-packages
```

This installs `google-genai`, `chromadb`, `pypdf`, `sentence-transformers`, and `streamlit`.
`sentence-transformers` pulls in PyTorch, so this step can take a few minutes.

### 4. Get a free Gemini API key

Go to **https://aistudio.google.com/apikey**, sign in, and generate a key.

Set it as an environment variable **in the same terminal you'll run the app from**
(this doesn't persist across terminal sessions — re-run it each time you open a new one,
or use `setx` on Windows / add it to your shell profile for a permanent version):

**Windows (PowerShell):**
```powershell
$env:GEMINI_API_KEY = "your_key_here"
```

**Mac/Linux:**
```bash
export GEMINI_API_KEY=your_key_here
```

### 5. Add textbook PDFs and build the index

**Option A — scaffold the folders first (optional, handy for many boards/subjects):**
```bash
python scripts/scaffold_folders.py
```
Edit the `STRUCTURE` dict at the top of that script to list the boards/grades/
subjects you plan to cover, then run it once to create all the empty folders
in one go, instead of `mkdir`-ing each one by hand.

**Option B — bulk-download PDFs directly into the right folders:**
```bash
python scripts/bulk_download_pdfs.py
```
Edit the `DOWNLOAD_LIST` at the top of that script with direct PDF URLs
(right-click a "PDF" link on ncert.nic.in → "Copy link address") paired with
where each one should be filed — it downloads and files them automatically,
skipping anything already downloaded. This doesn't auto-discover URLs (NCERT's
internal file codes change across sessions), so you supply the links yourself,
even 20-30 at a time pasted from the site.

**Option C — just drop PDFs in manually** under
`data/raw_pdfs/<Board>/<Grade>/<Subject>/`, however you obtained them.

Then, whichever option you used, build (or rebuild) the vector index:

```bash
python -m src.ingest
```

Re-run this any time you add or change PDFs. You should see output like
`Indexed N chunks from <file>.pdf`. Any PDF not exactly 3 folders deep under
`raw_pdfs/` is skipped with a warning, so misplaced files don't get silently
mistagged.

### 6. Run the app

```bash
streamlit run src/app.py
```

This opens a browser tab (usually `http://localhost:8501`) with:
- **Board / Grade / Subject dropdowns** in the sidebar, populated from whatever
  is actually indexed — pick "All" on any of them to search across everything.
- **Student view** — ask a doubt, get a grounded cited answer, flag questions,
  generate practice.
- **Teacher view** — dashboard of who needs attention.

> **Note on free-tier rate limits:** Gemini's free tier caps `gemini-2.5-flash` at
> ~20 requests/minute. If you see a `429` error, wait about a minute and try again —
> the app retries automatically once before showing this message.

## Project layout

```
nivaran/
├── data/
│   ├── raw_pdfs/                    # <Board>/<Grade>/<Subject>/chapter.pdf
│   └── processed/                   # vector index gets written here
├── src/
│   ├── config.py                    # all tunables in one place
│   ├── ingest.py                    # PDF -> chunks -> embeddings -> vector store
│   │                                #   (walks the board/grade/subject folders)
│   ├── retriever.py                 # vector store wrapper + board/grade/subject filtering
│   ├── llm_client.py                # single place that calls the LLM API
│   ├── doubt_agent.py               # core RAG query + "explain simpler" loop
│   ├── gap_tracker.py               # logs interactions, flagged questions, topic gaps
│   ├── practice_gen.py              # generates grounded practice questions
│   └── app.py                       # Streamlit app: board/grade/subject picker +
│                                     #   student chat + teacher dashboard
├── logs/
│   └── interactions.jsonl           # append-only interaction log (demo "DB")
├── scripts/
│   ├── scaffold_folders.py          # creates the board/grade/subject folder skeleton
│   └── bulk_download_pdfs.py        # downloads + files PDFs from a URL list
├── requirements.txt
└── README.md
```

## Design notes / what to customize first

- **`config.py`** is the only file you should need to touch to change chunk size,
  or swap the LLM model — keep tunables out of the logic files.
- **`llm_client.py`** isolates the API call. Currently wired to Gemini
  (`gemini-2.5-flash`) via the `google-genai` SDK, with automatic retry on
  503 (server overloaded) and 429 (rate limit) errors. If you swap to another
  provider or model later, this is the only file that changes.
- **`retriever.py`** filters by board/grade/subject via Chroma's `where` clause,
  all inside one shared collection — no need to create a new collection per
  subject as you add content.
- **Gap detection in `gap_tracker.py` starts as a simple rule** (repeated questions on
  the same topic, or explicit "still confused" flags). Upgrade to something smarter
  (e.g., LLM-classified topic tagging) only after the simple version demos well.
- **The vector store is local (Chroma)** — no external DB needed, keeps the demo
  self-contained and offline-friendly after the initial index build.
- **`interactions.jsonl`** is a flat file standing in for a real database — fine for
  a hackathon demo, swap for Postgres/SQLite later if the project continues.
