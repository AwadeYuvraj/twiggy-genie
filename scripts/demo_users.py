"""Create the public test logins listed in README.md. Safe to run again. Run: uv run python -m scripts.demo_users"""
import asyncio

from app import auth, db
from app.profiles import Profile

PASSWORD = "twiggy-demo-2027"  # public on purpose: these accounts hold only demo data
USERS = [
    ("asha@demo.twiggy.example", "Asha", Profile(diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)),
    ("ravi@demo.twiggy.example", "Ravi", Profile(diet="nonveg", allergens=["shellfish"], city="Chennai", budget=600)),
    ("jinal@demo.twiggy.example", "Jinal", Profile(diet="jain", allergens=[], city="Mumbai", budget=400)),
]


async def main() -> None:
    await db.open_pool()
    try:
        for email, name, profile in USERS:
            made = await auth.sign_up(email, PASSWORD, name, profile, days=1)
            print(email, "created" if made else "already exists")
    finally:
        await db.close_pool()


if __name__ == "__main__":
    asyncio.run(main())
