# Runbook: generic high 5xx rate
1. Check recent deploys (last 60 min) - rollback is the fastest mitigation.
2. Check dependencies (DB, cache, downstream APIs) dashboards.
3. Check saturation: CPU throttling, memory, connection pools, thread pools.
