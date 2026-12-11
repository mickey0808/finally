# FinAlly — AI Trading Workstation

## Project Specification

## 1. Vision

FinAlly (Finance Ally) is a visually stunning AI-powered trading workstation that streams live market data, lets users trade a simulated portfolio, and integrates an LLM chat assistant that can analyze positions and execute trades on the user's behalf. It looks and feels like a modern Bloomberg terminal with an AI copilot.

This is the capstone project for an agentic AI coding course. It is built entirely by Coding Agents demonstrating how orchestrated AI agents can produce a production-quality full-stack application. Agents interact through files in `planning/`.

## 2. User Experience

### First Launch

The user runs a single Docker command (or a provided start script). A browser opens to `http://localhost:8000`. No login, no signup. They immediately see:

- A watchlist of 10 default tickers with live-updating prices in a grid
- $10,000 in virtual cash
- A dark, data-rich trading terminal aesthetic
- An AI chat panel ready to assist

### What the User Can Do

- **Watch prices stream** — prices flash green (uptick) or red (downtick) with subtle CSS animations that fade
- **View sparkline mini-charts** — price action beside each ticker in the watchlist, accumulated on the frontend from the SSE stream since page load (sparklines fill in progressively)
- **Click a ticker** to see a larger detailed chart in the main chart area
- **Buy and sell shares** — market orders only, instant fill at current price, no fees, no confirmation dialog
- **Monitor their portfolio** — a heatmap (treemap) showing positions sized by weight and colored by P&L, plus a P&L chart tracking total portfolio value over time
- **View a positions table** — ticker, quantity, average cost, current price, unrealized P&L, % change
- **Chat with the AI assistant** — ask about their portfolio, get analysis, and have the AI execute trades and manage the watchlist through natural language
- **Manage the watchlist** — add/remove tickers manually or via the AI chat

### Visual Design

- **Dark theme**: backgrounds around `#0d1117` or `#1a1a2e`, muted gray borders, no pure black
- **Price flash animations**: brief green/red background highlight on price change, fading over ~500ms via CSS transitions
- **Connection status indicator**: a small colored dot (green = connected, yellow = reconnecting, red = disconnected) visible in the header
- **Professional, data-dense layout**: inspired by Bloomberg/trading terminals — every pixel earns its place
- **Responsive but desktop-first**: optimized for wide screens, functional on tablet

### Color Scheme
- Accent Yellow: `#ecad0a`
- Blue Primary: `#209dd7`
- Purple Secondary: `#753991` (submit buttons)

## 3. Architecture Overview

### Single Container, Single Port

```
┌─────────────────────────────────────────────────┐
│  Docker Container (port 8000)                   │
│                                                 │
│  FastAPI (Python/uv)                            │
│  ├── /api/*          REST endpoints             │
│  ├── /api/stream/*   SSE streaming              │
│  └── /*              Static file serving         │
│                      (Next.js export)            │
│                                                 │
│  SQLite database (volume-mounted)               │
│  Background task: market data polling/sim        │
└─────────────────────────────────────────────────┘
```

- **Frontend**: Next.js with TypeScript, built as a static export (`output: 'export'`), served by FastAPI as static files
- **Backend**: FastAPI (Python), managed as a `uv` project
- **Database**: SQLite, single file at `db/finally.db`, volume-mounted for persistence
- **Real-time data**: Server-Sent Events (SSE) — simpler than WebSockets, one-way server→client push, works everywhere
- **AI integration**: LiteLLM → OpenRouter (Cerebras for fast inference), with structured outputs for trade execution
- **Market data**: Environment-variable driven — simulator by default, real data via Massive API if key provided

### Why These Choices

| Decision | Rationale |
|---|---|
| SSE over WebSockets | One-way push is all we need; simpler, no bidirectional complexity, universal browser support |
| Static Next.js export | Single origin, no CORS issues, one port, one container, simple deployment |
| SQLite over Postgres | No auth = no multi-user = no need for a database server; self-contained, zero config |
| Single Docker container | Students run one command; no docker-compose for production, no service orchestration |
| uv for Python | Fast, modern Python project management; reproducible lockfile; what students should learn |
| Market orders only | Eliminates order book, limit order logic, partial fills — dramatically simpler portfolio math |

