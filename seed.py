from auth import *

with Session(engine) as s:
    for role in (
        "admin",
        "operator",
        "citizen",
        "police",
        "ambulance",
        "fire",
        "hospital",
        "police2",
    ):
        if not one(s, "select id from users where name=:n", n=role):
            password = secrets.token_urlsafe(15)
            uid = create(
                s,
                Registration(
                    name=role,
                    password=password,
                    role=role.rstrip("2"),
                    department="Training • " + role.title(),
                ),
                True,
            )
            with (root / "accounts.txt").open("a") as f:
                f.write(role + " " + password + "\n")
            if role.rstrip("2") in units:
                run(
                    s,
                    "insert into locations(vehicle,lat,lon,accuracy,sim) select id,28.45+id*0.008,77.5+id*0.002,0,true from vehicles where uid=:u",
                    u=uid,
                )
                run(
                    s,
                    "update availability set ready=true where vehicle in(select id from vehicles where uid=:u)",
                    u=uid,
                )
            if role == "hospital":
                run(s, "insert into hospitals values(:u,6,true,28.49,77.52)", u=uid)
                run(s, "insert into capabilities values(:u,'Emergency')", u=uid)
            s.commit()
