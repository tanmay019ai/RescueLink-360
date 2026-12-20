from routing import *
from voice import *
from fastapi.staticfiles import StaticFiles
import threading, traceback


@app.post("/api/received/{i}")
def received(i: int, u=U, s=S):
    a = allowed(s, u, i)
    if u["role"] in staff:
        changed = one(
            s,
            "insert into receipts(incident,uid) values(:i,:u) on conflict do nothing returning incident",
            i=i,
            u=u["id"],
        )
    else:
        changed = one(
            s,
            "update assignments set delivered_at=clock_timestamp() where incident=:i and uid=:u and active and delivered_at is null returning id",
            i=i,
            u=u["id"],
        )
    if changed:
        event(
            s,
            i,
            u["id"],
            ("Control room" if u["role"] in staff else u["role"].title())
            + " • received by portal",
        )
    s.commit()
    return True


@app.get("/api/revision")
def revision(u=U, s=S):
    return one(s, "select max(id) revision from notifications where uid=:u", u=u["id"])


@app.get("/api/desk")
def desk(u=U, s=S):
    uid, r = u["id"], u["role"]
    op = r in staff
    u.pop("sid")
    return dict(
        user=u,
        rules=rules,
        voice=current_call(s, uid),
        awaiting=[
            x["incident"]
            for x in query(
                s,
                "select incident from assignments where uid=:u and active and delivered_at is null",
                u=uid,
            )
        ],
        review_pending=[
            x["id"]
            for x in query(
                s,
                "select id from incidents i where status!='Closed' and not exists(select 1 from receipts where incident=i.id and uid=:u) order by id desc limit 100",
                u=uid,
            )
        ]
        if op
        else [],
        incidents=query(
            s,
            """select * from incidents where :op or owner_id=:u or id in
    (select incident from assignments where uid=:u and state not in ('Rejected','Cancelled')) order by id desc""",
            op=op,
            u=uid,
        ),
        notifications=query(
            s,
            "select * from notifications where uid=:u order by id desc limit 60",
            u=uid,
        ),
        fleet=[v for v in fleet(s) if op or v["uid"] == uid],
        hospitals=[v for v in hospitals(s) if op or v["uid"] == uid],
        pending=query(
            s,
            "select u.id,u.name,u.role,d.name department from users u join departments d on d.id=u.dept where not verified",
        )
        if r == "admin"
        else [],
        audit=query(s, "select * from audit order by id desc limit 100")
        if r == "admin"
        else [],
    )


@app.get("/api/incident/{i}")
def detail(i: int, u=U, s=S):
    a = allowed(s, u, i)
    req, sev = plan(a["hazards"])
    tasks = query(
        s,
        "select a.*,u.name,d.name department from assignments a join users u on a.uid=u.id join departments d on d.id=u.dept where incident=:i order by a.id",
        i=i,
    )
    assigned = {t["uid"] for t in tasks if t["active"]}
    op = u["role"] in staff
    media = query(
        s, "select id,mime,state,summary from media where incident=:i order by id", i=i
    )
    for m in media:
        m["results"] = query(
            s,
            "select * from detections where media=:id order by seconds limit 500",
            id=m["id"],
        )
    return dict(
        **a,
        routing=bool(os.getenv("OSRM_URL")),
        tasks=tasks,
        reviewed=one(
            s,
            "select min(received_at) received_at from receipts where incident=:i",
            i=i,
        )["received_at"],
        recommend=req,
        priority=sev,
        media=media,
        vehicles=[v for v in fleet(s) if v["uid"] in assigned],
        ranking=rank(a, fleet(s)) if op else [],
        facilities=rank(a, hospitals(s)) if op or u["role"] == "ambulance" else [],
        timeline=query(
            s,
            "select t.*,u.name from timeline t left join users u on u.id=t.actor where incident=:i order by t.id",
            i=i,
        ),
        messages=query(
            s,
            "select m.*,u.name from messages m join users u on u.id=m.actor where incident=:i order by m.id",
            i=i,
        )
        if op or u["id"] == a["owner_id"]
        else [],
    )


@app.post("/api/upload/{i}")
def upload(i: int, file: UploadFile, u=U, s=S):
    a = allowed(s, u, i, True)
    check((u["id"] == a["owner_id"] or u["role"] in staff) and a["status"] != "Closed")
    from media_limits import save_upload

    path, mime = save_upload(file, root / secrets.token_hex(20))
    run(
        s, "insert into media(incident,path,mime) values(:i,:p,:m)", i=i, p=path, m=mime
    )
    event(s, i, u["id"], "Evidence queued")
    s.commit()
    return True


@app.get("/api/media/{mid}")
def media(mid: int, processed: bool = False, u=U, s=S):
    m = one(s, "select * from media where id=:id", id=mid)
    check(m)
    allowed(s, u, m["incident"])
    check(not processed or m["state"] == "Ready")
    video = m["mime"].startswith("video")
    return FileResponse(
        m["path"] + ((".mp4" if video else ".jpg") if processed else ""),
        media_type="image/jpeg" if processed and not video else m["mime"],
    )


def work(stop):
    while not stop.is_set():
        try:
            with Session(engine) as s:
                m = one(
                    s,
                    """update media set state='Processing',started=now() where id=(select id from media where state='Queued'
                or (state='Processing' and started<now()-interval '30 minutes') order by id limit 1 for update skip locked) returning *""",
                )
                if m:
                    notify(s, m["incident"], "Processing evidence")
                    s.commit()
                    try:
                        from vision import analyze

                        def progress(percent):
                            run(
                                s,
                                "update media set started=now(),summary=:p where id=:id",
                                p=f"{percent}% analyzed",
                                id=m["id"],
                            )
                            s.commit()

                        rows, summary = analyze(
                            m["path"], m["mime"].startswith("video"), progress
                        )
                        if rows:
                            s.execute(
                                text(
                                    "insert into detections values(:media,:seconds,:label,:score,:box,:track)"
                                ),
                                [dict(row, media=m["id"]) for row in rows],
                            )
                        state = "Ready"
                    except Exception:
                        traceback.print_exc()
                        s.rollback()
                        state, summary = (
                            "Failed",
                            "Analysis incomplete. Try re-exporting as H.264 MP4. Original retained for review.",
                        )
                    run(
                        s,
                        "update media set state=:st,summary=:msg where id=:id",
                        st=state,
                        msg=summary,
                        id=m["id"],
                    )
                    event(s, m["incident"], None, "Analysis " + state + " • " + summary)
                    s.commit()
                    continue
        except Exception:
            traceback.print_exc()
        stop.wait(1)


@app.on_event("startup")
def start():
    app.state.stop = threading.Event()
    app.state.worker = threading.Thread(
        target=work, args=(app.state.stop,), daemon=True
    )
    app.state.worker.start()


@app.on_event("shutdown")
def shutdown():
    app.state.stop.set()
    app.state.worker.join(timeout=5)


if Path("out").exists():
    app.mount("/", StaticFiles(directory="out", html=True))
