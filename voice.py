"""Single-worker WebRTC signalling. SDP stays in memory and expires."""

from dispatch import *
from threading import RLock

calls = {}
guard_call = RLock()


class Signal(BaseModel):
    action: str
    incident: int = 0
    target: int = 0
    token: str = Field(default="", max_length=48)
    sdp: str = Field(default="", max_length=24000)


def valid_pair(s, c):
    return one(
        s,
        """select a.id from assignments a join incidents i on i.id=a.incident
        where a.incident=:i and a.uid=:u and a.active and i.status!='Closed'
        and (i.owner_id=:owner or exists(select 1 from users where id=:owner and role in ('admin','operator') and verified))""",
        i=c["incident"],
        u=c["callee"],
        owner=c["caller"],
    )


def expire_calls():
    for key, c in list(calls.items()):
        if time.monotonic() > c["deadline"]:
            calls.pop(key, None)


def current_call(s, uid):
    with guard_call:
        expire_calls()
        for c in list(calls.values()):
            if uid not in (c["caller"], c["callee"]):
                continue
            if not valid_pair(s, c):
                calls.pop(c["token"], None)
                return None
            return {
                k: v
                for k, v in c.items()
                if k not in ("deadline", "offer" if uid == c["caller"] else "answer")
            }


@app.post("/api/voice")
def voice(b: Signal, u=U, s=S):
    uid = u["id"]
    with guard_call:
        expire_calls()
        if b.action == "ring":
            allowed(s, u, b.incident)
            check(b.sdp.startswith("v=0") and b.target != uid, "Invalid call", 400)
            c = dict(
                caller=uid,
                caller_name=u["name"],
                callee=b.target,
                incident=b.incident,
                token=secrets.token_hex(12),
                offer=b.sdp,
                answer=None,
                deadline=time.monotonic() + 45,
            )
            check(
                valid_pair(s, c),
                "Only the reporter or control room can call an assigned team.",
            )
            check(
                not any(
                    {uid, b.target} & {x["caller"], x["callee"]} for x in calls.values()
                ),
                "One participant is already on a call",
                409,
            )
            calls[c["token"]] = c
            label = (
                "In-app call requested • "
                + one(s, "select name from users where id=:u", u=b.target)["name"]
            )
        else:
            c = calls.get(b.token)
            check(
                c and uid in (c["caller"], c["callee"]), "Call ended or timed out", 409
            )
            if b.action == "answer":
                check(
                    uid == c["callee"]
                    and not c["answer"]
                    and valid_pair(s, c)
                    and b.sdp.startswith("v=0")
                )
                c.update(answer=b.sdp, deadline=time.monotonic() + 900)
                label = "In-app call answered"
            else:
                check(b.action == "end")
                calls.pop(b.token)
                label = "In-app call ended"
        event(s, c["incident"], uid, label)
        s.commit()
        return c["token"]
