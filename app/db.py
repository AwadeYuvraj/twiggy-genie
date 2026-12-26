"""The Postgres connection pool, shared by every request in this process."""
import asyncpg

from app.config import Settings, clean_dsn

_pool: asyncpg.Pool | None = None


async def open_pool() -> None:
    global _pool
    _pool = await asyncpg.create_pool(
        clean_dsn(Settings().database_url),
        min_size=0,  # no database connection until the first query, so start-up stays fast
        max_size=5,
        command_timeout=10,
        statement_cache_size=0,  # Neon's pooler swaps connections, which breaks cached statements
    )


async def close_pool() -> None:
    if _pool:
        await _pool.close()


def pool() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("The database pool is not open")
    return _pool
