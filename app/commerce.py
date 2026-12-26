"""Twiggy's ordering service. MCP tools, the REST API and Genie all go through here, so no path skips a rule."""
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

import asyncpg
from pydantic import TypeAdapter

from app.db import pool
from app.models import Cart, CartLine, Catalog, Dish, Menu, Order, OrderLine, Preview, Restaurant, SearchResult, Step
from app.rules import (
    CONFIRMATION_SECONDS, DIET_NAMES, SECOND_YES_ABOVE, blocked_reason, distance_km, eta_minutes, order_status,
)


class CommerceError(Exception):
    """A refusal with a code a program can act on and a message a person can read."""

    def __init__(self, code: str, message: str, **details):
        super().__init__(message)
        self.code, self.message, self.details = code, message, details

    def as_dict(self) -> dict:
        return {"error": self.code, "message": self.message, **self.details}


# The restaurant description is untrusted text and is deliberately never selected.
DISH_SQL = """
    select d.id, d.name, d.veg_type::text, d.jain_friendly, d.spice_level, d.allergens, d.price, d.prep_minutes,
           d.rating, r.id as restaurant_id, r.name as restaurant, r.cuisine, r.city, r.lat, r.lng, r.is_open,
           r.open_hours, r.price_band, r.rating as restaurant_rating
    from dishes d join restaurants r on r.id = d.restaurant_id
"""


async def get_profile(db, user_id: UUID) -> asyncpg.Record:
    row = await db.fetchrow("select *, diet::text as diet from profiles where user_id = $1", user_id)
    if row is None:
        raise CommerceError("NO_PROFILE", "This user has no profile.")
    return row


async def require_account(db, user_id: UUID) -> None:
    """Website guests may look around and fill a cart. Ordering needs an account."""
    if await db.fetchval("select guest from users where id = $1", user_id):
        raise CommerceError("ACCOUNT_REQUIRED", "Create a free account or log in to order. Your cart is saved.")


def _eta(row, profile) -> int:
    return eta_minutes(row["prep_minutes"], distance_km(profile["lat"], profile["lng"], row["lat"], row["lng"]))


def _blocked(row, profile) -> tuple[str, str] | None:
    return blocked_reason(row, profile["diet"], profile["allergens"])


def _dish(row, profile) -> Dish:
    blocked = _blocked(row, profile)
    return Dish(
        dish_id=row["id"], eta_minutes=_eta(row, profile), blocked=blocked[1] if blocked else None,
        **{k: row[k] for k in ("name", "restaurant_id", "restaurant", "cuisine", "price", "veg_type", "jain_friendly",
                               "spice_level", "allergens", "rating", "prep_minutes")},
    )


def _restaurants(rows, profile) -> list[Restaurant]:
    groups: dict[str, list] = {}
    for row in rows:
        groups.setdefault(row["restaurant_id"], []).append(row)
    result = []
    for restaurant_id, dishes in groups.items():
        first, safe = dishes[0], [d for d in dishes if not _blocked(d, profile)]
        result.append(Restaurant(
            restaurant_id=restaurant_id, name=first["restaurant"], city=first["city"], cuisine=first["cuisine"],
            rating=first["restaurant_rating"], price_band=first["price_band"], is_open=first["is_open"],
            open_hours=first["open_hours"],
            distance_km=round(distance_km(profile["lat"], profile["lng"], first["lat"], first["lng"]), 1),
            dishes_total=len(dishes), dishes_that_fit=len(safe),
            fastest_eta_minutes=min((_eta(d, profile) for d in safe), default=None),
            cheapest_price=min((d["price"] for d in safe), default=None),
        ))
    return result


# ---------------------------------------------------------------- search and menu

def _matches_text(row, text: str) -> bool:
    """Every word must be in one place. Mixed matching would call a chicken roll from Biryani Express a chicken biryani."""
    text, restaurant = text.lower().strip(), row["restaurant"].lower()
    if text in row["cuisine"].lower() or all(word in restaurant for word in text.split()):
        return True
    words = text.replace(restaurant, " ").replace(" from ", " ").split()  # "masala dosa from Sweet Corner 85"
    return all(word.removesuffix("s") in row["name"].lower() for word in words)


