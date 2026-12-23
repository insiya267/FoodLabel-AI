
from ingredient_matcher import find_ingredients
from regulatory_checker import check_regulations


def main():
    print("=" * 48)
    print("FOODLABEL AI - FOOD ADDITIVE CHECKER")
    print("=" * 48)

    label_text = input(
        "\nPaste the ingredient text from a food label:\n> "
    )

    try:
        ingredients = find_ingredients(label_text)

        if not ingredients:
            print("\nNo known ingredients were recognized.")
            print("This does not mean the food contains no additives.")
            return

        for item in ingredients:
            print("\n" + "=" * 48)
            print(f"Ingredient: {item['ingredient']}")
            print(f"Function: {item['function']}")
            print(f"Matched as: {', '.join(item['matched_as'])}")

            records = check_regulations(item["ingredient_id"])

            if not records:
                print("No regulatory records are available.")
                continue

            print("\nRegulatory comparison:")

            for record in records:
                print(f"\n{record['jurisdiction']}")
                print(f"  Status: {record['status']}")
                print(f"  Food category: {record['food_category']}")
                print(f"  Conditions: {record['conditions']}")
                print(f"  Source: {record['source_url']}")

                if record["status"].strip().lower() == "unverified":
                    print("  Note: Verify against current official regulations.")

        print("\n" + "=" * 48)
        print("Important: Recognition is not a safety assessment.")
        print("Unverified status does not mean approved or prohibited.")
        print("Check the original package and official sources.")

    except (FileNotFoundError, ValueError, OSError) as error:
        print(f"\nError: {error}")


if __name__ == "__main__":
    main()
