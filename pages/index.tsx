import { useState, useEffect, useRef } from "react";
import { usePhone } from "../call";
function portalName() {
  if (typeof window === "undefined") return "";
  const name = new URLSearchParams(location.search).get("portal") || "";
  return Object.hasOwn(roles, name) ? name : "";
}
function scoped(url: string) {
  return (
    url +
    (portalName()
      ? (url.includes("?") ? "&" : "?") + "portal=" + portalName()
      : "")
  );
}
import Head from "next/head";
import dynamic from "next/dynamic";
const MapPanel = dynamic(() => import("../map"), { ssr: false });
const roles: any = {
  citizen: "Citizen",
  operator: "Control room",
  police: "Police",
  ambulance: "Ambulance",
  fire: "Fire brigade",
  hospital: "Hospital",
  admin: "Super administrator",
};
const date = (t: string) => new Date(t).toLocaleString();
let refresh: Promise<Response> | null = null;
async function api(path: string, b?: any, retry = true): Promise<any> {
  const res = await fetch(
    scoped("/api/" + path),
    b
      ? {
          method: "POST",
          headers:
            b instanceof FormData ? {} : { "Content-Type": "application/json" },
          body: b instanceof FormData ? b : JSON.stringify(b),
        }
      : {},
  );
  if (res.status === 401 && retry && path !== "login") {
    refresh ??= fetch(scoped("/api/refresh"), { method: "POST" }).finally(
      () => (refresh = null),
    );
    if ((await refresh).ok) return api(path, b, false);
  }
  if (!res.ok) {
    const j = await res.json().catch(() => ({}));
    throw Error(
      typeof j.detail === "string"
        ? j.detail
        : res.status === 413
          ? "Hosting upload limit reached. Use a shorter MP4 or the direct demo link."
          : res.status >= 500
            ? "Demo server unavailable. Check that the presenter laptop and HTTPS tunnel are online."
            : "Check the form values",
    );
  }
  return res.json();
}
function fields(e: any): any {
  e.preventDefault();
  return Object.fromEntries(new FormData(e.currentTarget));
}
function choices(all: string[], arr: string[], set: any) {
  return (
    <div className="flex gap-2 flex-wrap">
      {all.map((x) => (
        <button
          type="button"
          key={x}
          className={arr.includes(x) ? "chosen" : "light"}
          onClick={() =>
            set(arr.includes(x) ? arr.filter((y) => y !== x) : [...arr, x])
          }
        >
          {x}
        </button>
      ))}
    </div>
  );
}
function Evidence({ m }: { m: any }) {
  const media = (p: boolean) => {
    let url = scoped("/api/media/" + m.id + "?processed=" + p);
    return (
      <div>
        <small>{p ? "ANNOTATED" : "ORIGINAL"}</small>
        {m.mime.startsWith("video") ? (
          <video
            controls
            playsInline
            preload="metadata"
            style={{
              maxHeight: 360,
              width: "100%",
              background: "#122737",
              borderRadius: 10,
            }}
            src={url}
          />
        ) : (
          <a href={url} target="_blank">
            <img src={url} alt="Incident evidence" />
          </a>
        )}
        {p && (
          <a href={url} download>
            ↓ Download
          </a>
        )}
      </div>
    );
  };
  return (
    <section>
      <div className="grid sm:grid-cols-2 gap-3">
        {media(false)}
        {m.state === "Ready" && media(true)}
      </div>
      <b>
        {m.state} · {m.summary}
      </b>
      {m.state === "Processing" && (
        <progress
          aria-label="Analysis progress"
          className="w-full"
          max={100}
          value={parseInt(m.summary) || undefined}
        />
      )}
      <details>
        <summary>Detection samples · first 500</summary>
        <div className="scroll">
          {m.results.map((r: any, k: number) => (
            <p key={k}>
              {r.seconds.toFixed(2)}s · {r.label} #{r.track} ·{" "}
              {(100 * r.score).toFixed(1)}% · [{r.box.join(", ")}]
            </p>
          ))}
        </div>
      </details>
    </section>
  );
}
export default function Home() {
  const [busy, setBusy] = useState(""),
    [reportTypes, setReportTypes] = useState<string[]>([]),
    [route, setRoute] = useState<any>(),
    [d, D] = useState<any>(),
    [a, A] = useState<any>(),
    [reg, R] = useState(false),
    [msg, M] = useState(""),
    [online, O] = useState(false),
    [tab, T] = useState("Queue"),
    [h, H] = useState<string[]>([]),
    [req, Q] = useState<string[]>([]),
    [gps, G] = useState(false),
    [search, F] = useState("");
  const submitting = useRef(false),
    id = useRef(0),
    version = useRef(0);
  const u = d?.user,
    r = u?.role,
    op = ["operator", "admin"].includes(r),
    unit = d?.fleet.find((v: any) => v.uid === u.id),
    facility = d?.hospitals.find((v: any) => v.uid === u.id);
  const [portal, setPortal] = useState(""),
    [alert, setAlert] = useState<any>(),
    [signupRole, setSignupRole] = useState("citizen");
  const lastNotice = useRef<number | null>(null);
  const phone = usePhone(api, d, () => load(), M);
  useEffect(() => {
    setPortal(portalName());
    if (portalName() && portalName() !== "admin") setSignupRole(portalName());
  }, []);
  useEffect(() => {
    if (!d) return;
    const newest = d.notifications[0];
    const unseen = d.notifications.filter(
      (n: any) => n.id > (lastNotice.current ?? Infinity),
    );
    const important =
      unseen.find((n) => n.body.endsWith("request sent to " + d.user.name)) ||
      unseen.find(
        (n: any) =>
          n.body === "Reported" ||
          n.body.includes("request sent to") ||
          n.body.includes("approval requested"),
      );
    if (important) {
      setAlert(important);
      phone.ring();
      if (
        important.incident &&
        important.incident !== id.current &&
        tab === "Queue" &&
        (!a || a.status === "Closed") &&
        r !== "citizen"
      ) {
        load(important.incident);
      }
    } else if (
      unseen.length &&
      newest &&
      !newest.body.includes("received by portal")
    )
      setAlert((old: any) =>
        old?.body?.includes("request sent to") &&
        !newest.body.includes("Accepted") &&
        !newest.body.includes("Closed")
          ? old
          : newest,
      );
    lastNotice.current = newest?.id || 0;
    for (const i of [...d.awaiting, ...d.review_pending])
      api("received/" + i, {}).catch(() => {});
  }, [d]);
  const shown = useRef(0);
  async function load(next = id.current) {
    if (next) id.current = next;
    const ticket = ++version.current;
    try {
      const desk = await api("desk");
      const selected =
        desk.incidents.find((i: any) => i.id === next) || desk.incidents[0];
      const item = selected ? await api("incident/" + selected.id) : null;
      if (ticket !== version.current) return;
      if (shown.current !== item?.id) {
        shown.current = item?.id || 0;
        setRoute(undefined);
        H(item?.hazards || []);
        Q(item?.recommend || []);
      }
      id.current = item?.id || 0;
      D(desk);
      A(item);
    } catch (e: any) {
      if (e.message === "Sign in" || e.message === "Session ended")
        D(undefined);
      else M(e.message);
    }
  }
  async function go(fn: () => Promise<any>) {
    try {
      M("");
      await fn();
    } catch (e: any) {
      M(e.message);
    }
  }
  useEffect(() => {
    load();
    navigator.serviceWorker?.register("/sw.js");
  }, []);
  useEffect(() => {
    if (!u) return;
    if (location.hostname.endsWith(".vercel.app")) {
      let alive = true,
        timer: any,
        revision = -1;
      const check = async () => {
        try {
          const data = await api("revision");
          if (!alive) return;
          O(true);
          if (data.revision !== revision) {
            revision = data.revision;
            await load();
          }
        } catch {
          O(false);
        }
        if (alive) timer = setTimeout(check, 1800);
      };
      check();
      return () => {
        alive = false;
        clearTimeout(timer);
      };
    }
    let stop = false,
      ws: WebSocket,
      t: any;
    function connect() {
      ws = new WebSocket(
        location.origin.replace(/^http/, "ws") + scoped("/live"),
      );
      ws.onmessage = () => {
        O(true);
        load();
      };
      ws.onclose = () => {
        O(false);
        if (!stop) {
          load();
          t = setTimeout(connect, 3000);
        }
      };
    }
    connect();
    const timer = setInterval(() => {
      if (ws.readyState === 1) ws.send("sync");
    }, 1300);
    const poll = setInterval(() => load(), 30000);
    return () => {
      stop = true;
      clearTimeout(t);
      clearInterval(timer);
      clearInterval(poll);
      ws.close();
    };
  }, [u?.id]);
  useEffect(() => {
    if (!gps || !unit) return;
    let last = 0;
    const watch = navigator.geolocation.watchPosition(
      ({ coords: c }) => {
        if (Date.now() - last < 5000) return;
        last = Date.now();
        profile("Location", {
          lat: c.latitude,
          lon: c.longitude,
          accuracy: c.accuracy,
        });
      },
      (e) => {
        M(e.message);
        G(false);
      },
      { enableHighAccuracy: true },
    );
    return () => navigator.geolocation.clearWatch(watch);
  }, [gps, u?.id]);
  const profile = (action: string, data: any) =>
    go(async () => {
      await api("profile", { action, ...data });
      await load();
    });
  const act = (action: string, data: any = {}) =>
    go(async () => {
      await api("incident/" + a.id, { action, ...data });
      await load();
    });
  const analyzing = a?.media.some((m: any) =>
    ["Processing", "Queued"].includes(m.state),
  );
  useEffect(() => {
    if (!analyzing || !u) return;
    const timer = setInterval(() => load(), 4000);
    return () => clearInterval(timer);
  }, [analyzing, u?.id]);
  function validateFiles(files: File[]) {
    for (const f of files) {
      if (!f.size) throw Error(f.name + " is empty.");
      if (f.size > 256 * 1024 * 1024) throw Error(f.name + " exceeds 256 MiB.");
    }
  }
  async function upload(i: number, files: File[]) {
    try {
      validateFiles(files);
      for (const [index, f] of files.entries()) {
        setBusy(
          "Uploading " + (index + 1) + " of " + files.length + " · " + f.name,
        );
        const body = new FormData();
        body.append("file", f);
        await api("upload/" + i, body);
      }
    } catch (e: any) {
      throw Error(
        "Report #" +
          i +
          " is saved. " +
          e.message +
          " Check Evidence before retrying any missing files here.",
      );
    } finally {
      setBusy("");
      await load(i);
    }
  }
  function addFiles(e: any) {
    const files = Array.from(e.currentTarget.files || []) as File[];
    e.currentTarget.value = "";
    if (files.length) go(() => upload(a.id, files));
  }
  const task = a?.tasks.find((t: any) => t.active && t.uid === u?.id);
  const options: any = {
    Offered: ["Accepted", "Rejected"],
    Accepted: [r === "hospital" ? "Hospital Received" : "Dispatched"],
    Dispatched: ["Responders Arrived"],
    "Responders Arrived": ["Rescue In Progress"],
    "Rescue In Progress":
      r === "ambulance" ? ["Patient pickup", "Completed"] : ["Completed"],
    "Patient pickup": ["Patient Transport"],
    "Patient Transport": ["Completed"],
  };
  const head = (
    <>
      <Head>
        <title>RescueLink 360 · Response desk</title>
        <link rel="manifest" href="/manifest.webmanifest" />
        <meta name="theme-color" content="#102639" />
      </Head>
      {busy && (
        <div
          className="toast"
          role="status"
          style={{
            background: "#00766d",
            color: "white",
            padding: 12,
            borderRadius: 10,
          }}
        >
          {busy}
        </div>
      )}
      {msg && (
        <button className="toast" onClick={() => M("")}>
          {msg} ×
        </button>
      )}
    </>
  );
  const brand = (
    <strong className="brand">
      <i>✚</i> RescueLink <em>360</em>
    </strong>
  );
  const links = (
    <div className="portalLinks">
      {Object.keys(roles).map((k) => (
        <a
          className={portal === k ? "current" : ""}
          key={k}
          href={"/?portal=" + k}
          target="_blank"
          rel="noopener"
        >
          {roles[k]} ↗
        </a>
      ))}
    </div>
  );
  const about = (
    <details>
      <summary>About RescueLink 360</summary>
      <p>
        Intelligent Emergency Detection and Integrated Multi-Agency Response
        System
      </p>
      <p>Tanmay Srivastav · Galgotias University · B.Tech CSE (AI & ML)</p>
      <p>
        Separate reporting channels delay coordination. This workspace links
        evidence review, available responders and hospital handover in one
        timeline.
      </p>
      <p>
        Design thinking · Understand citizen and responder delays, define
        coordination gaps, explore dispatch rules, prototype role portals and
        test handovers across accounts.
      </p>
    </details>
  );
  if (!u)
    return (
      <main className="login">
        {head}
        <div className="intro">
          {brand}
          <div className="radar">
            <span>✚</span>
          </div>
          <small>INTERNAL RESPONSE NETWORK</small>
          <h1>Emergency operations</h1>
          <p>
            Report incidents, coordinate teams and follow each response through
            handover.
          </p>
        </div>
        <article>
          <small>{portal ? roles[portal] + " PORTAL" : "SECURE ACCESS"}</small>
          <h2>{reg ? "Create account" : "Sign in"}</h2>
          <form
            onSubmit={(e) => {
              const b = fields(e);
              go(async () => {
                if (reg) {
                  const result = await api("register", b);
                  R(false);
                  M(
                    result.pending
                      ? "Staff application sent. The presenter must sign in as admin → Approvals → Verify. Then sign in with this account."
                      : "Account created. Sign in.",
                  );
                } else {
                  await api("login", b);
                  await load();
                }
              });
            }}
          >
            <label>
              Username
              <input name="name" pattern="[a-zA-Z0-9_.-]{3,40}" required />
            </label>
            <label>
              Password
              <input
                type="password"
                name="password"
                required
                minLength={12}
                placeholder="12 or more characters"
              />
            </label>
            {reg && (
              <>
                <select
                  name="role"
                  value={signupRole}
                  onChange={(e) => setSignupRole(e.target.value)}
                >
                  {Object.keys(roles)
                    .filter((x) => x !== "admin")
                    .map((x) => (
                      <option key={x} value={x}>
                        {roles[x]}
                      </option>
                    ))}
                </select>
                <input
                  required={signupRole !== "citizen"}
                  name="department"
                  placeholder="Department or facility (staff only)"
                />
              </>
            )}
            {reg && (
              <>
                <p>
                  {signupRole === "citizen"
                    ? "Citizen access is immediate."
                    : "Staff accounts need approval from the demo owner. Registration alone does not grant responder access."}
                </p>
                <input
                  name="invite"
                  placeholder="Hosted demo registration code · local users leave blank"
                />
              </>
            )}
            <button>{reg ? "Register" : "Sign in →"}</button>
          </form>
          <button className="light" onClick={() => R(!reg)}>
            {reg ? "Return to sign in" : "Create an account"}
          </button>
          <p>
            Training system · No official emergency dispatch. Use fictional
            information only.
          </p>
          <h3>Open a portal</h3>
          <p>
            Use a separate tab for each role. Sign in with the matching account.
          </p>
          {links}
          <details>
            <summary>Who approves a new ID?</summary>
            <p>
              The person running the demo controls the Super administrator
              account named admin. They open Approvals and verify your
              department. Citizens can sign in immediately. A verified responder
              sets availability and location in Profile.
            </p>
          </details>
          {about}
        </article>
      </main>
    );
  const report = (
    <article>
      <h2>Report incident</h2>
      <form
        onSubmit={(e) => {
          const b = fields(e);
          if (submitting.current) return;
          const files = Array.from(
            e.currentTarget.querySelector<HTMLInputElement>(
              'input[name="file"]',
            )?.files || [],
          );
          go(async () => {
            validateFiles(files);
            submitting.current = true;
            setBusy("Saving incident…");
            try {
              const i = await api("report", {
                ...b,
                action: "Report",
                hazards: reportTypes,
                file: undefined,
              });
              T("Queue");
              await load(i);
              await upload(i, files);
            } finally {
              submitting.current = false;
              setBusy("");
            }
          });
        }}
      >
        {choices(Object.keys(d.rules), reportTypes, setReportTypes)}
        <label className="drill">
          <input type="checkbox" name="demo" /> Instant training dispatch
          <br />
          <span>
            Send the selected hazards to available simulated teams as soon as
            the report is saved. Leave off for operator review. No public
            emergency calls.
          </span>
        </label>
        <button
          type="button"
          className="light"
          onClick={(e) => {
            const form = e.currentTarget.form!;
            form.lat.value = "28.458";
            form.lon.value = "77.502";
            form.querySelector<HTMLInputElement>("[name=demo]")!.checked = true;
          }}
        >
          Use demo coordinates & instant dispatch
        </button>
        <textarea
          name="note"
          placeholder="What happened? Omit patient identifiers."
          required
        />
        <div className="flex gap-2">
          <input
            name="lat"
            type="number"
            step="any"
            required
            placeholder="Latitude"
          />
          <input
            name="lon"
            type="number"
            step="any"
            required
            placeholder="Longitude"
          />
        </div>
        <button
          type="button"
          className="light"
          onClick={(e) => {
            const f = e.currentTarget.form!;
            navigator.geolocation.getCurrentPosition(
              ({ coords: c }) => {
                f.lat.value = c.latitude;
                f.lon.value = c.longitude;
              },
              (err) => M(err.message),
            );
          }}
        >
          Use my GPS once
        </button>
        <label>
          Photos or MP4 videos · 256 MiB each · 10 minutes · up to 4K
          <input
            type="file"
            name="file"
            multiple
            accept="image/jpeg,image/png,video/mp4"
          />
        </label>
        <button disabled={!!busy}>Submit report</button>
      </form>
    </article>
  );
  const account = (
    <article key={String(u.id) + facility?.beds}>
      <h2>{u.name}</h2>
      <p>
        {roles[r]} · {u.department}
      </p>
      {unit && (
        <>
          <button
            onClick={() => profile("Availability", { ready: !unit.ready })}
          >
            {unit.ready ? "Go off duty" : "Go on duty"}
          </button>{" "}
          <button onClick={() => G(!gps)}>
            {gps ? "Stop sharing GPS" : "Share live GPS"}
          </button>
          <p>
            {unit.lat}, {unit.lon} ·{" "}
            {unit.sim ? "Simulation" : "±" + unit.accuracy + " m"} ·{" "}
            {unit.at && date(unit.at)}
          </p>
          <button
            className="light"
            disabled={gps}
            onClick={() =>
              profile("Location", {
                sim: true,
                lat: (unit.lat ?? 28.46) + 0.001,
                lon: unit.lon ?? 77.5,
              })
            }
          >
            Test mode · simulate one step north
          </button>
        </>
      )}
      {r === "hospital" && (
        <form
          onSubmit={(e) => {
            const b = fields(e);
            profile("Facility", {
              ...b,
              ready: !!b.ready,
              services: b.services.split(",").map((x: string) => x.trim()),
            });
          }}
        >
          <label>
            Available beds
            <input
              name="beds"
              type="number"
              min="0"
              required
              defaultValue={facility?.beds}
            />
          </label>
          <label>
            Capabilities
            <input
              name="services"
              required
              defaultValue={facility?.services.join(", ")}
              placeholder="Emergency, Trauma"
            />
          </label>
          {["lat", "lon"].map((x) => (
            <label key={x}>
              {x}
              <input
                name={x}
                type="number"
                step="any"
                required
                defaultValue={facility?.[x]}
              />
            </label>
          ))}
          <label>
            <input
              type="checkbox"
              name="ready"
              defaultChecked={facility?.ready}
            />{" "}
            Accepting patients
          </label>
          <button>Save facility</button>
        </form>
      )}
      {r === "admin" && (
        <>
          <h3>Awaiting verification · {d.pending.length}</h3>
          <p>
            Only a super administrator can approve staff. Check the name and
            department before granting access. Citizens do not need approval.
          </p>
          {!d.pending.length && <p>All staff requests reviewed.</p>}
          {d.pending.map((p: any) => (
            <p key={p.id}>
              {p.name} · {p.department} · {p.role}{" "}
              <button onClick={() => profile("Verify", { target: p.id })}>
                Verify
              </button>
            </p>
          ))}
          <details>
            <summary>Audit log</summary>
            {d.audit.map((p: any) => (
              <p key={p.id}>
                {date(p.at)} · {p.actor} · {p.action}
              </p>
            ))}
          </details>
        </>
      )}
      {about}
    </article>
  );
  const note = (action: string, placeholder: string) => (
    <form
      onSubmit={(e) => {
        const f = e.currentTarget;
        act(action, fields(e));
        f.reset();
      }}
    >
      <input name="note" required placeholder={placeholder} />
      <button>{action}</button>
    </form>
  );
  const closed = a?.status === "Closed";
  const review = a && op && !closed && (
    <article>
      <small>02 / DECISION</small>
      <h3>Operator review</h3>
      {a.status === "Reported" ? (
        <button onClick={() => act("Under Review")}>Start review</button>
      ) : a.status === "Under Review" ? (
        <>
          {choices(Object.keys(d.rules), h, (v: string[]) => {
            H(v);
            Q(Array.from(new Set<string>(v.flatMap((k) => d.rules[k]))));
          })}
          <p>
            High priority for fire, medical or multiple types. Otherwise
            standard. Confirm each type with a human.
          </p>
          {choices(["police", "ambulance", "fire"], req, Q)}
          <form
            onSubmit={(e) =>
              act("Confirmed", { ...fields(e), hazards: h, required: req })
            }
          >
            <input name="note" placeholder="Reason for changing agencies" />
            <button>Confirm classification</button>
          </form>
        </>
      ) : a.status !== "Resolved" ? (
        <>
          <h3>Available units</h3>
          <p>
            Ranked by straight-line distance. Live positions expire for dispatch
            after 3 minutes. SIM units are training only.
          </p>
          {a.ranking.map((v: any) => (
            <p key={v.id}>
              {v.name} · {v.capability} · {v.km} km {v.sim ? "· SIM" : ""} ·{" "}
              {date(v.at)}
            </p>
          ))}
          <form onSubmit={(e) => act("Allocate", fields(e))}>
            <select name="target">
              <option value="0">Nearest per agency</option>
              {a.ranking.map((v: any) => (
                <option key={v.uid} value={v.uid}>
                  Prefer {v.name}
                </option>
              ))}
            </select>
            <button>Allocate outstanding tasks</button>
          </form>
          <button className="light" onClick={() => act("Resolved")}>
            Mark resolved
          </button>
        </>
      ) : (
        <button onClick={() => act("Closed")}>Close incident</button>
      )}
      {a.status !== "Resolved" && (
        <details>
          <summary>Exceptional closure</summary>
          {note("Closed", "Justification · at least 8 characters")}
        </details>
      )}
    </article>
  );
  return (
    <>
      {head}
      <header>
        {brand}
        <nav>
          {[
            "Queue",
            "Alerts",
            "Profile",
            "Portals",
            ...(r === "admin" ? ["Approvals"] : []),
          ].map((x) => (
            <button
              key={x}
              className={x === tab ? "active" : ""}
              onClick={() => T(x)}
            >
              {x}
              {x === "Approvals" ? " (" + d.pending.length + ")" : ""}
            </button>
          ))}
        </nav>
        {phone.soundButton}
        <span>
          {online ? "🟢 Live" : "Connecting"} · {u.name}
        </span>
        <button
          onClick={() =>
            go(async () => {
              await api("logout", {});
              location.reload();
            })
          }
        >
          Sign out
        </button>
      </header>
      <main>
        {phone.panel}
        {alert && (
          <div className="alertBox" role="status">
            <button
              className="light"
              onClick={() => {
                if (alert.incident) {
                  T("Queue");
                  load(alert.incident);
                } else if (r === "admin") T("Approvals");
                setAlert(undefined);
              }}
            >
              {alert.incident ? "#" + alert.incident + " · " : ""}
              {alert.body} →
            </button>
            <button onClick={() => setAlert(undefined)}>Dismiss</button>
          </div>
        )}
        <div className="flex flex-wrap justify-between items-center gap-3 mb-5">
          <div>
            <small>INTERNAL DISPATCH ONLY · TRAINING</small>
            <h1>{roles[r]} portal</h1>
          </div>
          {(op || r === "citizen") && (
            <button
              onClick={() => {
                setReportTypes([]);
                T("Report");
              }}
            >
              ＋ Report incident
            </button>
          )}
        </div>
        {tab === "Portals" ? (
          <article>
            <h2>Response portals</h2>
            <p>
              Open each team in its own tab and sign in. Keep tabs open for live
              alerts. Select Enable sound in the receiving tab.
            </p>
            {links}
            <h3>Training walkthrough</h3>
            <ol>
              <li>1. Open Control room, Police and Ambulance.</li>
              <li>
                2. As Citizen, choose Road accident, then Use demo coordinates &
                instant dispatch. Attach the clip and submit.
              </li>
              <li>
                3. Watch delivery receipts. Accept the assignment in the
                responder portal.
              </li>
              <li>
                4. Use Call in app with microphone permission on the same Wi-Fi.
                No external numbers are dialed.
              </li>
            </ol>
          </article>
        ) : tab === "Profile" || tab === "Approvals" ? (
          account
        ) : tab === "Alerts" ? (
          <article>
            <h2>Notification history</h2>
            {d.notifications.map((v: any) => (
              <p key={v.id}>
                {date(v.at)} · {v.incident && "#" + v.incident} {v.body}
              </p>
            ))}
          </article>
        ) : tab === "Report" ? (
          report
        ) : (
          <div className="desk">
            <aside>
              <article>
                <h3>Incidents · {d.incidents.length}</h3>
                <input
                  placeholder="Search history"
                  value={search}
                  onChange={(e) => F(e.target.value)}
                />
                <div className="scroll">
                  {d.incidents
                    .filter((i: any) =>
                      JSON.stringify(i)
                        .toLowerCase()
                        .includes(search.toLowerCase()),
                    )
                    .map((i: any) => (
                      <button
                        key={i.id}
                        className={"row " + (a?.id === i.id ? "selected" : "")}
                        onClick={() => load(i.id)}
                      >
                        <small>
                          #{i.id} · {i.status}
                        </small>
                        <b>{i.hazards.join(" + ")}</b>
                        <p>{date(i.created)}</p>
                      </button>
                    ))}
                </div>
              </article>
              <article>
                <small>LATEST ALERT</small>
                <p>{d.notifications[0]?.body || "No notifications"}</p>
              </article>
            </aside>
            {!a ? (
              <article>
                <h2>No incidents yet</h2>
                <p>
                  {unit
                    ? "Check your availability and location in Profile."
                    : "New reports and assignments will appear here."}
                </p>
              </article>
            ) : (
              <>
                <div key={a.id}>
                  <article>
                    <small>
                      01 / INCIDENT #{a.id} · {a.status}
                    </small>
                    <h2>{a.hazards.join(" + ")}</h2>
                    <p>{a.details}</p>
                    <b>
                      {a.severity || a.priority + " suggested"} ·{" "}
                      {(a.required || a.recommend).join(" / ")}
                    </b>
                    <p>
                      {a.lat}, {a.lon}
                    </p>
                    <MapPanel a={a} route={route} />
                    {route?.incident === a.id && (
                      <p>
                        Road snapshot · {route.km} km · {route.minutes} min
                      </p>
                    )}
                    <p>
                      Red incident · Blue responder · Green hospital ·
                      Straight-line distances only
                    </p>
                    {a.vehicles.map((v: any) => (
                      <p key={v.uid}>
                        {a.routing && (op || v.uid === u.id) && (
                          <button
                            onClick={() =>
                              go(async () =>
                                setRoute({
                                  incident: a.id,
                                  ...(await api("route/" + a.id + "/" + v.uid)),
                                }),
                              )
                            }
                          >
                            Road route
                          </button>
                        )}{" "}
                        {v.name} · {v.sim ? "SIM" : "±" + v.accuracy + " m"} ·{" "}
                        {date(v.at)}
                      </p>
                    ))}
                  </article>
                  <article>
                    <h3>Evidence & analysis</h3>
                    <p>
                      Review all results. A missed detection cannot establish
                      safety. Crash and fire context require manual
                      confirmation.
                    </p>
                    {a.media.map((m: any) => (
                      <Evidence key={m.id} m={m} />
                    ))}
                    {!closed && (op || r === "citizen") && (
                      <>
                        <label>
                          Add evidence to report #{a.id}
                          <input
                            type="file"
                            multiple
                            disabled={!!busy}
                            accept="image/jpeg,image/png,video/mp4"
                            onChange={addFiles}
                          />
                        </label>
                        <p>
                          Choose multiple MP4s or photos. Up to 256 MiB each, 10
                          minutes per video, 4K or 20 MP photos. Analysis
                          continues in the background.
                        </p>
                        <label>
                          Capture photo
                          <input
                            type="file"
                            disabled={!!busy}
                            accept="image/*"
                            capture="environment"
                            onChange={addFiles}
                          />
                        </label>
                      </>
                    )}
                    {!closed &&
                      u.id === a.owner_id &&
                      note("Confirm evidence", "Confirm or correct findings")}
                  </article>
                  {(op || u.id === a.owner_id) && (
                    <article>
                      <h3>Control room chat</h3>
                      {a.messages.map((m: any) => (
                        <p key={m.id}>
                          <b>{m.name}</b> · {date(m.at)}
                          <br />
                          {m.body}
                        </p>
                      ))}
                      {!closed && note("Chat", "Message · omit personal data")}
                    </article>
                  )}
                </div>
                <aside>
                  {review}
                  <article>
                    <small>03 / RESPONSE</small>
                    <h3>Dispatch receipts</h3>
                    <section>
                      <b>Control room</b>
                      <p>
                        {a.reviewed
                          ? "Received by portal · " + date(a.reviewed)
                          : "Sent · awaiting portal connection"}
                      </p>
                    </section>
                    {a.demo && <small>SIMULATED TRAINING UNITS</small>}
                    {(a.required || a.recommend)
                      .filter(
                        (k: string) =>
                          !a.tasks.some(
                            (t: any) =>
                              t.kind === k &&
                              (t.active || t.state === "Completed"),
                          ),
                      )
                      .map((k: string) => (
                        <p key={k}>
                          <b>{roles[k]}</b> ·{" "}
                          {closed
                            ? "No active assignment"
                            : !a.required
                              ? "Waiting for operator confirmation"
                              : "No available assignment · operator retry needed"}
                        </p>
                      ))}
                    <p>
                      Received means the portal loaded the request. Acceptance
                      is a separate action. No emergency number is dialed.
                    </p>
                    <h3>Assignments</h3>
                    {a.tasks.map((t: any) => (
                      <p key={t.id}>
                        <b>
                          {t.department} · {t.name}
                        </b>
                        <br />
                        {t.sent_at && (
                          <>
                            Sent · {date(t.sent_at)}
                            <br />
                            {t.delivered_at
                              ? "Received by portal · " + date(t.delivered_at)
                              : t.active
                                ? "Waiting for portal receipt"
                                : "No portal receipt recorded"}
                            <br />
                          </>
                        )}
                        <strong>{t.state}</strong>{" "}
                        {t.eta && "· ETA " + t.eta + " min"}
                        {t.active && (op || a.owner_id === u.id) && (
                          <>
                            <br />
                            <button
                              disabled={phone.occupied}
                              onClick={() => phone.connect(t.uid, a.id)}
                            >
                              Call {roles[t.kind]} in app
                            </button>
                          </>
                        )}
                      </p>
                    ))}
                    {task && (
                      <>
                        <div className="flex flex-wrap gap-2">
                          {options[task.state]?.map((x: string) => (
                            <button
                              key={x}
                              onClick={() => act(x)}
                              disabled={
                                (x === "Hospital Received" &&
                                  a.status !== "Patient Transport") ||
                                (x === "Patient Transport" &&
                                  !a.tasks.some(
                                    (v: any) =>
                                      v.kind === "hospital" &&
                                      v.state === "Accepted",
                                  )) ||
                                (task.state === "Patient Transport" &&
                                  a.status !== "Hospital Received")
                              }
                            >
                              {x}
                            </button>
                          ))}
                        </div>
                        {task.state === "Patient pickup" &&
                          !a.tasks.some(
                            (v: any) => v.kind === "hospital" && v.active,
                          ) && (
                            <form
                              onSubmit={(e) =>
                                act("Request hospital", fields(e))
                              }
                            >
                              <select name="target" required>
                                {a.facilities.map((v: any) => (
                                  <option value={v.uid} key={v.uid}>
                                    {v.name} · {v.services.join(", ")} ·{" "}
                                    {v.beds} beds · {v.km} km
                                  </option>
                                ))}
                              </select>
                              <label>
                                ETA in minutes
                                <input
                                  name="eta"
                                  type="number"
                                  min="1"
                                  required
                                />
                              </label>
                              <button>Request hospital</button>
                            </form>
                          )}
                        {note(
                          "Note",
                          r === "police"
                            ? "Site safety / traffic actions"
                            : r === "fire"
                              ? "Fire control / rescue status"
                              : "Progress update",
                        )}
                      </>
                    )}
                  </article>
                  <article>
                    <h3>Incident timeline</h3>
                    {[...a.timeline].reverse().map((m: any) => (
                      <section key={m.id}>
                        <small>
                          {date(m.at)} · {m.name || "System"}
                        </small>
                        <p>{m.body}</p>
                      </section>
                    ))}
                  </article>
                </aside>
              </>
            )}
          </div>
        )}
      </main>
    </>
  );
}