async def get_catalog(user_id: UUID) -> Catalog:
    """Every restaurant and dish in the user's city, open or not, marked with what this user cannot have."""
    async with pool().acquire() as db:
        profile = await get_profile(db, user_id)
        rows = await db.fetch(DISH_SQL + " where r.city = $1 order by d.id", profile["city"])
    return Catalog(restaurants=_restaurants(rows, profile), dishes=[_dish(row, profile) for row in rows])


async def search(
    user_id: UUID, *, query: str | None = None, cuisine: str | None = None, max_price: int | None = None,
    min_spice: int | None = None, max_spice: int | None = None, min_rating: float | None = None,
    max_eta_minutes: int | None = None, restaurant_id: str | None = None, meals_only: bool = False, limit: int = 10,
) -> SearchResult:
    """Search open restaurants in the user's city. Diet and allergy rules always apply."""
    async with pool().acquire() as db:
        profile = await get_profile(db, user_id)
        rows = await db.fetch(DISH_SQL + " where r.city = $1 and r.is_open order by d.id", profile["city"])

    left, steps = list(rows), [Step(rule=f"Open now in {profile['city']}", left=len(rows), safety=False)]

    def narrow(rule: str, keep, safety: bool = False) -> None:
        nonlocal left
        left = [row for row in left if keep(row)]
        steps.append(Step(rule=rule, left=len(left), safety=safety))

    diet, allergens = profile["diet"], profile["allergens"]
    if diet != "nonveg":
        narrow(DIET_NAMES[diet].capitalize(), lambda row: not blocked_reason(row, diet, []), safety=True)
    for allergen in allergens:
        narrow(f"No {allergen.replace('_', ' ')}", lambda row: not blocked_reason(row, "nonveg", [allergen]), safety=True)
    safe = left

    def soft_rules(text: str | None, kitchen: str | None) -> None:
        if restaurant_id:
            narrow(f"At {restaurant_id}", lambda row: row["restaurant_id"] == restaurant_id)
        if text:
            narrow(f"Matches “{text}”", lambda row: _matches_text(row, text))
        if kitchen:
            narrow(kitchen, lambda row: row["cuisine"].lower() == kitchen.lower())
        if meals_only:
            narrow("A meal, not a dessert", lambda row: row["cuisine"] != "Desserts")
        if min_spice is not None:
            narrow(f"Spice {min_spice} or more", lambda row: row["spice_level"] >= min_spice)
        if max_spice is not None:
            narrow(f"Spice {max_spice} or less", lambda row: row["spice_level"] <= max_spice)
        if min_rating is not None:
            narrow(f"Rated {min_rating} or more", lambda row: row["rating"] >= min_rating)
        if max_price is not None:
            narrow(f"Up to ₹{max_price:,}", lambda row: row["price"] <= max_price)
        if max_eta_minutes is not None:
            narrow(f"Within {max_eta_minutes} min", lambda row: _eta(row, profile) <= max_eta_minutes)

    soft_rules(query, cuisine)
    found, alternatives, story = left, [], steps
    message = f"{len(found)} dishes match."
    if not found:
        emptied = next(step.rule for step in steps if step.left == 0)
        message = f"Nothing matches. The rule that ruled out the last dishes: {emptied}."
        # Look again with a looser wish: one word of it, last word first because it names the dish ("paneer biryani"),
        # then none. Safety rules and limits stay.
        number = (query or "").split()[-1:]  # restaurant names end in a unique number
        near = next((row for row in rows if number and number[0].isdigit() and row["restaurant"].endswith(" " + number[0])), None)
        if near:
            message += f" No restaurant is called {query!r}. Did they mean {near['restaurant']} ({near['restaurant_id']})?"
        for text in [*(word for word in reversed((query or "").split()) if len(word) > 2), None]:
            left, steps = safe, []
            if text:  # the dish itself: "Biryani Express" selling sweets is no answer to a biryani
                left = [row for row in safe if text.lower().removesuffix("s") in row["name"].lower()]
            soft_rules(None, None)
            if left:
                alternatives = [_dish(row, profile) for row in _best(left, 3)]
                message += " The closest safe dishes are in alternatives."
                break
    return SearchResult(
        matches=len(found), message=message, narrowing=story,
        restaurants=sorted(_restaurants(found, profile), key=lambda r: -r.rating)[:limit],
        dishes=[_dish(row, profile) for row in _best(found, limit)], alternatives=alternatives,
    )


