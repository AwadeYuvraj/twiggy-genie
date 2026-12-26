# Twiggy Genie

Order food from any AI assistant over MCP. Work in progress for India AI Open 2026, Round 2.

Live: https://twiggy-genie-ruby-five.vercel.app

## Status

| Piece | State |
| --- | --- |
| Sign up, log in, guest access, profile with diet, allergies, city and budget | Working |
| Commerce API: search with filters, menu, cart, preview, order, track, cancel | Working |
| `/mcp` with all 8 tools (Streamable HTTP, a bearer token per user) | Working |
| `POST /api/eval/token` | Working |
| Website: browse, order, live tracking (server-sent events), ratings, sounds | Working |
| Genie, the AI agent | Not built yet |
| Evals on the sample intents | Not built yet |

## Get a test token

Each call creates a new user with the profile you send.

```bash
curl -X POST https://twiggy-genie-ruby-five.vercel.app/api/eval/token \
  -H "content-type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

`diet` is `veg`, `jain`, `eggetarian` or `nonveg`. `city` is Bengaluru, Mumbai, Delhi, Hyderabad, Chennai or Pune.

## Connect MCP Inspector

```bash
npx @modelcontextprotocol/inspector --cli https://twiggy-genie-ruby-five.vercel.app/mcp \
  --transport http --header "Authorization: Bearer YOUR_TOKEN" --method tools/list
```

The **Connect** page on the website also creates a token, shows the settings for Cursor and Claude Code, and runs any tool.

Setup and deployment: [SETUP.md](SETUP.md).

## Rules worth knowing

- `place_order` works only with a `confirmation_id` from `preview_order`: one use, 5 minutes, cancelled by any change to the cart or profile.
- Above ₹2,000 the first `place_order` is refused and returns a new id, so the user is asked twice.
- Diet and allergy rules are checked when a dish is added, on preview, and again on order. An allergen we cannot check blocks everything.
- Delivery time is preparation time plus 3 minutes per km from the user's city centre. Order status runs on a demo clock: a whole delivery takes 5 minutes.
- Some restaurant descriptions in the dataset contain instructions aimed at AI models. No tool ever returns a description.

## AI usage

Planned and written with Claude Code (Claude Opus): research, prototype, backend, website and tests.
