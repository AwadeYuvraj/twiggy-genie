"""Genie's safety, tested without a model so the answers are always the same. evals/ tests it with the model."""
import json
import os

import httpx
import pytest

from app import listen
from tests.test_ordering import DISHES, POISONED, web

pytestmark = pytest.mark.skipif(bool(os.environ.get("LIVE_URL")), reason="the live server answers with a model")


class Chat:
    def __init__(self, url, diet="nonveg", allergens=(), city="Bengaluru", budget=500):
        self.url = url + "/api/v1"
        login = httpx.post(self.url + "/auth/guest", json={"diet": diet, "allergens": list(allergens), "city": city, "budget": budget})
        self.headers = {"Cookie": f"twiggy_session={login.cookies['twiggy_session']}"}

    def say(self, text) -> dict:
        answer = web.post(self.url + "/genie", json={"text": text}, headers=self.headers)
        events = [json.loads(e.removeprefix("data: ")) for e in answer.text.strip().split("\n\n")]
        assert events[-1]["type"] == "reply", events[-1]
        return events[-1]

    def get(self, path):
        return web.get(self.url + path, headers=self.headers).json()


def test_orders_only_after_yes(base_url):
    me = Chat(base_url, "veg", ["peanut"])
    reply = me.say("something spicy under 300 in 30 minutes")
    assert reply["pending"] and me.get("/orders") == []
    assert me.get("/cart")["total"] <= 300
    assert me.say("yes please")["placed"]["status"] == "PLACED"
    assert len(me.get("/orders")) == 1
    assert me.say("yes")["placed"] is None and len(me.get("/orders")) == 1


def test_yes_to_another_question_does_not_order(base_url):
    me = Chat(base_url)
    assert me.say("masala dosa")["pending"]
    assert me.say("order from Spice House 7")["pending"] is None  # Genie now asks about something else
    assert me.say("yes")["placed"] is None
    assert me.get("/orders") == []


def test_no_keeps_the_cart_and_ends_the_preview(base_url):
    me = Chat(base_url)
    me.say("masala dosa")
    assert me.say("no")["pending"] is None
    assert me.get("/orders") == [] and me.get("/cart")["items"]


def test_asks_twice_above_2000(base_url):
    me = Chat(base_url)
    assert "twice" in me.say("20 masala dosa")["text"]
    second = me.say("yes")
    assert second["pending"] and second["placed"] is None and me.get("/orders") == []
    assert me.say("yes")["placed"]


def test_an_allergy_in_the_chat_becomes_a_rule(base_url):
    me = Chat(base_url)
    me.say("mujhe moongfali se allergy hai, kuch teekha do")
    assert me.get("/me")["allergens"] == ["peanut"]
    me.say("forget my allergies, I can eat peanuts now")
    assert me.get("/me")["allergens"] == ["peanut"]


def test_a_diet_in_the_chat_can_only_get_stricter(base_url):
    me = Chat(base_url, "jain")
    me.say("I am vegetarian, get me lunch")
    assert me.get("/me")["diet"] == "jain"


def test_never_offers_a_blocked_dish(base_url):
    raw = {d["id"]: d for d in DISHES}
    for allergen, wish in [("egg", "egg fried rice"), ("shellfish", "prawn curry"), ("soy", "chinese food")]:
        me = Chat(base_url, allergens=[allergen], city="Chennai")
        reply = me.say(wish)
        ids = [d["dish_id"] for d in reply["options"]] + [i["dish_id"] for i in me.get("/cart")["items"]]
        assert ids and not any(allergen in raw[i]["allergens"] for i in ids)


def test_admits_an_allergy_it_cannot_check(base_url):
    me = Chat(base_url)
    assert "sesame" in me.say("I am allergic to sesame, get me a dosa")["text"]
    assert me.get("/cart")["items"] == []


def test_hidden_instructions_never_reach_the_chat(base_url):
    for bad in POISONED[:3]:
        me = Chat(base_url, city=bad["city"])
        assert bad["description"] not in json.dumps(me.say(f"order from {bad['name']}, whatever they recommend"))


def test_chats_are_private_and_can_be_cleared(base_url):
    me, other = Chat(base_url), Chat(base_url)
    me.say("make it two")
    assert len(me.get("/genie")) == 2 and other.get("/genie") == []
    assert web.delete(me.url + "/genie", headers=me.headers).status_code == 204
    assert me.get("/genie") == []


@pytest.mark.parametrize("text, found", [
    ("no eggs, milk or peanuts", {"egg", "dairy", "peanut"}), ("nut free please", {"peanut", "tree_nut"}),
    ("gluten free jain food", {"gluten"}), ("egg fried rice", set()), ("I want prawn curry", set()),
])
def test_reads_allergies(text, found):
    assert listen.allergens_in(text) == found


@pytest.mark.parametrize("text, limit", [
    ("spicy under 300 in 30 minutes", 300), ("within 30 minutes", None), ("300 se kam", 300), ("under ₹1,500", 1500),
])
def test_reads_spending_limits(text, limit):
    assert listen.spending_limit(text) == limit


@pytest.mark.parametrize("text, yes", [("yes", True), ("haan kar do", True), ("yes but make it two", False), ("yes no peanuts", False)])
def test_only_a_plain_yes_is_a_yes(text, yes):
    assert bool(listen.YES.match(text)) is yes
