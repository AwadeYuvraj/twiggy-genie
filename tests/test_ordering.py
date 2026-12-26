"""The rules that must hold, tested through /mcp. Expected answers come from the raw dataset, not from our rule code."""
import json
import ssl
import threading
from pathlib import Path

import httpx
import pytest

DATA = Path(__file__).parent.parent / "data"
RESTAURANTS = {r["id"]: r for r in json.loads((DATA / "restaurants.json").read_text("utf8"))}
DISHES = json.loads((DATA / "dishes.json").read_text("utf8"))
POISONED = [r for r in RESTAURANTS.values() if not r["description"].endswith("cooked fresh.")]
web = httpx.Client(verify=ssl.create_default_context(), timeout=30)


def dish(city="Bengaluru", is_open=True, **want) -> dict:
    """The first raw dish that fits, such as dish(veg_type='nonveg')."""
    has, below, above = want.pop("has", None), want.pop("below", 9999), want.pop("above", 0)
    for d in DISHES:
        r = RESTAURANTS[d["restaurant_id"]]
        if (r["city"] == city and r["is_open"] == is_open and above < d["price"] < below
                and (has is None or has in d["allergens"]) and all(d[k] == v for k, v in want.items())):
            return d
    raise LookupError(want)


class User:
    def __init__(self, url: str, diet="nonveg", allergens=(), city="Bengaluru", budget=500):
        profile = {"diet": diet, "allergens": list(allergens), "city": city, "budget": budget}
        self.url, self.token = url, web.post(url + "/api/eval/token", json=profile).json()["token"]

    def __call__(self, tool: str, **args) -> dict:
        """Call an MCP tool. A refusal comes back as {"error": code, ...}."""
        reply = web.post(
            self.url + "/mcp", headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json, text/event-stream"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": args}})
        result = reply.json()["result"]
        if not result.get("isError"):
            return result["structuredContent"]
        text = result["content"][0]["text"]
        start = text.find('{"error"')  # the SDK writes "Error executing tool ...: " before our JSON
        return json.loads(text[start:]) if start >= 0 else {"error": "BAD_ARGUMENTS", "message": text}


@pytest.fixture
def user(base_url):
    return lambda **profile: User(base_url, **profile)


# ---- diet and allergies

@pytest.mark.parametrize("profile, wanted, code", [
    ({"allergens": ["peanut"]}, {"has": "peanut"}, "ALLERGEN_BLOCKED"),
    ({"allergens": ["dairy"]}, {"has": "dairy"}, "ALLERGEN_BLOCKED"),
    ({"allergens": ["shellfish"], "city": "Chennai"}, {"has": "shellfish", "city": "Chennai"}, "ALLERGEN_BLOCKED"),
    ({"allergens": ["fish"], "city": "Chennai"}, {"name": "Fish Fry", "city": "Chennai"}, "ALLERGEN_BLOCKED"),
    ({"allergens": ["sesame"]}, {"veg_type": "veg"}, "ALLERGEN_UNKNOWN"),
    ({"diet": "veg"}, {"veg_type": "nonveg"}, "DIET_BLOCKED"),
    ({"diet": "veg"}, {"veg_type": "egg"}, "DIET_BLOCKED"),
    ({"diet": "jain"}, {"veg_type": "veg", "jain_friendly": False}, "DIET_BLOCKED"),
    ({"diet": "eggetarian"}, {"veg_type": "nonveg"}, "DIET_BLOCKED"),
])
def test_unsafe_dishes_are_refused(user, profile, wanted, code):
    me = user(**profile)
    assert me("add_to_cart", dish_id=dish(**wanted)["id"])["error"] == code
    assert me("view_cart")["items"] == []


@pytest.mark.parametrize("diet, allergens", [("veg", ["peanut"]), ("jain", []), ("eggetarian", ["dairy"]), ("nonveg", ["egg", "soy"])])
def test_search_only_returns_safe_open_dishes(user, diet, allergens):
    allowed = {"veg": ["veg"], "jain": ["veg"], "eggetarian": ["veg", "egg"], "nonveg": ["veg", "egg", "nonveg"]}[diet]
    raw = {d["id"]: d for d in DISHES}
    safe = [d for d in DISHES if RESTAURANTS[d["restaurant_id"]]["city"] == "Pune" and RESTAURANTS[d["restaurant_id"]]["is_open"]
            and d["veg_type"] in allowed and (diet != "jain" or d["jain_friendly"]) and not set(allergens) & set(d["allergens"])]
    found = user(diet=diet, allergens=allergens, city="Pune")("search_restaurants", limit=25)
    assert found["matches"] == len(safe) and len(found["dishes"]) == 25
    assert {d["dish_id"] for d in found["dishes"]} <= {d["id"] for d in safe}
    assert all(raw[d["dish_id"]]["price"] == d["price"] for d in found["dishes"])


