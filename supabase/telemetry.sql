-- AXON Student Telemetry & Live Teacher Dashboard — Supabase schema.
-- Run once in Supabase: SQL Editor -> New query -> paste -> Run.
-- Run supabase/quota.sql first (write quotas used below).
-- Security model:
-- 1) `anon` cannot SELECT/UPDATE/DELETE raw tables directly.
-- 2) Students push only an anonymous summary via `upsert_student_telemetry` (no names; per-IP quota).
-- 3) Each teacher has a key for ONE class, stored only as a bcrypt hash in `teacher_keys`.
--    `teacher_list_telemetry(secret, class_code)` returns that class only; failed attempts are logged per
--    (class, caller IP) and are never rolled back, so brute force is limited without locking out the teacher.
-- Add a teacher key (run in the SQL editor; pick a long random key, e.g. 4+ random words):
--   insert into public.teacher_keys (class_code, key_hash)
--   values ('11-А', extensions.crypt('<довгий випадковий ключ>', extensions.gen_salt('bf', 10)));

create table if not exists public.student_telemetry (
  student_id text primary key check (length(student_id) between 4 and 80),
  class_code text not null default 'open' check (length(class_code) between 1 and 32),
  display_name text not null default '' check (length(display_name) <= 40),
  summary jsonb not null check (pg_column_size(summary) < 8000),
  updated_at timestamptz not null default now()
);

create index if not exists student_telemetry_class_idx
  on public.student_telemetry (lower(class_code), updated_at desc);

create table if not exists public.teacher_secrets (
  id int primary key default 1,
  secret text not null check (length(secret) >= 6),
  updated_at timestamptz not null default now()
);

create table if not exists public.teacher_auth_attempts (
  id bigint generated always as identity primary key,
  attempted_at timestamptz not null default now(),
  success boolean not null default false
);
alter table public.teacher_auth_attempts add column if not exists class_code text not null default '';
alter table public.teacher_auth_attempts add column if not exists client text not null default 'unknown';
create index if not exists teacher_auth_attempts_idx
  on public.teacher_auth_attempts (lower(class_code), client, attempted_at desc);

create extension if not exists pgcrypto with schema extensions;

-- One key per class, bcrypt-hashed. The old shared plaintext key table is no longer used.
create table if not exists public.teacher_keys (
  id bigint generated always as identity primary key,
  class_code text not null check (length(trim(class_code)) between 1 and 32),
  key_hash text not null check (key_hash like '$2%'),
  created_at timestamptz not null default now()
);
create index if not exists teacher_keys_class_idx on public.teacher_keys (lower(class_code));

-- Security audit CRIT-1: the published demo key must never work again; plaintext secrets are wiped.
delete from public.teacher_secrets;

alter table public.student_telemetry enable row level security;
alter table public.teacher_secrets enable row level security;
alter table public.teacher_auth_attempts enable row level security;
alter table public.teacher_keys enable row level security;

revoke all on public.student_telemetry from anon, authenticated, public;
revoke all on public.teacher_secrets from anon, authenticated, public;
revoke all on public.teacher_auth_attempts from anon, authenticated, public;
revoke all on public.teacher_keys from anon, authenticated, public;

-- Security audit MED-1/MED-3: a row can be overwritten only with the write token that created it, and
-- every older overload of this function (some stored display names) is removed.
alter table public.student_telemetry add column if not exists write_hash text;
update public.student_telemetry set display_name = '' where display_name <> '';

do $$
declare f regprocedure;
begin
  for f in select p.oid::regprocedure from pg_proc p
            where p.proname = 'upsert_student_telemetry' and p.pronamespace = 'public'::regnamespace loop
    execute 'drop function ' || f;
  end loop;
end $$;

create function public.upsert_student_telemetry(
  p_student_id text,
  p_class_code text,
  p_summary jsonb,
  p_token text
) returns void
language plpgsql
security definer
set search_path = public, extensions
as $$
declare
  v_id text := left(trim(coalesce(p_student_id, '')), 80);
  v_class text := nullif(left(trim(coalesce(p_class_code, '')), 32), '');
  v_hash text;
  v_existing text;
