"""Genie without AI: used when no model is set up, or the free quota has run out. Same tools, simpler understanding."""
import re

NUMBERS = {"one": 1, "ek": 1, "two": 2, "do": 2, "three": 3, "teen": 3, "four": 4, "char": 4, "five": 5, "six": 6, "ten": 10}
ALIASES = {"biriyani": "biryani", "biryanis": "biryani", "pakora": "fry", "murgh": "chicken", "chawal": "rice", "dosas": "dosa"}
CUISINES = {
    "chinese": "Chinese", "dessert|sweet|meetha": "Desserts", "south indian": "South Indian", "north indian": "North Indian",
    "street food|snack|chaat": "Street Food", "seafood": "Seafood", "healthy": "Healthy",
}
DISH_WORDS = set("""aloo paratha bhel puri butter chicken chettinad kathi roll chilli paneer brownie chole bhature crab masala dabeli dal
makhani egg biryani fried rice fish fry fruit custard grilled bowl gulab jamun idli sambar jeera kadai kung pao lemon dosa medu
vada millet khichdi mutton mysore tikka salad pani pav bhaji chikki prawn curry quinoa rasmalai rava upma rogan josh schezwan
sprouts chaat hakka noodles manchurian thali""".split())


def quantity_in(text: str) -> int | None:
    text = re.sub(r"(under|below|within|less than|max|up ?to)\s*(rs\.?|₹)?\s*\d+|\d+\s*(min\w*|rupees|rs|se kam)", " ", text)
    match = re.search(r"\b(\d{1,2}|one|ek|two|three|teen|four|char|five|six|ten)\b|\b(do)\b(?=\s+\w)", text)
    word = match and (match[1] or match[2])
    return (NUMBERS.get(word) or int(word)) if word else None


WEATHER_FOOD = {"rain": "Street Food", "hot": "Healthy", "cold": "North Indian"}


