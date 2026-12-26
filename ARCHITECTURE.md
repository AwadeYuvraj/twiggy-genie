# Architecture

One Python app serves the website, the REST API, the MCP server and Genie. It runs on Vercel in Singapore, next to a Neon Postgres database.

```mermaid
flowchart TD
  person([Person]) --> site[Website, React]
  assistant([Any AI assistant]) -->|bearer token| mcp[MCP server, 8 tools]
  site -->|cookie| rest[REST API]
  rest --> genie[Genie]
  genie <-->|which tool next?| model[Gemini, free tier]
  genie -->|as an MCP client| mcp
  rest --> commerce[commerce.py: search, cart, preview, order]
  mcp --> commerce
  commerce --> rules[rules.py: diet, allergy, limits]
  commerce --> db[(Postgres)]
```

The website, outside assistants and Genie all end in the same functions in `commerce.py`. There is no second path to an order, so there is no path that skips a check.

## How one Genie message works

1. **Code reads the message first** (`listen.py`): a plain yes or no, allergies, diet and spending limits.
2. A plain "yes" right after a preview places that order. **The model is not involved, and is never given `place_order`.**
3. Otherwise the model picks tools: search, menu, cart, tracking. Genie calls them through our own MCP server with a token that lives for that one message.
4. If the cart changed, code makes the preview and keeps the confirmation id. The model never sees the id.
5. If Gemini is busy or over its free limit, a second model is tried, then simple built-in rules (`genie_rules.py`). The safety code is the same in every case.

## Where each rule lives

| Rule | Enforced by |
| --- | --- |
| No order without a yes | `place_order` needs a confirmation id: random, 5 minutes, one use, tied to the cart version, the profile version and the total |
| No double order | `orders.confirmation_id` is unique in the database, and the cart row is locked while ordering |
| Diet and allergies | `rules.py`, on add, on preview and again on order. An allergen we cannot check blocks everything |
| Two yeses above ₹2,000 | The first `place_order` is refused and returns a new id |
| "Under 300" | Genie passes the limit to the cart, which refuses to go over it |
| Text written by restaurants | Descriptions are never selected from the database, so no model can read them |
| Guests cannot order | `place_order` checks for an account, so the website, Genie and MCP all refuse. Users from `/api/eval/token` can order |
| Group orders | Each line belongs to one person and is checked against that person's rules on add, on preview and on order. Only the host can order, and any friend's edit cancels the host's open preview |
| One user cannot touch another's data | Every query uses the user id from the token, never one from the request. The one exception is a group link, which opens only the dishes in that order, never the address |

## Data model

```mermaid
erDiagram
  users ||--|| profiles : has
  users ||--o{ tokens : "signs in with"
  users ||--|| carts : has
  carts ||--o{ cart_items : holds
  users ||--o{ confirmations : previews
  confirmations ||--o| orders : "allows one"
  orders ||--o{ order_items : copies
  users ||--o{ messages : "chats in"
  users ||--o{ groups : hosts
  groups ||--o{ group_members : "joined by"
  restaurants ||--o{ dishes : sells
```

`carts.version` and `profiles.version` go up on every edit. A confirmation stores both, so any change makes it invalid. Tokens are stored only as SHA-256 hashes and passwords as argon2id. `order_items` copies names and prices, so old orders never change.

## Trade-offs

- **Order status is worked out from the time**, not written by a background job. It cannot get stuck, and serverless hosting has no place for a job. The demo clock takes 5 minutes for a delivery.
- **Group orders reuse the host's cart** instead of having their own. That way they get every existing check for free. The page asks for changes every 3 seconds, which is simpler on serverless hosting than a live connection.
- **Stateless MCP.** Any server instance can answer any request. The cost is no server-to-client messages, which these tools do not need.
- **Genie uses our MCP server instead of calling functions directly.** It costs a few milliseconds, and it means Genie proves the same interface other assistants use.
- **A small free model.** It sometimes picks a worse dish or phrases things badly. It cannot break a safety rule, because none depends on it.
- **Allergies in chat only add rules.** "No egg" said once stays in the profile. Removing a rule needs the My rules page. Blocking a dish too many is better than one too few.
- **"Yes" counts only right after a preview.** If Genie asked something else in between, it shows the preview again.
- **One gap in the data is fixed while loading it.** The dataset never lists fish as an allergen, not even for its 93 fish dishes, so the loader adds it.

## Not built

Real payment, splitting the bill in a group order, and real restaurants.
