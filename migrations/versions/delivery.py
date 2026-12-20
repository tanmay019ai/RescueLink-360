from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute(
        "alter table assignments add column sent_at timestamptz, add column delivered_at timestamptz"
    )
    op.execute("alter table incidents add column demo boolean not null default false")
    op.execute(
        "create table receipts(incident int references incidents, uid int references users, received_at timestamptz default clock_timestamp(),primary key(incident,uid))"
    )
