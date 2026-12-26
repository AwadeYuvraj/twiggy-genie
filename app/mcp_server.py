"""The Twiggy MCP server. Tools here only translate: every rule lives in app/commerce.py."""
from mcp.server import MCPServer
from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

from app import commerce
from app.auth import DatabaseTokenVerifier, current_user_id

mcp = MCPServer(
    "twiggy",
    title="Twiggy food delivery",
    version="0.1.0",
    instructions="Order food from Twiggy for the signed-in user. Prices are in Indian rupees.",
    token_verifier=DatabaseTokenVerifier(),
    # We issue plain bearer tokens and run no OAuth server, so no OAuth metadata is advertised.
    auth=AuthSettings(issuer_url="https://twiggy.invalid", resource_server_url=None),
)


@mcp.tool(title="View cart", annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
async def view_cart() -> commerce.Cart:
    """Show the signed-in user's cart: the restaurant, each dish with its quantity and price, and the total."""
    return await commerce.get_cart(current_user_id())


mcp_app = mcp.streamable_http_app(
    stateless_http=True,  # any server instance can answer any request, as serverless hosting needs
    json_response=True,
    # The SDK's default accepts only localhost. Host checks guard servers that trust the network;
    # this one needs a bearer token on every request, which a hostile web page does not have.
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)
