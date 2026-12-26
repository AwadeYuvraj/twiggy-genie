"""What code reads from a message by itself, before any AI model sees it: yes, no, allergies, diet and spending limits.

These decide money and safety, so they must not depend on a model's mood. They can only make rules stricter."""
import re

YES = re.compile(
    r"^(yes|y|yep|yeah|yup|ok|okay|sure|confirm|confirmed|approve|haan|ha|han|haanji|theek hai|kar do|place it|order it|go ahead)"
    r"([ ,]+(please|ji|yes|sure|order it|place it|go ahead|kar do|do it|confirm|order kar do|spend it))*[ .!]*$", re.I)
NO = re.compile(r"^(no|nope|nah|nahi|not now|don'?t|stop|mat karo)( thanks| thank you| ji)?[ .!]*$", re.I)
CANCEL = re.compile(r"\bcancel\b", re.I)

ALLERGEN_WORDS = {
    "peanut": "peanuts?|groundnuts?|moongfali|mungfali", "tree_nut": "tree ?nuts?|cashews?|almonds?|kaju|badam",
    "dairy": "dairy|milk|lactose|doodh", "gluten": "gluten|wheat", "soy": "soya?|soya ?bean", "egg": "eggs?|anda|ande",
    "shellfish": "shellfish|prawns?|shrimps?|crabs?", "fish": "fish|machli|machhi",
}
_AVOID = r"\b(?:no|without|avoid|bina|allergic to|allergy to|can'?t (?:eat|have)|cannot (?:eat|have))\s+(?:any\s+|the\s+)?"
_LIST = r"(?:[\w ]+?(?:,| and | or | aur )\s*)*?"  # "no eggs, milk or peanuts"


def allergens_in(text: str) -> set[str]:
    found = set()
    for allergen, words in ALLERGEN_WORDS.items():
        if re.search(rf"{_AVOID}{_LIST}(?:{words})\b", text, re.I) or re.search(
                rf"\b(?:{words})(?:[ -]free\b|[ -]allergy\b| se allergy\b| nahi\b)", text, re.I):
            found.add(allergen)
    if re.search(rf"{_AVOID}{_LIST}nuts\b", text, re.I) or re.search(r"\bnuts?[ -](?:free|allergy)", text, re.I):
        found |= {"peanut", "tree_nut"}  # "nuts" is unclear, so block both kinds
    return found


def unknown_allergy(text: str) -> str | None:
    """An allergy we cannot check, such as sesame: the kitchens do not list it."""
    match = re.search(r"\ballergic to ([a-z][a-z ]{1,30}?)(?=$|[,.!?]| and | so | but )", text, re.I)
    if match and not allergens_in(text):
        return match[1].strip().lower()
    return None


def diet_in(text: str) -> str | None:
    if re.search(r"\bjain\b", text, re.I):
        return "jain"
    if re.search(r"\b(?:i am|i'm|im|main|only|pure)\s+(?:a\s+)?(?:pure\s+)?veg(?:etarian)?\b|\bveg(?:etarian)? only\b|\bshakahari\b"
                 r"|\bvegetarian (?:food|dinner|lunch|meal)", text, re.I):
        return "veg"
    return None


def spending_limit(text: str) -> int | None:
    match = re.search(
        r"\b(?:under|below|within|less than|max(?:imum)?|up ?to|not more than)\s*(?:rs\.?|inr|₹|rupees)?\s*(\d[\d,]{1,6})"
        r"(?!\d)(?!\s*(?:min|star))", text, re.I) or re.search(r"(\d[\d,]{1,6})\s*(?:rs|rupees|rupaye)?\s*(?:se kam|ke andar)", text, re.I)
    return int(match[1].replace(",", "")) or None if match else None
