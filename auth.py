from db import *
from fastapi import (
    FastAPI,
    Request,
    Response,
    HTTPException,
    Depends,
    WebSocket,
    UploadFile,
)
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel, Field
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from collections import defaultdict, deque
import jwt, time, asyncio
from media_limits import MAX_BYTES

app = FastAPI(
    title="RescueLink 360",
    **(
        dict(docs_url=None, redoc_url=None, openapi_url=None)
        if os.getenv("DEMO_INVITE")
        else {}
    ),
)
key = secret("JWT_KEY")
ph = PasswordHasher(memory_cost=32768, parallelism=1)
staff = ("admin", "operator")
units = ("police", "ambulance", "fire")
limits = defaultdict(deque)
origin = os.getenv("ORIGIN", "")


def check(ok, msg="Access denied", code=403):
    if not ok:
        raise HTTPException(code, msg)


def same(r):
    allowed_origins = {origin or "http://127.0.0.1:8360"}
    if os.getenv("DEMO_INVITE") and (root / "site.txt").exists():
        allowed_origins.update((root / "site.txt").read_text().splitlines())
    return r.headers.get("origin") in allowed_origins


@app.middleware("http")
async def guard(r: Request, next):
    if r.method == "POST":
        if not same(r):
            return JSONResponse({"detail": "Invalid origin"}, 403)
        limit = MAX_BYTES + 65536 if r.url.path.startswith("/api/upload/") else 1048576
        if int(r.headers.get("content-length", "999999999")) > limit:
            return JSONResponse(
                {
                    "detail": "File exceeds 256 MiB"
                    if limit > 1048576
                    else "Request too large"
                },
                413,
            )
        q = limits[r.client.host, r.url.path]
        now = time.time()
        while q and q[0] < now - 60:
            q.popleft()
        if len(q) >= (20 if r.url.path in ["/api/login", "/api/register"] else 240):
            return JSONResponse({"detail": "Try again later"}, 429)
        q.append(now)
    res = await next(r)
    res.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "X-Frame-Options": "DENY",
        }
    )
    return res


def db():
    with Session(engine) as s:
        yield s


S = Depends(db)


class Login(BaseModel):
    name: str = Field(pattern=r"^[a-zA-Z0-9_.-]{3,40}$")
    password: str = Field(min_length=12, max_length=128)


class Registration(Login):
    invite: str = Field(default="", max_length=80)
    role: str = "citizen"
    department: str = Field(default="", max_length=80)


def create(s, b, approved=False):
    check(b.role in (*units, "citizen", "operator", "hospital") or approved)
    d = None
    if b.role != "citizen":
        check(b.department.strip(), "Enter department", 400)
        d = one(
            s,
            "insert into departments(name,kind) values(:n,:k) returning id",
            n=b.department,
            k=b.role,
        )["id"]
    u = one(
        s,
        "insert into users(name,hash,role,dept,verified) values(:n,:h,:r,:d,:v) on conflict do nothing returning id",
        n=b.name.lower(),
        h=ph.hash(b.password),
        r=b.role,
        d=d,
        v=approved or b.role == "citizen",
    )
    check(u, "Username unavailable", 409)
    if b.role in units:
        v = one(
            s,
            "insert into vehicles(uid,capability) values(:id,:k) returning id",
            **u,
            k=b.role,
        )
        run(s, "insert into availability(vehicle) values(:id)", **v)
    return u["id"]


@app.post("/api/register")
def register(b: Registration, s=S):
    if os.getenv("DEMO_INVITE"):
        check(
            secrets.compare_digest(
                b.invite.encode(), os.environ["DEMO_INVITE"].encode()
            ),
            "Ask the presenter for the demo registration code.",
        )
    uid = create(s, b)
    if b.role != "citizen":
        run(
            s,
            "insert into notifications(uid,body) select id,:m from users where role='admin' and verified",
            m="Staff approval requested • " + b.name + " • " + b.role,
        )
    run(s, "insert into audit(actor,action) values(:u,'Registered')", u=uid)
    s.commit()
    return {"pending": b.role != "citizen"}


def slot(req):
    role = req.query_params.get("portal", "")
    check(
        role
        in (
            "",
            "admin",
            "operator",
            "citizen",
            "police",
            "fire",
            "ambulance",
            "hospital",
        )
    )
    return role + "_" if role else ""


def cookies(req):
    return {
        kind: req.cookies.get(slot(req) + kind, "") for kind in ("access", "refresh")
    }


def issue(s, r, uid, prefix=""):
    sid = secrets.token_hex(24)
    run(s, "insert into sessions values(:id,:u,now()+interval '7 days')", id=sid, u=uid)
    for kind, ttl in [("access", 900), ("refresh", 604800)]:
        r.set_cookie(
            prefix + kind,
            jwt.encode(
                dict(sid=sid, kind=kind, exp=int(time.time()) + ttl),
                key,
                algorithm="HS256",
            ),
            max_age=ttl,
            httponly=True,
            samesite="strict",
            secure=origin.startswith("https"),
        )
    s.commit()
    return True


@app.post("/api/login")
def login(b: Login, r: Response, request: Request, s=S):
    u = one(s, "select * from users where name=:n", n=b.name.lower())
    try:
        check(u and ph.verify(u["hash"], b.password), "Invalid credentials", 401)
    except VerificationError:
        raise HTTPException(401, "Invalid credentials")
    check(
        u["verified"],
        "Pending staff approval. The presenter signs in as admin and opens Approvals. Citizens can sign in immediately.",
    )
    check(
        not slot(request) or slot(request) == u["role"] + "_",
        "Wrong portal. Select the portal matching this account.",
    )
    run(s, "insert into audit(actor,action) values(:u,'Signed in')", u=u["id"])
    return issue(s, r, u["id"], slot(request))


def identify(s, c, kind="access"):
    try:
        p = jwt.decode(c.get(kind, ""), key, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Sign in")
    check(p["kind"] == kind)
    u = one(
        s,
        "select u.id,u.role,u.name,d.name department,x.id sid from sessions x join users u on u.id=x.uid left join departments d on d.id=u.dept where x.id=:id and x.expires>now() and verified",
        id=p["sid"],
    )
    check(u, "Session ended", 401)
    return u


def user(r: Request, s=S):
    return identify(s, cookies(r))


U = Depends(user)


@app.post("/api/refresh")
def refresh(r: Request, res: Response, s=S):
    u = identify(s, cookies(r), "refresh")
    check(one(s, "delete from sessions where id=:id returning id", id=u["sid"]))
    return issue(s, res, u["id"], slot(r))


@app.post("/api/logout")
def logout(res: Response, request: Request, u=U, s=S):
    run(s, "delete from sessions where id=:id", id=u["sid"])
    s.commit()
    for k in ["access", "refresh"]:
        res.delete_cookie(slot(request) + k)
    return True


@app.websocket("/live")
async def live(ws: WebSocket):
    if not same(ws):
        return await ws.close(code=1008)
    await ws.accept()

    def latest():
        with Session(engine) as s:
            u = identify(s, cookies(ws))
            return one(
                s, "select max(id) n from notifications where uid=:i", i=u["id"]
            )["n"]

    last = -1
    try:
        while True:
            n = await asyncio.to_thread(latest)
            if n != last:
                await ws.send_json({"revision": n})
            last = n
            await asyncio.wait_for(ws.receive_text(), 15)
            await asyncio.sleep(0.4)
    except Exception:
        try:
            await ws.close()
        except Exception:
            pass
