"""Twiggy's ordering rules. MCP tools, the REST API and Genie all go through here."""
from uuid import UUID

from pydantic import BaseModel, Field

from app.db import pool


class CartLine(BaseModel):
    dish_id: str
    name: str
    quantity: int
    price: int = Field(description="Price of one, in rupees")
    line_total: int


class Cart(BaseModel):
    restaurant_id: str | None = Field(description="A cart holds dishes from one restaurant")
    restaurant: str | None
    items: list[CartLine]
    total: int = Field(description="In rupees. There are no extra fees")


async def get_cart(user_id: UUID) -> Cart:
    rows = await pool().fetch(
        """select d.id as dish_id, d.name, i.quantity, d.price, d.price * i.quantity as line_total,
                  r.id as restaurant_id, r.name as restaurant
           from cart_items i join dishes d on d.id = i.dish_id join restaurants r on r.id = d.restaurant_id
           where i.user_id = $1 order by d.id, i.for_person""",
        user_id,
    )
    return Cart(
        restaurant_id=rows[0]["restaurant_id"] if rows else None,
        restaurant=rows[0]["restaurant"] if rows else None,
        items=[CartLine(**{k: row[k] for k in CartLine.model_fields}) for row in rows],
        total=sum(row["line_total"] for row in rows),
    )
