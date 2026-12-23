import csv
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
REGULATORY_FILE = PROJECT_DIR / "data" / "regulatory_status.csv"


def load_regulatory_records():
    """Load regulatory records from the CSV file."""
    if not REGULATORY_FILE.exists():
        raise FileNotFoundError(
            f"Regulatory database not found: {REGULATORY_FILE}"
        )

    with open(
        REGULATORY_FILE, "r", encoding="utf-8-sig", newline=""
    ) as file:
        reader = csv.DictReader(file)

        if not reader.fieldnames:
            raise ValueError("regulatory_status.csv has no header.")

        required = {
            "ingredient_id",
            "jurisdiction",
            "food_category",
            "status",
            "conditions",
            "source_url",
            "checked_date",
        }

        missing = required - set(reader.fieldnames)
        if missing:
            raise ValueError(
                "Missing CSV columns: " + ", ".join(sorted(missing))
            )

        return list(reader)


def check_regulations(ingredient_id):
    """Return all regulatory records for one ingredient ID."""
    records = load_regulatory_records()

    return [
        record for record in records
        if record["ingredient_id"].strip() == ingredient_id
    ]


def display_regulations(ingredient_id, ingredient_name):
    """Display regulatory records without treating unverified data as fact."""
    records = check_regulations(ingredient_id)

    print(f"\nRegulatory records for {ingredient_name} ({ingredient_id})")
    print("-" * 55)

    if not records:
        print("No regulatory records found.")
        return

    for record in records:
        print(f"\nJurisdiction: {record['jurisdiction']}")
        print(f"Food category: {record['food_category']}")
        print(f"Status: {record['status']}")
        print(f"Conditions: {record['conditions']}")
        print(f"Source: {record['source_url']}")
        print(f"Last checked: {record['checked_date']}")

        if record["status"].strip().lower() == "unverified":
            print("Note: This record has not been verified against current rules.")


if __name__ == "__main__":
    try:
        ingredient_id = input("Enter ingredient ID (e.g. ING005): ").strip()
        display_regulations(ingredient_id, "Selected ingredient")
    except (FileNotFoundError, ValueError, OSError) as error:
        print(f"\nError: {error}")