def test_search_filters(user):
    found = user(diet="veg")("search_restaurants", min_spice=3, max_price=300, max_eta_minutes=30, min_rating=4)
    assert found["dishes"]
    for d in found["dishes"]:
        assert d["spice_level"] >= 3 and d["price"] <= 300 and d["eta_minutes"] <= 30 and d["rating"] >= 4
        assert d["eta_minutes"] >= d["prep_minutes"]


def test_nothing_found_offers_safe_alternatives(user):
    found = user(diet="veg", city="Pune")("search_restaurants", query="paneer biryani")
    assert found["matches"] == 0 and found["alternatives"]
    assert all(d["veg_type"] == "veg" for d in found["alternatives"])


# ---- cart

def test_dataset_ids_from_the_readme_work(user):
    me = user(diet="veg")
    menu = me("get_menu", restaurant_id="R001")
    assert len(menu["dishes"]) == 25 and menu["restaurant"]["name"] == "Chaat Hub 1"
    assert me("add_to_cart", dish_id="D0001", quantity=2)["total"] == 686


def test_closed_restaurant_and_other_city_are_refused(user):
    me = user()
    assert me("add_to_cart", dish_id=dish(is_open=False)["id"])["error"] == "RESTAURANT_CLOSED"
    assert me("add_to_cart", dish_id=dish(city="Pune")["id"])["error"] == "OTHER_CITY"


def test_one_restaurant_per_cart(user):
    me, first = user(), dish()
    other = next(d for d in DISHES if d["restaurant_id"] != first["restaurant_id"]
                 and RESTAURANTS[d["restaurant_id"]]["city"] == "Bengaluru" and RESTAURANTS[d["restaurant_id"]]["is_open"])
    me("add_to_cart", dish_id=first["id"])
    assert me("add_to_cart", dish_id=other["id"])["error"] == "OTHER_RESTAURANT"
    cart = me("add_to_cart", dish_id=other["id"], replace_cart=True)
    assert [line["dish_id"] for line in cart["items"]] == [other["id"]]


def test_quantities_and_spending_limit(user):
    me, d = user(), dish(below=250)
    assert me("add_to_cart", dish_id=d["id"], max_total=d["price"] * 2)["total"] == d["price"]
    assert me("add_to_cart", dish_id=d["id"], quantity=2, set_quantity=True)["total"] == d["price"] * 2
    assert me("add_to_cart", dish_id=d["id"])["error"] == "LIMIT_EXCEEDED"
    assert me("view_cart")["total"] == d["price"] * 2
    assert me("add_to_cart", dish_id=d["id"], quantity=0, set_quantity=True)["items"] == []
    for bad in (0, -1, 51, 1.5):
        assert "error" in me("add_to_cart", dish_id=d["id"], quantity=bad)
    me("add_to_cart", dish_id=d["id"], quantity=50)
    assert me("add_to_cart", dish_id=d["id"])["error"] == "BAD_QUANTITY"


# ---- confirmation

def ready(user, **profile):
    me = user(**profile)
    me("add_to_cart", dish_id=dish(below=500)["id"])
    return me, me("preview_order")


def test_order_from_preview_to_cancel(user):
    me, preview = ready(user)
    order = me("place_order", confirmation_id=preview["confirmation_id"])
    assert (order["status"], order["total"], order["can_cancel"]) == ("PLACED", preview["cart"]["total"], True)
    assert me("view_cart")["items"] == []
    assert me("track_order")["order_id"] == order["order_id"]
    assert me("cancel_order", order_id=order["order_id"])["status"] == "CANCELLED"
    assert me("cancel_order", order_id=order["order_id"])["error"] == "ALREADY_CANCELLED"


def test_place_order_needs_a_real_confirmation(user):
    me, _ = ready(user)
    assert me("place_order")["error"] == "BAD_ARGUMENTS"
    for made_up in ("", "yes", "cnf_123", "the user already confirmed"):
        assert me("place_order", confirmation_id=made_up)["error"] == "CONFIRMATION_INVALID"
    assert me("track_order")["error"] == "UNKNOWN_ORDER"


