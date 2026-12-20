from auth import *
import math

rules = {
    "Road accident": ["police", "ambulance"],
    "Vehicle fire": ["fire", "police"],
    "Building fire": ["fire", "police", "ambulance"],
    "Smoke": ["fire"],
    "Medical": ["ambulance"],
    "Other": ["police"],
}


def distance(a, b):
    x, y = map(math.radians, [a["lat"], b["lat"]])
    return round(
        12742
        * math.asin(
            min(
                1,
                math.sqrt(
                    math.sin((x - y) / 2) ** 2
                    + math.cos(x)
                    * math.cos(y)
                    * math.sin(math.radians(a["lon"] - b["lon"]) / 2) ** 2
                ),
            )
        ),
        3,
    )


def plan(h):
    check(h and set(h) <= rules.keys(), "Select incident type", 400)
    return sorted(set(k for t in h for k in rules[t])), (
        "High"
        if len(set(h)) > 1 or set(h) & {"Vehicle fire", "Building fire", "Medical"}
        else "Standard"
    )


def allowed(s, u, i, lock=False):
    a = one(
        s, "select * from incidents where id=:i" + (" for update" if lock else ""), i=i
    )
    check(
        a
        and (
            u["role"] in staff
            or a["owner_id"] == u["id"]
            or one(
                s,
                "select id from assignments where uid=:u and incident=:i and state not in ('Rejected','Cancelled')",
                i=i,
                u=u["id"],
            )
        )
    )
    return a


def notify(s, i, msg, chat=False):
    run(
        s,
        """insert into notifications(uid,incident,body) select id,:i,:m from users where verified and
    (role in ('admin','operator') or id=(select owner_id from incidents where id=:i) or
    (:agency and id in(select uid from assignments where incident=:i and active)))""",
        i=i,
        m=msg,
        agency=not chat,
    )


def event(s, i, uid, msg):
    run(
        s,
        "insert into timeline(incident,actor,body) values(:i,:u,:m)",
        i=i,
        u=uid,
        m=msg,
    )
    run(s, "insert into audit(actor,action) values(:u,:m)", u=uid, m=f"#{i} {msg}")
    notify(s, i, msg)


def fleet(s):
    return query(
        s,
        """select v.*,u.name,a.ready,l.lat,l.lon,l.accuracy,l.at,l.sim,
    exists(select 1 from assignments where uid=v.uid and active) busy
    from vehicles v join users u on u.id=v.uid join availability a on a.vehicle=v.id
    left join lateral (select * from locations where vehicle=v.id order by id desc limit 1) l on true where verified""",
    )


def hospitals(s):
    return query(
        s,
        """select h.*,d.name,array(select c.name from capabilities c where c.uid=h.uid) services
    from hospitals h join users u on u.id=h.uid join departments d on d.id=u.dept where verified""",
    )


def rank(a, rows):
    return sorted(
        [
            dict(v, km=distance(a, v))
            for v in rows
            if v["lat"] is not None
            and (
                "capability" not in v
                or v.get("sim")
                or time.time() - v["at"].timestamp() < 180
            )
            and v["ready"]
            and not v.get("busy")
            and v.get("beds", 1) > 0
        ],
        key=lambda x: x["km"],
    )


class Command(BaseModel):
    action: str = Field(max_length=50)
    note: str = Field(default="", max_length=1200)
    hazards: list[str] = Field(default=[], max_length=6)
    required: list[str] = Field(default=[], max_length=3)
    target: int = 0
    lat: float = Field(default=0, ge=-90, le=90)
    lon: float = Field(default=0, ge=-180, le=180)
    accuracy: float = Field(default=0, ge=0, le=100000)
    demo: bool = False
    sim: bool = False
    ready: bool = False
    beds: int = Field(default=0, ge=0, le=10000)
    eta: int = Field(default=15, ge=1, le=1440)
    services: list[str] = Field(default=[], max_length=20)


@app.post("/api/report")
def report(b: Command, u=U, s=S):
    check(u["role"] in (*staff, "citizen") and b.note.strip())
    plan(b.hazards)
    i = one(
        s,
        "insert into incidents(owner_id,details,lat,lon,hazards) values(:u,:n,:x,:y,:h) returning id",
        u=u["id"],
        n=b.note,
        x=b.lat,
        y=b.lon,
        h=b.hazards,
    )["id"]
    event(s, i, u["id"], "Reported")
    if b.demo:
        required, sev = plan(b.hazards)
        run(
            s,
            "update incidents set demo=true,status='Confirmed',required=:req,severity=:sev where id=:i",
            req=required,
            sev=sev,
            i=i,
        )
        event(
            s,
            i,
            u["id"],
            "Training drill • reporter selected simulated dispatch • "
            + ", ".join(required),
        )
        allocate(s, one(s, "select * from incidents where id=:i", i=i))
    s.commit()
    return i


