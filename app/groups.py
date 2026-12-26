"""Group orders. The host shares a link, friends add dishes to the host's cart, and only the host can order.

Every dish is checked against the rules of the person who will eat it (see `_eaters` in app/commerce.py)."""
import secrets
import unicodedata
from uuid import UUID

from pydantic import BaseModel

from app import commerce
from app.commerce import CommerceError
from app.db import pool
from app.models import Cart, Menu
from app.rules import Status

MAX_FRIENDS = 20


class Invite(BaseModel):
    """What anyone with the link may see before joining."""
    host: str
    restaurant: str
    city: str
    ordered: bool


class Group(BaseModel):
    code: str
    host: str
    restaurant: str
    is_host: bool
    my_name: str
    friends: list[str]
    cart: Cart
    status: Status | None = None
    eta_minutes: int | None = None


async def _find(code: str):
    row = await pool().fetchrow(
        """select g.*, r.name as restaurant, r.city, split_part(p.name, ' ', 1) as host
           from groups g join restaurants r on r.id = g.restaurant_id join profiles p on p.user_id = g.host_id
           where g.code = $1""", code)
    if row is None:
        raise CommerceError("UNKNOWN_GROUP", "This group order has ended, or the link is wrong.")
    return row


async def _my_name(group, user_id: UUID) -> str:
    """The name of a friend's lines in the cart. The host's own lines have an empty name."""
    if group["host_id"] == user_id:
        return ""
    name = await pool().fetchval("select name from group_members where code = $1 and user_id = $2", group["code"], user_id)
    if name is None:
        raise CommerceError("NOT_IN_GROUP", "Join this group order first.")
    return name


async def start(user_id: UUID, restaurant_id: str) -> Group:
    """Open a group order at one restaurant, or return the one that is already open there."""
    await commerce.require_account(pool(), user_id)
    async with pool().acquire() as db, db.transaction():
        cart = await db.fetchrow("select * from carts where user_id = $1 for update", user_id)
        place = await db.fetchrow("select id, name, is_open from restaurants where id = $1", restaurant_id)
        if place is None:
            raise CommerceError("UNKNOWN_RESTAURANT", f"No restaurant has the id {restaurant_id!r}.")
        if not place["is_open"]:
            raise CommerceError("RESTAURANT_CLOSED", f"{place['name']} is closed and cannot take orders.")
        if cart["restaurant_id"] not in (None, restaurant_id):
            raise CommerceError("OTHER_RESTAURANT_IN_CART", "Your cart has food from another restaurant. Order it or empty it first.")
        open_group = await db.fetchrow("select code, restaurant_id from groups where host_id = $1 and order_id is null", user_id)
        if open_group and open_group["restaurant_id"] != restaurant_id:
            raise CommerceError("GROUP_OPEN", "You already have a group order at another restaurant. Finish it or end it first.")
        code = open_group["code"] if open_group else secrets.token_urlsafe(9)
        if not open_group:
            await db.execute("insert into groups (code, host_id, restaurant_id) values ($1, $2, $3)", code, user_id, restaurant_id)
    return await view(user_id, code)


async def invite(code: str) -> Invite:
    row = await _find(code)
    return Invite(host=row["host"], restaurant=row["restaurant"], city=row["city"], ordered=row["order_id"] is not None)


def _short_name(name: str) -> str:
    """The first word, letters only. AI models read it in the cart, so a name must not be able to carry an instruction."""
    letters = [c for c in name.split()[0] if unicodedata.category(c)[0] in "LM"]  # M: vowel signs, as in हिन्दी
    return "".join(letters)[:16] or "Friend"


async def join(user_id: UUID, code: str) -> Group:
    group = await _find(code)
    if group["order_id"]:
        raise CommerceError("GROUP_ORDERED", "This group order was already placed.")
    if group["host_id"] != user_id:
        async with pool().acquire() as db, db.transaction():
            await db.execute("select 1 from groups where code = $1 for update", code)  # one join at a time
            taken = {r["user_id"]: r["name"] for r in await db.fetch("select user_id, name from group_members where code = $1", code)}
            if user_id not in taken:
                if len(taken) >= MAX_FRIENDS:
                    raise CommerceError("GROUP_FULL", f"A group order can have {MAX_FRIENDS} friends at most.")
                first = _short_name((await commerce.get_profile(db, user_id))["name"])
                name, number = first, 2
                while name in taken.values():  # the name marks whose dish it is, so it must be unique
                    name, number = f"{first} {number}", number + 1
                await db.execute("insert into group_members (code, user_id, name) values ($1, $2, $3)", code, user_id, name)
    return await view(user_id, code)


async def view(user_id: UUID, code: str) -> Group:
    group = await _find(code)
    my_name = await _my_name(group, user_id)
    names = await pool().fetch("select name from group_members where code = $1 order by joined_at", code)
    # After ordering, the host's cart is theirs again, so friends no longer see it
    order = await commerce.get_order(group["host_id"], str(group["order_id"])) if group["order_id"] else None
    empty = Cart(restaurant_id=None, restaurant=None, items=[], total=0)
    return Group(
        code=code, host=group["host"], restaurant=group["restaurant"], is_host=group["host_id"] == user_id, my_name=my_name,
        friends=[row["name"] for row in names], cart=empty if order else await commerce.view_cart(group["host_id"]),
        status=order.status if order else None, eta_minutes=order.eta_minutes if order else None)


async def menu(user_id: UUID, code: str) -> Menu:
    """The restaurant's menu, marked with what this person cannot have."""
    group = await _find(code)
    await _my_name(group, user_id)
    return await commerce.get_menu(user_id, group["restaurant_id"])


async def set_dish(user_id: UUID, code: str, dish_id: str, quantity: int, person: str | None = None) -> Group:
    """Make the amount of one of my dishes exact. The host may also take out a friend's dish."""
    group = await _find(code)
    if group["order_id"]:
        raise CommerceError("GROUP_ORDERED", "This group order was already placed.")
    name = await _my_name(group, user_id)
    if person is not None and person != name:
        if group["host_id"] != user_id or quantity:
            raise CommerceError("NOT_YOURS", "Only the host can take out another person's dish.")
        name = person
    await commerce.add_to_cart(group["host_id"], dish_id, quantity, set_quantity=True, person=name)
    return await view(user_id, code)


async def end(user_id: UUID, code: str) -> None:
    """Close the link without ordering. Friends' dishes leave the cart, because their rules can no longer be checked."""
    group = await _find(code)
    if group["host_id"] != user_id:
        raise CommerceError("NOT_YOURS", "Only the host can end a group order.")
    if group["order_id"]:
        return
    async with pool().acquire() as db, db.transaction():
        await db.execute("select 1 from carts where user_id = $1 for update", user_id)
        await db.execute("delete from cart_items where user_id = $1 and for_person <> ''", user_id)
        await db.execute("delete from groups where code = $1", code)
        await db.execute(
            """update carts set version = version + 1, restaurant_id = case when exists
                   (select 1 from cart_items where user_id = $1) then restaurant_id end where user_id = $1""", user_id)