---

## 4. Directory Structure

```
finally/
├── frontend/                 # Next.js TypeScript project (static export)
├── backend/                  # FastAPI uv project (Python)
│   └── db/                   # Schema definitions, seed data, migration logic
├── planning/                 # Project-wide documentation for agents
│   ├── PLAN.md               # This document
│   └── ...                   # Additional agent reference docs
├── scripts/
│   ├── start_mac.sh          # Launch Docker container (macOS/Linux)
│   ├── stop_mac.sh           # Stop Docker container (macOS/Linux)
│   ├── start_windows.ps1     # Launch Docker container (Windows PowerShell)
│   └── stop_windows.ps1      # Stop Docker container (Windows PowerShell)
├── test/                     # Playwright E2E tests + docker-compose.test.yml
├── db/                       # Local-run SQLite location (Docker uses the finally-data volume)
│   └── .gitkeep              # Directory exists in repo; finally.db is gitignored
├── Dockerfile                # Multi-stage build (Node → Python)
├── docker-compose.yml        # Optional convenience wrapper
├── .env                      # Environment variables (gitignored, .env.example committed)
└── .gitignore
```

### Key Boundaries

- **`frontend/`** is a self-contained Next.js project. It knows nothing about Python. It talks to the backend via `/api/*` endpoints and `/api/stream/*` SSE endpoints. Internal structure is up to the Frontend Engineer agent.
- **`backend/`** is a self-contained uv project with its own `pyproject.toml`. It owns all server logic including database initialization, schema, seed data, API routes, SSE streaming, market data, and LLM integration. Internal structure is up to the Backend/Market Data agents.
- **`backend/db/`** contains schema SQL definitions and seed logic. The backend initializes the database at application startup (FastAPI lifespan hook) — creating tables and seeding default data if the SQLite file doesn't exist or is empty. See §7.
- **`db/`** at the top level is the database location for local (non-Docker) runs (`../db/finally.db` relative to `backend/`). In Docker, `/app/db` is backed by the named volume `finally-data` (see §11). `finally.db` is gitignored.
- **`planning/`** contains project-wide documentation, including this plan. All agents reference files here as the shared contract.
- **`test/`** contains Playwright E2E tests and supporting infrastructure (e.g., `docker-compose.test.yml`). Unit tests live within `frontend/` and `backend/` respectively, following each framework's conventions.
- **`scripts/`** contains start/stop scripts that wrap Docker commands.

---

## 5. Environment Variables

```bash
# Recommended: OpenRouter API key for LLM chat functionality
# The app starts and works without it; only AI chat is unavailable (see §9)
OPENROUTER_API_KEY=your-openrouter-api-key-here

# Optional: Massive (Polygon.io) API key for real market data
# If not set, the built-in market simulator is used (recommended for most users)
MASSIVE_API_KEY=

# Optional: Massive poll interval in seconds (default 15 = free tier; paid tiers 2-15)
# Read by create_market_data_source(): parsed as float, invalid values fall back to 15, minimum 2
MASSIVE_POLL_INTERVAL=15

# Optional: Set to "true" for deterministic mock LLM responses (testing)
LLM_MOCK=false

# Optional: SQLite file path
# Default: /app/db/finally.db in the container, ../db/finally.db relative to backend/ locally
DB_PATH=
```

### Behavior

- If `MASSIVE_API_KEY` is set and non-empty → backend uses Massive REST API for market data
- If `MASSIVE_API_KEY` is absent or empty → backend uses the built-in market simulator
- If `LLM_MOCK=true` → backend returns deterministic mock LLM responses (for E2E tests)
- If `LLM_MOCK` is not true and `OPENROUTER_API_KEY` is missing/empty → the app still starts; chat returns a friendly "not configured" message (§9)
- The backend reads `.env` from the project root (mounted into the container or read via docker `--env-file`)

---

## 6. Market Data

### Two Implementations, One Interface

Both the simulator and the Massive client implement the same abstract interface. The backend selects which to use based on the environment variable. All downstream code (SSE streaming, price cache, frontend) is agnostic to the source.

### Simulator (Default)