@app.post("/api/profile")
def profile(b: Command, u=U, s=S):
    uid = u["id"]
    if b.action == "Verify":
        check(u["role"] == "admin")
        check(
            one(
                s,
                "update users set verified=true where id=:i and not verified returning id",
                i=b.target,
            ),
            "Account already verified or missing",
            409,
        )
        run(
            s,
            "insert into notifications(uid,body) values(:i,'Approved • set duty and location in Profile')",
            i=b.target,
        )
    elif b.action == "Facility":
        check(
            u["role"] == "hospital"
            and b.services
            and all(0 < len(x) <= 64 for x in b.services)
        )
        run(
            s,
            """insert into hospitals values(:u,:beds,:ready,:lat,:lon) on conflict(uid) do update set
        beds=:beds,ready=:ready,lat=:lat,lon=:lon""",
            u=uid,
            **b.model_dump(),
        )
        run(s, "delete from capabilities where uid=:u", u=uid)
        for x in set(b.services):
            run(s, "insert into capabilities values(:u,:x)", u=uid, x=x)
    else:
        check(u["role"] in units)
        v = one(s, "select id from vehicles where uid=:u", u=uid)["id"]
        if b.action == "Availability":
            run(s, "update availability set ready=:r where vehicle=:v", r=b.ready, v=v)
        else:
            check(b.action == "Location")
            run(
                s,
                "insert into locations(vehicle,lat,lon,accuracy,sim) values(:v,:lat,:lon,:accuracy,:sim)",
                v=v,
                **b.model_dump(),
            )
        for row in query(
            s, "select incident from assignments where uid=:u and active", u=uid
        ):
            notify(s, row["incident"], u["name"] + " • " + b.action)
    run(
        s,
        "insert into audit(actor,action) values(:u,:a)",
        u=uid,
        a=b.action + " " + str(b.target),
    )
    run(
        s,
        "insert into notifications(uid,body) select id,:a from users where role in ('admin','operator')",
        a=b.action,
    )
    s.commit()
    return True


stages = [
    "Confirmed",
    "Resources Assigned",
    "Dispatched",
    "Responders Arrived",
    "Rescue In Progress",
    "Patient Transport",
    "Hospital Received",
    "Resolved",
    "Closed",
]


def advance(s, i, status):
    run(s, "update incidents set status=:t where id=:i", i=i, t=status)


def offer(s, i, uid, kind, eta=None):
    run(
        s,
        "insert into assignments(incident,uid,kind,eta,sent_at) values(:i,:u,:k,:e,clock_timestamp())",
        i=i,
        u=uid,
        k=kind,
        e=eta,
    )
    event(
        s,
        i,
        None,
        kind.title()
        + " • request sent to "
        + one(s, "select name from users where id=:u", u=uid)["name"],
    )


def allocate(s, a, target=0):
    i = a["id"]
    for k in sorted(a["required"]):
        if one(
            s,
            "select id from assignments where incident=:i and kind=:k and (active or state='Completed')",
            i=i,
            k=k,
        ):
            continue
        candidates = rank(
            a,
            [
                v
                for v in fleet(s)
                if v["capability"] == k
                and (not a.get("demo") or (v["sim"] and v["name"] in (k, k + "2")))
            ],
        )
        for v in sorted(candidates, key=lambda v: v["uid"] != target):
            if one(
                s,
                "select id from assignments where incident=:i and uid=:u and state='Rejected'",
                i=i,
                u=v["uid"],
            ):
                continue
            if not one(
                s,
                "select vehicle from availability where vehicle=:v and ready for update skip locked",
                v=v["id"],
            ):
                continue
            if one(s, "select id from assignments where active and uid=:u", u=v["uid"]):
                continue
            offer(s, i, v["uid"], k)
            if a["status"] == "Confirmed":
                advance(s, i, "Resources Assigned")
            break
        else:
            event(s, i, None, "No available " + k + " • retry allocation")


