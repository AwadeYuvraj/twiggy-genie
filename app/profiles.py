"""What a user profile may contain, and how loose input is turned into it."""
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

# Middle point of each city's restaurants in the dataset. New users start there.
CITY_CENTRES = {
    "Bengaluru": (12.96801, 77.58710),
    "Chennai": (13.06893, 80.27467),
    "Delhi": (28.62248, 77.21457),
    "Hyderabad": (17.38923, 78.48036),
    "Mumbai": (19.05897, 72.87822),
    "Pune": (18.51159, 73.87447),
}
CITY_ALIASES = {"bangalore": "Bengaluru", "bombay": "Mumbai", "new delhi": "Delhi", "madras": "Chennai"}

# Words people use, mapped to the dataset's allergen names. "nuts" is unclear, so it blocks both kinds.
ALLERGEN_ALIASES = {
    "peanuts": ["peanut"], "groundnut": ["peanut"],
    "nut": ["peanut", "tree_nut"], "nuts": ["peanut", "tree_nut"], "tree_nuts": ["tree_nut"],
    "milk": ["dairy"], "lactose": ["dairy"], "wheat": ["gluten"], "soya": ["soy"], "eggs": ["egg"],
    "prawn": ["shellfish"], "prawns": ["shellfish"], "shrimp": ["shellfish"], "crab": ["shellfish"],
}


def _city(value: str) -> str:
    key = value.strip().lower()
    for city in CITY_CENTRES:
        if key == city.lower():
            return city
    if key in CITY_ALIASES:
        return CITY_ALIASES[key]
    raise ValueError(f"city must be one of {', '.join(CITY_CENTRES)}")


def _allergens(values: list[str]) -> list[str]:
    """Unknown names are kept, never dropped, so the ordering rules can refuse what they cannot check."""
    found: set[str] = set()
    for value in values:
        key = value.strip().lower().replace(" ", "_").replace("-", "_")
        if key:
            found.update(ALLERGEN_ALIASES.get(key, [key]))
    return sorted(found)


class Profile(BaseModel):
    model_config = ConfigDict(
        extra="ignore",
        # Fills in the form on /docs, so "Try it out" works without typing
        json_schema_extra={
            "examples": [{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}]
        },
    )

    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: Annotated[
        list[Annotated[str, Field(max_length=40)]], Field(max_length=30), AfterValidator(_allergens)
    ] = []
    city: Annotated[str, AfterValidator(_city)]
    budget: int = Field(default=500, gt=0, le=1_000_000)
