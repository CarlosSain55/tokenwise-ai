"""Shared rate limiting (Redis store, proxy headers) and anonymous metrics."""

import asyncio

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.db.models import AnalysisRun
from app.db.session import SessionLocal
from app.main import app
from app.middleware.rate_limit import RateLimitMiddleware, RedisRateLimitStore


class FakeRedis:
    def __init__(self, fail=False):
        self.values: dict[str, int] = {}
        self.fail = fail

    async def incr(self, key):
        if self.fail:
            raise ConnectionError("redis down")
        self.values[key] = self.values.get(key, 0) + 1
        return self.values[key]

    async def expire(self, key, seconds):
        return True


def test_redis_store_blocks_after_limit_across_instances():
    shared = FakeRedis()
    first, second = RedisRateLimitStore(shared), RedisRateLimitStore(shared)

    async def run():
        assert await first.hit("1.2.3.4", 2, 60) is None
        assert await second.hit("1.2.3.4", 2, 60) is None  # other "instance"
        retry = await first.hit("1.2.3.4", 2, 60)
        assert retry is not None and retry >= 1

    asyncio.run(run())


def test_redis_store_fails_open():
    store = RedisRateLimitStore(FakeRedis(fail=True))
    assert asyncio.run(store.hit("k", 1, 60)) is None


def _client(trust: bool) -> TestClient:
    api = FastAPI()
    api.add_middleware(RateLimitMiddleware, max_requests=1, trust_proxy_headers=trust)

    @api.post("/api/v1/optimization/analyze")
    def analyze():
        return {"ok": True}

    return TestClient(api)


def test_forwarded_ip_used_only_when_trusted():
    with _client(trust=True) as client:
        assert (
            client.post(
                "/api/v1/optimization/analyze", headers={"X-Forwarded-For": "9.9.9.1"}
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/v1/optimization/analyze", headers={"X-Forwarded-For": "9.9.9.2"}
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/v1/optimization/analyze", headers={"X-Forwarded-For": "9.9.9.1"}
            ).status_code
            == 429
        )

    with _client(trust=False) as client:
        assert (
            client.post(
                "/api/v1/optimization/analyze", headers={"X-Forwarded-For": "1.1.1.1"}
            ).status_code
            == 200
        )
        # Spoofed header does not grant a new bucket.
        assert (
            client.post(
                "/api/v1/optimization/analyze", headers={"X-Forwarded-For": "2.2.2.2"}
            ).status_code
            == 429
        )


def test_runs_are_recorded_without_text_and_aggregated():
    secret = "TOP SECRET PROMPT please please"
    with TestClient(app) as client:
        from tests.test_auth_and_history import auth, make_token

        admin = auth(make_token(sub="github:admin", email="admin@example.com"))
        before = client.get("/api/v1/stats", headers=admin).json()
        assert (
            client.post("/api/v1/optimization/analyze", json={"prompt": secret}).status_code == 200
        )
        after = client.get("/api/v1/stats", headers=admin).json()

    assert after["total_runs"] == before["total_runs"] + 1
    assert after["recording_enabled"] is True
    assert any(group["name"] == "optimizer" for group in after["by_feature"])

    with SessionLocal() as db:
        row = db.query(AnalysisRun).order_by(AnalysisRun.id.desc()).first()
        stored = " ".join(str(value) for value in vars(row).values())
    assert "SECRET" not in stored
