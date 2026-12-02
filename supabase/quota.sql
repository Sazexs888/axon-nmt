-- AXON write quotas for anonymous endpoints (security audit HIGH-2, 02.12.2026).
-- Run in the Supabase SQL editor BEFORE telemetry.sql, account_vault.sql, schema.sql and user_progress.sql
-- (they call the functions below). Safe to re-run.
--
-- Model: every anonymous write function asks take_quota(bucket, limit, window) first. The bucket is keyed
-- by the caller's IP (from the PostgREST request headers) so one client cannot fill the free-tier database,
-- and a global size cap stops writes before the project runs out of space. Nothing here is readable by anon.

create table if not exists public.write_quota_log (
  id bigint generated always as identity primary key,
  bucket text not null,
  client text not null,
  at timestamptz not null default now()
);
create index if not exists write_quota_log_idx on public.write_quota_log (bucket, client, at desc);

alter table public.write_quota_log enable row level security;
revoke all on public.write_quota_log from anon, authenticated, public;

-- Caller's address as seen by Supabase's proxy; 'unknown' when not called through PostgREST (SQL editor, tests).
create or replace function public.client_ip()
returns text
language sql stable
set search_path = public
as $$
  select coalesce(
    nullif(trim(split_part(
      coalesce(nullif(current_setting('request.headers', true), '')::json ->> 'x-forwarded-for', ''), ',', 1)), ''),
    'unknown');
$$;

-- Raises 'quota_exceeded' when this client already made p_limit writes in the bucket within p_window.
create or replace function public.take_quota(p_bucket text, p_limit int, p_window interval)
returns void
language plpgsql security definer
set search_path = public
as $$
declare
  v_client text := public.client_ip();
  v_used int;
begin
  select count(*) into v_used
    from public.write_quota_log
   where bucket = p_bucket and client = v_client and at > now() - p_window;
  if v_used >= p_limit then
    raise exception 'quota_exceeded';
  end if;
  insert into public.write_quota_log (bucket, client) values (p_bucket, v_client);
  -- Keep the log small: old entries are useless for any window used here (max 1 day).
  delete from public.write_quota_log where at < now() - interval '2 days';
end;
$$;

-- Raises 'storage_full' when a table (with its TOAST data and indexes) is already larger than p_max_bytes.
create or replace function public.ensure_table_below(p_table regclass, p_max_bytes bigint)
returns void
language plpgsql security definer
set search_path = public
as $$
begin
  if pg_total_relation_size(p_table) > p_max_bytes then
    raise exception 'storage_full';
  end if;
end;
$$;

revoke all on function public.client_ip() from public;
revoke all on function public.take_quota(text, int, interval) from public;
revoke all on function public.ensure_table_below(regclass, bigint) from public;
-- Not granted to anon: only the SECURITY DEFINER write functions and triggers call them.
