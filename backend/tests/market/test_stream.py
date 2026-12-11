"""Tests for the SSE price stream router."""

import json
from unittest.mock import AsyncMock, MagicMock

from fastapi import FastAPI

from app.market.cache import PriceCache
from app.market.stream import _generate_events, create_stream_router


def _prices_routes(app: FastAPI) -> list:
    return [r for r in app.routes if getattr(r, "path", None) == "/api/stream/prices"]


class TestCreateStreamRouter:
    def test_registers_prices_route(self):
        app = FastAPI()
        app.include_router(create_stream_router(PriceCache()))
        assert len(_prices_routes(app)) == 1

    def test_each_call_returns_new_router(self):
        a = create_stream_router(PriceCache())
        b = create_stream_router(PriceCache())
        assert a is not b
        assert len(a.routes) == 1
        assert len(b.routes) == 1

    def test_multiple_apps_have_no_duplicate_routes(self):
        for _ in range(3):
            app = FastAPI()
            app.include_router(create_stream_router(PriceCache()))
            assert len(_prices_routes(app)) == 1


def _request(disconnect_after: int) -> MagicMock:
    """Fake Request that reports disconnected after N is_disconnected() checks."""
    request = MagicMock()
    request.client.host = "test"
    request.is_disconnected = AsyncMock(
        side_effect=[False] * disconnect_after + [True]
    )
    return request


async def _collect(cache: PriceCache, disconnect_after: int) -> list[str]:
    gen = _generate_events(cache, _request(disconnect_after), interval=0)
    return [chunk async for chunk in gen]


class TestGenerateEvents:
    async def test_sends_retry_first(self):
        events = await _collect(PriceCache(), disconnect_after=0)
        assert events == ["retry: 1000\n\n"]

    async def test_no_data_event_when_cache_empty(self):
        events = await _collect(PriceCache(), disconnect_after=3)
        assert events == ["retry: 1000\n\n"]

    async def test_sends_all_tickers_in_one_event(self):
        cache = PriceCache()
        cache.update("AAPL", 190.0)
        cache.update("MSFT", 410.0)
        events = await _collect(cache, disconnect_after=1)

        assert len(events) == 2
        assert events[1].startswith("data: ") and events[1].endswith("\n\n")
        payload = json.loads(events[1][len("data: "):])
        assert set(payload) == {"AAPL", "MSFT"}
        assert payload["AAPL"]["ticker"] == "AAPL"
        assert payload["AAPL"]["price"] == 190.0

    async def test_payload_has_all_plan_fields(self):
        """Every field PLAN.md §6 lists for an SSE price entry is present."""
        plan_fields = {
            "ticker", "price", "previous_price", "timestamp",
            "change", "change_percent", "direction", "seed_price",
        }
        cache = PriceCache()
        cache.update("AAPL", 190.0)
        cache.update("AAPL", 191.0)
        events = await _collect(cache, disconnect_after=1)

        entry = json.loads(events[1][len("data: "):])["AAPL"]
        assert plan_fields <= set(entry)  # subset: to_dict() also sends change_since_seed_pct
        assert entry["seed_price"] == 190.0
        assert entry["previous_price"] == 190.0
        assert entry["direction"] == "up"

    async def test_sends_new_event_after_price_change(self):
        cache = PriceCache()
        cache.update("AAPL", 190.0)
        gen = _generate_events(cache, _request(disconnect_after=10), interval=0)
        try:
            assert await anext(gen) == "retry: 1000\n\n"
            first = json.loads((await anext(gen))[len("data: "):])
            assert first["AAPL"]["price"] == 190.0

            cache.update("AAPL", 191.0)
            second_chunk = await anext(gen)
            assert second_chunk.startswith("data: ")
            second = json.loads(second_chunk[len("data: "):])
            assert second["AAPL"]["price"] == 191.0
            assert second["AAPL"]["previous_price"] == 190.0
        finally:
            await gen.aclose()

    async def test_only_sends_when_prices_change(self):
        cache = PriceCache()
        cache.update("AAPL", 190.0)
        # Several loop iterations with no cache change → only one data event
        events = await _collect(cache, disconnect_after=5)
        assert sum(e.startswith("data: ") for e in events) == 1