- Generates prices using geometric Brownian motion (GBM) with configurable drift and volatility per ticker
- Updates at ~500ms intervals
- Correlated moves across tickers (e.g., tech stocks move together)
- Occasional random "events" — sudden 2-5% moves on a ticker for drama
- Starts from realistic seed prices (e.g., AAPL ~$190, GOOGL ~$175, etc.); tickers outside the 10 defaults start at a random $50–$300 with default GBM params (σ=0.25, μ=0.05)
- Runs as an in-process background task — no external dependencies

### Massive API (Optional)

- REST API polling (not WebSocket) — simpler, works on all tiers
- Polls for the union of all tracked tickers on a configurable interval (`MASSIVE_POLL_INTERVAL`)
- Free tier (5 calls/min): poll every 15 seconds (default)
- Paid tiers: poll every 2-15 seconds depending on tier
- Parses REST response into the same format as the simulator

### Tracked Tickers

The market data source tracks **watchlist tickers ∪ tickers with an open position**, so held positions keep valid prices even after they are removed from the watchlist.
- Removing a held ticker from the watchlist keeps it tracked
- Selling the last share of a ticker not on the watchlist stops tracking it

### Seed Price and Change %

The watchlist "change %" is **change since the seed price**: `(current_price - seed_price) / seed_price * 100`.
- Seed price = the first price recorded for a ticker in the current backend process: the `SEED_PRICES` value (default tickers), the random starting price (other simulator tickers), or the first polled price (Massive)
- The backend owns it: `PriceCache` stores `seed_price` per ticker and exposes it in SSE and `GET /api/watchlist`, so all clients show the same value
- It resets on backend restart, or when a ticker is removed and re-added

### Shared Price Cache

- A single background task (simulator or Massive poller) writes to an in-memory price cache
- The cache holds the latest price, previous price, seed price, and timestamp for each ticker
- SSE streams read from this cache and push updates to connected clients
- This architecture supports future multi-user scenarios without changes to the data layer

### SSE Streaming

- Endpoint: `GET /api/stream/prices` (implemented in `app/market/stream.py`)
- Long-lived SSE connection; client uses native `EventSource` API
- Sends `retry: 1000` once, then checks every ~500ms and sends an event **only when prices changed**
- Each event contains **all** tracked tickers, keyed by symbol (the frontend shows only watchlist tickers in the watchlist panel):

```
data: {"AAPL": {"ticker": "AAPL", "price": 190.5, "previous_price": 190.4, "timestamp": 1765447200.123,
                "change": 0.1, "change_percent": 0.05, "direction": "up", "seed_price": 190.0}, ...}
```

- `change` / `change_percent` are tick-to-tick (drive the flash animation); `direction` is `"up"`, `"down"` or `"flat"`; `timestamp` is Unix epoch seconds (float)
- Client handles reconnection automatically (EventSource has built-in retry)

---

## 7. Database

### SQLite with Initialization at Startup

The database is created and seeded in the FastAPI **lifespan startup hook** (not lazily on first request), because the market data source must start with tickers read from the database. If the file doesn't exist or tables are missing, it creates the schema and seeds default data (idempotent). This means:

- No separate migration step
- No manual database setup
- Fresh Docker volumes start with a clean, seeded database automatically

App construction (`create_app()`, before lifespan runs):
1. Create the `PriceCache` and the (unstarted) market data source via `create_market_data_source(cache)`; store both on `app.state`
2. Include all `/api/*` routers, passing the cache (and source) through router factories or `app.state`; `create_stream_router(cache)` must build a new `APIRouter` on each call (no module-level router)
3. Mount `StaticFiles` at `/` last (§11)

Lifespan startup order:
1. Create schema if missing; seed default data if empty
2. Read watchlist tickers ∪ held tickers
3. `await source.start(tickers)`
4. Start the portfolio snapshot background task (records one snapshot immediately)

Lifespan shutdown: cancel the snapshot task, then `await source.stop()`.

The database path comes from `DB_PATH` (default `/app/db/finally.db` in the container, `../db/finally.db` relative to `backend/` locally).

### Schema

All tables include a `user_id` column defaulting to `"default"`, except `users_profile`, whose `id` is the user identifier that the other tables reference. This is hardcoded for now (single-user) but enables future multi-user support without schema migration. All timestamps are ISO 8601 UTC strings.

