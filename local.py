from db import *
import subprocess as sp, sys

bin = Path("node_modules/@embedded-postgres/windows-x64/native/bin").resolve()
data = (root / "pg").resolve()
secret("PGPASS_LOCAL")
if not (data / "PG_VERSION").exists():
    sp.run(
        [
            bin / "initdb.exe",
            "-D",
            data,
            "-U",
            "rescue",
            "--pwfile=private/PGPASS_LOCAL",
            "-A",
            "scram-sha-256",
            "--locale=C",
            "-E",
            "UTF8",
        ],
        check=True,
    )
ctl = [bin / "pg_ctl.exe", "-D", data]
if "stop" in sys.argv:
    sys.exit(sp.call(ctl + ["stop"]))
if sp.call(ctl + ["status"]):
    sp.run(
        ctl
        + [
            "-l",
            str((root / "postgres.log").resolve()),
            "-o",
            "-p 55439 -h 127.0.0.1 -B 4096 -N 30",
            "start",
        ],
        check=True,
    )
sp.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
