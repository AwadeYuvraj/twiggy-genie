"""Login and the REST API the website uses."""
import json
import re
import secrets
import ssl
from pathlib import Path

import httpx

TLS = ssl.create_default_context()
PROFILE = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}


def browser(url: str) -> httpx.Client:
    return httpx.Client(base_url=url + "/api/v1", verify=TLS, timeout=30)


def keep_cookie(client: httpx.Client, reply: httpx.Response) -> str:
    """The cookie is marked Secure, so a test over plain http has to pass it on by hand."""
    header = reply.headers["set-cookie"]
    assert "HttpOnly" in header and "Secure" in header and "samesite=lax" in header.lower()
    client.headers["cookie"] = header.split(";")[0]
    return header


def test_sign_up_log_in_and_log_out(base_url):
    email, password = f"{secrets.token_hex(6)}@example.com", secrets.token_urlsafe(12)
    me = browser(base_url)
    body = {"email": email, "password": password, "name": "Asha", "profile": PROFILE}
    keep_cookie(me, me.post("/auth/signup", json=body))
    assert me.get("/me").json()["name"] == "Asha"
    assert me.post("/auth/signup", json=body).status_code == 409
    me.post("/auth/logout")
    assert me.get("/me").status_code == 401

    again = browser(base_url)
    assert again.post("/auth/login", json={"email": email, "password": "wrong"}).status_code == 401
    assert again.post("/auth/login", json={"email": "nobody@example.com", "password": password}).status_code == 401
    keep_cookie(again, again.post("/auth/login", json={"email": email.upper(), "password": password}))
    assert again.get("/me").json()["email"] == email


def test_everything_personal_needs_a_login(base_url):
    for path in ("/me", "/cart", "/orders", "/catalog", "/search"):
        assert browser(base_url).get(path).status_code == 401


def member(url: str, name: str = "Asha", **rules) -> httpx.Client:
    me = browser(url)
    body = {"email": f"{secrets.token_hex(6)}@example.com", "password": secrets.token_urlsafe(12), "name": name, "profile": {**PROFILE, **rules}}
    keep_cookie(me, me.post("/auth/signup", json=body))
    return me


def test_order_and_follow_live_updates(base_url):
    me = member(base_url)
    city = me.get("/catalog").json()
    places = city["restaurants"]
    assert len(places) == 20 and len(city["dishes"]) == 500 and any(not r["is_open"] for r in places)
    found = me.get("/search", params={"query": "dosa", "limit": 5}).json()["dishes"][0]
    assert me.post("/cart", json={"dish_id": found["dish_id"]}).status_code == 200
    preview = me.post("/orders/preview").json()
    order = me.post("/orders", json={"confirmation_id": preview["confirmation_id"]}).json()
    with me.stream("GET", f"/orders/{order['order_id']}/events") as live:
        line = next(line for line in live.iter_lines() if line.startswith("data:"))
    assert '"PLACED"' in line
    assert me.post(f"/orders/{order['order_id']}/cancel").json()["status"] == "CANCELLED"


def test_profile_change_cancels_an_open_preview(base_url):
    me = member(base_url, diet="nonveg", allergens=[])
    dairy = next(d for d in me.get("/search", params={"query": "paneer", "limit": 50}).json()["dishes"] if "dairy" in d["allergens"])
    me.post("/cart", json={"dish_id": dairy["dish_id"]})
    preview = me.post("/orders/preview").json()
    edit = {**PROFILE, "allergens": ["dairy"], "name": "Asha", "address": "12 MG Road"}
    assert me.put("/me", json=edit).json()["address"] == "12 MG Road"
    assert me.post("/orders", json={"confirmation_id": preview["confirmation_id"]}).json()["error"] == "CONFIRMATION_INVALID"
    assert me.post("/orders/preview").json()["error"] == "ALLERGEN_BLOCKED"
    assert "dairy" in me.get("/cart").json()["items"][0]["problem"]


def test_assistant_token_from_the_website_works_and_replaces_the_old_one(base_url):
    me = browser(base_url)
    keep_cookie(me, me.post("/auth/guest", json=PROFILE))
    old, new = (me.post("/mcp-token").json()["token"] for _ in range(2))
    ask = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    status = [httpx.post(base_url + "/mcp", json=ask, verify=TLS, headers={
        "Authorization": f"Bearer {t}", "Accept": "application/json, text/event-stream"}).status_code for t in (old, new)]
    assert status == [401, 200]


def test_home_page_and_its_files_load(base_url):
    web = httpx.Client(base_url=base_url, verify=TLS, timeout=30)
    page = web.get("/")
    assert page.status_code == 200 and "<title>Twiggy Genie</title>" in page.text
    files = re.findall(r'(?:src|href)="(/assets/[^"]+)"', page.text)
    assert len(files) >= 2 and all(web.get(f).status_code == 200 for f in files)
    assert web.get("/assets/food/veg-thali.webp").headers["content-type"] == "image/webp"


def test_every_dish_has_a_photo_with_a_credit():
    food = Path("app/website/assets/food")
    names = {re.sub(r" \(.*", "", d["name"]) for d in json.loads(Path("data/dishes.json").read_text("utf8"))}
    credits = (food / "credits.html").read_text("utf8")
    for name in names:
        file = name.lower().replace(" ", "-")
        assert (food / f"{file}.webp").exists() and (food / f"{file}-small.webp").exists(), name
        assert f"<td>{name}</td>" in credits
