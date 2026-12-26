-- The published figures. Counts per square and month only: no individual police records.
create extension if not exists postgis;

create table squares (
  id       integer primary key check (id >= 0),  -- same number as in the pipeline: row * 28 + column
  ref      text not null unique,                 -- as shown on the site, such as L16
  near     text not null,
  outline  geometry(Polygon, 4326) not null
);
create index on squares using gist (outline);

-- One row for each set of figures loaded. Older sets stay, so a past forecast can still be explained.
create table model_versions (
  id             integer generated always as identity primary key,
  checksum       text not null unique,           -- SHA-256 of the whole set of figures
  is_current     boolean not null default false,
  loaded_at      timestamptz not null default now(),
  forecast_month date not null,
  first_month    date not null,
  last_month     date not null,
  recommended    text not null check (recommended in ('average', 'model')),
  method         text not null,
  code           text,                           -- commit that last changed the model
  data_checksum  text not null,                  -- SHA-256 over the police files used
  source         jsonb not null,                 -- licence statements
  grid           jsonb not null,
  check (first_month <= last_month and last_month < forecast_month)
);
create unique index one_current_version on model_versions (is_current) where is_current;

create table crime_types (
  version_id     integer not null references model_versions on delete cascade,
  name           text not null,
  position       integer not null,
  police_led     boolean not null,
  has_forecast   boolean not null,
  test_incidents integer,
  primary key (version_id, name),
  unique (version_id, position),
  unique (version_id, name, has_forecast),
  -- Drugs and weapons records partly reflect where police search, so they are never forecast.
  constraint police_led_types_have_no_forecast check (not (police_led and has_forecast)),
  constraint named_police_led_types check (police_led = (name in ('Drugs', 'Possession of weapons')))
);

create table monthly_counts (
  version_id integer not null,
  crime_type text not null,
  square_id  integer not null references squares,
  month      date not null check (extract(day from month) = 1),
  incidents  integer not null check (incidents > 0),  -- a missing row means none recorded
  primary key (version_id, crime_type, square_id, month),
  foreign key (version_id, crime_type) references crime_types on delete cascade
);

create table forecasts (
  version_id   integer not null references model_versions on delete cascade,
  crime_type   text,                                  -- empty for all types together
  has_forecast boolean not null default true check (has_forecast),
  square_id    integer not null references squares,
  average      double precision not null check (average >= 0),
  model        double precision not null check (model >= 0),
  average_rank integer not null check (average_rank > 0),
  model_rank   integer not null check (model_rank > 0),
  level        smallint not null check (level between 0 and 2),
  unique nulls not distinct (version_id, crime_type, square_id),
  -- Only a type marked as having a forecast can have one.
  foreign key (version_id, crime_type, has_forecast) references crime_types (version_id, name, has_forecast) on delete cascade
);

-- Squares where most recent incidents sit on a map point for one site, such as a prison.
create table square_sites (
  version_id integer not null references model_versions on delete cascade,
  square_id  integer not null references squares,
  site       text not null,
  share      double precision not null check (share between 0.5 and 1),
  primary key (version_id, square_id)
);

create table places (
  version_id integer not null references model_versions on delete cascade,
  position   integer not null,
  name       text not null,
  point      geometry(Point, 4326) not null,
  primary key (version_id, position)
);

create table test_results (
  version_id integer not null references model_versions on delete cascade,
  test       text not null check (test in ('recent', 'older')),
  results    jsonb not null,
  primary key (version_id, test)
);

-- The website uses this role. It can read the figures and change nothing.
do $$ begin
  create role lantern_app nologin;
exception when duplicate_object or unique_violation then null;
end $$;
grant lantern_app to current_user;  -- so the login that owns the database can act as it
grant usage on schema public to lantern_app;
grant select on squares, model_versions, crime_types, monthly_counts, forecasts, square_sites, places, test_results to lantern_app;
