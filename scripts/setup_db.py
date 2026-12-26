"""Create the tables from db/schema.sql, once. Run: uv run python -m scripts.setup_db"""
import asyncio
from pathlib import Path

import asyncpg

from app.config import Settings, clean_dsn


async def main() -> None:
    db = await asyncpg.connect(clean_dsn(Settings().database_url), statement_cache_size=0)
    try:
        if await db.fetchval("select to_regclass('public.users') is not null"):
            print("Tables already exist. Nothing changed.")
            return
        async with db.transaction():
            await db.execute(Path("db/schema.sql").read_text("utf8"))
        print("Tables created.")
    finally:
        await db.close()


asyncio.run(main())
