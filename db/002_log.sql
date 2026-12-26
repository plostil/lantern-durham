-- Accounts, the shared log of invented entries, and the record of every change to either.
-- The log never mixes with the police figures: nothing here is read by the forecast or its totals.

create table users (
  id            integer generated always as identity primary key,
  username      text not null unique check (username ~ '^[a-z0-9][a-z0-9_-]{2,29}$'),  -- no email address or real name is asked for
  role          text not null check (role in ('officer', 'admin')),
  password_hash text not null,
  must_change   boolean not null default true,  -- set while the password is one an admin has seen
  disabled      boolean not null default false,
  created_at    timestamptz not null default now()
);

create table sessions (
  token_hash bytea primary key,  -- SHA-256 of the cookie, so a copy of this table cannot be used to sign in
  user_id    integer not null references users,
  expires_at timestamptz not null
);
create index on sessions (user_id);

-- Three fixed fields and nowhere to type, so names and personal details cannot be entered.
create table log_entries (
  id          integer generated always as identity primary key,
  crime_type  text not null check (crime_type in (
    'Anti-social behaviour', 'Bicycle theft', 'Burglary', 'Criminal damage and arson', 'Drugs', 'Other crime', 'Other theft',
    'Possession of weapons', 'Public order', 'Robbery', 'Shoplifting', 'Theft from the person', 'Vehicle crime',
    'Violence and sexual offences')),
  happened_on date not null check (happened_on >= '2020-01-01'),
  square_id   integer not null references squares,
  created_by  integer not null references users,
  created_at  timestamptz not null default now(),
  version     integer not null default 1,        -- goes up with each change, so two people cannot overwrite each other
  request_key uuid unique,                       -- sent by the page, so a repeated request adds one entry and not two
  removed     boolean not null default false     -- removing hides an entry and keeps its history
);
create index on log_entries (happened_on desc, id desc) where not removed;

create table change_record (
  id         bigint generated always as identity primary key,
  at         timestamptz not null default now(),
  actor_id   integer references users,           -- empty for the command line
  actor      text not null,
  action     text not null,
  subject    text not null check (subject in ('entry', 'account')),
  subject_id integer not null,
  before     jsonb,
  after      jsonb
);

-- Who is making this change. The app names the user at the start of each transaction; without a name nothing is saved.
create function current_actor(out id integer, out name text) language plpgsql set search_path = pg_catalog, public, pg_temp as $$
declare who text := nullif(current_setting('lantern.actor', true), '');
begin
  if who is null then
    raise exception 'No user was named for this change';
  elsif who = 'command line' then
    if current_setting('role') = 'lantern_app' then raise exception 'The website cannot act as the command line'; end if;
    name := who;
  else
    select u.id, u.username into strict id, name from public.users u where u.id = who::integer;
  end if;
end $$;

-- These run with the owner's rights because the website's role may not write to the record itself.
create function record_entry() returns trigger language plpgsql security definer set search_path = pg_catalog, public, pg_temp as $$
declare
  who record;
  show constant text := 'select jsonb_build_object(''crimeType'', $1, ''date'', $2, ''square'', (select ref from public.squares where id = $3))';
  was jsonb; is_now jsonb;
begin
  select * into who from public.current_actor();
  if tg_op = 'UPDATE' then execute show into was using old.crime_type, old.happened_on, old.square_id; end if;
  if not new.removed then execute show into is_now using new.crime_type, new.happened_on, new.square_id; end if;
  insert into public.change_record (actor_id, actor, action, subject, subject_id, before, after) values (who.id, who.name,
    case when tg_op = 'INSERT' then 'added' when new.removed and not old.removed then 'removed' else 'changed' end,
    'entry', new.id, was, is_now);
  return null;
end $$;
create trigger record_entry after insert or update on log_entries for each row execute function record_entry();

create function record_account() returns trigger language plpgsql security definer set search_path = pg_catalog, public, pg_temp as $$
declare who record;
begin
  select * into who from public.current_actor();
  insert into public.change_record (actor_id, actor, action, subject, subject_id, before, after) values (who.id, who.name,
    case when tg_op = 'INSERT' then 'created account'
         when new.disabled and not old.disabled then 'disabled account'
         when old.disabled and not new.disabled then 'enabled account'
         when new.must_change then 'reset password' else 'changed password' end,
    'account', new.id, null, jsonb_build_object('username', new.username, 'role', new.role));
  return null;
end $$;
create trigger record_account after insert or update on users for each row execute function record_account();

-- Nobody edits history, including the owner by accident.
create function refuse_change() returns trigger language plpgsql as $$
begin raise exception 'This history cannot be changed'; end $$;
create trigger keep_record before update or delete or truncate on change_record for each statement execute function refuse_change();
create trigger keep_entries before delete or truncate on log_entries for each statement execute function refuse_change();
create trigger keep_users before delete or truncate on users for each statement execute function refuse_change();

revoke execute on function record_entry(), record_account(), refuse_change(), current_actor() from public;
grant select, insert on users, log_entries to lantern_app;
grant update (password_hash, must_change, disabled) on users to lantern_app;
grant update (crime_type, happened_on, square_id, version, removed) on log_entries to lantern_app;
grant select, insert, delete on sessions to lantern_app;
grant select on change_record to lantern_app;
