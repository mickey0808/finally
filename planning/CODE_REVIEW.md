# Code Review: uncommitted changes (2026-12-11)

Scope: `git diff HEAD` plus untracked code files:

- `backend/app/market/factory.py`: reads `MASSIVE_POLL_INTERVAL` and passes it to `MassiveDataSource`
- `backend/app/market/stream.py`: `APIRouter` is now created inside `create_stream_router()`
- `backend/tests/market/test_factory.py`: new `TestPollInterval`
- `backend/tests/market/test_stream.py` (new): router factory and `_generate_events` tests

Checked against PLAN.md §5 (MASSIVE_POLL_INTERVAL), §6 (SSE Streaming), §7 (app construction / lifespan startup order) and §8 (Error Format).
Not reviewed (out of scope): `planning/PLAN_FEEDBACK.md`, `planning/PLANNING_REVIEW.md`, `.claude/agents/*`.

## Test and lint results

```
$ cd backend && uv run --python 3.12 --extra dev pytest -q
97 passed in 1.00s

$ uv run --python 3.12 --extra dev ruff check app tests
All checks passed!
```

## Verdict

The change is small, correct and matches the updated PLAN.md. I found no Must fix or Should fix issues.

- **§5:** `_read_poll_interval()` (`factory.py:20-36`) does what the new PLAN comment says. Unset or blank gives 15. Unparseable, `nan` and `inf` give 15 with a warning. Values below 2 are raised to 2 with a warning. The value is passed through as `poll_interval`, which `MassiveDataSource` stores as `_interval` (`massive_client.py:28-36`) and uses in `_poll_loop` (`massive_client.py:83-87`). The simulator path never reads the variable, which is correct: the setting only applies to Massive.
- **§7:** `create_stream_router()` now builds a new `APIRouter` on every call (`stream.py:25`), and no module-level `router` remains. I grepped `app/` and `tests/`: nothing imported the old `stream.router`, so removing it breaks nothing. `app/market/__init__.py` only re-exports the factory.
- **§6:** `_generate_events` behaviour is unchanged. It sends `retry: 1000` once, then sends a `data:` event containing all tickers only when `price_cache.version` changes, checking every 0.5 s.
- **§8:** this diff adds no API routes, so the new `RequestValidationError`/400 rule has nothing to check yet. It applies to the upcoming portfolio, watchlist and chat routers.

## Findings

### Must fix

None.

### Should fix

None.

### Nit

1. **The SSE "only on change" test checks only half the behaviour.** `tests/market/test_stream.py:72-77` (`test_only_sends_when_prices_change`) proves that an unchanged cache sends no repeat events. It never proves that a cache change *does* send a new event. If someone made the version check always skip after the first event, every test would still pass and the frontend would freeze after one tick. I checked the current code with a throwaway script (no files changed): calling `cache.update("AAPL", 191.0)` after the first data event produces exactly 2 data events. So the code is correct and only the test is missing.
   Fix: add a test that consumes the generator, calls `cache.update(...)` after the first `data:` chunk, and asserts that a second `data:` event carries the new price.

2. **The SSE payload test does not pin the contract fields.** `test_sends_all_tickers_in_one_event` (`test_stream.py:61-70`) asserts only `ticker` and `price`. PLAN.md §6 lists `previous_price`, `timestamp`, `change`, `change_percent`, `direction` and `seed_price`, and the frontend depends on `seed_price` and `direction`. `test_models.py::test_to_dict` covers serialization, but nothing covers what actually goes out over SSE.
   Fix: assert `set(PLAN_FIELDS) <= set(payload["AAPL"])`. Use a subset check, because `to_dict()` also emits `change_since_seed_pct`.

3. **The poll interval has no upper bound.** If `MASSIVE_POLL_INTERVAL=1e9` is set by mistake, the value is accepted and prices go stale after the first poll with no warning. This is harmless for the demo and PLAN.md defines no maximum, so it is optional.
   Fix: log a warning above, say, 300 s. A clamp is not needed.

4. **Tests do not check that warnings are logged.** `TestPollInterval` checks the fallback values but not the warnings in `factory.py:29,32`. A `caplog` assertion on one invalid case would lock in the diagnostic. Low value; optional.

### Simplify

None. `_read_poll_interval` is about as small as it can be while handling NaN and inf. Routing `ValueError` through `math.nan` so that one `isfinite` check covers all invalid input is a reasonable trick.

## Top 3 actions

1. Add a test showing that a price change after the first event produces a second SSE `data:` event (Nit 1).
2. Assert the full PLAN.md §6 field set in the SSE payload test (Nit 2).
3. When the app factory and routers are built, follow the new §7 construction order and §8 error format: `create_app()` builds the cache, source and routers, mounts `StaticFiles` last, and registers a `RequestValidationError` handler that returns 400 with a string `detail`. Nothing in this diff breaks that, but nothing implements it yet.
