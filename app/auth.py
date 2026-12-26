"""Bearer tokens. Only a SHA-256 hash is stored, so a leaked database gives nobody a working token."""
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken

from app.db import pool
from app.profiles import CITY_CENTRES, Profile


def _hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


async def create_eval_user(profile: Profile, days: int) -> str:
    """Make a fresh user with this profile and return a token for /mcp."""
    token = "twg_" + secrets.token_urlsafe(32)
    lat, lng = CITY_CENTRES[profile.city]
    async with pool().acquire() as db, db.transaction():
        user_id = await db.fetchval("insert into users (is_eval) values (true) returning id")
        await db.execute(
            """insert into profiles (user_id, city, address, lat, lng, diet, allergens, budget)
               values ($1, $2, $3, $4, $5, $6, $7, $8)""",
            user_id, profile.city, f"{profile.city} centre", lat, lng,
            profile.diet, profile.allergens, profile.budget,
        )
        await db.execute("insert into carts (user_id) values ($1)", user_id)
        await db.execute(
            "insert into tokens (hash, user_id, kind, expires_at) values ($1, $2, 'mcp', $3)",
            _hash(token), user_id, datetime.now(UTC) + timedelta(days=days),
        )
    return token


class DatabaseTokenVerifier:
    """The MCP SDK calls this on every request to /mcp. None means 401."""

    async def verify_token(self, token: str) -> AccessToken | None:
        row = await pool().fetchrow(
            "select user_id, expires_at from tokens where hash = $1 and kind = 'mcp' and expires_at > now()",
            _hash(token),
        )
        if row is None:
            return None
        return AccessToken(
            token=token, client_id="twiggy", subject=str(row["user_id"]),
            scopes=[], expires_at=int(row["expires_at"].timestamp()),
        )


def current_user_id() -> UUID:
    """The user behind this tool call. It comes from the token, never from a tool argument."""
    access = get_access_token()
    if access is None or access.subject is None:
        raise PermissionError("Not signed in")
    return UUID(access.subject)
