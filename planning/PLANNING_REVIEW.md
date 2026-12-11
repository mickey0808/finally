# FinAlly Planning Review

**Reviewer:** reviewer agent · **Date:** 2026-12-11
**Scope:** `planning/PLAN.md`, `planning/MARKET_DATA_SUMMARY.md`, checked against `backend/app/market/`, `backend/pyproject.toml`, `backend/tests/`, and the repo layout. Archive docs were consulted only for the Massive API.
**Existing review:** `planning/PLAN_FEEDBACK.md` (cited below as FB#1–FB#7). This review doesn't repeat those points. Where I agree or disagree with one, I say so.

Severity levels: **Must fix** (agents will build incompatible or broken things) · **Should clarify** · **Simplify** · **Nit**

---

## Must fix

### M1. `MASSIVE_POLL_INTERVAL` is documented but nothing reads it
- **What:** PLAN.md §5 and §6 describe `MASSIVE_POLL_INTERVAL` (default 15). `create_market_data_source()` never reads it. It builds `MassiveDataSource(api_key=..., price_cache=...)` (`backend/app/market/factory.py:24-28`), so the poll interval is always the constructor default of 15.0 (`backend/app/market/massive_client.py:32`). MARKET_DATA_SUMMARY.md says the market data component is "Complete", which hides this gap.
- **Why it matters:** Paid-tier users who set the variable get no effect. A backend agent that trusts the summary won't touch `market/`.
- **Fix:** Add a small task: the factory reads `MASSIVE_POLL_INTERVAL` as a float, defaults to 15, falls back to 15 on bad values, and clamps to at least 2. Add a test to `test_factory.py`. Alternatively, remove the variable from §5.

### M2. The PriceCache lifecycle conflicts with how the router has to be registered, and `stream.py` uses a module-level router
- **What:** PLAN.md §7 creates the `PriceCache` inside the lifespan hook (startup step 3). But `create_stream_router(price_cache)` needs the cache when the router is built (`backend/app/market/stream.py:20`). §11 also requires every `/api/*` router to be included before the static mount, at app-construction time, which is before lifespan runs. On top of that, `router` is a module-level global (`stream.py:17`) and the factory decorates it on each call (`stream.py:26`). Every `create_stream_router()` call therefore adds another `/prices` route to the same shared router. Tests that build several apps will pile up duplicate routes.
- **Why it matters:** Following §7 literally leaves the backend agent unable to wire the SSE router. Agents will each pick a different workaround, such as globals, `app.state`, or lazy lookup.
- **Fix:** Amend §7 so that `create_app()` builds the `PriceCache` and the source object, includes all routers (each getting the cache through a factory or `app.state`), and then mounts static files. Lifespan only does DB init, `source.start(tickers)`, the snapshot task, and shutdown. In `stream.py`, move `router = APIRouter(...)` inside `create_stream_router`.

### M3. The §8 error format contradicts FastAPI's validation errors
- **What:** §8 says "All errors use HTTP 4xx with `{"detail": "human-readable message"}`", and the Ticker Rules require `400` for a bad ticker format. If an agent validates with Pydantic (for example `pattern=` on `ticker`, `Literal["buy","sell"]` on `side`, `gt=0` on `quantity`), FastAPI returns **422** with `detail` as a **list of objects**, not a string.
- **Why it matters:** The frontend will render `detail` as a string and show `[object Object]`. E2E or unit tests expecting 400 will fail. The backend and frontend agents will each "follow the spec" and still be incompatible.
- **Fix:** Add one line to §8: "Register a `RequestValidationError` handler that returns `400` with a single string `detail` (for example the first error's `msg`). Ticker normalization and the regex check happen in the handler, after uppercasing." Uppercasing has to come first. Otherwise the regex `^[A-Z]...` rejects `aapl` before it can be normalized.

---

## Should clarify

### S1. Name one owner for the "tracked = watchlist ∪ held" rule
- **What:** §6 states the rule, but no section says who calls `source.add_ticker` / `remove_ticker`. Both sources' `remove_ticker` also delete the cache entry (`simulator.py:251-254`, `massive_client.py:72-75`, `cache.py:63-66`). So a watchlist DELETE handler that simply calls `source.remove_ticker` wipes the price of a held position. Valuation and selling for that ticker then fail. The simulator also doesn't uppercase (`simulator.py:242`), while Massive does (`massive_client.py:67`).
- **Fix:** Specify one backend helper, for example `sync_tracking(ticker)`. It runs after every watchlist change and every trade, and calls `add_ticker` if `ticker in watchlist or held`, otherwise `remove_ticker`. Callers always pass already-normalized tickers. Add a unit test: "remove a held ticker from the watchlist → `cache.get_price` is still non-null."

### S2. Check the units of the Massive `last_trade.timestamp`
- **What:** The code divides by 1000 on the assumption that the value is milliseconds (`massive_client.py:103`). The archive doc says the same (`planning/archive/MASSIVE_API.md:249`). The tests mock millisecond values (`backend/tests/market/test_massive.py:11-17`), so they can't catch a mismatch. As far as I know, Polygon's v2 snapshot documents `lastTrade.t` as a **nanosecond** SIP timestamp. I couldn't confirm this here because it needs a live call.
- **Why it matters:** If the value is nanoseconds, SSE timestamps are off by 10^6. Frontend charts keyed on `timestamp` (see FB#7's per-ticker timestamp suggestion) would break, but only in Massive mode, which E2E doesn't cover.
- **Fix:** Check one real response. Then either fix the divisor or normalize by magnitude (`>1e14` → ns, `>1e11` → ms). Record the answer in MARKET_DATA_SUMMARY.md.

### S3. DB path default and schema location
- **What:**
  - §4 puts schema and seed code in `backend/db/`, but the package is `app` (`pyproject.toml`: `packages = ["app"]`). Code outside `app/` isn't importable as `app.*` and isn't packaged.
  - §5 and §7 give two defaults: `/app/db/finally.db` in the container and `../db/finally.db` locally. If the Docker `WORKDIR` is `/app/backend`, both are the same path. The top-level `db/` directory (with `.gitkeep`) doesn't exist yet.
- **Fix:** Put schema and seed code in `backend/app/db/`. Define one default: `DB_PATH` or `<backend dir>/../db/finally.db`, resolved from `Path(__file__)` rather than the CWD. Pin `WORKDIR /app/backend` in §11. Create the parent directory at startup.

### S4. Static file directory and local frontend development
- **What:** §11 uses `StaticFiles(directory="static")`, which resolves against the CWD. A Next export writes to `frontend/out/`. No section says where `out/` is copied, or what happens when `static/` is missing (a backend-only local run crashes at mount time). §10 also gives no dev workflow. `next dev` on port 3000 can't reach `/api` on 8000 without CORS or rewrites, and Next rewrites aren't supported with `output: 'export'`.
- **Fix:** §11: copy `frontend/out/` to `/app/backend/static/`, and mount only if the directory exists. §10: dev workflow is either (a) `next build` plus the backend on 8000, or (b) `next dev` with `NEXT_PUBLIC_API_BASE=http://localhost:8000` and dev-only CORS for `localhost:3000`. Pick one.

### S5. Loading `.env`, a missing `.env`, and dependencies
- **What:** §5 says the backend reads `.env` from the project root. `pyproject.toml` has no `python-dotenv` and no `litellm`. `docker run --env-file .env` fails outright when `.env` doesn't exist, which is the normal state for a first-time student. §4 lists `.env.example`, but it doesn't exist yet.
- **Fix:** For local runs, load `../.env` with `python-dotenv` (`override=False`); Docker uses `--env-file`. The start scripts pass `--env-file .env` only if the file exists, otherwise they print a hint (or copy `.env.example`). Add `litellm` and `python-dotenv` to the backend task list.

### S6. The frontend must also refetch `/api/watchlist`
- **What:** The SSE stream carries every tracked ticker, including held tickers that aren't on the watchlist (§6). So watchlist membership has to come from `GET /api/watchlist`. §10 only requires refetching `/api/portfolio` after trades and chat. But trades auto-add tickers to the watchlist (§8 Ticker Rules), and chat can add or remove them. FB#6 covers history refetches only.
- **Fix:** §10: "After every trade, chat response, or watchlist mutation, refetch `/api/portfolio` and `/api/watchlist` (and `/api/portfolio/history`, per FB#6)."

### S7. The positions table "% change" and whether derived views are live
- **What:** §2 and §10 list "% change" in the positions table. It could mean `unrealized_pnl_pct` or change since seed. §10 makes the header live (cash + Σ qty × SSE price) but doesn't say whether the positions table and heatmap use live prices or the last `/api/portfolio` fetch. If they're mixed, the header and the table disagree.
- **Fix:** "% change" = `unrealized_pnl_pct`. The positions table, heatmap, and header all recompute from the latest SSE price and the `avg_cost` / `quantity` values from `/api/portfolio`. If there are no positions, the heatmap shows an empty-state message (for example "No positions — buy something").

### S8. The structured-output schema needs to be strict-mode compatible
- **What:** §9 marks `trades` and `watchlist_changes` as optional and only shows `"action": "add"`. Strict JSON-schema structured outputs generally require every property to be listed as required, with `additionalProperties: false`. The §8 response shape also doesn't say what `price` is for a rejected trade.
- **Fix:** Make both arrays required (they may be empty). Use `side: enum["buy","sell"]`, `action: enum["add","remove"]`, `quantity: number`. A rejected trade returns `price: null` and an `error` string. A non-positive or non-numeric quantity from the LLM is reported as a rejected item and is never coerced.

### S9. The main chart's data source and default selection
- **What:** §10 asks for "price over time" in the main chart, but no endpoint serves price history. Only the sparkline buffer of 300 points accumulated since page load exists. No section says which ticker is selected on first load. E2E tests need both answers.
- **Fix:** The main chart reads the same per-ticker frontend buffer that the sparklines use. On load, the first watchlist ticker is selected. Say explicitly that there is no backend price history (simplest option).

### S10. E2E state isolation and determinism
- **What:** The E2E scenarios in §12 change persistent state (buys, PYPL add/remove), and simulator prices are random. The mock "sell" response is rejected only if no AAPL is held, so the result depends on whether an earlier "buy" test ran. No section says whether `docker-compose.test.yml` uses a fresh DB.
- **Fix:** `docker-compose.test.yml` uses no named volume (a fresh DB on each run). Playwright runs serially (`workers: 1`) in a fixed order. Assertions are relative ("cash decreased", "position row exists") rather than exact amounts. List the exact chat prompts the tests send (see N4).

### S11. The SSE endpoint has no tests
- **What:** `stream.py` is the only market module without tests. Nothing in `backend/tests/` references `create_stream_router` or `_generate_events`, and MARKET_DATA_SUMMARY.md's coverage table leaves it out. §12 requires API route tests, and the SSE stream is the contract the frontend depends on most.
- **Fix:** Add a test that runs `_generate_events` with a stub `Request` and asserts the first chunk is `retry: 1000` and the second is a `data:` event with the §6 keys. M2's router fix should land together with this test.

---

## Simplify

### X1. Drop snapshot thinning
§7 adds an hourly cleanup that thins snapshots older than 24h to one per hour. But `GET /api/portfolio/history` only returns the last 24h, so the thinned data is never shown. At 30s intervals that's about 2,900 rows a day, which SQLite handles easily. **Fix:** Remove the cleanup step, keep the fixed 24h window, and don't add range parameters. This partly disagrees with FB#6's second half; the refetch half of FB#6 is still valid.

### X2. FB#1: keep the transaction, drop idempotency keys
I agree that the cash and holdings checks must run inside the same transaction as the writes. A single `BEGIN IMMEDIATE` block, or one serialized code path, is enough for one process. Idempotency keys for trades and chat are production hardening. Nothing in the demo retries a POST automatically. **Fix:** State "check + write in one transaction; the snapshot runs after commit and its failure is logged, not rolled back," and leave it there.

### X3. FB#2: one rule for missing prices, and no Massive auto-removal
Rather than defining pending, stale, and invalid states, use one rule. A ticker without a cached price has `price` / `current_price: null` in API responses. It can't be traded (this is already in §8). The snapshot task skips a cycle if any held ticker has no price. **Also drop** the §8 rule that removes a provisional Massive ticker after one empty poll. That removes the false-removal problem FB#2 describes, and the user can delete a bad ticker by hand.

### X4. FB#3: render results, and don't track "pending suggestions"
I agree the UI should render fills and rejections from the executed `trades[]` / `watchlist_changes[]` arrays. §10 already asks for inline confirmations, so that part is cheap. I disagree with building machinery to identify "the exact pending trade". The LLM sees the last 20 messages and can re-emit the trade when the user says "yes". One system-prompt line ("only emit trades when the user explicitly asks or agrees") is enough.

---

## Nits

- **N1.** The SSE example in §6 leaves out `change_since_seed_pct`, which the code sends (`backend/app/market/models.py:58`). Add it to the example so the frontend uses it directly instead of recomputing it.
- **N2.** The test table in MARKET_DATA_SUMMARY.md lists `test_simulator.py` with 17 tests, but the file has 19. The rows sum to 81, while the stated total is 83 (83 is the correct total).
- **N3.** The usage section of MARKET_DATA_SUMMARY.md doesn't show mounting the SSE router (`app.include_router(create_stream_router(cache))`). It also doesn't mention that `SimulatorDataSource.add_ticker` silently does nothing before `start()` (`simulator.py:243`).
- **N4.** The mock matches substrings, so "add" also matches "address" or "additional". That's fine, but pin the E2E prompts to `"buy"`, `"sell"`, `"add PYPL"`, `"remove PYPL"`, and `"hello"`.
- **N5.** Rounding: the cache stores prices at 2 decimal places (`cache.py:39`), so fill prices are 2dp. `change_since_seed_pct` is 4dp (`models.py:24`), while the §8 example shows `0.26`. State whether the API rounds or passes values through (passing through is simplest).
- **N6.** `.gitignore` has no entries for `db/finally.db`, `node_modules/`, `frontend/out/`, or `backend/static/`. Add them before the frontend agent's first build.
- **N7.** `rich` is a core dependency (`pyproject.toml`) but only `market_data_demo.py` uses it. Move it to the `dev` extra to keep the image lean.

---

## Top 3 actions

1. **Fix app wiring (M2 + M3):** amend §7 so `create_app()` creates the `PriceCache` and source and includes routers before the static mount, with lifespan only starting things. Move the router inside `create_stream_router`. Require a validation handler that returns `400` with a string `detail`.
2. **Close the "complete" market-data gaps (M1, S1, S2, S11):** wire up `MASSIVE_POLL_INTERVAL`, specify one `sync_tracking()` helper so held tickers keep their prices, check the Massive timestamp units, and add SSE tests.
3. **Cut scope before it's built (X1–X4):** drop snapshot thinning, idempotency keys, multi-state quotes, Massive auto-removal, and pending-suggestion tracking. Use one "null price" rule and render chat results from the executed actions.
