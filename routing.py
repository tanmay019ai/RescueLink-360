from dispatch import *
import httpx


@app.get("/api/route/{i}/{uid}")
def route(i: int, uid: int, u=U, s=S):
    a = allowed(s, u, i)
    check(u["role"] in staff or u["id"] == uid)
    host = os.getenv("OSRM_URL")
    check(host, "Routing is disabled. Configure an authorized OSRM server.", 503)
    check(
        one(
            s,
            "select id from assignments where uid=:u and incident=:i and active",
            u=uid,
            i=i,
        )
    )
    v = next((v for v in fleet(s) if v["uid"] == uid and v["lat"] != None), None)
    check(v, "Unit has no position", 400)
    try:
        coords = f"{v['lon']},{v['lat']};{a['lon']},{a['lat']}"
        response = httpx.get(
            host.rstrip("/")
            + "/route/v1/driving/"
            + coords
            + "?overview=full&geometries=geojson",
            timeout=5,
        )
        row = response.json()["routes"][0]
        return dict(
            km=round(row["distance"] / 1000, 2),
            minutes=round(row["duration"] / 60, 1),
            points=[p[::-1] for p in row["geometry"]["coordinates"]],
        )
    except Exception:
        raise HTTPException(503, "No road route available")