def _best(rows, limit: int) -> list:
    """Best rated first, then cheapest. Sizes of the same dish at the same place count once."""
    seen, result = set(), []
    for row in sorted(rows, key=lambda r: (-r["rating"], r["price"], r["id"])):
        key = (row["restaurant_id"], row["name"].split(" (")[0])
        if key not in seen:
            seen.add(key)
            result.append(row)
    return result[:limit]


async def get_menu(user_id: UUID, restaurant_id: str) -> Menu:
    async with pool().acquire() as db:
        profile = await get_profile(db, user_id)
        rows = await db.fetch(DISH_SQL + " where r.id = $1 order by d.id", restaurant_id.strip().upper())
    if not rows:
        raise CommerceError("UNKNOWN_RESTAURANT", f"No restaurant has the id {restaurant_id!r}.")
    return Menu(restaurant=_restaurants(rows, profile)[0], dishes=[_dish(row, profile) for row in rows])


# ---------------------------------------------------------------- cart

async def _cart_rows(db, user_id: UUID) -> list[asyncpg.Record]:
    return await db.fetch(
        "select x.*, i.quantity, i.for_person from cart_items i join (" + DISH_SQL + ") x on x.id = i.dish_id "
        "where i.user_id = $1 order by i.for_person, x.id", user_id)


async def _open_group(db, user_id: UUID):
    return await db.fetchrow("select code, restaurant_id from groups where host_id = $1 and order_id is null", user_id)


async def _eaters(db, profile, group) -> dict[str, asyncpg.Record]:
    """Whose rules apply to each line: the user's own, and in a group order each friend's."""
    friends = await db.fetch(
        """select m.name, p.allergens, p.diet::text as diet from group_members m join profiles p using (user_id)
           where m.code = $1""", group["code"]) if group else []
    return {"": profile, **{friend["name"]: friend for friend in friends}}


def _total(rows) -> int:
    return sum(row["price"] * row["quantity"] for row in rows)


def _problem(row, profile, eater) -> tuple[str, str] | None:
    """Why `eater` cannot have this dish delivered to `profile` now. Checked on add, on preview and again on place."""
    if row["city"] != profile["city"]:
        return ("OTHER_CITY", f"{row['restaurant']} is in {row['city']}, and this user is in {profile['city']}.")
    if not row["is_open"]:
        return ("RESTAURANT_CLOSED", f"{row['restaurant']} is closed and cannot take orders.")
    return _blocked(row, eater)


def _cart(rows, profile, eaters, max_total: int | None, group) -> Cart:
    lines = []
    for row in rows:
        problem = _problem(row, profile, eaters[row["for_person"]])
        lines.append(CartLine(
            dish_id=row["id"], name=row["name"], veg_type=row["veg_type"], quantity=row["quantity"],
            price=row["price"], line_total=row["price"] * row["quantity"],
            for_person=row["for_person"], problem=problem[1] if problem else None,
        ))
    return Cart(
        restaurant_id=rows[0]["restaurant_id"] if rows else None, restaurant=rows[0]["restaurant"] if rows else None,
        items=lines, total=_total(rows), max_total=max_total, group_code=group["code"] if group else None,
    )


async def view_cart(user_id: UUID) -> Cart:
    async with pool().acquire() as db:
        limit = await db.fetchval("select spend_limit from carts where user_id = $1", user_id)
        profile, group = await get_profile(db, user_id), await _open_group(db, user_id)
        return _cart(await _cart_rows(db, user_id), profile, await _eaters(db, profile, group), limit, group)