begin
  if length(v_id) < 4 then
    raise exception 'invalid_student_id';
  end if;
  if v_class is null then
    raise exception 'class_required';
  end if;
  if coalesce(p_token, '') !~ '^[0-9a-f]{64}$' then
    raise exception 'invalid_token';
  end if;
  if p_summary is null or pg_column_size(p_summary) >= 8000 then
    raise exception 'invalid_summary_size';
  end if;
  v_hash := encode(extensions.digest(p_token, 'sha256'), 'hex');
  -- Security audit HIGH-2: every write is rate-limited per IP; new students also per IP and globally.
  perform public.take_quota('telemetry_write', 1000, interval '1 hour');

  select write_hash into v_existing from public.student_telemetry where student_id = v_id for update;
  if not found then
    perform public.take_quota('telemetry_new_student', 100, interval '1 day');
    perform public.ensure_table_below('public.student_telemetry', 50 * 1024 * 1024);
    insert into public.student_telemetry (student_id, class_code, display_name, summary, write_hash, updated_at)
    values (v_id, v_class, '', p_summary, v_hash, now());
    return;
  end if;
  -- Rows written before tokens existed are claimed by the first token that updates them.
  if v_existing is not null and v_existing <> v_hash then
    raise exception 'telemetry_forbidden';
  end if;
  update public.student_telemetry
     set class_code = v_class, display_name = '', summary = p_summary, write_hash = v_hash, updated_at = now()
   where student_id = v_id;
end;
$$;

revoke all on function public.upsert_student_telemetry(text, text, jsonb, text) from public;
grant execute on function public.upsert_student_telemetry(text, text, jsonb, text) to anon, authenticated;

-- The return type gains a `status` column, so the old function must be dropped first.
drop function if exists public.teacher_list_telemetry(text, text);

create or replace function public.teacher_list_telemetry(
  p_secret text,
  p_class_code text default null
) returns table (
  status text,
  student_id text,
  class_code text,
  display_name text,
  summary jsonb,
  updated_at timestamptz
)
language plpgsql
security definer
set search_path = public, extensions
as $$
declare
  v_class text := nullif(left(trim(coalesce(p_class_code, '')), 32), '');
  v_client text := public.client_ip();
  v_recent_fails int := 0;
begin
  -- Errors are returned as a status row instead of an exception: an exception would roll back the
  -- failed-attempt record below and make the brute-force limit useless (security audit HIGH-1).
  if v_class is null then
    return query select 'class_required'::text, null::text, null::text, null::text, null::jsonb, null::timestamptz;
    return;
  end if;

  select count(*) into v_recent_fails
    from public.teacher_auth_attempts a
   where not a.success and lower(a.class_code) = lower(v_class) and a.client = v_client
     and a.attempted_at > now() - interval '15 minutes';
  if v_recent_fails >= 5 then
    return query select 'rate_limited'::text, null::text, null::text, null::text, null::jsonb, null::timestamptz;
    return;
  end if;

  if not exists (
    select 1 from public.teacher_keys k
     where lower(k.class_code) = lower(v_class)
       and k.key_hash = extensions.crypt(coalesce(p_secret, ''), k.key_hash)
  ) then
    insert into public.teacher_auth_attempts (success, class_code, client) values (false, v_class, v_client);
    return query select 'invalid_teacher_secret'::text, null::text, null::text, null::text, null::jsonb, null::timestamptz;
    return;
  end if;

  insert into public.teacher_auth_attempts (success, class_code, client) values (true, v_class, v_client);
  delete from public.teacher_auth_attempts where attempted_at < now() - interval '1 day';

  return query
    select 'ok'::text, t.student_id, t.class_code, ''::text as display_name, t.summary, t.updated_at
      from public.student_telemetry t
     where lower(t.class_code) = lower(v_class)
     order by t.updated_at desc
     limit 500;
end;
$$;

revoke all on function public.teacher_list_telemetry(text, text) from public;
grant execute on function public.teacher_list_telemetry(text, text) to anon, authenticated;