**users_profile** — User state (cash balance)
- `id` TEXT PRIMARY KEY (default: `"default"`)
- `cash_balance` REAL (default: `10000.0`)
- `created_at` TEXT (ISO timestamp)

**watchlist** — Tickers the user is watching
- `id` TEXT PRIMARY KEY (UUID)
- `user_id` TEXT (default: `"default"`)
- `ticker` TEXT
- `added_at` TEXT (ISO timestamp)
- UNIQUE constraint on `(user_id, ticker)`

**positions** — Current holdings (one row per ticker per user)
- `id` TEXT PRIMARY KEY (UUID)
- `user_id` TEXT (default: `"default"`)
- `ticker` TEXT
- `quantity` REAL (fractional shares supported)
- `avg_cost` REAL
- `updated_at` TEXT (ISO timestamp)
- UNIQUE constraint on `(user_id, ticker)`

**trades** — Trade history (append-only log)
- `id` TEXT PRIMARY KEY (UUID)
- `user_id` TEXT (default: `"default"`)
- `ticker` TEXT
- `side` TEXT (`"buy"` or `"sell"`)
- `quantity` REAL (fractional shares supported)
- `price` REAL
- `executed_at` TEXT (ISO timestamp)

**portfolio_snapshots** — Portfolio value over time (for P&L chart). Recorded once at startup, every 30 seconds by a background task, and immediately after each trade execution. Retention: full resolution for the last 24 hours; older snapshots are thinned to one per hour by an hourly cleanup step in the same task.
- `id` TEXT PRIMARY KEY (UUID)
- `user_id` TEXT (default: `"default"`)
- `total_value` REAL
- `recorded_at` TEXT (ISO timestamp)

**chat_messages** — Conversation history with LLM
- `id` TEXT PRIMARY KEY (UUID)
- `user_id` TEXT (default: `"default"`)
- `role` TEXT (`"user"` or `"assistant"`)
- `content` TEXT
- `actions` TEXT (JSON — the `trades` and `watchlist_changes` arrays from the `/api/chat` response, including each item's `status` and `error`; null for user messages)
- `created_at` TEXT (ISO timestamp)

### Default Seed Data

- One user profile: `id="default"`, `cash_balance=10000.0`
- Ten watchlist entries: AAPL, GOOGL, MSFT, AMZN, TSLA, NVDA, META, JPM, V, NFLX

---

## 8. API Endpoints

### Market Data
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/stream/prices` | SSE stream of live price updates |

### Portfolio
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/portfolio` | Current positions, cash balance, total value, unrealized P&L |
| POST | `/api/portfolio/trade` | Execute a trade: `{ticker, quantity, side}` |
| GET | `/api/portfolio/history` | Portfolio value snapshots over time (for P&L chart) |

### Watchlist
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/watchlist` | Current watchlist tickers with latest prices |
| POST | `/api/watchlist` | Add a ticker: `{ticker}` |
| DELETE | `/api/watchlist/{ticker}` | Remove a ticker |

### Chat
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/chat` | Send a message, receive complete JSON response (message + executed actions) |

### System
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Health check (for Docker/deployment) |

### Error Format

All errors use HTTP `4xx` with `{"detail": "human-readable message"}` — `detail` is always a **string**.

FastAPI's default request-validation error is `422` with `detail` as a list of objects, which breaks this contract. The backend must register a `RequestValidationError` handler that returns `400` with a single string `detail` (e.g. the first error's `msg`). Ticker inputs are uppercased **before** the format regex is checked, so `aapl` is accepted as `AAPL` (do not put the regex in a Pydantic `pattern=` on the raw input).

### Response Shapes

