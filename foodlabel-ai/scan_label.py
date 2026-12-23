
from pathlib import Path

from ocr import extract_text
from ingredient_matcher import find_ingredients
from regulatory_checker import check_regulations


def main():
    print("=" * 50)
    print("FOODLABEL AI - FOOD PACKET SCANNER")
    print("=" * 50)

    image_path = input(
        "\nEnter the full path of your food-label image:\n> "
    ).strip().strip('"')

    if not Path(image_path).is_file():
        print("\nError: Image file not found.")
        print("Check the path and try again.")
        return

    try:
        print("\nStep 1: Reading text from the image...")
        label_text = extract_text(image_path)

        if not label_text or not label_text.strip():
            print("No text was extracted. Try a clearer image.")
            return

        print("\n--- EXTRACTED LABEL TEXT ---")
        print(label_text)

        print("\nStep 2: Recognizing ingredients...")
        ingredients = find_ingredients(label_text)

        if not ingredients:
            print("\nNo known ingredients were recognized.")
            print("This does not mean the label contains no additives.")
            return

        print(f"\nRecognized ingredients: {len(ingredients)}")

        for item in ingredients:
            print("\n" + "=" * 50)
            print(f"Ingredient: {item['ingredient']}")
            print(f"Ingredient ID: {item['ingredient_id']}")
            print(f"Function: {item['function']}")
            print(f"Matched as: {', '.join(item['matched_as'])}")

            records = check_regulations(item["ingredient_id"])

            print("\nRegulatory records:")

            if not records:
                print("No regulatory records found.")
                continue

            for record in records:
                print(f"\nJurisdiction: {record['jurisdiction']}")
                print(f"Status: {record['status']}")
                print(f"Food category: {record['food_category']}")
                print(f"Conditions: {record['conditions']}")
                print(f"Source: {record['source_url']}")

                if record["status"].strip().lower() == "unverified":
                    print("Warning: Not verified against current regulations.")

        print("\n" + "=" * 50)
        print("IMPORTANT")
        print("OCR may misread text. Check the original package.")
        print("Recognition does not establish safety or legal approval.")
        print("Unverified status does not mean approved or prohibited.")

    except (FileNotFoundError, ValueError, OSError) as error:
        print(f"\nError: {error}")


if __name__ == "__main__":
    main()
