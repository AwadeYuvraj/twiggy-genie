"""What the API and the MCP tools return. The MCP output schemas are generated from these."""
from datetime import datetime

from pydantic import BaseModel, Field

from app.rules import Status


class Dish(BaseModel):
    dish_id: str
    name: str
    restaurant_id: str
    restaurant: str
    cuisine: str
    price: int = Field(description="Rupees")
    veg_type: str
    jain_friendly: bool
    spice_level: int = Field(description="0 (none) to 5 (very hot)")
    allergens: list[str]
    rating: float
    prep_minutes: int
    eta_minutes: int = Field(description="Preparation plus travel to the user")
    blocked: str | None = Field(default=None, description="Why this user cannot order it. Null means it is safe for them")


class Restaurant(BaseModel):
    restaurant_id: str
    name: str
    city: str
    cuisine: str
    rating: float
    price_band: int
    is_open: bool
    open_hours: str
    distance_km: float
    dishes_total: int
    dishes_that_fit: int = Field(description="Dishes that are safe for this user's diet and allergies")
    fastest_eta_minutes: int | None
    cheapest_price: int | None


class Step(BaseModel):
    rule: str
    left: int = Field(description="Dishes still in after this rule")
    safety: bool = Field(description="True for diet and allergy rules, which cannot be dropped")


class Catalog(BaseModel):
    """Everything in the user's city, so the website can filter without asking the server again."""
    restaurants: list[Restaurant]
    dishes: list[Dish]


class SearchResult(BaseModel):
    matches: int
    message: str
    narrowing: list[Step] = Field(description="How each rule narrowed the search, in order")
    restaurants: list[Restaurant]
    dishes: list[Dish]
    alternatives: list[Dish] = Field(default=[], description="Closest safe dishes, filled in only when nothing matched")


class Menu(BaseModel):
    restaurant: Restaurant
    dishes: list[Dish]


class CartLine(BaseModel):
    dish_id: str
    name: str
    veg_type: str
    quantity: int
    price: int = Field(description="Price of one, in rupees")
    line_total: int
    for_person: str = Field(default="", description="A friend in a group order. Empty for the user's own dishes")
    problem: str | None = Field(default=None, description="Why this line can no longer be ordered")


class Cart(BaseModel):
    restaurant_id: str | None = Field(description="A cart holds dishes from one restaurant")
    restaurant: str | None
    items: list[CartLine]
    total: int = Field(description="In rupees. There are no extra fees")
    max_total: int | None = Field(default=None, description="Spending limit the user gave for this order")
    group_code: str | None = Field(default=None, description="Set while friends can add dishes through a shared link")


class Preview(BaseModel):
    confirmation_id: str = Field(description="Pass to place_order, only after the user has agreed to this preview")
    expires_at: datetime
    cart: Cart
    address: str
    eta_minutes: int
    over_usual_budget: bool
    needs_second_yes: bool = Field(description="True above 2,000 rupees: place_order will ask for a second confirmation")


class OrderLine(BaseModel):
    dish_id: str
    name: str
    quantity: int
    price: int
    for_person: str = Field(default="", description="A friend in a group order")


class Order(BaseModel):
    order_id: str
    status: Status
    restaurant_id: str
    restaurant: str
    items: list[OrderLine]
    total: int
    address: str
    eta_minutes: int
    placed_at: datetime
    age_seconds: int = Field(description="Seconds since it was placed")
    can_cancel: bool
    stars: int | None = Field(default=None, description="The user's rating, 1 to 5")