```jsonc
// GET /api/portfolio
{
  "cash_balance": 8095.0,
  "positions_value": 1905.0,
  "total_value": 10000.0,
  "unrealized_pnl": 0.0,
  "positions": [
    {"ticker": "AAPL", "quantity": 10, "avg_cost": 190.5, "current_price": 190.5,
     "market_value": 1905.0, "unrealized_pnl": 0.0, "unrealized_pnl_pct": 0.0}
  ]
}

// POST /api/portfolio/trade   body: {"ticker": "AAPL", "quantity": 10, "side": "buy"}
// 200 → {"trade": {"id": "...", "ticker": "AAPL", "side": "buy", "quantity": 10, "price": 190.5, "executed_at": "..."},
//        "portfolio": { ...same shape as GET /api/portfolio... }}
// 400 → {"detail": "Insufficient cash: need $1905.00, have $500.00"}

// GET /api/portfolio/history   (last 24 hours by default)
{"snapshots": [{"total_value": 10000.0, "recorded_at": "2026-12-11T10:00:00Z"}]}

// GET /api/watchlist
{"tickers": [{"ticker": "AAPL", "price": 190.5, "previous_price": 190.4,
              "seed_price": 190.0, "change_since_seed_pct": 0.26, "direction": "up"}]}
// POST /api/watchlist   body: {"ticker": "PYPL"} → 201 with the new entry (200 if it already existed)
// DELETE /api/watchlist/{ticker} → 204 (404 if not on the watchlist)

// POST /api/chat   body: {"message": "Buy 5 NVDA"}
{
  "message": "Done — bought 5 NVDA at $875.20.",
  "trades": [{"ticker": "NVDA", "side": "buy", "quantity": 5, "status": "filled", "price": 875.2, "error": null}],
  "watchlist_changes": [{"ticker": "PYPL", "action": "add", "status": "applied", "error": null}]
}
// trade status: "filled" | "rejected"; watchlist status: "applied" | "rejected"; error holds the reason when rejected

// GET /api/health → {"status": "ok"}
```

### Ticker Rules

| Situation | Rule |
|---|---|
| Ticker format | Normalized to uppercase server-side; must match `^[A-Z][A-Z0-9.\-]{0,9}$`, otherwise `400` |
| Add a ticker not among the 10 defaults (simulator) | Accepted; seeded at a random $50–$300 with default GBM params (already how `GBMSimulator` behaves) |
| Add a ticker while using Massive | Accepted provisionally (format check only). If the next poll returns no data for it, it is removed from the watchlist and the source, with a logged warning |
| Add a ticker already on the watchlist | Idempotent: `200` with the existing entry |
| Trade a ticker not on the watchlist | It is added to the watchlist automatically, then traded if a price is available |
| Trade a ticker with no cached price yet | `400` `"No price available for {TICKER} yet"`; nothing is written (mostly affects Massive — simulator prices exist as soon as a ticker is added) |
| Remove a ticker you still hold | Allowed; it leaves the watchlist but stays tracked for pricing (§6) |

The same rules apply to trades and watchlist changes requested by the LLM; rejections are reported in the chat response.

### Trade Execution Rules

- `quantity` must be > 0; fractional shares allowed down to 0.0001, rounded to 4 decimal places
- Fill price = the current `PriceCache` price at execution time
- **Buy:** `cost = quantity × price`; reject if `cost > cash`. New `avg_cost = (old_qty × old_avg + qty × price) / (old_qty + qty)`
- **Sell:** reject if `quantity > held` (1e-9 tolerance). `avg_cost` is unchanged. If the remaining quantity is below 1e-9, delete the position row
- Each trade (cash update, position upsert, trade log insert) runs in **one SQLite transaction**, followed by a portfolio snapshot
- Realized P&L is not stored (out of scope); it can be derived from the `trades` table later

---

## 9. LLM Integration

When writing code to make calls to LLMs, use cerebras-inference skill to use LiteLLM via OpenRouter to the `openrouter/openai/gpt-oss-120b` model with Cerebras as the inference provider. Structured Outputs should be used to interpret the results.

There is an OPENROUTER_API_KEY in the .env file in the project root.

### How It Works

When the user sends a chat message, the backend:

1. Loads the user's current portfolio context (cash, positions with P&L, watchlist with live prices, total portfolio value)
2. Loads recent conversation history (the last 20 messages) from the `chat_messages` table
3. Constructs a prompt with a system message, portfolio context, conversation history, and the user's new message
4. Calls the LLM via LiteLLM → OpenRouter, requesting structured output, using the cerebras-inference skill
5. Parses the complete structured JSON response
6. Auto-executes any trades or watchlist changes specified in the response
7. Stores the message and executed actions in `chat_messages`
8. Returns the complete JSON response to the frontend (no token-by-token streaming — Cerebras inference is fast enough that a loading indicator is sufficient). Response shape: see §8 (`POST /api/chat`) — each trade and watchlist change carries its `status` and `error`

