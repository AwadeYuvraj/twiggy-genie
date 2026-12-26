"""Entry point. Vercel finds `app` in this file."""
import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.api import router
from app.auth import create_eval_user
from app.commerce import CommerceError
from app.config import Settings
from app.db import close_pool, open_pool, pool
from app.mcp_server import mcp_app
from app.profiles import Profile

# The built website, made by `npm run build` in web/. Not named "public": Vercel keeps that folder from the Python app.
WEBSITE = Path(__file__).parent / "website"


@asynccontextmanager
async def lifespan(_: FastAPI):
    await open_pool()
    async with mcp_app.router.lifespan_context(mcp_app):
        yield
    await close_pool()


app = FastAPI(title="Twiggy Commerce API", version="1.0.0", lifespan=lifespan)
app.include_router(router)


@app.exception_handler(CommerceError)
async def refused(_: Request, error: CommerceError) -> JSONResponse:
    return JSONResponse(error.as_dict(), status_code=404 if error.code.startswith("UNKNOWN_") else 409)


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


mimetypes.add_type("image/webp", ".webp")  # Python 3.12 does not know it


class Assets(StaticFiles):
    """Lets browsers keep photos and scripts for a week, and Vercel's network until the next deployment."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "public, max-age=604800, s-maxage=31536000"
        return response


if (WEBSITE / "assets").is_dir():
    app.mount("/assets", Assets(directory=WEBSITE / "assets"))


@app.get("/", include_in_schema=False)
async def website() -> FileResponse:
    return FileResponse(WEBSITE / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/", mcp_app)  # serves /mcp. Keep last: it catches every path not matched above
