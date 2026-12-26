"""Users, passwords and bearer tokens. Only a SHA-256 hash of a token is stored, so a leaked database gives nobody one."""
import asyncio
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken

from app.db import pool
from app.profiles import CITY_CENTRES, Profile

passwords = PasswordHasher()  # argon2id with the library's recommended settings
DUMMY_HASH = passwords.hash("nobody has this password")  # makes a wrong email take as long as a wrong password


def _hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


async def _add_user(db, profile: Profile, *, email: str | None, password_hash: str | None, name: str, guest: bool = False) -> UUID:
    lat, lng = CITY_CENTRES[profile.city]
    user_id = await db.fetchval(
        "insert into users (email, password_hash, is_eval, guest) values ($1, $2, $3, $4) returning id",
        email, password_hash, email is None, guest)
    await db.execute(
        """insert into profiles (user_id, name, city, address, lat, lng, diet, allergens, budget)
           values ($1, $2, $3, $4, $5, $6, $7, $8, $9)""",
        user_id, name, profile.city, f"{profile.city} centre", lat, lng, profile.diet, profile.allergens, profile.budget)
    await db.execute("insert into carts (user_id) values ($1)", user_id)
    return user_id


async def issue_token(db, user_id: UUID, kind: str, days: int) -> str:
    """kind is 'web' for the site's login cookie, 'mcp' for a token the user gives to an assistant."""
    token = "twg_" + secrets.token_urlsafe(32)
    await db.execute(
        "insert into tokens (hash, user_id, kind, expires_at) values ($1, $2, $3, $4)",
        _hash(token), user_id, kind, datetime.now(UTC) + timedelta(days=days))
    return token


async def create_eval_user(profile: Profile, days: int) -> str:
    """A fresh user for /api/eval/token, who can order like anyone with an account. Returns an MCP token."""
    async with pool().acquire() as db, db.transaction():
        return await issue_token(db, await _add_user(db, profile, email=None, password_hash=None, name="Guest"), "mcp", days)


async def create_guest(profile: Profile, name: str, days: int) -> str:
    """Someone looking around on the website. They can fill a cart, but need an account to order."""
    async with pool().acquire() as db, db.transaction():
        return await issue_token(db, await _add_user(db, profile, email=None, password_hash=None, name=name, guest=True), "web", days)


async def guest_behind(token: str | None) -> UUID | None:
    """The guest this browser session belongs to, if it is a guest's."""
    row = await find_token(token, ["web"]) if token else None
    return await pool().fetchval("select id from users where id = $1 and guest", row["user_id"]) if row else None


async def sign_up(email: str, password: str, name: str, profile: Profile, days: int, guest_id: UUID | None = None) -> str | None:
    """Returns a web token, or None if the email is taken. A guest becomes the account, so the cart and chat stay."""
    password_hash = await asyncio.to_thread(passwords.hash, password)
    async with pool().acquire() as db, db.transaction():
        if await db.fetchval("select 1 from users where email = $1", email):
            return None
        if guest_id:
            user_id = guest_id
            await db.execute("delete from tokens where user_id = $1", guest_id)  # a new login gets a new token
            await db.execute(
                "update users set email = $2, password_hash = $3, is_eval = false, guest = false where id = $1", guest_id, email, password_hash)
            await db.execute(
                # A new version cancels open previews, so only when the rules really changed
                """update profiles set name = $2, diet = $3, allergens = $4, budget = $5, city = $6,
                       version = version + ((diet, allergens, budget, city) is distinct from ($3, $4, $5, $6))::int where user_id = $1""",
                guest_id, name, profile.diet, profile.allergens, profile.budget, profile.city)
        else:
            user_id = await _add_user(db, profile, email=email, password_hash=password_hash, name=name)
        return await issue_token(db, user_id, "web", days)


async def log_in(email: str, password: str, days: int) -> str | None:
    row = await pool().fetchrow("select id, password_hash from users where email = $1", email)
    try:
        await asyncio.to_thread(passwords.verify, row["password_hash"] if row else DUMMY_HASH, password)
    except (Argon2Error, InvalidHashError):
        return None
    return await issue_token(pool(), row["id"], "web", days) if row else None


async def log_out(token: str) -> None:
    await pool().execute("delete from tokens where hash = $1", _hash(token))


async def find_token(token: str, kinds: list[str]):
    return await pool().fetchrow(
        "select user_id, expires_at from tokens where hash = $1 and kind = any($2::text[]) and expires_at > now()",
        _hash(token), kinds)


class DatabaseTokenVerifier:
    """The MCP SDK calls this on every request to /mcp. None means 401."""

    async def verify_token(self, token: str) -> AccessToken | None:
        row = await find_token(token, ["mcp"])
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
