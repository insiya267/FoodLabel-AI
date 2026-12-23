# FoodLabel AI

An AI-powered food label analysis app combining OCR scanning, ingredient and INS/E-number matching, ChromaDB retrieval-augmented generation (RAG), and local LLM responses through Ollama.

**Backend Version:** `1.7.0`

## Features

- **Food Label OCR Scanning:** Extracts text from food label images for downstream analysis.
- **Ingredient & INS/E-Number Matching:** Maps ingredients and food additive codes using a dedicated matcher and source register.
- **ChromaDB RAG Pipeline:** Retrieves relevant reference context from a local ChromaDB vector index.
- **Local LLM Answers via Ollama:** Generates grounded explanations locally without sending queries to external LLM APIs.
- **Evidence Filtering & Source Tracking:** Filters retrieved evidence and keeps responses tied back to registered sources (`source_register.csv`).
- **Web Interface:** Lightweight static frontend (`HTML`, `CSS`, `JavaScript`) inside the `website/` directory.

## Project Structure

```text
FoodLabel-AI/
├── foodlabel-ai/
│   ├── api.py                 # FastAPI backend server (v1.7.0)
│   ├── ask_foodlabel.py       # Query script for FoodLabel AI
│   ├── build_index.py         # Builds the ChromaDB vector index
│   ├── ingredient_matcher.py  # Ingredient and INS/E-number matching module
│   ├── source_register.csv    # Reference source register
│   ├── test_data.py           # Test data script
│   └── data/                  # Local ChromaDB index and metadata files
└── website/
    ├── index.html
    ├── style.css
    ├── script.js
    └── README.md
```

## Tech Stack

- **Backend:** Python (3.13), FastAPI, Pydantic, Requests
- **AI & Retrieval:** ChromaDB, Sentence Transformers, Ollama (local LLM)
- **Frontend:** HTML, CSS, JavaScript

## Getting Started

### Prerequisites

- Python 3.13 (or a compatible Python 3.x environment)
- [Ollama](https://ollama.com/) installed and running locally with your chosen model pulled

### 1. Clone the Repository

Open your terminal and clone the repository from GitHub, then move into the project folder:

```bash
cd FoodLabel-AI
```

### 2. Set Up the Backend

Move into the backend directory, create a virtual environment, and install the required packages:

```bash
cd foodlabel-ai
python -m venv .venv
```

Activate the virtual environment on Windows (PowerShell):

```powershell
.venv\Scripts\Activate.ps1
```

Or on macOS/Linux:

```bash
source .venv/bin/activate
```

Install dependencies (use `pip install -r requirements.txt` if you have one, otherwise install the core packages):

```bash
pip install fastapi uvicorn chromadb sentence-transformers pydantic requests
```

Make sure Ollama is running locally before starting the server. To rebuild the ChromaDB index from scratch when updating source data, run:

```bash
python build_index.py
```

Start the FastAPI backend:

```bash
uvicorn api:app --reload
```

Once running, FastAPI exposes interactive API documentation at `http://127.0.0.1:8000/docs`.

### 3. Run the Frontend

Open `website/index.html` in a browser (or serve the `website/` folder with a local server such as VS Code Live Server) while the FastAPI backend is running.

## Notes

- Keep local secrets (`.env`), virtual environments (`.venv/`), editor settings (`.vscode/`), and Python cache files (`__pycache__/`) out of version control.
- For quick local testing of queries without the web UI, check `ask_foodlabel.py` and `test_data.py`.
