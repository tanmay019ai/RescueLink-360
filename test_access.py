"""Exercise verification, account scope, duty and session controls in training only."""

from test_flow import client, accounts, secrets, read

if __name__ == "__main__":
    applicant, admin = client(), client()
    name = "test_" + secrets.token_hex(4)
    credentials = dict(name=name, password=secrets.token_urlsafe(16))
    read(
        applicant.post(
            "register", json=dict(**credentials, role="admin", department="Invalid")
        ),
        403,
    )
    read(
        applicant.post(
            "register",
            json=dict(**credentials, role="police", department="Training verification"),
        )
    )
    read(applicant.post("login", json=credentials), 403)
    read(admin.post("login", json=dict(name="admin", password=accounts["admin"])))
    uid = next(
        row["id"] for row in read(admin.get("desk"))["pending"] if row["name"] == name
    )
    read(admin.post("profile", json=dict(action="Verify", target=uid)))
    read(applicant.post("login", json=credentials))
    assert not read(applicant.get("desk"))["incidents"]
    read(applicant.post("profile", json=dict(action="Verify", target=uid)), 403)
    read(
        applicant.post(
            "profile", json=dict(action="Location", sim=True, lat=28.48, lon=77.51)
        )
    )
    read(applicant.post("profile", json=dict(action="Availability", ready=True)))
    unit = next(v for v in read(admin.get("desk"))["fleet"] if v["uid"] == uid)
    assert unit["ready"] and unit["sim"] and unit["lat"] == 28.48
    read(applicant.post("profile", json=dict(action="Availability", ready=False)))
    read(applicant.post("logout"))
    read(applicant.get("desk"), 401)
    print("PASS staff verification, admin isolation, simulated GPS and sign-out")
