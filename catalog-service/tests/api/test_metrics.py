import pytest
from httpx import AsyncClient
from prometheus_client import REGISTRY


def http_requests(handler: str, status: str) -> float:
    value = REGISTRY.get_sample_value(
        "http_requests_total", {"handler": handler, "method": "GET", "status": status}
    )
    return value or 0.0


def http_requests_total_sum() -> float:
    return sum(
        sample.value
        for metric in REGISTRY.collect()
        if metric.name == "http_requests"
        for sample in metric.samples
        if sample.name == "http_requests_total"
    )


@pytest.mark.asyncio
async def test_http_metrics_record_requests_and_exclude_health_and_metrics(
    client: AsyncClient,
) -> None:
    before_none = http_requests("none", "4xx")
    before_total = http_requests_total_sum()

    response = await client.get("/nope")

    assert response.status_code == 404
    assert http_requests("none", "4xx") == before_none + 1
    assert http_requests_total_sum() == before_total + 1

    await client.get("/health/live")
    response = await client.get("/metrics")

    assert response.status_code == 200
    assert "http_requests_total" in response.text
    assert http_requests_total_sum() == before_total + 1
