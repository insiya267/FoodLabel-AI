
"""
FoodLabel AI - FastAPI Backend
Version: 1.7.0

Features:
- Food label OCR scanning
- Ingredient and INS/E-number matching
- ChromaDB retrieval-augmented generation (RAG)
- Local answers using Ollama
- Evidence filtering and source citations
"""

import os
import re
import tempfile
from pathlib import Path
from typing import Any

import chromadb
import requests
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sentence_transformers import SentenceTransformer

from ingredient_matcher import find_ingredients
from ocr import extract_text


# ============================================================
# CONFIGURATION
# ============================================================

APP_VERSION = "1.7.0"

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CHROMA_DIR = DATA_DIR / "chroma_db"

COLLECTION_NAME = "foodlabel_sources"
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://localhost:11434/api/generate",
)

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "llama3.2:latest",
)

OLLAMA_TIMEOUT = 180

SEMANTIC_RESULTS = 50
MAX_EVIDENCE_PASSAGES = 6
MAX_SCAN_SIZE = 10 * 1024 * 1024

# Used when deciding whether an answer has enough evidence.
MIN_EVIDENCE_SCORE = 3


# ============================================================
# INGREDIENT ALIASES
# ============================================================

INGREDIENT_ALIASES = {
    "erythrosine": [
        "erythrosine",
        "erythrosin",
        "erythrosine red",
        "red no 3",
        "red no. 3",
        "fd&c red no 3",
        "e127",
        "ins 127",
        "ins127",
        "127",
    ],
    "tartrazine": [
        "tartrazine",
        "e102",
        "ins 102",
        "ins102",
        "yellow 5",
        "yellow no 5",
        "fd&c yellow no 5",
    ],
    "potassium sorbate": [
        "potassium sorbate",
        "e202",
        "ins 202",
        "ins202",
    ],
    "sodium benzoate": [
        "sodium benzoate",
        "e211",
        "ins 211",
        "ins211",
    ],
    "carrageenan": [
        "carrageenan",
        "carrageenin",
        "e407",
        "ins 407",
        "ins407",
    ],
    "guar gum": [
        "guar gum",
        "e412",
        "ins 412",
        "ins412",
    ],
    "xanthan gum": [
        "xanthan gum",
        "e415",
        "ins 415",
        "ins415",
    ],
    "mono- and diglycerides of fatty acids": [
        "mono and diglycerides",
        "mono- and diglycerides",
        "monoglycerides",
        "diglycerides",
        "e471",
        "ins 471",
        "ins471",
    ],
    "disodium hydrogen phosphate": [
        "disodium hydrogen phosphate",
        "disodium phosphate",
        "e339",
        "e339ii",
        "ins 339",
        "ins339",
        "ins 339(ii)",
        "ins339(ii)",
        "339(ii)",
    ],
    "citric acid": [
        "citric acid",
        "e330",
        "ins 330",
        "ins330",
    ],
    "silicon dioxide": [
        "silicon dioxide",
        "silica",
        "e551",
        "ins 551",
        "ins551",
    ],
    "gum arabic": [
        "gum arabic",
        "acacia gum",
        "e414",
        "ins 414",
        "ins414",
    ],
    "titanium dioxide": [
        "titanium dioxide",
        "e171",
        "ins 171",
        "ins171",
    ],
    "brilliant blue": [
        "brilliant blue",
        "brilliant blue fcf",
        "blue 1",
        "blue no 1",
        "e133",
        "ins 133",
        "ins133",
    ],
    "carmoisine": [
        "carmoisine",
        "azorubine",
        "e122",
        "ins 122",
        "ins122",
    ],
    "indigotine": [
        "indigotine",
        "indigo carmine",
        "blue 2",
        "e132",
        "ins 132",
        "ins132",
    ],
    "sunset yellow": [
        "sunset yellow",
        "sunset yellow fcf",
        "yellow 6",
        "yellow no 6",
        "e110",
        "ins 110",
        "ins110",
    ],
    "carnauba wax": [
        "carnauba wax",
        "e903",
        "ins 903",
        "ins903",
    ],
}


# ============================================================
# TOPIC KEYWORDS
# ============================================================

