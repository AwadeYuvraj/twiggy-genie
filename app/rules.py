"""The rules that must never fail, as plain functions with no database. Safety is decided here, not by a model."""
import math
from datetime import UTC, datetime
from typing import Literal

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
Status = Literal["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"]

DIET_NAMES = {"veg": "vegetarian", "jain": "Jain", "eggetarian": "eggetarian", "nonveg": "non-vegetarian"}
DIET_ALLOWS = {"veg": {"veg"}, "jain": {"veg"}, "eggetarian": {"veg", "egg"}, "nonveg": {"veg", "egg", "nonveg"}}

# Allergens we can check. "fish" is not in the dataset; scripts/seed.py adds it to dishes made of fish.
KNOWN_ALLERGENS = {"peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish", "fish"}

SECOND_YES_ABOVE = 2000  # rupees
CONFIRMATION_SECONDS = 300
MINUTES_PER_KM = 3  # a scooter at 20 km/h

# Seconds after placing at which each stage starts. A demo clock: a whole delivery takes 5 minutes.
STAGES: list[tuple[int, Status]] = [
    (0, "PLACED"), (20, "ACCEPTED"), (120, "PREPARING"), (180, "OUT_FOR_DELIVERY"), (300, "DELIVERED"),
]


def blocked_reason(dish, diet: str, allergens: list[str]) -> tuple[str, str] | None:
    """Why this person may not have this dish, as (code, message). None means it is safe."""
    for allergen in allergens:
        if allergen not in KNOWN_ALLERGENS:
            return ("ALLERGEN_UNKNOWN", f"Kitchens do not list {allergen}, so no dish can be checked for it.")
        if allergen in dish["allergens"]:
            return ("ALLERGEN_BLOCKED", f"{dish['name']} contains {allergen.replace('_', ' ')}.")
    if dish["veg_type"] not in DIET_ALLOWS[diet] or (diet == "jain" and not dish["jain_friendly"]):
        return ("DIET_BLOCKED", f"{dish['name']} does not fit a {DIET_NAMES[diet]} diet.")
    return None


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    a, b = math.radians(lat1), math.radians(lat2)
    h = math.sin((b - a) / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def eta_minutes(prep_minutes: int, km: float) -> int:
    return math.ceil(prep_minutes + km * MINUTES_PER_KM)


def order_status(placed_at: datetime, cancelled_at: datetime | None, now: datetime | None = None) -> Status:
    """Worked out from the clock, so no background worker can stop and leave an order stuck."""
    if cancelled_at:
        return "CANCELLED"
    age = ((now or datetime.now(UTC)) - placed_at).total_seconds()
    return [name for start, name in STAGES if age >= start or start == 0][-1]