async def add_to_cart(
    user_id: UUID, dish_id: str, quantity: int = 1, *, set_quantity: bool = False,
    replace_cart: bool = False, max_total: int | None = None, person: str = "",
) -> Cart:
    """Add a dish, or with set_quantity make the amount exact (0 removes it). Any edit cancels open previews.

    `person` is a friend in the user's group order (app/groups.py), whose own rules then apply."""
    if not (0 if set_quantity else 1) <= quantity <= 50:
        raise CommerceError("BAD_QUANTITY", "Quantity must be from 1 to 50. To remove a dish, set its quantity to 0.")
    async with pool().acquire() as db, db.transaction():
        cart = await db.fetchrow("select * from carts where user_id = $1 for update", user_id)
        profile, group = await get_profile(db, user_id), await _open_group(db, user_id)
        eaters = await _eaters(db, profile, group)
        dish = await db.fetchrow(DISH_SQL + " where d.id = $1", dish_id.strip().upper())
        if dish is None:
            raise CommerceError("UNKNOWN_DISH", f"No dish has the id {dish_id!r}.")
        if quantity and person not in eaters:
            raise CommerceError("GROUP_ENDED", "This group order has just ended.")
        if quantity and (problem := _problem(dish, profile, eaters[person])):
            raise CommerceError(*problem)
        if quantity and group and group["restaurant_id"] != dish["restaurant_id"]:
            raise CommerceError("GROUP_OPEN", "A group order at another restaurant is open. Finish it or end it on the website first.")

        limit = cart["spend_limit"]
        if replace_cart:
            await db.execute("delete from cart_items where user_id = $1 and for_person = $2", user_id, person)
            limit = None
        elif quantity and cart["restaurant_id"] not in (None, dish["restaurant_id"]):
            raise CommerceError(
                "OTHER_RESTAURANT", "The cart already holds another restaurant's food. Ask the user, then pass "
                "replace_cart=true to empty it and start again.", cart_restaurant_id=cart["restaurant_id"])
        limit = max_total if max_total is not None else limit

        if quantity == 0:
            await db.execute("delete from cart_items where user_id = $1 and dish_id = $2 and for_person = $3", user_id, dish["id"], person)
        else:
            amount = await db.fetchval(
                """insert into cart_items (user_id, dish_id, quantity, for_person) values ($1, $2, $3, $5)
                   on conflict (user_id, dish_id, for_person) do update
                   set quantity = case when $4 then $3 else cart_items.quantity + $3 end
                   where case when $4 then $3 else cart_items.quantity + $3 end <= 50
                   returning quantity""",
                user_id, dish["id"], quantity, set_quantity, person)
            if amount is None:
                raise CommerceError("BAD_QUANTITY", "One dish can be ordered at most 50 times.")
        rows = await _cart_rows(db, user_id)
        if limit is not None and quantity and _total(rows) > limit:
            raise CommerceError(  # raising rolls the edit back, so the cart stays as it was
                "LIMIT_EXCEEDED", f"That makes ₹{_total(rows):,}, above the ₹{limit:,} limit for this order. "
                "The cart is unchanged.", max_total=limit, total=_total(rows))
        await db.execute(
            "update carts set version = version + 1, restaurant_id = $2, spend_limit = $3 where user_id = $1",
            user_id, rows[0]["restaurant_id"] if rows else None, limit if rows else None)
        return _cart(rows, profile, eaters, limit if rows else None, group)


# ---------------------------------------------------------------- preview and place

async def _checked_cart(db, user_id: UUID, profile, eaters, limit: int | None) -> list[asyncpg.Record]:
    rows = await _cart_rows(db, user_id)
    if not rows:
        raise CommerceError("EMPTY_CART", "The cart is empty.")
    for row in rows:
        if problem := _problem(row, profile, eaters[row["for_person"]]):
            raise CommerceError(*problem, dish_id=row["id"])
    if limit is not None and _total(rows) > limit:
        raise CommerceError("LIMIT_EXCEEDED", f"The cart is above the ₹{limit:,} limit for this order.")
    return rows