### Missing API Key and Failures

The app never fails to start because of the LLM.
- If `LLM_MOCK` is not true and `OPENROUTER_API_KEY` is missing/empty, `POST /api/chat` returns `200` with a friendly assistant message, e.g. *"AI chat isn't configured. Add OPENROUTER_API_KEY to your .env file and restart the app."*, and empty `trades` / `watchlist_changes`. Prices, trading and the watchlist work normally
- LLM call failures (30-second timeout, network error, invalid or unparseable JSON) are handled the same way: a friendly error message in the chat reply, no trades executed, no crash

### Structured Output Schema

The LLM is instructed to respond with JSON matching this schema:

```json
{
  "message": "Your conversational response to the user",
  "trades": [
    {"ticker": "AAPL", "side": "buy", "quantity": 10}
  ],
  "watchlist_changes": [
    {"ticker": "PYPL", "action": "add"}
  ]
}
```

- `message` (required): The conversational text shown to the user
- `trades` (optional): Array of trades to auto-execute. Each trade goes through the same validation as manual trades (sufficient cash for buys, sufficient shares for sells)
- `watchlist_changes` (optional): Array of watchlist modifications

### Auto-Execution

Trades specified by the LLM execute automatically — no confirmation dialog. This is a deliberate design choice:
- It's a simulated environment with fake money, so the stakes are zero
- It creates an impressive, fluid demo experience
- It demonstrates agentic AI capabilities — the core theme of the course

If a trade fails validation (e.g., insufficient cash), the error is included in the chat response so the LLM can inform the user.

### System Prompt Guidance

The LLM should be prompted as "FinAlly, an AI trading assistant" with instructions to:
- Analyze portfolio composition, risk concentration, and P&L
- Suggest trades with reasoning
- Execute trades when the user asks or agrees
- Manage the watchlist proactively
- Be concise and data-driven in responses
- Always respond with valid structured JSON

### LLM Mock Mode

When `LLM_MOCK=true`, the backend returns deterministic mock responses instead of calling OpenRouter. The mock matches on the lowercased user message, first match wins:

| Message contains | Mock response |
|---|---|
| `buy` | Buys 1 share of AAPL; message confirms it |
| `sell` | Sells 1 share of AAPL (rejected if none held — exercises the error path) |
| `add` | Adds PYPL to the watchlist |
| `remove` | Removes PYPL from the watchlist |
| anything else | `"This is a mock response from FinAlly."` with no actions |

Mock actions go through the same execution and validation as real ones. This enables:
- Fast, free, reproducible E2E tests
- Development without an API key
- CI/CD pipelines

---

## 10. Frontend Design

### Layout

The frontend is a single-page application with a dense, terminal-inspired layout. The specific component architecture and layout system is up to the Frontend Engineer, but the UI should include these elements:

