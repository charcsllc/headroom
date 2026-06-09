"""Surface per-strategy compression counters on the /stats endpoint.

The internal `compressions_by_strategy` and `tokens_saved_by_strategy`
counters (PR #302) are exposed on the `/stats` response root so local
tooling can read them. (The telemetry beacon that used to ship them to a
remote Supabase table has been removed, so only the local /stats path
remains.)
"""

from __future__ import annotations

import pytest


def test_stats_endpoint_exposes_per_strategy_counters() -> None:
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from headroom.proxy.server import ProxyConfig, create_app

    app = create_app(
        ProxyConfig(
            optimize=False,
            cache_enabled=False,
            rate_limit_enabled=False,
            cost_tracking_enabled=False,
            log_requests=False,
            ccr_inject_tool=False,
            ccr_handle_responses=False,
            ccr_context_tracking=False,
        )
    )

    proxy = app.state.proxy
    proxy.metrics.record_compression("smart_crusher", original_tokens=300, compressed_tokens=80)
    proxy.metrics.record_compression("smart_crusher", original_tokens=100, compressed_tokens=40)
    proxy.metrics.record_compression("diff", original_tokens=120, compressed_tokens=70)

    with TestClient(app) as client:
        response = client.get("/stats")

    assert response.status_code == 200
    body = response.json()
    assert body["compressions_by_strategy"] == {"smart_crusher": 2, "diff": 1}
    assert body["tokens_saved_by_strategy"] == {
        "smart_crusher": (300 - 80) + (100 - 40),
        "diff": 120 - 70,
    }
