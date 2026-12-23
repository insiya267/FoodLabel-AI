
import re
from pathlib import Path

import pytesseract
from PIL import (
    Image,
    ImageOps,
    ImageEnhance,
    ImageFilter,
    ImageChops,
)

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


def prepare_image(image):
    """Prepare an image or crop for reading small printed text."""
    image = ImageOps.exif_transpose(image).convert("RGB")

    background = Image.new("RGB", image.size, "white")
    difference = ImageChops.difference(image, background)
    difference = ImageEnhance.Contrast(difference).enhance(2)
    bbox = difference.getbbox()

    if bbox:
        left, top, right, bottom = bbox
        margin = max(5, int(max(image.size) * 0.01))

        bbox = (
            max(0, left - margin),
            max(0, top - margin),
            min(image.width, right + margin),
            min(image.height, bottom + margin),
        )
        image = image.crop(bbox)

    image = image.resize(
        (image.width * 3, image.height * 3),
        Image.Resampling.LANCZOS,
    )
    image = ImageOps.grayscale(image)
    image = ImageEnhance.Contrast(image).enhance(2)
    image = image.filter(ImageFilter.SHARPEN)

    return image


def run_ocr(image):
    """Try two Tesseract page-segmentation modes."""
    prepared = prepare_image(image)
    results = []

    for psm in (6, 11):
        text = pytesseract.image_to_string(
            prepared,
            config=f"--oem 3 --psm {psm}",
        ).strip()

        if text:
            results.append(text)

    if not results:
        return ""

    keywords = (
        "ingredients", "emulsifier", "stabilizer",
        "stabiliser", "preservative", "colour", "color",
        "flavour", "flavor", "acidity regulator",
        "glazing agent",
    )

    def score(text):
        lowered = text.lower()
        keyword_score = sum(
            10 for word in keywords if word in lowered
        )
        code_score = len(
            re.findall(r"\b(?:ins\s*)?\d{3,4}\b", lowered)
        )
        return keyword_score + code_score + len(text) / 1000

    return max(results, key=score)


def extract_text(image_path):
    """
    Read the whole label and separately inspect its lower section.
    The original image is never modified.
    """
    image_path = Path(image_path)

    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    with Image.open(image_path) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")

    # First pass: the complete image.
    full_text = run_ocr(image)

    # Second pass: the lower 38% often contains ingredients on packages.
    # This is a heuristic; label layouts differ.
    crop_top = int(image.height * 0.62)
    crop_bottom = int(image.height * 0.90)
    lower_section = image.crop(
        (0, crop_top, image.width, crop_bottom)
    )
    lower_text = run_ocr(lower_section)

    # Return both results so the ingredient matcher can search them.
    sections = []

    if full_text:
        sections.append(full_text)

    if lower_text and lower_text.casefold() not in (
        full_text.casefold() if full_text else ""
    ):
        sections.append(
            "[Additional OCR from lower label section]\n" + lower_text
        )

    return "\n\n".join(sections)


if __name__ == "__main__":
    print("FOODLABEL AI - FOOD LABEL OCR")
    print("--------------------------------")

    image_path = input(
        "\nEnter the full path of a food-label image:\n> "
    ).strip().strip('"')

    try:
        extracted_text = extract_text(image_path)

        if extracted_text:
            print("\nExtracted text:\n")
            print(extracted_text)
        else:
            print("\nNo text detected. Try a clearer, closer image.")

    except (
        FileNotFoundError,
        OSError,
        pytesseract.TesseractNotFoundError,
    ) as error:
        print(f"\nError: {error}")
