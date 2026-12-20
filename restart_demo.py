"""Restart only the isolated presentation service after a reboot."""

from pathlib import Path
import os, sys, subprocess as sp, socket, time, re, webbrowser, urllib.request
import psutil

if __name__ != "__main__":
    sys.exit(0)
site = "https://rescuelink-360-demo.vercel.app"
root = Path.cwd()
private = root / "private"
work = (root / "../work").resolve()
cli = work / "host/node_modules/.bin/vercel.cmd"
cf = work / "cloudflared.exe"
project = work / "rescuelink-360-demo"


def ready(port):
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def health():
    try:
        with urllib.request.urlopen(site + "/api/desk", timeout=8) as res:
            return False
    except urllib.error.HTTPError as e:
        return e.code == 401 and b"Sign in" in e.read()
    except OSError:
        return False


def launch(command, log):
    with (private / log).open("wb") as f:
        return sp.Popen(
            command, stdout=f, stderr=sp.STDOUT, creationflags=sp.CREATE_NO_WINDOW
        )


if not all(
    p.exists()
    for p in [
        cli,
        cf,
        project / ".vercel/project.json",
        root / "out/index.html",
        private / "phone/site.txt",
    ]
):
    raise SystemExit(
        "Run from the prepared presentation laptop with its original work and private folders."
    )
if ready(8372) and health():
    print("Phone demo already running", site)
    webbrowser.open(site)
    sys.exit(0)
if ready(8372):
    raise SystemExit(
        "The demo port is occupied but the site is unavailable. Check the network or restart the laptop before trying again."
    )
if not ready(55439):
    sp.run([sys.executable, "local.py"], check=True)
for proc in psutil.process_iter(["exe", "cmdline"]):
    try:
        if (
            proc.info["exe"]
            and Path(proc.info["exe"]) == cf
            and "http://127.0.0.1:8372" in (proc.info["cmdline"] or [])
        ):
            proc.terminate()
            proc.wait(8)
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        pass
cloud = launch(
    [
        cf,
        "tunnel",
        "--no-autoupdate",
        "--protocol",
        "http2",
        "--url",
        "http://127.0.0.1:8372",
    ],
    "phone.log",
)
server = None
try:
    for _ in range(60):
        time.sleep(1)
        if re.search(
            r"https://[a-z0-9-]+\.trycloudflare\.com",
            (private / "phone.log").read_text(errors="ignore"),
        ):
            break
    else:
        raise RuntimeError("Could not start phone tunnel. Check private/phone.log.")
    server = launch([sys.executable, "phone_server.py"], "phone-errors.log")
    for _ in range(60):
        if ready(8372):
            break
        time.sleep(1)
    else:
        raise RuntimeError("Check private/phone-errors.log")
    sp.run([sys.executable, "publish_demo.py"], check=True)
    sp.run(
        [str(cli), "deploy", "--prod", "--yes", "--scope", "tanmay019ais-projects"],
        cwd=project,
        check=True,
    )
    for _ in range(10):
        if health():
            break
        time.sleep(2)
    else:
        raise RuntimeError("The API could not be verified")
    print("Open", site)
    webbrowser.open(site)
except Exception:
    cloud.terminate()
    if server:
        server.terminate()
    raise
