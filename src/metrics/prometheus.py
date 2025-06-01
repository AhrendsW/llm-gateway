"""Prometheus metrics for the LLM Gateway."""

from prometheus_client import Counter, Histogram

REQUEST_COUNT = Counter(
    "llm_gateway_requests_total",
    "Total number of requests to the gateway",
    ["method", "endpoint", "status"],
)

REQUEST_LATENCY = Histogram(
    "llm_gateway_request_latency_seconds",
    "Request latency in seconds",
    ["method", "endpoint"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

CACHE_HITS = Counter(
    "llm_gateway_cache_hits_total",
    "Total cache hits",
)

CACHE_MISSES = Counter(
    "llm_gateway_cache_misses_total",
    "Total cache misses",
)
