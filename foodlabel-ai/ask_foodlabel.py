
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer


BASE_DIR = Path(__file__).parent
CHROMA_DIR = BASE_DIR / "data" / "chroma_db"
MODEL_NAME = "all-MiniLM-L6-v2"


def main():
    print("FOODLABEL AI - EVIDENCE-BASED Q&A")
    print("=" * 45)

    question = input("\nAsk a question about a food additive:\n> ").strip()

    if not question:
        print("Please enter a question.")
        return

    client = chromadb.PersistentClient(path=str(CHROMA_DIR))

    try:
        collection = client.get_collection("foodlabel_sources")
    except Exception:
        print("ERROR: Index not found. Run build_index.py first.")
        return

    model = SentenceTransformer(MODEL_NAME)
    query_embedding = model.encode(
        [question],
        normalize_embeddings=True,
    ).tolist()

    results = collection.query(
        query_embeddings=query_embedding,
        n_results=min(5, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]

    if not documents:
        print("\nNo relevant passages were retrieved.")
        return

    print("\nANSWER BASED ON RETRIEVED SOURCES")
    print("=" * 45)
    print(
        "The following evidence was retrieved for your question. "
        "Review the passages before drawing a conclusion.\n"
    )

    for index, (document, metadata) in enumerate(
        zip(documents, metadatas),
        start=1,
    ):
        source = metadata.get("source", "Unknown source")
        page = metadata.get("page", "Unknown page")

        print(f"\nEvidence {index}")
        print(f"Source: {source}")
        print(f"Page: {page}")
        print("-" * 45)
        print(document[:1800])

    print("\n" + "=" * 45)
    print("LIMITATIONS")
    print(
        "- Retrieved text is evidence, not a personalized medical opinion."
    )
    print(
        "- OCR or extraction errors may affect the text."
    )
    print(
        "- Regulatory permission depends on jurisdiction, food category, "
        "and conditions of use."
    )
    print(
        "- No safety or legal approval conclusion is made automatically."
    )


if __name__ == "__main__":
    main()
