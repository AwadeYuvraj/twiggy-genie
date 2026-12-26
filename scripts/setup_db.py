"""Create the tables from db/schema.sql, once. Run: uv run python -m scripts.setup_db"""
import asyncio
from pathlib import Path

import asyncpg

from app.config import Settings, clean_dsn


async def main() -> None:
    db = await asyncpg.connect(clean_dsn(Settings().database_url), statement_cache_size=0)
    try:
        if await db.fetchval("select to_regclass('public.users') is not null"):
            # Columns added after the first release, so an existing database catches up
            await db.execute("alter table orders add column if not exists stars smallint check (stars between 1 and 5)")
            await db.execute("alter table users add column if not exists guest boolean not null default false")
            if not await db.fetchval("select to_regclass('public.groups') is not null"):
                schema = Path("db/schema.sql").read_text("utf8")
                await db.execute(schema[schema.index("create table groups"):schema.index("create table messages")])
            print("Tables already exist and are up to date.")
            return
        async with db.transaction():
            await db.execute(Path("db/schema.sql").read_text("utf8"))
        print("Tables created.")
    finally:
        await db.close()


asyncio.run(main())