@app.post("/api/incident/{i}")
def act(i: int, b: Command, u=U, s=S):
    a = allowed(s, u, i, True)
    uid, r = u["id"], u["role"]
    op = r in staff
    t, x, n = a["status"], b.action, b.note.strip()
    check(t != "Closed", "Already closed", 409)

    def valid(ok):
        check(ok, "Invalid transition or missing justification", 409)

    msg = x + (" • " + n if n else "")
    if x == "Chat":
        check((op or uid == a["owner_id"]) and n)
        run(
            s,
            "insert into messages(incident,actor,body) values(:i,:u,:n)",
            i=i,
            u=uid,
            n=n,
        )
        notify(s, i, "New message", True)
    elif x == "Confirm evidence":
        check(uid == a["owner_id"] and n)
    elif x == "Note":
        check(
            n
            and (
                op
                or one(
                    s,
                    "select id from assignments where incident=:i and uid=:u and active",
                    i=i,
                    u=uid,
                )
            )
        )
    elif op:
        if x == "Under Review":
            valid(t == "Reported")
            advance(s, i, x)
        elif x == "Confirmed":
            valid(t == "Under Review")
            req, sev = plan(b.hazards)
            valid(
                b.required
                and set(b.required) <= set(units)
                and (set(req) == set(b.required) or n)
            )
            run(
                s,
                "update incidents set status='Confirmed',hazards=:h,required=:r,severity=:v where id=:i",
                i=i,
                h=b.hazards,
                r=sorted(set(b.required)),
                v=sev,
            )
            msg += " • " + sev + " • " + ", ".join(b.required)
        elif x == "Allocate":
            valid(t in stages[:-2])
            allocate(s, a, b.target)
        elif x == "Resolved":
            valid(t in stages[1:-2])
            done = query(
                s,
                "select kind from assignments where incident=:i and state in ('Completed','Hospital Received')",
                i=i,
            )
            valid(
                set(a["required"]) <= {d["kind"] for d in done}
                and not one(
                    s, "select id from assignments where incident=:i and active", i=i
                )
            )
            advance(s, i, x)
        elif x == "Closed":
            valid(t == "Resolved" or len(n) >= 8)
            run(
                s,
                "update hospitals set beds=beds+1 where uid in(select uid from assignments where incident=:i and active and kind='hospital')",
                i=i,
            )
            notify(s, i, msg)
            run(
                s,
                "update assignments set active=false,state='Cancelled' where incident=:i and active",
                i=i,
            )
            advance(s, i, x)
        else:
            valid(False)
    else:
        task = one(
            s,
            "select * from assignments where incident=:i and uid=:u and active",
            i=i,
            u=uid,
        )
        check(task)
        old = task["state"]
        hosp = one(
            s,
            "select * from assignments where incident=:i and kind='hospital' and (active or state='Hospital Received')",
            i=i,
        )
        if x == "Request hospital":
            valid(r == "ambulance" and old == "Patient pickup" and not hosp)
            valid(
                one(
                    s,
                    "update hospitals set beds=beds-1 where uid=:u and ready and beds>0 returning uid",
                    u=b.target,
                )
            )
            offer(s, i, b.target, "hospital", b.eta)
            msg += f" • ETA {b.eta} min"
        else:
            transitions = {
                "Offered": ["Accepted", "Rejected"],
                "Accepted": ["Dispatched"],
                "Dispatched": ["Responders Arrived"],
                "Responders Arrived": ["Rescue In Progress"],
                "Rescue In Progress": ["Completed", "Patient pickup"]
                if r == "ambulance"
                else ["Completed"],
                "Patient pickup": ["Patient Transport"],
                "Patient Transport": ["Completed"],
            }
            if r == "hospital":
                transitions = {
                    "Offered": ["Accepted", "Rejected"],
                    "Accepted": ["Hospital Received"],
                }
                if x == "Hospital Received":
                    valid(t == "Patient Transport")
                if x == "Rejected":
                    run(s, "update hospitals set beds=beds+1 where uid=:u", u=uid)
            valid(x in transitions.get(old, []))
            if x == "Patient Transport":
                valid(hosp and hosp["state"] == "Accepted")
            if old == "Patient Transport":
                valid(hosp and hosp["state"] == "Hospital Received")
            run(
                s,
                "update assignments set state=:x,active=:a where id=:id",
                x=x,
                a=x not in ["Completed", "Rejected", "Hospital Received"],
                id=task["id"],
            )
            if x in stages and stages.index(x) > stages.index(t):
                advance(s, i, x)
            if x == "Rejected" and r in units:
                allocate(s, a)
            msg = r + " • " + msg
            run(
                s,
                "insert into notifications(uid,incident,body) values(:u,:i,:m)",
                u=uid,
                i=i,
                m=msg,
            )
    if x != "Chat":
        event(s, i, uid, msg)
    s.commit()
    return True
