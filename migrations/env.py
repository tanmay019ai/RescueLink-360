from alembic import context
from db import engine

with engine.begin() as c:
    context.configure(connection=c)
    context.run_migrations()
