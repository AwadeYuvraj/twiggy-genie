"""The REST API the website uses. Like the MCP tools, it only translates: the rules are in app/commerce.py."""
import asyncio
import json
import time
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr, Field, StringConstraints

from app import auth, commerce, genie, groups, weather
from app.db import pool
from app.models import Cart, Catalog, Menu, Order, Preview, SearchResult
from app.profiles import CITY_CENTRES, Profile
from app.rules import KNOWN_ALLERGENS

COOKIE = "twiggy_session"
WEB_DAYS, MCP_DAYS = 30, 45
router = APIRouter(prefix="/api/v1")

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Email = Annotated[EmailStr, StringConstraints(to_lower=True)]


async def signed_in(
    session: Annotated[str | None, Cookie(alias=COOKIE)] = None,
    authorization: Annotated[str | None, Header()] = None,
) -> UUID:
    """The website sends a cookie. Scripts may send the same bearer token they use for /mcp."""
    bearer = authorization[7:] if authorization and authorization.lower().startswith("bearer ") else None
    row = await auth.find_token(bearer or session or "", ["web", "mcp"])
    if row is None:
        raise HTTPException(401, "Please sign in.")
    return row["user_id"]


User = Annotated[UUID, Depends(signed_in)]
Session = Annotated[str | None, Cookie(alias=COOKIE)]


def _set_cookie(response: Response, token: str) -> None:
    # HttpOnly: page scripts cannot read it. SameSite=Lax: other sites cannot send orders with it.
    response.set_cookie(COOKIE, token, max_age=WEB_DAYS * 86400, httponly=True, secure=True, samesite="lax")


# ---------------------------------------------------------------- account

class SignUp(BaseModel):
    email: Email
    password: str = Field(min_length=8, max_length=200)
    name: Name
    profile: Profile


class Guest(Profile):
    name: Name = "Guest"


class LogIn(BaseModel):
    email: Email
    password: str = Field(max_length=200)


class ProfileEdit(Profile):
    name: Name
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class Me(BaseModel):
    name: str
    email: str | None
    diet: str
    allergens: list[str]
    city: str
    address: str
    budget: int
    cities: list[str] = sorted(CITY_CENTRES)
    known_allergens: list[str] = sorted(KNOWN_ALLERGENS)


@router.post("/auth/signup", status_code=204)
async def signup(body: SignUp, response: Response, session: Session = None) -> None:
    token = await auth.sign_up(body.email, body.password, body.name, body.profile, WEB_DAYS, await auth.guest_behind(session))
    if token is None:
        raise HTTPException(409, "That email already has an account. Log in instead.")
    _set_cookie(response, token)


@router.post("/auth/login", status_code=204)
async def login(body: LogIn, response: Response, session: Session = None) -> None:
    """A guest who logs in takes the cart along, as far as the account's own food rules allow."""
    token = await auth.log_in(body.email, body.password, WEB_DAYS)
    if token is None:
        raise HTTPException(401, "That email and password do not match.")
    if guest_id := await auth.guest_behind(session):
        user_id, moved = (await auth.find_token(token, ["web"]))["user_id"], False
        for line in (await commerce.view_cart(guest_id)).items:
            try:
                await commerce.add_to_cart(user_id, line.dish_id, line.quantity, set_quantity=True, replace_cart=not moved)
                moved = True
            except commerce.CommerceError:
                pass  # not for this account, such as a dish in another city
        await auth.log_out(session)
    _set_cookie(response, token)


@router.post("/auth/guest", status_code=204)
async def guest(body: Guest, response: Response) -> None:
    """Look around without an account."""
    _set_cookie(response, await auth.create_guest(body, body.name, WEB_DAYS))


@router.post("/auth/logout", status_code=204)
async def logout(response: Response, session: Session = None) -> None:
    if session:
        await auth.log_out(session)
    response.delete_cookie(COOKIE)


@router.get("/me")
async def me(user: User) -> Me:
    row = await pool().fetchrow(
        "select p.*, p.diet::text as diet, u.email from profiles p join users u on u.id = p.user_id where user_id = $1", user)
    return Me(**{k: row[k] for k in ("name", "email", "diet", "allergens", "city", "address", "budget")})


@router.put("/me")
async def edit_me(body: ProfileEdit, user: User) -> Me:
    """Any profile change raises the version, which cancels open order confirmations."""
    lat, lng = CITY_CENTRES[body.city]
    await pool().execute(
        """update profiles set name = $2, diet = $3, allergens = $4, city = $5, address = $6, budget = $7,
                  lat = $8, lng = $9, version = version + 1 where user_id = $1""",
        user, body.name, body.diet, body.allergens, body.city, body.address, body.budget, lat, lng)
    return await me(user)


@router.post("/mcp-token")
async def mcp_token(user: User) -> dict[str, str]:
    """A new token for Claude, Cursor or MCP Inspector. Older ones stop working."""
    async with pool().acquire() as db, db.transaction():
        await db.execute("delete from tokens where user_id = $1 and kind = 'mcp'", user)
        return {"token": await auth.issue_token(db, user, "mcp", MCP_DAYS)}