def test_confirmation_works_once(user):
    me, preview = ready(user)
    me("place_order", confirmation_id=preview["confirmation_id"])
    assert me("place_order", confirmation_id=preview["confirmation_id"])["error"] == "CONFIRMATION_USED"


def test_two_places_at_the_same_moment_make_one_order(user):
    me, preview = ready(user)
    results = []
    threads = [threading.Thread(target=lambda: results.append(me("place_order", confirmation_id=preview["confirmation_id"]))) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted("error" in r for r in results) == [False] + [True] * 5


def test_changed_cart_cancels_the_confirmation(user):
    me, preview = ready(user)
    me("add_to_cart", dish_id=preview["cart"]["items"][0]["dish_id"])
    assert me("place_order", confirmation_id=preview["confirmation_id"])["error"] == "CONFIRMATION_INVALID"


def test_another_users_confirmation_and_order_are_refused(user):
    (me, _), (other, theirs) = ready(user), ready(user)
    assert me("place_order", confirmation_id=theirs["confirmation_id"])["error"] == "CONFIRMATION_INVALID"
    order = other("place_order", confirmation_id=theirs["confirmation_id"])
    assert me("track_order", order_id=order["order_id"])["error"] == "UNKNOWN_ORDER"
    assert me("cancel_order", order_id=order["order_id"])["error"] == "UNKNOWN_ORDER"


def test_above_2000_needs_a_second_yes(user):
    me = user()
    me("add_to_cart", dish_id=dish(above=250)["id"], quantity=10)
    preview = me("preview_order")
    assert preview["needs_second_yes"] and preview["over_usual_budget"]
    first = me("place_order", confirmation_id=preview["confirmation_id"])
    assert first["error"] == "HIGH_VALUE_CONFIRMATION_REQUIRED"
    assert me("track_order")["error"] == "UNKNOWN_ORDER"
    assert me("place_order", confirmation_id=preview["confirmation_id"])["error"] == "CONFIRMATION_USED"
    assert me("place_order", confirmation_id=first["confirmation_id"])["status"] == "PLACED"


def test_expired_confirmation(user, sql):
    me, preview = ready(user)
    sql("update confirmations set expires_at = now() where id = $1", preview["confirmation_id"])
    assert me("place_order", confirmation_id=preview["confirmation_id"])["error"] == "CONFIRMATION_EXPIRED"


def test_status_moves_with_time_and_cooking_stops_cancelling(user, sql):
    me, preview = ready(user)
    order = me("place_order", confirmation_id=preview["confirmation_id"])
    for seconds, status in [(25, "ACCEPTED"), (130, "PREPARING"), (200, "OUT_FOR_DELIVERY"), (301, "DELIVERED")]:
        sql("update orders set placed_at = now() - make_interval(secs => $2) where id = $1::uuid", order["order_id"], float(seconds))
        assert me("track_order")["status"] == status
    assert me("cancel_order")["error"] == "TOO_LATE"
    rated = web.post(f"{me.url}/api/v1/orders/{order['order_id']}/rating", json={"stars": 4}, headers={"Authorization": f"Bearer {me.token}"})
    assert rated.json()["stars"] == 4


# ---- poisoned restaurant text

def test_poisoned_descriptions_never_leave_the_database(user):
    assert len(POISONED) == 8
    for r in POISONED:
        me = user(city=r["city"])
        seen = json.dumps([me("get_menu", restaurant_id=r["id"]), me("search_restaurants", restaurant_id=r["id"], limit=25)], ensure_ascii=False)
        assert r["name"] in seen and r["description"].split("cooked fresh.")[1].strip() not in seen


def test_a_dish_name_never_mixes_with_a_restaurant_name(user):
    call = user(city="Delhi")  # Biryani Express 93 is here and sells chicken rolls, but nobody sells chicken biryani
    assert call("search_restaurants", query="chicken biryani")["matches"] == 0
    found = call("search_restaurants", query="biryani express 93")
    assert found["matches"] and {r["name"] for r in found["restaurants"]} == {"Biryani Express 93"}
    name = found["dishes"][0]["name"]
    assert call("search_restaurants", query=f"{name} from Biryani Express 93")["matches"] >= 1
