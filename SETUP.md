# Setup: do these in order

Already on this computer: Python 3.12, Node 26, npm, Git, VS Code. Docker and a local Postgres are not needed.

## 1. Accounts (free, all in the browser)

- [ ] **GitHub**: create an empty public repo named `twiggy-genie`.
- [ ] **Neon** (neon.tech): create a Postgres project in Singapore. Copy the pooled connection string.
- [ ] **Vercel** (vercel.com): sign up with GitHub.
- [ ] **Google AI Studio** (aistudio.google.com): create an API key. Not needed until the agent step.

## 2. Work on this computer

Install the packages:

```powershell
python -m uv sync
```

Start a local Postgres and leave it running (first time only, run `npm install --prefix devdb` before it):

```powershell
npm start --prefix devdb
```

In a second terminal, run the tests:

```powershell
python -m uv run pytest -q
```

After changing anything in `web/`, rebuild the site into `app/website/` (first time only, run `npm install --prefix web` before it):

```powershell
npm run build --prefix web
```

## 3. Go live

1. Copy `.env.example` to `.env` and paste the Neon **pooled** connection string as `DATABASE_URL`. Never commit `.env`.
2. Create the tables in Neon, then load the restaurants and dishes. Both are safe to run again:

```powershell
python -m uv run python -m scripts.setup_db
```

```powershell
python -m uv run python -m scripts.seed
```

3. Push this folder to the public GitHub repo.
4. In Vercel, choose **Add New > Project**, import the repo, add the environment variable `DATABASE_URL` with the same string, and deploy.
5. Run the same tests against the live address:

```powershell
$env:LIVE_URL = "https://YOUR-APP.vercel.app"; python -m uv run pytest -q
```

6. Connect MCP Inspector to `https://YOUR-APP.vercel.app/mcp` with a test token (see README.md). Step 1 is finished when this works.