async def _new_confirmation(db, user_id: UUID, cart_version: int, profile_version: int, total: int, second: bool):
    confirmation_id = "cnf_" + secrets.token_urlsafe(18)
    expires_at = datetime.now(UTC) + timedelta(seconds=CONFIRMATION_SECONDS)
    await db.execute(
        """insert into confirmations (id, user_id, cart_version, profile_version, total, is_second_yes, expires_at)
           values ($1, $2, $3, $4, $5, $6, $7)""",
        confirmation_id, user_id, cart_version, profile_version, total, second, expires_at)
    return confirmation_id, expires_at


async def preview_order(user_id: UUID) -> Preview:
    async with pool().acquire() as db, db.transaction():
        cart = await db.fetchrow("select * from carts where user_id = $1 for update", user_id)
        profile, group = await get_profile(db, user_id), await _open_group(db, user_id)
        eaters = await _eaters(db, profile, group)
        rows = await _checked_cart(db, user_id, profile, eaters, cart["spend_limit"])
        total = _total(rows)
        confirmation_id, expires_at = await _new_confirmation(
            db, user_id, cart["version"], profile["version"], total, second=False)
    return Preview(
        confirmation_id=confirmation_id, expires_at=expires_at, cart=_cart(rows, profile, eaters, cart["spend_limit"], group),
        address=profile["address"], eta_minutes=max(_eta(row, profile) for row in rows),
        over_usual_budget=total > profile["budget"], needs_second_yes=total > SECOND_YES_ABOVE,
    )


async def place_order(user_id: UUID, confirmation_id: str) -> Order:
    """The only way an order is ever created. The confirmation is checked and used up in the same transaction."""
    async with pool().acquire() as db, db.transaction():
        await require_account(db, user_id)
        cart = await db.fetchrow("select * from carts where user_id = $1 for update", user_id)
        ticket = await db.fetchrow(
            "select * from confirmations where id = $1 and user_id = $2 for update", confirmation_id, user_id)
        profile = await get_profile(db, user_id)
        if ticket is None:
            raise CommerceError("CONFIRMATION_INVALID", "That confirmation id is not valid. Call preview_order first.")
        if ticket["used_at"]:
            raise CommerceError("CONFIRMATION_USED", "That confirmation id was already used. Preview again.")
        if ticket["expires_at"] <= datetime.now(UTC):
            raise CommerceError("CONFIRMATION_EXPIRED", "That preview expired after 5 minutes. Preview again.")
        if (ticket["cart_version"], ticket["profile_version"]) != (cart["version"], profile["version"]):
            raise CommerceError("CONFIRMATION_INVALID", "The cart or profile changed after that preview. Preview again.")
        group = await _open_group(db, user_id)
        rows = await _checked_cart(db, user_id, profile, await _eaters(db, profile, group), cart["spend_limit"])
        total = _total(rows)
        if total != ticket["total"]:
            raise CommerceError("CONFIRMATION_INVALID", "A price changed after that preview. Preview again.")

        await db.execute("update confirmations set used_at = now() where id = $1", confirmation_id)
        if total > SECOND_YES_ABOVE and not ticket["is_second_yes"]:
            second_id, _ = await _new_confirmation(
                db, user_id, cart["version"], profile["version"], total, second=True)
            order = None  # no raise in here: that would undo the two writes above
        else:
            order = await db.fetchrow(
                """insert into orders (user_id, restaurant_id, confirmation_id, total, address, eta_minutes)
                   values ($1, $2, $3, $4, $5, $6) returning id""",
                user_id, rows[0]["restaurant_id"], confirmation_id, total, profile["address"],
                max(_eta(row, profile) for row in rows))
            await db.executemany(
                "insert into order_items (order_id, dish_id, name, price, quantity, for_person) values ($1, $2, $3, $4, $5, $6)",
                [(order["id"], row["id"], row["name"], row["price"], row["quantity"], row["for_person"]) for row in rows])
            if group:  # the link now shows friends the delivery instead of the cart
                await db.execute("update groups set order_id = $2 where code = $1", group["code"], order["id"])
            await db.execute("delete from cart_items where user_id = $1", user_id)
            await db.execute(
                """update carts set version = version + 1, restaurant_id = null, spend_limit = null
                   where user_id = $1""", user_id)
    if order is None:
        raise CommerceError(
            "HIGH_VALUE_CONFIRMATION_REQUIRED",
            f"Not ordered yet. ₹{total:,} is above ₹{SECOND_YES_ABOVE:,}, so ask the user once more. "
            "If they agree again, call place_order with this new confirmation_id.",
            confirmation_id=second_id, total=total)
    return await get_order(user_id, str(order["id"]))


