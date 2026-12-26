"""Load the competition dataset from data/. Safe to run again. Run: uv run python -m scripts.seed"""
import asyncio
import json
from pathlib import Path

import asyncpg

from app.config import Settings, clean_dsn

DATA = Path(__file__).parent.parent / "data"


def known_gaps(name: str) -> list[str]:
    """The dataset has no "fish" allergen, so a fish dish looks safe to someone allergic to fish."""
    return ["fish"] if "fish" in name.lower() else []


async def seed(db: asyncpg.Connection) -> tuple[int, int]:
    restaurants = json.loads((DATA / "restaurants.json").read_text("utf8"))
    dishes = json.loads((DATA / "dishes.json").read_text("utf8"))
    async with db.transaction():
        await db.executemany(
            """insert into restaurants (id, name, city, cuisine, description, lat, lng, rating, open_hours, is_open, price_band)
               values ($1, $2, $3, $4, $5, $6, $7, $8::float8, $9, $10, $11) on conflict (id) do nothing""",
            [tuple(r[k] for k in ("id", "name", "city", "cuisine", "description", "lat", "lng", "rating",
                                  "open_hours", "is_open", "price_band")) for r in restaurants])
        await db.executemany(
            """insert into dishes (id, restaurant_id, name, veg_type, jain_friendly, spice_level, allergens, price, prep_minutes, rating)
               values ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10::float8) on conflict (id) do nothing""",
            [(d["id"], d["restaurant_id"], d["name"], d["veg_type"], d["jain_friendly"], d["spice_level"],
              d["allergens"] + known_gaps(d["name"]), d["price"], d["prep_minutes"], d["rating"]) for d in dishes])
    return await db.fetchval("select count(*) from restaurants"), await db.fetchval("select count(*) from dishes")


async def main() -> None:
    db = await asyncpg.connect(clean_dsn(Settings().database_url), statement_cache_size=0)
    try:
        print("Restaurants and dishes in the database:", *await seed(db))
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
