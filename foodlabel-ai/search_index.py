
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

BASE_DIR = Path(__file__).parent
CHROMA_DIR = BASE_DIR / "data" / "chroma_db"
MODEL_NAME = "all-MiniLM-L6-v2"
COLLECTION_NAME = "foodlabel_sources"


def main():
    print("FOODLABEL AI - SOURCE SEARCH")
    print("=" * 45)

    question = input("\nEnter your question:\n> ").strip()

    if not question:
        print("Please enter a question.")
        return

    client = chromadb.PersistentClient(path=str(CHROMA_DIR))

    try:
        collection = client.get_collection(COLLECTION_NAME)
    except Exception:
        print("ERROR: Index not found. Run build_index.py first.")
        return

    model = SentenceTransformer(MODEL_NAME)

    query_embedding = model.encode(
        [question],
        normalize_embeddings=True
    ).tolist()

    results = collection.query(
        query_embeddings=query_embedding,
        n_results=min(10, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    if not documents:
        print("\nNo relevant passages found.")
        return

    # Basic heuristic to demote bibliography-only passages.
    ranked_results = []

    for document, metadata, distance in zip(
        documents, metadatas, distances
    ):
        text = document.lower()

        reference_signals = [
            "references",
            "et al.",
            "doi:",
            "available from:",
            "journal of",
        ]

        reference_penalty = sum(
            1 for signal in reference_signals if signal in text
        )

        adjusted_score = distance + (reference_penalty * 0.08)

        ranked_results.append(
            (adjusted_score, distance, document, metadata)
        )

    ranked_results.sort(key=lambda item: item[0])

    print("\nMOST RELEVANT RETRIEVED PASSAGES")
    print("=" * 45)

    for number, (_, distance, document, metadata) in enumerate(
        ranked_results[:5], start=1
    ):
        source = metadata.get("source", "Unknown source")
        page = metadata.get("page", "Unknown page")

        print(f"\nEvidence {number}")
        print(f"Source: {source}")
        print(f"Page: {page}")
        print(f"Original distance: {distance:.4f}")
        print("-" * 45)
        print(document[:1500])

    print("\n" + "=" * 45)
    print("Note: Ranking is heuristic, not a scientific relevance score.")
    print("Always verify the retrieved passage in the original source.")


if __name__ == "__main__":
    main()
