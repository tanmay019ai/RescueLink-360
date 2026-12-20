"""Run on an idle training instance."""

from concurrent.futures import ThreadPoolExecutor
from test_flow import client, read, accounts


def operator():
    c = client()
    read(c.post("login", json=dict(name="operator", password=accounts["operator"])))
    return c


def prepare(c):
    i = read(
        c.post(
            "report",
            json=dict(
                action="Report",
                note="Concurrent dispatch drill",
                hazards=["Medical"],
                lat=28.45,
                lon=77.51,
            ),
        )
    )
    path = f"incident/{i}"
    read(c.post(path, json=dict(action="Under Review")))
    read(
        c.post(
            path,
            json=dict(action="Confirmed", hazards=["Medical"], required=["ambulance"]),
        )
    )
    return c, path


def offer(pair):
    c, path = pair
    read(c.post(path, json=dict(action="Allocate")))


if __name__ == "__main__":
    pairs = [prepare(operator()) for _ in range(2)]
    try:
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(offer, pairs))
        jobs = [read(c.get(p))["tasks"] for c, p in pairs]
        assert sum(len(row) for row in jobs) == 1, jobs
        print(
            "PASS: exactly one active ambulance offer across two concurrent allocations"
        )
    finally:
        for c, p in pairs:
            read(c.post(p, json=dict(action="Closed", note="End of concurrency drill")))
