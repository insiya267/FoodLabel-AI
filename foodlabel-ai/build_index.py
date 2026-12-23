
from pathlib import Path
import re

import chromadb
from sentence_transformers import SentenceTransformer


BASE_DIR = Path(__file__).parent
PROCESSED_DIR = BASE_DIR / "data" / "processed"
CHROMA_DIR = BASE_DIR / "data" / "chroma_db"

MODEL_NAME = "all-MiniLM-L6-v2"
CHUNK_SIZE = 1200
CHUNK_OVERLAP = 200


def split_into_pages(text):
    """Split text using page markers, when available."""
    parts = re.split(r"\[Page\s+(\d+)\]", text)

    if len(parts) > 1:
        pages = []

        # Text before the first page marker, if any.
        if parts[0].strip():
            pages.append((0, parts[0].strip()))

        for i in range(1, len(parts), 2):
            page_number = int(parts[i])
            page_text = parts[i + 1].strip()
            if page_text:
                pages.append((page_number, page_text))

        return pages

    # Fallback for older text files without page markers.
    return [(0, text.strip())] if text.strip() else []


def split_into_chunks(text):
    """Create overlapping chunks without discarding text."""
    chunks = []
    start = 0

    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end == len(text):
            break

        start = end - CHUNK_OVERLAP

    return chunks


def main():
    if not PROCESSED_DIR.exists():
        print("ERROR: Processed folder not found.")
        return

    text_files = sorted(PROCESSED_DIR.glob("*.txt"))

    if not text_files:
        print("ERROR: No .txt files found in data/processed.")
        return

    print("FOODLABEL AI - RAG INDEX BUILDER")
    print("=" * 45)

    records = []

    for file_path in text_files:
        text = file_path.read_text(encoding="utf-8", errors="replace")
        pages = split_into_pages(text)
        file_chunk_count = 0

        for page_number, page_text in pages:
            chunks = split_into_chunks(page_text)

            for chunk_number, chunk in enumerate(chunks):
                records.append({
                    "id": (
                        f"{file_path.stem}_p{page_number}"
                        f"_c{chunk_number}"
                    ),
                    "text": chunk,
                    "source": file_path.name,
                    "page": page_number,
                })
                file_chunk_count += 1

        print(f"{file_path.name}: {file_chunk_count} chunks")

    if not records:
        print("ERROR: No text chunks were created.")
        return

    print(f"\nTotal chunks: {len(records)}")
    print(f"Loading embedding model: {MODEL_NAME}")
    print("The first run may download the model.")

    model = SentenceTransformer(MODEL_NAME)

    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    collection = client.get_or_create_collection(
        name="foodlabel_sources",
        metadata={"description": "FoodLabel AI source evidence"},
    )

    # Batch processing helps avoid excessive memory usage.
    batch_size = 64

    for start in range(0, len(records), batch_size):
        batch = records[start:start + batch_size]
        documents = [item["text"] for item in batch]

        embeddings = model.encode(
            documents,
            normalize_embeddings=True,
            show_progress_bar=False,
        ).tolist()

        collection.upsert(
            ids=[item["id"] for item in batch],
            documents=documents,
            embeddings=embeddings,
            metadatas=[
                {
                    "source": item["source"],
                    "page": item["page"],
                }
                for item in batch
            ],
        )

        print(
            f"Indexed {min(start + batch_size, len(records))}"
            f"/{len(records)} chunks"
        )

    print("\n" + "=" * 45)
    print("SUCCESS: RAG index created.")
    print(f"Total indexed chunks: {collection.count()}")
    print(f"Index location: {CHROMA_DIR}")


if __name__ == "__main__":
    main()
