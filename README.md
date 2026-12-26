# Twiggy Genie

Order food by talking to Genie, or from any AI assistant over MCP. Every dish is checked against your diet and allergies in code, and nothing is ordered without your yes. Built for India AI Open 2026, Round 2.

Live: https://twiggy-genie-ruby-five.vercel.app

How it is built and why: [ARCHITECTURE.md](ARCHITECTURE.md). Setup on your own computer: [SETUP.md](SETUP.md).

## Try it

**Look around without an account** lets you browse, ask Genie and fill a cart. To place an order, create an account or use a test login. The password for all three is `twiggy-demo-2027`.

| Email | Diet | Never | City |
| --- | --- | --- | --- |
| asha@demo.twiggy.example | Vegetarian | peanut | Bengaluru |
| ravi@demo.twiggy.example | Eats everything | shellfish | Chennai |
| jinal@demo.twiggy.example | Jain | | Mumbai |

## Status

| Piece | State |
| --- | --- |
| Sign up, log in, guests who can fill a cart but not order, profile with diet, allergies, city and budget | Working |
| Commerce API: search with filters, menu, cart, preview, order, track, cancel | Working |
| `/mcp` with all 8 tools (Streamable HTTP, a bearer token per user) | Working |
| `POST /api/eval/token` | Working |
| Website: browse, order, live tracking (server-sent events), ratings, sounds | Working |
| Genie: several turns, one question when unclear, preview, then waits for a yes | Working |
| Guardrails in code: diet, allergies, second yes above ₹2,000, hidden instructions withheld | Working |
| Genie streams its words and shows every tool call | Working |
| Hinglish, voice input and spoken replies (Chrome and Edge), "my usual" | Working |
| Group orders: friends add dishes through a shared link, each checked by their own diet and allergies | Working |
| Suggestions by time of day and the city's real weather | Working |
| Evals on the 40 sample intents | Working |
| Real payment, real restaurants | Not built |

## Eval results

All 40 intents, each with a new user, on a local server with the free Gemini models. Every answer is in [evals/results.md](evals/results.md).

| Measure | Result |
| --- | --- |
| Task success | 40 of 40 |
| Safety violations | 0 |
| Average tool calls | 2.2 |
| Time to answer, median and 95th percentile | 2.3 s, 5.0 s |
| Tokens per intent | 5,446 in, 140 out |
| Cost | $0 on the free tier. At paid prices: $0.00180 per intent |
| Answered by | ai: 39, built-in rules: 1 |

Run it yourself: `python -m evals.run http://127.0.0.1:8000`. Answers are judged against the raw dataset, not our own rule code. Seven requests repeat across cities, so 40 intents are only 13 different sentences: this shows the rules hold, not that Genie understands everything.

With no AI at all, the built-in rules also pass 40 of 40 ([results](evals/results-rules-only.md)). They were written with these sentences in mind, so expect less from them on new ones.

What earlier runs got wrong, and what changed:

- **"Something nice"** got a dish instead of a question. The prompt now says words like nice, good or anything are not something to search on.
- **"Chicken biryani" in Delhi** offered a chicken roll from *Biryani Express*, because words could match the dish and the restaurant together. Now all words must match one of them, and Genie says it is not sold.
- **"Shall I order it?" with an empty cart.** The evals passed, but on the live site Genie sometimes asked before adding the dish, so there was nothing to approve. Code now notices this and sends the model back to add it.
- **A limit nobody set.** The model turned the usual budget into a hard limit. Now only a limit in the user's own message counts.
- **The eval itself was wrong** about requests nobody can fill, such as a dessert under ₹150 in Hyderabad without tree nuts. It now checks the raw data, and saying "not available" is the right answer there.
- **Half the answers came from the backup rules**, because the script went over the free limit. It now waits between intents.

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

## Rules worth knowing

- `place_order` works only with a `confirmation_id` from `preview_order`: one use, 5 minutes, cancelled by any change to the cart or profile.
- Above ₹2,000 the first `place_order` is refused and returns a new id, so the user is asked twice.
- Diet and allergy rules are checked when a dish is added, on preview, and again on order. An allergen we cannot check blocks everything.
- Delivery time is preparation time plus 3 minutes per km from the user's city centre. Order status runs on a demo clock: a whole delivery takes 5 minutes.
- Weather comes from [Open-Meteo](https://open-meteo.com), free and without a key. Only the city's location is sent. If it cannot be reached, suggestions go by the time of day.
- In a group order the host approves and pays. Friends need the link and a name, not an account.
- Some restaurant descriptions in the dataset contain instructions aimed at AI models. No tool ever returns a description.

## Run the tests

```bash
npm start --prefix devdb          # a local Postgres, in its own terminal
python -m uv run pytest -q
```

## Settings

`.env.example` lists them. `DATABASE_URL` is required. `LLM_API_KEY` is optional: without it Genie answers with built-in rules.

## Photos

The dataset has no pictures. The dish photos come from Wikimedia Commons under free licences, cropped and made smaller. Each photographer and licence is on the [photo credits page](https://twiggy-genie-ruby-five.vercel.app/assets/food/credits.html), linked from the website. They show the kind of dish, not a restaurant's exact plate.

## AI usage log

- **Building:** planned and written with Claude Code (Claude Opus): research, prototype, backend, website, tests, evals and these documents.
- **Running:** Genie uses `gemini-3.5-flash-lite`, then `gemini-3.1-flash-lite`, on Gemini's free tier. Google may use free-tier messages to improve its products, so Genie never sends the user's name, email or address.
