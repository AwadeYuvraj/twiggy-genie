# Twiggy Genie

Order food from any AI assistant over MCP. Work in progress for India AI Open 2026, Round 2.

## Status

| Piece | State |
| --- | --- |
| `POST /api/eval/token` | Working |
| `/mcp` (Streamable HTTP, a bearer token per user) | Working, with `view_cart` only |
| The other 7 tools, commerce rules, Genie, web app, evals | Not built yet |

## Get a test token

Each call creates a new user with the profile you send.

```bash
curl -X POST https://YOUR-APP.vercel.app/api/eval/token \
  -H "content-type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

`diet` is `veg`, `jain`, `eggetarian` or `nonveg`. `city` is Bengaluru, Mumbai, Delhi, Hyderabad, Chennai or Pune.

## Connect MCP Inspector

```bash
npx @modelcontextprotocol/inspector --cli https://YOUR-APP.vercel.app/mcp \
  --transport http --header "Authorization: Bearer YOUR_TOKEN" --method tools/list
```

Setup and deployment: [SETUP.md](SETUP.md).

## AI usage

Planned and written with Claude Code (Claude Opus): research, prototype, backend code and tests.