TOPIC_TERMS = {
    "health_effects": [
        "health effect",
        "health effects",
        "side effect",
        "side effects",
        "adverse effect",
        "adverse effects",
        "toxicity",
        "toxicological",
        "toxicology",
        "harmful",
        "risk",
        "risks",
        "allergy",
        "allergic",
        "cancer",
        "carcinogenic",
        "hyperactivity",
    ],
    "safety": [
        "safe",
        "safety",
        "safety assessment",
        "acceptable",
        "risk assessment",
        "toxicology",
        "toxicological",
        "long term",
        "lifetime",
    ],
    "adi": [
        "adi",
        "acceptable daily intake",
        "daily intake",
        "mg/kg bw/day",
        "mg per kg body weight",
        "body weight basis",
    ],
    "regulatory_status": [
        "regulation",
        "regulatory status",
        "approved",
        "approval",
        "permitted",
        "prohibited",
        "banned",
        "ban",
        "legal limit",
        "maximum level",
        "fssai",
        "fda",
        "efsa",
        "india",
        "united states",
        "european union",
    ],
    "uses": [
        "use",
        "uses",
        "used as",
        "function",
        "food additive",
        "preservative",
        "colour",
        "color",
        "stabilizer",
        "emulsifier",
        "thickener",
    ],
}


# ============================================================
# FASTAPI APPLICATION
# ============================================================

app = FastAPI(
    title="FoodLabel AI API",
    description=(
        "Scan food labels, identify ingredients, "
        "and ask evidence-based food safety questions."
    ),
    version=APP_VERSION,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:5501",
        "http://localhost:5501",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# DATABASE AND EMBEDDING MODEL
# ============================================================

chroma_client = None
collection = None
embedding_model = None
startup_error = None


def initialize_database() -> None:
    """Initialize the ChromaDB collection and embedding model."""
    global chroma_client
    global collection
    global embedding_model
    global startup_error

    try:
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)

        chroma_client = chromadb.PersistentClient(
            path=str(CHROMA_DIR)
        )

        collection = chroma_client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

        embedding_model = SentenceTransformer(
            EMBEDDING_MODEL_NAME
        )

        startup_error = None

        print("FoodLabel AI database initialized.")
        print(f"ChromaDB path: {CHROMA_DIR}")
        print(f"Collection: {COLLECTION_NAME}")
        print(f"Passages indexed: {collection.count()}")

    except Exception as exc:
        startup_error = str(exc)
        print(f"Database initialization failed: {exc}")


@app.on_event("startup")
def startup_event() -> None:
    initialize_database()


# ============================================================
# REQUEST MODELS
# ============================================================

class AskRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=3,
        max_length=2000,
        description="Question about a food ingredient or food safety.",
    )


# ============================================================
# TEXT NORMALIZATION AND TOPIC DETECTION
# ============================================================

