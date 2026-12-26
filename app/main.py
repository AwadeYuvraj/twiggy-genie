"""Entry point. Vercel finds `app` in this file."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel

from app.auth import create_eval_user
from app.config import Settings
from app.db import close_pool, open_pool, pool
from app.mcp_server import mcp_app
from app.profiles import Profile


@asynccontextmanager
async def lifespan(_: FastAPI):
    await open_pool()
    async with mcp_app.router.lifespan_context(mcp_app):
        yield
    await close_pool()


app = FastAPI(title="Twiggy Commerce API", version="0.1.0", lifespan=lifespan)


class TokenOut(BaseModel):
    token: str


@app.post("/api/eval/token")
async def eval_token(profile: Profile) -> TokenOut:
    """Create a fresh test user with this profile. The token works as the bearer token for /mcp."""
    return TokenOut(token=await create_eval_user(profile, Settings().eval_token_days))


@app.get("/api/health")
async def health() -> dict[str, str]:
    await pool().fetchval("select 1")
    return {"status": "ok"}


app.mount("/", mcp_app)  # serves /mcp. Keep last: it catches every path not matched above
