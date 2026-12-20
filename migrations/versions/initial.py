from alembic import op

revision = "001"
down_revision = None


def upgrade():
    for statement in schema.split(";"):
        if statement.strip():
            op.execute(statement)


schema = """
create table roles(name text primary key);
insert into roles values ('citizen'),('operator'),('admin'),('ambulance'),('police'),('fire'),('hospital');
create table departments(id serial primary key,name text not null,kind text references roles);
create table users(id serial primary key,name text unique not null,hash text not null,role text references roles,dept int references departments,verified bool default false);
create table sessions(id text primary key,uid int references users,expires timestamptz);
create table incidents(id serial primary key,owner_id int references users,details text,lat float8,lon float8,hazards text[],required text[],severity text,status text default 'Reported',created timestamptz default now());
create table media(id serial primary key,incident int references incidents,path text,mime text,state text default 'Queued',summary text,started timestamptz);
create table detections(media int references media,seconds float8,label text,score real,box int[],track int);
create table vehicles(id serial primary key,uid int unique references users,capability text references roles);
create table availability(vehicle int primary key references vehicles,ready bool default false);
create table locations(id serial primary key,vehicle int references vehicles,lat float8,lon float8,accuracy float8,sim bool,at timestamptz default clock_timestamp());
create index on locations(vehicle,id desc);
create table hospitals(uid int primary key references users,beds int check(beds>=0),ready bool,lat float8,lon float8);
create table capabilities(uid int references hospitals,name text,primary key(uid,name));
create table assignments(id serial primary key,incident int references incidents,uid int references users,kind text references roles,state text default 'Offered',eta int,active bool default true);
create unique index busy on assignments(uid) where active and kind!='hospital';
create unique index once_active on assignments(incident,kind) where active;
create table timeline(id serial primary key,incident int references incidents,actor int references users,body text,at timestamptz default clock_timestamp());
create table messages(id serial primary key,incident int references incidents,actor int references users,body text,at timestamptz default now());
create table notifications(id serial primary key,uid int references users,incident int references incidents,body text,at timestamptz default clock_timestamp());
create index on notifications(uid,id desc);
create table audit(id serial primary key,actor int references users,action text,at timestamptz default now());
"""