# ---------------------------------------------------------------- orders

ORDER_SQL = """
    select o.*, r.name as restaurant,
           (select json_agg(json_build_object('dish_id', i.dish_id, 'name', i.name, 'quantity', i.quantity,
                                              'price', i.price, 'for_person', i.for_person)
                            order by i.for_person, i.dish_id)
            from order_items i where i.order_id = o.id)::text as items
    from orders o join restaurants r on r.id = o.restaurant_id where o.user_id = $1
"""
ORDER_LINES = TypeAdapter(list[OrderLine])


def _order(row) -> Order:
    status = order_status(row["placed_at"], row["cancelled_at"])
    return Order(
        order_id=str(row["id"]), status=status, items=ORDER_LINES.validate_json(row["items"]),
        can_cancel=status in ("PLACED", "ACCEPTED"),
        age_seconds=int((datetime.now(UTC) - row["placed_at"]).total_seconds()),
        **{k: row[k] for k in ("restaurant_id", "restaurant", "total", "address", "eta_minutes", "placed_at", "stars")},
    )


async def list_orders(user_id: UUID, limit: int = 20) -> list[Order]:
    rows = await pool().fetch(ORDER_SQL + " order by o.placed_at desc limit $2", user_id, limit)
    return [_order(row) for row in rows]


async def get_order(user_id: UUID, order_id: str | None = None) -> Order:
    """One order, or the latest when no id is given."""
    if order_id is None:
        orders = await list_orders(user_id, 1)
        if not orders:
            raise CommerceError("UNKNOWN_ORDER", "This user has no orders yet.")
        return orders[0]
    try:
        row = await pool().fetchrow(ORDER_SQL + " and o.id = $2", user_id, UUID(order_id))
    except ValueError:
        row = None
    if row is None:
        raise CommerceError("UNKNOWN_ORDER", "This user has no order with that id.")
    return _order(row)


async def cancel_order(user_id: UUID, order_id: str | None = None) -> Order:
    order = await get_order(user_id, order_id)
    async with pool().acquire() as db, db.transaction():
        row = await db.fetchrow(
            "select placed_at, cancelled_at from orders where id = $1 for update", UUID(order.order_id))
        status = order_status(row["placed_at"], row["cancelled_at"])
        if status == "CANCELLED":
            raise CommerceError("ALREADY_CANCELLED", "That order is already cancelled.")
        if status not in ("PLACED", "ACCEPTED"):
            raise CommerceError("TOO_LATE", f"The order is {status}. It can be cancelled only before cooking starts.")
        await db.execute("update orders set cancelled_at = now() where id = $1", UUID(order.order_id))
    return await get_order(user_id, order.order_id)


async def rate_order(user_id: UUID, order_id: str, stars: int) -> Order:
    order = await get_order(user_id, order_id)
    if order.status != "DELIVERED":
        raise CommerceError("NOT_DELIVERED", "An order can be rated once it is delivered.")
    await pool().execute("update orders set stars = $2 where id = $1", UUID(order.order_id), stars)
    return await get_order(user_id, order.order_id)
