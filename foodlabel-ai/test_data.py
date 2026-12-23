
import csv
from pathlib import Path


# Project folders
PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"

INGREDIENTS_FILE = DATA_DIR / "ingredients.csv"
REGULATORY_FILE = DATA_DIR / "regulatory_status.csv"


def read_csv(file_path):
    """Read a CSV file and check that it has a header row."""
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    with open(file_path, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        if not reader.fieldnames:
            raise ValueError(f"{file_path.name} is empty or has no header.")

        reader.fieldnames = [
            (name or "").strip().lstrip("\ufeff")
            for name in reader.fieldnames
        ]

        rows = list(reader)
        return reader.fieldnames, rows


def check_columns(file_name, actual_columns, required_columns):
    """Check whether all required columns are present."""
    missing = set(required_columns) - set(actual_columns)

    if missing:
        print(f"FAIL: {file_name} is missing: {', '.join(sorted(missing))}")
        return False

    print(f"PASS: {file_name} has all required columns.")
    return True


def main():
    print("FOODLABEL AI - DATA VALIDATION")
    print("=" * 35)

    try:
        ingredient_columns, ingredients = read_csv(INGREDIENTS_FILE)
        regulatory_columns, regulatory_rows = read_csv(REGULATORY_FILE)

        ingredients_ok = check_columns(
            "ingredients.csv",
            ingredient_columns,
            [
                "ingredient_id",
                "common_name",
                "ins_number",
                "e_number",
                "function",
                "synonyms",
            ],
        )

        regulatory_ok = check_columns(
            "regulatory_status.csv",
            regulatory_columns,
            [
                "ingredient_id",
                "jurisdiction",
                "food_category",
                "status",
                "conditions",
                "source_url",
                "checked_date",
            ],
        )

        print(f"\nIngredients loaded: {len(ingredients)}")
        print(f"Regulatory records loaded: {len(regulatory_rows)}")

        ingredient_ids = {
            row.get("ingredient_id", "").strip()
            for row in ingredients
        }

        regulatory_ids = {
            row.get("ingredient_id", "").strip()
            for row in regulatory_rows
        }

        unknown_ids = regulatory_ids - ingredient_ids

        if unknown_ids:
            print(
                "\nWARNING: Regulatory records contain unknown ingredient IDs:",
                ", ".join(sorted(unknown_ids)),
            )
        else:
            print("\nPASS: Regulatory ingredient IDs match the ingredient database.")

        if not ingredients:
            print("WARNING: No ingredient records were found.")

        if not regulatory_rows:
            print("WARNING: No regulatory records were found.")

        if ingredients_ok and regulatory_ok:
            print("\nSUCCESS: Both CSV files passed the column checks.")
        else:
            print("\nSome checks failed. Review the messages above.")

    except (FileNotFoundError, ValueError, OSError) as error:
        print(f"\nERROR: {error}")


if __name__ == "__main__":
    main()
