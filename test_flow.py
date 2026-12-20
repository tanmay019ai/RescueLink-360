"""Destructive to training capacity only. Use with the local training database."""

import time, httpx, secrets, sys
from pathlib import Path

base = "http://127.0.0.1:8360"
accounts = dict(
    x.split() for x in Path("private/accounts.txt").read_text().splitlines()
)


def client():
    return httpx.Client(
        base_url=base + "/api/", headers={"Origin": base}, timeout=40, trust_env=False
    )


def read(r, code=200):
    assert r.status_code == code, (r.url, r.status_code, r.text[:160])
    if code == 200:
        return r.json()


if __name__ == "__main__":
    c = {k: client() for k in accounts}
    for k, v in c.items():
        read(v.post("login", json=dict(name=k, password=accounts[k])))
    new = client()
    creds = dict(
        name="training_" + secrets.token_hex(4), password=secrets.token_urlsafe(15)
    )
    read(new.post("register", json=creds))
    read(new.post("login", json=creds))
    read(new.post("refresh"))
    h = ["Vehicle fire", "Road accident"]
    i = read(
        c["citizen"].post(
            "report",
            json=dict(
                action="Report",
                hazards=h,
                note="Training exercise • multi-agency response",
                lat=28.458,
                lon=77.502,
            ),
        )
    )
    path = "incident/" + str(i)

    def detail():
        return read(c["operator"].get(path))

    def act(k, x, status=200, **data):
        read(c[k].post(path, json=dict(action=x, **data)), status)
        print(k, x, status, flush=True)

    read(new.get(path), 403)
    act("citizen", "Under Review", 403)
    act("citizen", "Chat", note="Training report received?")
    assert detail()["messages"]
    act("operator", "Chat", note="Review started")
    read(c["citizen"].post(f"upload/{i}", files={"file": ("foo.jpg", b"fake")}), 415)
    for filename in sys.argv[1:]:
        p = Path(filename)
        read(c["citizen"].post(f"upload/{i}", files={"file": (p.name, p.read_bytes())}))
    for j in range(120):
        m = detail()["media"]
        if all(x["state"] == "Ready" for x in m):
            break
        time.sleep(1)
    assert all(x["state"] == "Ready" for x in m), m
    for item in m:
        print(item["summary"])
        url = "media/" + str(item["id"]) + "?processed=true"
        read(new.get(url), 403)
        assert len(c["citizen"].get(url).content) > 100
    act("operator", "Under Review")
    act("operator", "Confirmed", hazards=h, required=["ambulance", "fire", "police"])
    act("operator", "Allocate")
    act("operator", "Resolved", 409)
    act("ambulance", "Patient Transport", 409)
    act("operator", "Allocate")
    assert len(detail()["tasks"]) == 3
    act("police", "Rejected")
    assert {t["name"] for t in detail()["tasks"] if t["active"]} == {
        "police2",
        "fire",
        "ambulance",
    }
    for k in ["fire", "police2", "ambulance"]:
        for state in [
            "Accepted",
            "Dispatched",
            "Responders Arrived",
            "Rescue In Progress",
        ]:
            act(k, state)
        act(k, "Note", note="Training task underway")
        if k != "ambulance":
            act(k, "Completed")
    act("ambulance", "Patient pickup")
    act(
        "ambulance", "Request hospital", target=detail()["facilities"][0]["uid"], eta=10
    )
    act("hospital", "Rejected")
    act("ambulance", "Request hospital", target=detail()["facilities"][0]["uid"], eta=9)
    act("hospital", "Accepted")
    act("hospital", "Hospital Received", 409)
    act("ambulance", "Patient Transport")
    act("hospital", "Hospital Received")
    act("ambulance", "Completed")
    act("operator", "Resolved")
    act("operator", "Closed")
    assert detail()["status"] == "Closed"
    print("PASS", i)
