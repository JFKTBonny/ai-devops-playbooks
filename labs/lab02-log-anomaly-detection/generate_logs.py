#!/usr/bin/env python3
"""Generate 2h of realistic service logs with an incident injected at minute 90-100. Deterministic (seeded)."""
import random
import sys
import uuid
from datetime import datetime, timedelta

random.seed(42)
START = datetime(2026, 12, 1, 10, 0, 0)
MINUTES = 120
INCIDENT = range(90, 101)

NORMAL = [
    (60, "INFO", "http GET /api/orders/{id} status=200 latency_ms={lat} req_id={rid}"),
    (25, "INFO", "http POST /api/checkout status=201 latency_ms={lat} req_id={rid}"),
    (8, "INFO", "cache hit ratio={ratio} keys={keys}"),
    (4, "WARN", "slow query table=orders duration_ms={slow}"),
    (2, "INFO", "user {uid} logged in from {ip}"),
    (1, "ERROR", "http GET /api/orders/{id} status=500 latency_ms={lat} req_id={rid}"),
]
INCIDENT_LINES = [
    (30, "ERROR", "db connection refused host=10.0.3.{oct} port=5432 attempt={n}"),
    (15, "ERROR", "http POST /api/checkout status=503 latency_ms={big} req_id={rid}"),
    (3, "FATAL", "container api-7f9c OOMKilled memory_limit=512Mi"),
]


def fill(tpl: str) -> str:
    return tpl.format(
        id=random.randint(1000, 99999), lat=int(random.gauss(80, 20)), rid=uuid.uuid4().hex[:12],
        ratio=round(random.uniform(0.85, 0.97), 2), keys=random.randint(10000, 12000),
        slow=random.randint(900, 1500), uid=random.randint(1, 5000),
        ip=f"192.168.{random.randint(0, 255)}.{random.randint(1, 254)}",
        oct=random.randint(10, 12), n=random.randint(1, 5), big=random.randint(3000, 9000),
    )


def main(out=sys.stdout):
    for m in range(MINUTES):
        base = START + timedelta(minutes=m)
        volume = int(random.gauss(100, 8))
        events = []
        for _ in range(volume):
            w, lvl, tpl = random.choices(NORMAL, weights=[n[0] for n in NORMAL])[0]
            events.append((lvl, tpl))
        if m in INCIDENT:
            for w, lvl, tpl in INCIDENT_LINES:
                events += [(lvl, tpl)] * int(w * random.uniform(0.7, 1.3))
        for lvl, tpl in events:
            ts = base + timedelta(seconds=random.uniform(0, 59.999))
            out.write(f"{ts.isoformat(timespec='milliseconds')}Z {lvl:<5} api {fill(tpl)}\n")


if __name__ == "__main__":
    main()