def normalize_text(text: str) -> str:
    """Normalize text for matching and retrieval."""
    text = text.lower()
    text = text.replace("–", "-").replace("—", "-")
    text = re.sub(r"[^a-z0-9()./\-\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def detect_topic(question: str) -> str | None:
    """Identify the main topic of the user's question."""
    normalized = normalize_text(question)

    # Check ADI first so its definition is not mistaken for
    # a general safety or regulatory question.
    if (
        "acceptable daily intake" in normalized
        or re.search(r"\badi\b", normalized)
        or "mg/kg bw/day" in normalized
        or "daily intake" in normalized
    ):
        return "adi"

    if any(
        term in normalized
        for term in [
            "health effect",
            "side effect",
            "adverse effect",
            "harmful",
            "toxicity",
            "toxicology",
            "toxicological",
            "cancer",
            "carcinogenic",
            "allergy",
            "allergic",
            "hyperactivity",
        ]
    ):
        return "health_effects"

    if any(
        term in normalized
        for term in [
            "regulation",
            "regulatory status",
            "approved",
            "approval",
            "permitted",
            "prohibited",
            "banned",
            "ban",
            "legal limit",
            "maximum level",
            "fssai",
            "fda",
            "efsa",
            "india",
            "united states",
            "european union",
        ]
    ):
        return "regulatory_status"

    if any(
        term in normalized
        for term in [
            "what is it used for",
            "what is the use",
            "what are its uses",
            "function",
            "used as",
            "purpose",
        ]
    ):
        return "uses"

    if any(
        term in normalized
        for term in [
            "safe",
            "safety",
            "is it harmful",
            "is it safe",
            "risk",
            "risks",
        ]
    ):
        return "safety"

    return None


# ============================================================
# INGREDIENT DETECTION
# ============================================================

def phrase_present(text: str, phrase: str) -> bool:
    """Match an alias as a phrase instead of a partial word."""
    normalized_text = normalize_text(text)
    normalized_phrase = normalize_text(phrase)

    if not normalized_phrase:
        return False

    pattern = (
        r"(?<![a-z0-9])"
        + re.escape(normalized_phrase).replace(r"\ ", r"\s+")
        + r"(?![a-z0-9])"
    )

    return re.search(pattern, normalized_text) is not None


def find_target_ingredients(question: str) -> list[str]:
    """Find ingredient names and aliases mentioned in a question."""
    targets = []

    for ingredient, aliases in INGREDIENT_ALIASES.items():
        if any(
            phrase_present(question, alias)
            for alias in aliases
        ):
            targets.append(ingredient)

    # Preserve order while removing duplicates.
    return list(dict.fromkeys(targets))


def passage_mentions_ingredient(
    passage_text: str,
    ingredient: str,
) -> bool:
    """Check whether a passage mentions the requested ingredient."""
    aliases = INGREDIENT_ALIASES.get(
        ingredient,
        [ingredient],
    )

    return any(
        phrase_present(passage_text, alias)
        for alias in aliases
    )


def passage_matches_topic(
    passage_text: str,
    topic: str,
) -> bool:
    """Check whether a passage contains terms related to a topic."""
    normalized = normalize_text(passage_text)

    terms = TOPIC_TERMS.get(topic, [])

    for term in terms:
        if phrase_present(normalized, term):
            return True

    return False


# ============================================================
# GENERAL ADI DEFINITION DETECTION
# ============================================================

def is_general_adi_definition_question(
    question: str,
) -> bool:
    """
    Identify questions asking what ADI means generally.

    This should not classify ingredient-specific questions
    about a particular ADI value as general definitions.
    """
    normalized = normalize_text(question)

    asks_about_adi = (
        "acceptable daily intake" in normalized
        or re.search(r"\badi\b", normalized) is not None
    )

    if not asks_about_adi:
        return False

    # An ingredient-specific question needs ingredient-specific
    # evidence rather than a general definition.
    if find_target_ingredients(question):
        return False

    definition_intent = [
        "what is",
        "what does",
        "what do",
        "explain",
        "meaning",
        "means",
        "define",
        "definition",
        "in simple words",
        "simple terms",
    ]

    return any(
        phrase in normalized
        for phrase in definition_intent
    )


# ============================================================
# CHROMADB RESULT CONVERSION
# ============================================================

def result_to_passages(
    result: dict[str, Any],
) -> list[dict[str, Any]]:
    """Convert ChromaDB query/get results to passage dictionaries."""
    passages = []

    documents = result.get("documents") or []
    metadatas = result.get("metadatas") or []
    ids = result.get("ids") or []
    distances = result.get("distances") or []

    # ChromaDB query results are nested by query.
    if documents and isinstance(documents[0], list):
        documents = documents[0]

    if metadatas and isinstance(metadatas[0], list):
        metadatas = metadatas[0]

    if ids and isinstance(ids[0], list):
        ids = ids[0]

    if distances and isinstance(distances[0], list):
        distances = distances[0]

    for index, document in enumerate(documents):
        if not document or not document.strip():
            continue

        metadata = (
            metadatas[index]
            if index < len(metadatas)
            and isinstance(metadatas[index], dict)
            else {}
        )

        passage = {
            "id": (
                ids[index]
                if index < len(ids)
                else f"passage-{index}"
            ),
            "text": document,
            "metadata": metadata,
        }

        if index < len(distances):
            passage["distance"] = distances[index]

        passages.append(passage)

    return passages


def load_all_passages(
    batch_size: int = 500,
) -> list[dict[str, Any]]:
    """Load all indexed passages in batches."""
    if collection is None:
        return []

    passages = []
    offset = 0
    total = collection.count()

    while offset < total:
        result = collection.get(
            limit=batch_size,
            offset=offset,
            include=["documents", "metadatas"],
        )

        batch = result_to_passages(result)

        if not batch:
            break

        passages.extend(batch)
        offset += batch_size

    return passages


# ============================================================
# RETRIEVAL
# ============================================================

def retrieve_candidates(
    question: str,
) -> list[dict[str, Any]]:
    """
    Retrieve semantic candidates and supplement them with
    exact ingredient matches.
    """
    if collection is None or embedding_model is None:
        return []

    candidates = []
    seen_ids = set()

    try:
        question_embedding = embedding_model.encode(
            question,
            normalize_embeddings=True,
        ).tolist()

        semantic_result = collection.query(
            query_embeddings=[question_embedding],
            n_results=min(
                SEMANTIC_RESULTS,
                max(collection.count(), 1),
            ),
            include=[
                "documents",
                "metadatas",
                "distances",
            ],
        )

        for passage in result_to_passages(semantic_result):
            passage_id = passage.get("id")

            if passage_id not in seen_ids:
                seen_ids.add(passage_id)
                candidates.append(passage)

    except Exception as exc:
        print(f"Semantic retrieval failed: {exc}")

    # Add all indexed passages that explicitly mention a requested
    # ingredient, even if they were not in the semantic top results.
    targets = find_target_ingredients(question)

    if targets:
        for passage in load_all_passages():
            passage_id = passage.get("id")

            if passage_id in seen_ids:
                continue

            if any(
                passage_mentions_ingredient(
                    passage.get("text", ""),
                    target,
                )
                for target in targets
            ):
                seen_ids.add(passage_id)
                candidates.append(passage)

    return candidates


# ============================================================
# EVIDENCE RANKING AND FILTERING
# ============================================================

def rank_passages(
    question: str,
    candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Rank evidence and filter weak matches.

    General ADI definition questions require passages that
    actually explain ADI, not just passages that mention it.
    """
    targets = find_target_ingredients(question)
    topic = detect_topic(question)
    normalized_question = normalize_text(question)

    general_adi = is_general_adi_definition_question(question)

    definition_phrases = [
        "acceptable daily intake",
        "taken daily",
        "daily in the diet",
        "body weight basis",
        "without risk",
        "over a lifetime",
        "lifetime without risk",
    ]

    ranked = []
    seen_text = set()

    question_words = {
        word
        for word in normalized_question.split()
        if len(word) > 3
    }

    for original_passage in candidates:
        passage = dict(original_passage)
        passage_text = passage.get("text", "").strip()

        if not passage_text:
            continue

        normalized = normalize_text(passage_text)

        # If the user named an ingredient, require the passage
        # to mention that ingredient or one of its aliases.
        if targets and not any(
            passage_mentions_ingredient(passage_text, target)
            for target in targets
        ):
            continue

        # For general ADI questions, require a definition-like
        # passage. A numerical ADI value alone is not enough.
        if general_adi:
            has_definition = (
                "acceptable daily intake" in normalized
                and any(
                    phrase in normalized
                    for phrase in [
                        "taken daily",
                        "daily in the diet",
                        "body weight basis",
                        "without risk",
                        "over a lifetime",
                        "lifetime without risk",
                    ]
                )
            )

            if not has_definition:
                continue

        # Apply the topic filter to other questions. For general
        # ADI definitions, the stronger definition filter above
        # is used instead.
        if not general_adi and topic:
            if not passage_matches_topic(passage_text, topic):
                continue

        fingerprint = normalized[:350]

        if fingerprint in seen_text:
            continue

        seen_text.add(fingerprint)

        score = 0

        if targets:
            score += 10

        if topic:
            score += 3

        overlap = sum(
            1
            for word in question_words
            if word in normalized
        )
        score += overlap

        if general_adi:
            score += sum(
                10
                for phrase in definition_phrases
                if phrase in normalized
            )

        distance = passage.get("distance")

        if isinstance(distance, (int, float)):
            score += max(0, 2 - float(distance))

        passage["score"] = score
        ranked.append(passage)

    ranked.sort(
        key=lambda item: item.get("score", 0),
        reverse=True,
    )

    if general_adi:
        # One or two good definition passages are usually enough.
        return ranked[:2]

    relevant = [
        passage
        for passage in ranked
        if passage.get("score", 0) >= MIN_EVIDENCE_SCORE
    ]

    return relevant[:MAX_EVIDENCE_PASSAGES]


# ============================================================
# SOURCE FORMATTING
# ============================================================

def source_details(
    passage: dict[str, Any],
) -> dict[str, Any]:
    """Extract source metadata safely from a passage."""
    metadata = passage.get("metadata") or {}

    source_name = (
        metadata.get("source")
        or metadata.get("file")
        or metadata.get("filename")
        or metadata.get("url")
        or "Unknown source"
    )

    details = {
        "source": str(source_name),
    }

    page = metadata.get("page")

    if page is not None:
        details["page"] = page

    url = metadata.get("url")

    if url:
        details["url"] = url

    return details


def make_evidence(
    passages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Create evidence objects for the API response."""
    evidence = []

    for index, passage in enumerate(passages, start=1):
        source = source_details(passage)

        item = {
            "id": index,
            "text": passage.get("text", ""),
            "source": source["source"],
        }

        if "page" in source:
            item["page"] = source["page"]

        if "url" in source:
            item["url"] = source["url"]

        evidence.append(item)

    return evidence


def make_source_list(
    passages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return unique sources for the response."""
    sources = []
    seen = set()

    for passage in passages:
        details = source_details(passage)

        key = (
            details.get("source"),
            details.get("page"),
            details.get("url"),
        )

        if key in seen:
            continue

        seen.add(key)
        sources.append(details)

    return sources


# ============================================================
# OLLAMA ANSWER GENERATION
# ============================================================

def generate_local_answer(
    question: str,
    passages: list[dict[str, Any]],
) -> str:
    """
    Generate an answer using the local Ollama model.

    The model is instructed to rely on the supplied evidence
    and cite passages as [Source 1], [Source 2], etc.
    """
    if not passages:
        return (
            "I could not find sufficiently relevant information "
            "in the indexed sources to answer this question reliably. "
            "Try rephrasing the question or adding relevant official "
            "food safety documents to the knowledge base."
        )

    context_parts = []

    for index, passage in enumerate(passages, start=1):
        details = source_details(passage)

        citation = details.get("source", "Unknown source")

        if details.get("page") is not None:
            citation += f", page {details['page']}"

        context_parts.append(
            f"[Source {index}: {citation}]\n"
            f"{passage.get('text', '')}"
        )

    context = "\n\n".join(context_parts)

    prompt = f"""
You are FoodLabel AI, an assistant that explains food ingredients
and food safety using reliable indexed source documents.

Answer the user's question using ONLY the evidence provided below.

Rules:
1. Use simple, clear language.
2. Do not invent facts, limits, dates, studies, or regulatory status.
3. Cite factual claims using [Source 1], [Source 2], etc.
4. Only cite a source when it supports the claim being made.
5. If the evidence does not answer part of the question, say so.
6. Do not treat a general definition as proof of an ingredient's
   specific safety or regulatory status.
7. If sources disagree or apply to different jurisdictions, explain
   that distinction only when the evidence supports it.
8. Do not give a numerical acceptable daily intake unless that
   specific value is supported by the supplied evidence.
9. Do not claim that an additive is universally banned or approved
   based on evidence for only one country or product category.

EVIDENCE:
{context}

USER QUESTION:
{question}

Write a concise, helpful answer with citations.
""".strip()

    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.1,
        },
    }

    try:
        response = requests.post(
            OLLAMA_URL,
            json=payload,
            timeout=OLLAMA_TIMEOUT,
        )

        response.raise_for_status()

        data = response.json()
        answer = data.get("response", "").strip()

        if not answer:
            return (
                "The local language model returned an empty answer. "
                "Please try again."
            )

        return answer

    except requests.exceptions.Timeout:
        return (
            "The local language model took too long to respond. "
            "Please try again."
        )

    except requests.exceptions.ConnectionError:
        return (
            "I could not connect to Ollama. Make sure Ollama is running "
            "and the configured model is installed."
        )

    except requests.exceptions.RequestException as exc:
        print(f"Ollama request failed: {exc}")
        return (
            "An error occurred while generating the answer. "
            "Please check the backend terminal and try again."
        )

    except (ValueError, TypeError) as exc:
        print(f"Invalid Ollama response: {exc}")
        return "The local language model returned an invalid response."


# ============================================================
# API ROUTES
# ============================================================

@app.get("/")
def home() -> dict[str, Any]:
    """Basic API information."""
    return {
        "name": "FoodLabel AI",
        "version": APP_VERSION,
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
def health() -> dict[str, Any]:
    """Report backend, database, and model initialization status."""
    database_count = 0

    if collection is not None:
        try:
            database_count = collection.count()
        except Exception:
            database_count = 0

    return {
        "status": (
            "ok"
            if collection is not None
            and embedding_model is not None
            else "degraded"
        ),
        "version": APP_VERSION,
        "database_initialized": collection is not None,
        "embedding_model_initialized": embedding_model is not None,
        "collection": COLLECTION_NAME,
        "indexed_passages": database_count,
        "ollama_url": OLLAMA_URL,
        "ollama_model": OLLAMA_MODEL,
        "startup_error": startup_error,
    }


@app.post("/scan")
async def scan_food_label(
    file: UploadFile = File(...),
) -> dict[str, Any]:
    """
    Scan a food label image using OCR and identify recognized
    ingredients with the ingredient matcher.
    """
    allowed_extensions = {
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
        ".bmp",
        ".tif",
        ".tiff",
    }

    suffix = Path(file.filename or "").suffix.lower()

    if suffix not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=(
                "Unsupported file type. Upload a PNG, JPG, JPEG, "
                "WEBP, BMP, TIF, or TIFF image."
            ),
        )

    contents = await file.read()

    if not contents:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty.",
        )

    if len(contents) > MAX_SCAN_SIZE:
        raise HTTPException(
            status_code=413,
            detail="The image exceeds the 10 MB upload limit.",
        )

    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=suffix,
        ) as temp_file:
            temp_file.write(contents)
            temp_path = temp_file.name

        extracted_text = extract_text(temp_path)

        if isinstance(extracted_text, dict):
            # Support OCR implementations that return structured data.
            extracted_text = (
                extracted_text.get("text")
                or extracted_text.get("extracted_text")
                or ""
            )

        extracted_text = str(extracted_text or "").strip()

        if not extracted_text:
            return {
                "success": True,
                "filename": file.filename,
                "extracted_text": "",
                "ingredients": [],
                "message": (
                    "No text could be extracted. Try a clearer image "
                    "with better lighting and less blur."
                ),
            }

        matched_ingredients = find_ingredients(extracted_text)

        return {
            "success": True,
            "filename": file.filename,
            "extracted_text": extracted_text,
            "ingredients": matched_ingredients,
            "ingredient_count": len(matched_ingredients),
            "message": (
                "Label scanned successfully."
                if matched_ingredients
                else (
                    "Text was extracted, but no ingredients from the "
                    "current ingredient database were recognized."
                )
            ),
        }

    except HTTPException:
        raise

    except Exception as exc:
        print(f"Food label scan failed: {exc}")

        raise HTTPException(
            status_code=500,
            detail=(
                "The food label could not be processed. "
                "Check the backend terminal for details."
            ),
        ) from exc

    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass

        await file.close()


@app.post("/ask")
def ask_question(
    request: AskRequest,
) -> dict[str, Any]:
    """
    Answer a food safety question using retrieved source evidence
    and the locally running Ollama model.
    """
    question = request.question.strip()

    if len(question) < 3:
        raise HTTPException(
            status_code=400,
            detail="Please enter a longer question.",
        )

    if collection is None or embedding_model is None:
        raise HTTPException(
            status_code=503,
            detail=(
                "The knowledge base is not initialized. "
                "Check the backend terminal for startup errors."
            ),
        )

    try:
        candidates = retrieve_candidates(question)

        evidence_passages = rank_passages(
            question,
            candidates,
        )

        if not evidence_passages:
            return {
                "success": True,
                "status": "insufficient_evidence",
                "question": question,
                "answer": (
                    "I could not find sufficiently relevant evidence "
                    "in the current knowledge base to answer this "
                    "question reliably. Try rephrasing the question "
                    "or adding a relevant official or scientific source."
                ),
                "evidence": [],
                "sources": [],
                "evidence_count": 0,
                "candidate_count": len(candidates),
            }

        answer = generate_local_answer(
            question,
            evidence_passages,
        )

        return {
            "success": True,
            "status": "answered",
            "question": question,
            "answer": answer,
            "evidence": make_evidence(evidence_passages),
            "sources": make_source_list(evidence_passages),
            "evidence_count": len(evidence_passages),
            "candidate_count": len(candidates),
        }

    except HTTPException:
        raise

    except Exception as exc:
        print(f"Question answering failed: {exc}")

        raise HTTPException(
            status_code=500,
            detail=(
                "An error occurred while answering the question. "
                "Check the backend terminal for details."
            ),
        ) from exc
