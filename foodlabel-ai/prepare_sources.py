
from pathlib import Path

import pytesseract
from pdf2image import convert_from_path
from pypdf import PdfReader


SOURCE_DIR = Path(__file__).parent / "data" / "sources"
OUTPUT_DIR = Path(__file__).parent / "data" / "processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Poppler folder on this computer
POPPLER_PATH = (
    r"C:\Users\insiya badani\Downloads\Release-26.09.0-0"
    r"\poppler-26.09.0\Library\bin"
)

# Tesseract OCR executable
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


def extract_pdf_text(pdf_path):
    """Extract embedded text, using OCR if the PDF is image-based."""
    reader = PdfReader(str(pdf_path))
    page_texts = []
    total_characters = 0

    # First try normal PDF text extraction.
    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        page_texts.append(text)
        total_characters += len(text.strip())

    # If little text is available, OCR the PDF pages.
    if total_characters < 200:
        print("Little or no embedded text found. Starting OCR...")
        page_texts = []

        for page_number in range(1, len(reader.pages) + 1):
            print(f"  OCR page {page_number}/{len(reader.pages)}")

            images = convert_from_path(
                str(pdf_path),
                dpi=200,
                first_page=page_number,
                last_page=page_number,
                poppler_path=POPPLER_PATH,
            )

            if images:
                text = pytesseract.image_to_string(
                    images[0],
                    lang="eng",
                )
                page_texts.append(
                    f"[Page {page_number}]\n{text.strip()}"
                )

    else:
        # Preserve page numbers for ordinary text extraction too.
        page_texts = [
            f"[Page {i}]\n{text.strip()}"
            for i, text in enumerate(page_texts, start=1)
        ]

    return "\n\n".join(page_texts)


def main():
    pdf_files = sorted(SOURCE_DIR.rglob("*.pdf"))

    if not pdf_files:
        print("No PDF files found in the sources folder.")
        return

    print("FOODLABEL AI - SOURCE PREPARATION")
    print("=" * 40)

    for pdf_path in pdf_files:
        print(f"\nReading: {pdf_path.name}")

        try:
            text = extract_pdf_text(pdf_path)

            output_path = OUTPUT_DIR / f"{pdf_path.stem}.txt"
            output_path.write_text(text, encoding="utf-8")

            print(f"Characters extracted: {len(text)}")
            print(f"Saved to: {output_path}")

            if len(text.strip()) < 200:
                print("WARNING: Very little text was extracted.")
            else:
                print("PASS: Text extraction appears successful.")

        except Exception as error:
            print(f"ERROR processing {pdf_path.name}: {error}")

    print("\n" + "=" * 40)
    print("Source preparation finished.")


if __name__ == "__main__":
    main()
