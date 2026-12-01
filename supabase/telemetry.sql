-- AXON Student Telemetry & Live Teacher Dashboard — Supabase schema.
-- Run once in Supabase: SQL Editor -> New query -> paste -> Run.
-- Security model:
-- 1) `anon` cannot SELECT/UPDATE/DELETE raw tables directly.
-- 2) Students push only their own anonymized/pseudonymous summary via `upsert_student_telemetry`.
-- 3) Teachers read class summaries only via `teacher_list_telemetry(secret, class_code)`.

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

-- Default demo teacher key (CHANGE THIS immediately after running in Supabase!):
insert into public.teacher_secrets (id, secret)
values (1, 'axon-teacher-2026')
on conflict (id) do nothing;

alter table public.student_telemetry enable row level security;
alter table public.teacher_secrets enable row level security;
alter table public.teacher_auth_attempts enable row level security;

revoke all on public.student_telemetry from anon, authenticated, public;
revoke all on public.teacher_secrets from anon, authenticated, public;
revoke all on public.teacher_auth_attempts from anon, authenticated, public;

create or replace function public.upsert_student_telemetry(
  p_student_id text,
  p_class_code text,
  p_display_name text,
  p_summary jsonb
) returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_id text := left(trim(coalesce(p_student_id, '')), 80);
  v_class text := coalesce(nullif(left(trim(coalesce(p_class_code, '')), 32), ''), 'open');
  v_name text := left(trim(coalesce(p_display_name, '')), 40);
begin
  if length(v_id) < 4 then
    raise exception 'invalid_student_id';
  end if;
  if p_summary is null or pg_column_size(p_summary) >= 8000 then
    raise exception 'invalid_summary_size';
  end if;

  insert into public.student_telemetry (student_id, class_code, display_name, summary, updated_at)
  values (v_id, v_class, v_name, p_summary, now())
  on conflict (student_id) do update
    set class_code = excluded.class_code,
        display_name = excluded.display_name,
        summary = excluded.summary,
        updated_at = now();
end;
$$;

revoke all on function public.upsert_student_telemetry(text, text, text, jsonb) from public;
grant execute on function public.upsert_student_telemetry(text, text, text, jsonb) to anon, authenticated;

create or replace function public.teacher_list_telemetry(
  p_secret text,
  p_class_code text default null
) returns table (
  student_id text,
  class_code text,
  display_name text,
  summary jsonb,
  updated_at timestamptz
)
language plpgsql
security definer
set search_path = public
as $$
declare
  v_class text := nullif(trim(coalesce(p_class_code, '')), '');
  v_recent_fails int := 0;
begin
  select count(*) into v_recent_fails
  from public.teacher_auth_attempts
  where not success and attempted_at > now() - interval '5 minutes';

  if v_recent_fails >= 5 then
    raise exception 'rate_limited';
  end if;

  if not exists (
    select 1 from public.teacher_secrets s where s.secret = coalesce(p_secret, '')
  ) then
    insert into public.teacher_auth_attempts (success) values (false);
    raise exception 'invalid_teacher_secret';
  end if;

  insert into public.teacher_auth_attempts (success) values (true);
  delete from public.teacher_auth_attempts where attempted_at < now() - interval '1 day';

  return query
    select t.student_id, t.class_code, t.display_name, t.summary, t.updated_at
    from public.student_telemetry t
    where v_class is null or lower(t.class_code) = lower(v_class)
    order by t.updated_at desc
    limit 500;
end;
$$;

revoke all on function public.teacher_list_telemetry(text, text) from public;
grant execute on function public.teacher_list_telemetry(text, text) to anon, authenticated;
