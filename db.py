from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from pathlib import Path
import os, secrets

root = Path(os.getenv("RESCUE_DATA", "private"))
root.mkdir(exist_ok=True)


def secret(key):
    p = root / key
    if key in os.environ:
        return os.environ[key]
    if not p.exists():
        p.write_text(secrets.token_hex(32))
    return p.read_text().strip()


url = (
    os.getenv("DATABASE_URL")
    or "postgresql+psycopg://rescue:"
    + secret("PGPASS_LOCAL")
    + "@127.0.0.1:55439/postgres"
)
engine = create_engine(url, pool_pre_ping=True, pool_size=4)


def query(s, sql, **kw):
    return [dict(r) for r in s.execute(text(sql), kw).mappings()]


def one(s, sql, **kw):
    return next(iter(query(s, sql, **kw)), None)


def run(s, sql, **kw):
    s.execute(text(sql), kw)
