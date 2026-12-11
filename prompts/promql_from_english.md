Translate the question into a PromQL query for our Prometheus.

Rules:
- Use ONLY metrics and labels from the catalog below. If the question can't be answered with them, say so and
  name the metric that would be needed. Never invent metric names.
- Counters: always use rate()/increase() with a range >= 4x the scrape interval (scrape interval: 30s → use [2m]+).
- Latency percentiles from histograms: histogram_quantile(q, sum by (le, <group>) (rate(<metric>_bucket[5m]))).
- Return: the query in a code block, then one line explaining it, then one line on pitfalls (e.g. missing labels).

<metric_catalog>
http_requests_total{service, route, method, status, region}        counter
http_request_duration_seconds_bucket{service, route, le, region}   histogram
container_memory_working_set_bytes{namespace, pod, container}      gauge
kube_pod_container_status_restarts_total{namespace, pod, container} counter
</metric_catalog>

Question: <e.g. p95 latency of checkout by region over the last 6h>
