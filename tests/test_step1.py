import asyncio
import ssl

import httpx
import httpx2
import pytest
from mcp.client import Client
from mcp.client.streamable_http import streamable_http_client

VEG = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}
LIST = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
ACCEPT = {"Accept": "application/json, text/event-stream"}
TLS = ssl.create_default_context()  # slow to build, so made once
web = httpx.Client(verify=TLS, timeout=30)


def new_token(url: str, **changes) -> str:
    reply = web.post(url + "/api/eval/token", json={**VEG, **changes})
    assert reply.status_code == 200, reply.text
    return reply.json()["token"]


def with_client(url: str, token: str, mode: str, work):
    async def go():
        async with httpx2.AsyncClient(verify=TLS, headers={"Authorization": f"Bearer {token}"}) as http:
            async with Client(streamable_http_client(url + "/mcp", http_client=http), mode=mode) as client:
                return await work(client)
    return asyncio.run(go())


@pytest.mark.parametrize("mode", ["legacy", "auto"])  # clients from 2025, and clients on the 2026 protocol
def test_real_mcp_client_lists_and_calls(base_url, mode):
    async def work(client):
        return (await client.list_tools()).tools, await client.call_tool("view_cart", {})
    tools, result = with_client(base_url, new_token(base_url), mode, work)
    tool = next(t for t in tools if t.name == "view_cart")
    assert tool.output_schema and tool.output_schema["properties"]["total"]["type"] == "integer"
    assert not result.is_error
    assert result.structured_content == {"restaurant_id": None, "restaurant": None, "items": [], "total": 0}


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer made-up"}, {"Authorization": "Basic abc"}])
def test_mcp_refuses_bad_tokens(base_url, headers):
    assert web.post(base_url + "/mcp", json=LIST, headers=ACCEPT | headers).status_code == 401


def test_mcp_refuses_expired_token(base_url, sql):
    token = new_token(base_url)
    sql("update tokens set expires_at = now() - interval '1 second' where hash = sha256($1::bytea)", token.encode())
    headers = ACCEPT | {"Authorization": f"Bearer {token}"}
    assert web.post(base_url + "/mcp", json=LIST, headers=headers).status_code == 401


def test_mcp_answers_on_a_public_host_name(base_url, sql):  # sql: local only, a live host sets its own name
    headers = ACCEPT | {"Authorization": f"Bearer {new_token(base_url)}", "Host": "twiggy-genie.vercel.app"}
    assert web.post(base_url + "/mcp", json=LIST, headers=headers).status_code == 200


def test_each_token_is_a_new_user_with_that_profile(base_url, sql):
    token = new_token(base_url, diet="jain", allergens=["Nuts", "milk", "sesame"], city="bangalore", budget=750)
    assert token != new_token(base_url)
    row = sql("select p.* from profiles p join tokens t using (user_id) where hash = sha256($1::bytea)", token.encode())[0]
    assert (row["diet"], row["city"], row["budget"]) == ("jain", "Bengaluru", 750)
    assert row["allergens"] == ["dairy", "peanut", "sesame", "tree_nut"]  # sesame is unknown, but kept


@pytest.mark.parametrize("bad", [{"diet": "keto"}, {"city": "Paris"}, {"budget": -5}, {"allergens": "peanut"}])
def test_bad_profiles_are_refused(base_url, bad):
    assert web.post(base_url + "/api/eval/token", json={**VEG, **bad}).status_code == 422


def test_carts_are_private(base_url, sql):
    mine, other = new_token(base_url), new_token(base_url)
    sql("""insert into restaurants values ('R001','Chaat Hub 1','Bengaluru','South Indian','x',13,77.6,4.7,'10-23',true,2)""")
    sql("""insert into dishes values ('D0001','R001','Mysore Masala Dosa','veg',false,4,'{}',343,10,4.1)""")
    sql("""insert into cart_items (user_id, dish_id, quantity)
           select user_id, 'D0001', 2 from tokens where hash = sha256($1::bytea)""", mine.encode())

    async def total(client):
        return (await client.call_tool("view_cart", {})).structured_content["total"]
    assert with_client(base_url, mine, "auto", total) == 686
    assert with_client(base_url, other, "auto", total) == 0
