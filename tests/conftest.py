"""Starts the real server on a real Postgres. Needs `npm start --prefix devdb` in another terminal.

Set LIVE_URL to run the same tests against a deployed server. Tests that need SQL access are skipped there.
"""
import asyncio
import os
import subprocess
import sys
import time
from pathlib import Path

import asyncpg
import httpx
import pytest

from scripts.seed import seed

DSN = "postgresql://twiggy:twiggy@127.0.0.1:54329/twiggy_test"  # local only, wiped on every run
PORT = 8765
LIVE_URL = os.environ.get("LIVE_URL", "").rstrip("/")


@pytest.fixture(scope="session")
def sql():
    """Run one SQL statement against the test database."""
    if LIVE_URL:
        pytest.skip("needs direct access to the test database")

    def run(query: str, *args):
        async def go():
            db = await asyncpg.connect(DSN)
            try:
                return await db.fetch(query, *args)
            finally:
                await db.close()
        return asyncio.run(go())
    return run


@pytest.fixture(scope="session")
def base_url():
    if LIVE_URL:
        yield LIVE_URL
        return

    async def reset():
        db = await asyncpg.connect(DSN)
        await db.execute("drop schema public cascade; create schema public")
        await db.execute(Path("db/schema.sql").read_text("utf8"))
        await seed(db)
        await db.close()
    asyncio.run(reset())
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT), "--log-level", "warning"],
        # The extra option is the one Neon puts in its links. It must not break the connection.
        env={**os.environ, "DATABASE_URL": DSN + "?channel_binding=prefer", "LLM_API_KEY": ""},
    )
    url = f"http://127.0.0.1:{PORT}"
    try:
        web = httpx.Client()
        for _ in range(100):
            try:
                if web.get(url + "/api/health").status_code == 200:
                    break
            except httpx.TransportError:
                time.sleep(0.1)
        else:
            pytest.fail("The server did not start")
        yield url
    finally:
        server.terminate()
        server.wait(10)
