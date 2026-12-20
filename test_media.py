from test_flow import accounts, client, read, Path, time

if __name__ == "__main__":
    c = client()
    read(c.post("login", json=dict(name="operator", password=accounts["operator"])))
    for file, hazard in [
        ("traffic.mp4", "Other"),
        ("uncertain.mp4", "Other"),
        ("crash.jpg", "Road accident"),
        ("vehicle.mp4", "Vehicle fire"),
        ("building.mp4", "Building fire"),
    ]:
        f = Path("private/samples") / file
        i = read(
            c.post(
                "report",
                json=dict(
                    action="Report",
                    note="Media drill • "
                    + file
                    + " • simulated coordinates, see CREDITS.md",
                    hazards=[hazard],
                    lat=28.46,
                    lon=77.5,
                ),
            )
        )
        path = f"incident/{i}"
        read(c.post(f"upload/{i}", files={"file": ("unknown", f.read_bytes())}))
        read(c.post(path, json=dict(action="Under Review")))
        for j in range(120):
            m = read(c.get(path))["media"][0]
            if m["state"] == "Ready":
                break
            time.sleep(1)
        assert m["state"] == "Ready", m
        print(file, i, m["summary"], flush=True)
        assert c.get(f"media/{m['id']}?processed=true").status_code == 200
        read(
            c.post(
                path,
                json=dict(
                    action="Closed",
                    note="Training evidence only. No response required.",
                ),
            )
        )