# ---------------------------------------------------------------- food

@router.get("/catalog")
async def catalog(user: User) -> Catalog:
    return await commerce.get_catalog(user)


@router.get("/restaurants/{restaurant_id}/menu")
async def menu(restaurant_id: str, user: User) -> Menu:
    return await commerce.get_menu(user, restaurant_id)


@router.get("/search")
async def search(
    user: User, query: str | None = None, cuisine: str | None = None, max_price: int | None = None,
    min_spice: int | None = None, max_spice: int | None = None, min_rating: float | None = None,
    max_eta_minutes: int | None = None, meals_only: bool = False, limit: Annotated[int, Field(ge=1, le=50)] = 20,
) -> SearchResult:
    return await commerce.search(
        user, query=query, cuisine=cuisine, max_price=max_price, min_spice=min_spice, max_spice=max_spice,
        min_rating=min_rating, max_eta_minutes=max_eta_minutes, meals_only=meals_only, limit=limit)


@router.get("/weather")
async def weather_now(user: User) -> weather.Weather | None:
    return await weather.today((await commerce.get_profile(pool(), user))["city"])


class CartEdit(BaseModel):
    dish_id: str
    quantity: int = 1
    set_quantity: bool = False
    replace_cart: bool = False
    max_total: int | None = Field(default=None, gt=0)


@router.get("/cart")
async def cart(user: User) -> Cart:
    return await commerce.view_cart(user)


@router.post("/cart")
async def edit_cart(body: CartEdit, user: User) -> Cart:
    return await commerce.add_to_cart(user, **body.model_dump())


# ---------------------------------------------------------------- orders

class Place(BaseModel):
    confirmation_id: str


@router.post("/orders/preview")
async def preview(user: User) -> Preview:
    return await commerce.preview_order(user)


@router.post("/orders", status_code=201)
async def place(body: Place, user: User) -> Order:
    return await commerce.place_order(user, body.confirmation_id)


@router.get("/orders")
async def orders(user: User) -> list[Order]:
    return await commerce.list_orders(user)


@router.get("/orders/{order_id}")
async def order(order_id: str, user: User) -> Order:
    return await commerce.get_order(user, order_id)


@router.post("/orders/{order_id}/cancel")
async def cancel(order_id: str, user: User) -> Order:
    return await commerce.cancel_order(user, order_id)


class Rating(BaseModel):
    stars: int = Field(ge=1, le=5)


@router.post("/orders/{order_id}/rating")
async def rate(order_id: str, body: Rating, user: User) -> Order:
    return await commerce.rate_order(user, order_id, body.stars)


@router.get("/orders/{order_id}/events")
async def order_events(order_id: str, user: User) -> StreamingResponse:
    """Live tracking. Sends the order whenever its status changes. The browser reconnects by itself after 50 s."""
    first = await commerce.get_order(user, order_id)

    async def events():
        current, until = first, time.monotonic() + 50
        yield f"retry: 1000\ndata: {current.model_dump_json()}\n\n"
        while time.monotonic() < until and current.status not in ("DELIVERED", "CANCELLED"):
            await asyncio.sleep(2)
            latest = await commerce.get_order(user, order_id)
            yield f"data: {latest.model_dump_json()}\n\n" if latest.status != current.status else ": still here\n\n"
            current = latest

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


# ---------------------------------------------------------------- group orders

class StartGroup(BaseModel):
    restaurant_id: str


class GroupDish(BaseModel):
    dish_id: str
    quantity: int = Field(ge=0, le=50)
    person: str | None = Field(default=None, description="Another person's dish. Only the host may take one out")


@router.post("/groups", status_code=201)
async def start_group(body: StartGroup, user: User) -> groups.Group:
    return await groups.start(user, body.restaurant_id)


@router.get("/groups/{code}/invite")
async def group_invite(code: str) -> groups.Invite:
    """The only group route without a login: it tells a friend what they are joining."""
    return await groups.invite(code)


@router.post("/groups/{code}/join")
async def join_group(code: str, user: User) -> groups.Group:
    return await groups.join(user, code)


@router.get("/groups/{code}")
async def group(code: str, user: User) -> groups.Group:
    return await groups.view(user, code)


@router.get("/groups/{code}/menu")
async def group_menu(code: str, user: User) -> Menu:
    return await groups.menu(user, code)


@router.post("/groups/{code}/dishes")
async def set_group_dish(code: str, body: GroupDish, user: User) -> groups.Group:
    return await groups.set_dish(user, code, body.dish_id, body.quantity, body.person)


@router.delete("/groups/{code}", status_code=204)
async def end_group(code: str, user: User) -> None:
    await groups.end(user, code)


# ---------------------------------------------------------------- Genie

class Say(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


@router.post("/genie")
async def say(body: Say, user: User) -> StreamingResponse:
    """Send Genie a message. Streams its tool calls, its words, then the full reply."""
    async def events():
        async for event in genie.chat(user, body.text):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@router.get("/genie")
async def genie_history(user: User) -> list[dict]:
    return await genie.history(user)


@router.delete("/genie", status_code=204)
async def new_chat(user: User) -> None:
    await genie.forget(user)