async def rules_brain(text: str, cart: dict, limit: int | None, call, weather: str | None = None) -> str:
    """Returns what Genie says. `call(tool, args)` runs a tool; Genie previews the cart afterwards if it changed."""
    low = re.sub(r"[₹,?!.]", " ", text.lower())
    items = cart["items"]

    picked = re.search(r"\b(d\d{4})\b", low)  # a button in the chat names the exact dish
    if picked:
        result = await call("add_to_cart", {"dish_id": picked[1].upper(), "quantity": quantity_in(low.replace(picked[1], "")) or 1, "replace_cart": bool(items)})
        return result.get("message") or "Here is your order. Shall I place it?"
    if re.search(r"\bcancel\b", low):
        order = await call("cancel_order", {})
        return order.get("message") or f"Your {order['restaurant']} order is cancelled."
    if items and re.fullmatch(r"\s*(yes|ok|okay|sure|haan|order it|checkout)\s*", low):
        result = await call("preview_order", {})
        return result.get("message") or f"Here is your order from {cart['restaurant']}. Shall I place it?"
    if re.search(r"\b(where|track|status|kahan)\b", low):
        order = await call("track_order", {})
        return order.get("message") or f"Your {order['restaurant']} order is {order['status'].replace('_', ' ').lower()}."
    if re.search(r"\b(usual|same as last|last order|phir se)\b", low):
        orders = (await call("past_orders", {}))["orders"]
        if not orders:
            return "You have no past order to repeat yet. What would you like?"
        for i, line in enumerate(orders[0]["items"]):
            result = await call("add_to_cart", {"dish_id": line["dish_id"], "quantity": line["quantity"], "set_quantity": True, "replace_cart": i == 0})
            if "error" in result:
                return result["message"]
        return f"Your usual from {orders[0]['restaurant']}, checked again against your rules. Shall I order it?"

    amount = quantity_in(low)
    if re.search(r"\bmake (it|that|them)\b|\bkar do\b", low) and amount:
        if not items:
            return "Which dish? Your cart is empty. Tell me a dish, or a mood such as something spicy."
        result = await call("add_to_cart", {"dish_id": items[-1]["dish_id"], "quantity": amount, "set_quantity": True})
        return result.get("message") or f"Now {amount} × {items[-1]['name']}. Shall I order it?"
    if items and re.search(r"\b(remove|delete|hata)\b", low):
        line = next((x for x in items if any(w in low for w in x["name"].lower().split() if len(w) > 3)), None)
        if not line:
            return "Which dish should I remove?"
        await call("add_to_cart", {"dish_id": line["dish_id"], "quantity": 0, "set_quantity": True})
        return f"Removed {line['name']}."
    if items and re.search(r"less spicy|milder|kam teekh", low):
        line = items[-1]
        menu = await call("get_menu", {"restaurant_id": cart["restaurant_id"]})
        spice = next((d["spice_level"] for d in menu["dishes"] if d["dish_id"] == line["dish_id"]), 5)
        milder = [d for d in menu["dishes"] if d["spice_level"] < spice and not d["blocked"]]
        # Keep to the same kind of dish when there is one: a milder biryani for a biryani
        kind = re.sub(r" \(.*", "", line["name"]).split()[-1]
        milder = [d for d in milder if kind in d["name"]] or milder
        if not milder:
            return f"{cart['restaurant']} has nothing milder that fits your rules. Your cart is unchanged."
        best = max(milder, key=lambda d: d["rating"])
        await call("add_to_cart", {"dish_id": line["dish_id"], "quantity": 0, "set_quantity": True})
        await call("add_to_cart", {"dish_id": best["dish_id"], "quantity": line["quantity"]})
        return f"Swapped {line['name']} for {best['name']}, spice {best['spice_level']} instead of {spice}. Shall I order it?"

    wish: dict = {}
    named = re.search(r"\bfrom ([A-Z][\w']*(?: [A-Z\d][\w']*)*)", text)
    if named:
        wish["query"] = named[1]
    else:
        # Take out what must be avoided first, so "no egg" is not a wish for egg
        want = re.sub(r"\b(no|without|avoid|bina|allergic to|allergy to)\s+(any\s+)?\w+|\b\w+[ -](free|allergy)\b", " ", low)
        words = [ALIASES.get(w, w) for w in re.findall(r"[a-z]+", want)]
        words = [w if w in DISH_WORDS else w.removesuffix("s") for w in words]
        dish = " ".join(dict.fromkeys(w for w in words if w in DISH_WORDS))
        kitchen = next((name for pattern, name in CUISINES.items() if re.search(rf"\b({pattern})", low)), None)
        if dish and dish != "chaat":
            wish["query"] = dish
        elif kitchen:
            wish["cuisine"] = kitchen
        elif weather:
            wish |= {"cuisine": WEATHER_FOOD[weather]} if weather in WEATHER_FOOD else {"meals_only": True}
    if re.search(r"not spicy|\bmild\b|\blight\b", low):
        wish["max_spice"] = 2
    elif re.search(r"spicy|teekh", low):
        wish["min_spice"] = 3
    minutes = re.search(r"(\d{1,3})\s*min", low)
    if minutes:
        wish["max_eta_minutes"] = int(minutes[1])
    if re.search(r"\b(top|best|highly)[ -]rated\b", low):
        wish["min_rating"] = 4.5
    food = re.search(r"\b(lunch|dinner|breakfast|meal|khana|food)\b", low)
    if not wish and not (food and (limit or re.search(r"\bjain|veg|free|without|no\b", low))):
        return "Happy to pick. One thing first: do you want a full meal, a snack or something sweet?"
    if "query" not in wish and "cuisine" not in wish:
        wish["meals_only"] = True

    people = re.search(r"\bfor (two|three|four|\d+)\b", low)
    amount = (NUMBERS.get(people[1]) or int(people[1])) if people else amount or 1
    if limit:
        wish["max_price"] = limit // amount
    found = await call("search_restaurants", wish)
    if not found["dishes"]:
        near = re.search(r"Did they mean (.+?) \(", found["message"])
        if near:
            return f"I could not find {wish['query']}. Did you mean {near[1]}?"
        others = " or ".join(f"{d['name']} from {d['restaurant']}" for d in found["alternatives"][:2])
        return "Nothing fits all of that and your food rules." + (f" The closest is {others}. Would you like one of these?" if others else "")
    dish = found["dishes"][0]
    result = await call("add_to_cart", {"dish_id": dish["dish_id"], "quantity": amount, "replace_cart": bool(items)})
    if "error" in result:
        return result["message"]
    return f"{dish['name']} from {dish['restaurant']}{f', {amount} of them' if amount > 1 else ''}. Shall I order it?"
