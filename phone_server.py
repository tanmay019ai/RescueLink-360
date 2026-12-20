"""Starts a separate local instance for the opt-in, temporary hosted demo."""

import os, sys, subprocess, secrets, re
from pathlib import Path
import psycopg
from psycopg import sql

if __name__ == "__main__":
    parent = Path("private")
    directory = parent / "phone"
    directory.mkdir(exist_ok=True, parents=True)
    tunnel = re.search(
        r"https://[a-z0-9-]+\.trycloudflare\.com", (parent / "phone.log").read_text()
    ).group()

    def private(name):
        file = directory / name
        if not file.exists():
            file.write_text(secrets.token_hex(16))
        return file.read_text().strip()

    pw = private("database")
    with psycopg.connect(
        host="127.0.0.1",
        port=55439,
        user="rescue",
        password=(parent / "PGPASS_LOCAL").read_text().strip(),
        dbname="postgres",
        autocommit=True,
    ) as c:
        if not c.execute(
            "select 1 from pg_roles where rolname='phone_demo'"
        ).fetchone():
            c.execute(
                sql.SQL("create role phone_demo login password {}").format(
                    sql.Literal(pw)
                )
            )
        if not c.execute(
            "select 1 from pg_database where datname='phone_demo'"
        ).fetchone():
            c.execute("create database phone_demo owner phone_demo")
    os.environ.update(
        RESCUE_DATA=str(directory),
        DATABASE_URL=f"postgresql+psycopg://phone_demo:{pw}@127.0.0.1:55439/phone_demo",
        JWT_KEY=private("JWT_KEY"),
        DEMO_INVITE=private("registration-code.txt"),
        ORIGIN=tunnel,
    )
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    subprocess.run([sys.executable, "seed.py"], check=True)
    import uvicorn

    uvicorn.run(
        "main:app", host="127.0.0.1", port=8372, proxy_headers=False, access_log=False
    )