- **Watchlist panel** — grid/table of watched tickers with: ticker symbol, current price (flashing green/red on change), change % since the seed price (§6, from the backend's `seed_price`), and a sparkline mini-chart (accumulated from SSE since page load, capped at the last 300 points per ticker ≈ 2.5 minutes)
- **Main chart area** — larger chart for the currently selected ticker, with at minimum price over time. Clicking a ticker in the watchlist selects it here.
- **Portfolio heatmap** — treemap visualization where each rectangle is a position, sized by portfolio weight, colored by P&L (green = profit, red = loss)
- **P&L chart** — line chart showing total portfolio value over time, using data from `portfolio_snapshots`
- **Positions table** — tabular view of all positions: ticker, quantity, avg cost, current price, unrealized P&L, % change
- **Trade bar** — simple input area: ticker field, quantity field, buy button, sell button. Market orders, instant fill.
- **AI chat panel** — docked/collapsible sidebar. Message input, scrolling conversation history, loading indicator while waiting for LLM response. Trade executions and watchlist changes shown inline as confirmations.
- **Header** — portfolio total value (updating live), connection status indicator, cash balance. The live total is computed on the frontend as `cash + Σ(quantity × latest SSE price)` from the most recent `/api/portfolio` data; `/api/portfolio` is refetched after every trade or chat action (no polling)

### Technical Notes

- Use `EventSource` for SSE connection to `/api/stream/prices`
- Canvas-based charting library preferred (Lightweight Charts or Recharts) for performance
- Price flash effect: on receiving a new price, briefly apply a CSS class with background color transition, then remove it
- All API calls go to the same origin (`/api/*`) — no CORS configuration needed
- Tailwind CSS for styling with a custom dark theme
- Next.js config: `output: 'export'`, `trailingSlash: true`, `images: { unoptimized: true }`

---

## 11. Docker & Deployment

### Multi-Stage Dockerfile

```
Stage 1: Node 20 slim
  - Copy frontend/
  - npm install && npm run build (produces static export)

Stage 2: Python 3.12 slim
  - Install uv
  - Copy backend/
  - uv sync (install Python dependencies from lockfile)
  - Copy frontend build output into a static/ directory
  - Expose port 8000
  - CMD: uvicorn serving FastAPI app
```

FastAPI serves the static frontend files and all API routes on port 8000. All `/api/*` routers must be registered **before** mounting `StaticFiles(directory="static", html=True)` at `/`, otherwise the static mount shadows the API.

### Docker Volume

The SQLite database persists via the named Docker volume `finally-data` (behaves the same on every OS; used by the start scripts and `docker-compose.yml`):

```bash
docker run -v finally-data:/app/db -p 8000:8000 --env-file .env finally
```

The backend writes `finally.db` to `DB_PATH` (default `/app/db/finally.db` in the container). The project-root `db/` folder is only used for local runs outside Docker.

### Start/Stop Scripts

**`scripts/start_mac.sh`** (macOS/Linux):
- Builds the Docker image if not already built (or if `--build` flag passed)
- Runs the container with the volume mount, port mapping, and `.env` file
- Prints the URL to access the app
- Optionally opens the browser

**`scripts/stop_mac.sh`** (macOS/Linux):
- Stops and removes the running container
- Does NOT remove the volume (data persists)

**`scripts/start_windows.ps1`** / **`scripts/stop_windows.ps1`**: PowerShell equivalents for Windows.

All scripts should be idempotent — safe to run multiple times.

### Optional Cloud Deployment

The container is designed to deploy to AWS App Runner, Render, or any container platform. A Terraform configuration for App Runner may be provided in a `deploy/` directory as a stretch goal, but is not part of the core build.

---

## 12. Testing Strategy

### Unit Tests (within `frontend/` and `backend/`)

**Backend (pytest)**:
- Market data: simulator generates valid prices, GBM math is correct, Massive API response parsing works, both implementations conform to the abstract interface
- Portfolio: trade execution logic, P&L calculations, edge cases (selling more than owned, buying with insufficient cash, selling at a loss)
- LLM: structured output parsing handles all valid schemas, graceful handling of malformed responses, trade validation within chat flow
- API routes: correct status codes, response shapes, error handling

**Frontend (React Testing Library or similar)**:
- Component rendering with mock data
- Price flash animation triggers correctly on price changes
- Watchlist CRUD operations
- Portfolio display calculations
- Chat message rendering and loading state

### E2E Tests (in `test/`)

**Infrastructure**: A separate `docker-compose.test.yml` in `test/` that spins up the app container plus a Playwright container. This keeps browser dependencies out of the production image.

**Environment**: Tests run with `LLM_MOCK=true` by default for speed and determinism.

**Key Scenarios**:
- Fresh start: default watchlist appears, $10k balance shown, prices are streaming
- Add and remove a ticker from the watchlist
- Buy shares: cash decreases, position appears, portfolio updates
- Sell shares: cash increases, position updates or disappears
- Portfolio visualization: heatmap renders with correct colors, P&L chart has data points
- AI chat (mocked): send a message, receive a response, trade execution appears inline
- SSE resilience: cut the stream with Playwright `page.route('**/api/stream/prices', r => r.abort())`, check the status dot turns yellow/red, then unroute and check it returns to green and prices resume
