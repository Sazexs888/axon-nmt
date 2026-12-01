-- AXON research pilot — Supabase schema.
-- Run once in Supabase: SQL Editor → New query → paste → Run.
-- Model: the site (anon key) may only INSERT rows for issued codes; nobody can read through the API.
-- The researcher reads data in the Supabase dashboard (Table Editor) or with scripts/pilot_cloud_export.py
-- using the service_role key locally (never commit that key).

create table if not exists public.pilot_codes (
  code text primary key check (code ~ '^P(0[1-9]|[1-9][0-9])$'),
  note text default '',            -- e.g. «друг 1»; do NOT store real names
  active boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists public.pilot_sessions (
  id text primary key,
  participant_code text not null references public.pilot_codes(code),
  payload jsonb not null,
  received_at timestamptz not null default now()
);

create table if not exists public.pilot_attempts (
  id text primary key,
  participant_code text not null references public.pilot_codes(code),
  payload jsonb not null,
  received_at timestamptz not null default now()
);

create table if not exists public.pilot_events (
  id text primary key,
  participant_code text not null references public.pilot_codes(code),
  payload jsonb not null,
  received_at timestamptz not null default now()
);

create table if not exists public.pilot_surveys (
  id text primary key,
  participant_code text not null references public.pilot_codes(code),
  payload jsonb not null,
  received_at timestamptz not null default now()
);

-- Size guard: one row must stay small (protects the free tier from abuse). Re-runnable.
do $$
declare t text;
begin
  foreach t in array array['pilot_sessions','pilot_attempts','pilot_events','pilot_surveys'] loop
    if not exists (select 1 from pg_constraint where conname = t || '_size') then
      execute format('alter table public.%I add constraint %I check (pg_column_size(payload) < 4000) not valid', t, t || '_size');
    end if;
  end loop;
end $$;

create or replace function public.pilot_code_ok(code text)
returns boolean language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.pilot_codes c where c.code = upper(pilot_code_ok.code) and c.active);
$$;
revoke all on function public.pilot_code_ok(text) from public;
grant execute on function public.pilot_code_ok(text) to anon, authenticated;

alter table public.pilot_codes enable row level security;
alter table public.pilot_sessions enable row level security;
alter table public.pilot_attempts enable row level security;
alter table public.pilot_events enable row level security;
alter table public.pilot_surveys enable row level security;

-- No SELECT/UPDATE/DELETE policies for anon: the browser can only add rows.
drop policy if exists insert_sessions on public.pilot_sessions;
create policy insert_sessions on public.pilot_sessions for insert to anon with check (public.pilot_code_ok(participant_code));
drop policy if exists insert_attempts on public.pilot_attempts;
create policy insert_attempts on public.pilot_attempts for insert to anon with check (public.pilot_code_ok(participant_code));
drop policy if exists insert_events on public.pilot_events;
create policy insert_events on public.pilot_events for insert to anon with check (public.pilot_code_ok(participant_code));
drop policy if exists insert_surveys on public.pilot_surveys;
create policy insert_surveys on public.pilot_surveys for insert to anon with check (public.pilot_code_ok(participant_code));

grant insert on public.pilot_sessions, public.pilot_attempts, public.pilot_events, public.pilot_surveys to anon;
revoke select, update, delete on public.pilot_codes, public.pilot_sessions, public.pilot_attempts, public.pilot_events, public.pilot_surveys from anon;

-- Issue codes (edit the range as needed). Notes stay pseudonymous.
insert into public.pilot_codes (code)
select 'P' || lpad(n::text, 2, '0') from generate_series(1, 30) as n
on conflict (code) do nothing;
