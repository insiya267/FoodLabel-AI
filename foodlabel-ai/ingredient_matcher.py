
import csv
import re
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
INGREDIENTS_FILE = PROJECT_DIR / "data" / "ingredients.csv"


# Evidence fields are deliberately cautious.
# Add verified, ingredient-specific research before making health claims.
HEALTH_INFORMATION = {
    "INS 127": {
        "health_effects": (
            "Erythrosine is a synthetic food colour. Its safety evaluation "
            "and permitted uses depend on the applicable food regulations. "
            "Do not infer an individual health risk from its presence alone."
        ),
        "regulatory_status": (
            "Verify current permitted uses and limits for the relevant "
            "country before classifying this ingredient."
        ),
        "sources": [
            {
                "name": "WHO/JECFA food additives database",
                "url": (
                    "https://apps.who.int/food-additives-contaminants-"
                    "jecfa-database/Home/Chemical/632"
                ),
            },
            {
                "name": "US FDA: FD&C Red No. 3",
                "url": (
                    "https://www.fda.gov/industry/color-additives/"
                    "fdc-red-no-3"
                ),
            },
        ],
    }
}


def normalize(text):
    """Normalize text for ingredient-name matching."""
    text = str(text).lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def load_ingredients():
    """Load and validate the ingredient database."""
    if not INGREDIENTS_FILE.exists():
        raise FileNotFoundError(
            f"Ingredient database not found: {INGREDIENTS_FILE}"
        )

    with open(
        INGREDIENTS_FILE,
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(file)

        if not reader.fieldnames:
            raise ValueError(
                "ingredients.csv is empty or has no header."
            )

        reader.fieldnames = [
            (name or "").strip().lstrip("\ufeff")
            for name in reader.fieldnames
        ]

        required = {
            "ingredient_id",
            "common_name",
            "ins_number",
            "e_number",
            "function",
            "synonyms",
        }

        missing = required - set(reader.fieldnames)

        if missing:
            raise ValueError(
                "Missing CSV columns: "
                + ", ".join(sorted(missing))
            )

        return [
            {
                key: (value or "").strip()
                for key, value in row.items()
            }
            for row in reader
            if (row.get("common_name") or "").strip()
        ]


def get_health_information(ins_number):
    """Return available evidence fields for an additive."""
    key = f"INS {ins_number}".strip()

    if key in HEALTH_INFORMATION:
        return HEALTH_INFORMATION[key]

    return {
        "health_effects": (
            "Ingredient-specific health effects have not yet been "
            "verified in this application's evidence database."
        ),
        "regulatory_status": (
            "Current regulatory status has not yet been verified. "
            "Check the applicable country's official food regulations."
        ),
        "sources": [],
    }


def find_ingredients(label_text):
    """Find ingredient names and additive codes in label text."""
    ingredients = load_ingredients()
    raw_label = str(label_text).lower()
    normalized_label = normalize(raw_label)

    # Find additive codes near relevant function headings.
    context_pattern = re.compile(
        r"\b(colou?rs?|colourings?|emulsifiers?|"
        r"preservatives?|glazing\s+agents?|"
        r"stabili[sz]ers?|thickeners?|"
        r"acidity\s+regulators?|anti[\s-]?caking\s+agents?|"
        r"flavou?r\s+enhancers?)\b"
        r"[^.\n]{0,120}?"
        r"((?:\(?\s*\d{3,4}\s*\)?(?:\s*\([ivx]+\))?"
        r"[\s,;/]*){1,12})",
        re.IGNORECASE,
    )

    contextual_codes = set()

    for match in context_pattern.finditer(raw_label):
        contextual_codes.update(
            re.findall(r"(?<!\d)\d{3,4}(?!\d)", match.group(2))
        )

    matches = []

    for ingredient in ingredients:
        common_name = ingredient["common_name"]
        ins = ingredient.get("ins_number", "").strip()
        e_number = ingredient.get("e_number", "").strip()
        function = ingredient.get("function", "")

        names = [common_name]

        names.extend(
            synonym.strip()
            for synonym in ingredient.get("synonyms", "").split(";")
            if synonym.strip()
        )

        if ins:
            names.extend([f"INS {ins}", f"INS{ins}"])

        if e_number:
            names.extend([e_number, e_number.replace("E", "E ")])

        found_as = []

        for name in names:
            normalized_name = normalize(name)

            if not normalized_name:
                continue

            pattern = (
                r"(?<![a-z0-9])"
                + re.escape(normalized_name)
                + r"(?![a-z0-9])"
            )

            if (
                re.search(pattern, normalized_label)
                and name not in found_as
            ):
                found_as.append(name)

        # Match bare additive codes only when they occur in a
        # relevant function context, to avoid unrelated numbers.
        if ins:
            base_code = re.match(r"\d{3,4}", ins)

            if base_code and base_code.group(0) in contextual_codes:
                found_as.append(f"Additive code {base_code.group(0)}")

        if found_as:
            health_info = get_health_information(ins)

            matches.append({
                "ingredient_id": ingredient["ingredient_id"],
                "ingredient": common_name,
                "function": function,
                "ins_number": ins,
                "e_number": e_number,
                "matched_as": list(dict.fromkeys(found_as)),
                "health_effects": health_info["health_effects"],
                "regulatory_status": health_info["regulatory_status"],
                "sources": health_info["sources"],
            })

    return matches


if __name__ == "__main__":
    print("FOODLABEL AI - INGREDIENT RECOGNITION")
    print("--------------------------------------")

    try:
        label_text = input(
            "\nPaste the ingredients from a food label:\n> "
        )

        results = find_ingredients(label_text)

        if results:
            print("\nIngredients recognized:")

            for result in results:
                print(f"\nIngredient: {result['ingredient']}")
                print(f"ID: {result['ingredient_id']}")
                print(f"Function: {result['function']}")
                print(f"INS: {result['ins_number']}")
                print(f"E number: {result['e_number']}")
                print(
                    "Matched as: "
                    + ", ".join(result["matched_as"])
                )
                print(
                    "Health information: "
                    + result["health_effects"]
                )
                print(
                    "Regulatory status: "
                    + result["regulatory_status"]
                )

            print(f"\nTotal recognized: {len(results)}")

        else:
            print("\nNo known ingredients were recognized.")
            print(
                "This does not mean the label contains no additives."
            )

    except (FileNotFoundError, ValueError, OSError) as error:
        print(f"\nError: {error}")
