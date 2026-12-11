# Runbook: Postgres connection exhaustion
Symptoms: "too many clients already", "remaining connection slots are reserved", pool exhausted.
Math: replicas x pool_size must be < max_connections - reserved (default 3) - other apps.
Mitigation (fast): roll back the last deploy that changed pool size OR scale replicas down; HPA scale-up makes it WORSE.
Mitigation (proper): put PgBouncer in transaction mode in front of the DB.
Verify: SELECT count(*), state FROM pg_stat_activity GROUP BY state;
