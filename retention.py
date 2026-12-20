"""Run daily with --apply to expire closed evidence, messages, old GPS and expired sessions."""

from db import *
import sys

days = max(1, int(os.getenv("RETENTION_DAYS", "30")))
with Session(engine) as s:
    cutoff = one(s, "select now()-:n * interval '1 day' dt", n=days)["dt"]
    ids = [
        r["id"]
        for r in query(
            s,
            """select id from incidents where status='Closed' and
        (select max(at) from timeline where incident=incidents.id)<:dt""",
            dt=cutoff,
        )
    ]
    print("Eligible closed incidents", ids)
    if "--apply" in sys.argv:
        for i in ids:
            for m in query(s, "select * from media where incident=:i for update", i=i):
                p = Path(m["path"]).resolve()
                if p.parent != root.resolve():
                    raise ValueError("Unexpected media location")
                for suffix in ["", ".jpg", ".mp4"]:
                    Path(str(p) + suffix).unlink(missing_ok=True)
                run(s, "delete from detections where media=:m", m=m["id"])
            run(s, "delete from media where incident=:i", i=i)
            run(s, "delete from messages where incident=:i", i=i)
            run(s, "update incidents set details='Expired' where id=:i", i=i)
        run(s, "delete from sessions where expires<now()")
        run(s, "delete from locations where at<:dt", dt=cutoff)
        run(s, "delete from notifications where at<:dt", dt=cutoff)
        run(s, "insert into audit(action) values('Retention job completed')")
        s.commit()
