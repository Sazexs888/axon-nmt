-- AXON password-free accounts: encrypted progress vault (task 68).
-- Run once in the Supabase SQL editor (project from app/pilot_config.js), after supabase/quota.sql. Safe to re-run.
--
-- Privacy model: the browser derives everything from a 12-word phrase that never leaves the device.
-- This table stores only a random account id, the SHA-256 of a write token, and AES-GCM ciphertext.
-- No names, e-mails, passwords or IP-linked profiles. The public (anon) key cannot read or list the table:
-- it may only call the three functions below, and vault_get needs the exact 128-bit account id.

create extension if not exists pgcrypto with schema extensions;

create table if not exists public.account_vault (
  account_id text primary key check (account_id ~ '^[0-9a-f]{32}$'),
  write_hash text not null check (write_hash ~ '^[0-9a-f]{64}$'),
  blob       text not null check (length(blob) <= 7000000),
  version    integer not null default 1,
  updated_at timestamptz not null default now()
);

alter table public.account_vault enable row level security;
-- Deliberately no policies: with RLS on and no policy, anon/authenticated get nothing from the table.
revoke all on public.account_vault from anon, authenticated;

create or replace function public.vault_get(p_account text)
returns table (blob text, version integer, updated_at timestamptz)
language sql stable security definer set search_path = public, extensions as $$
  select v.blob, v.version, v.updated_at from public.account_vault v where v.account_id = p_account;
$$;

create or replace function public.vault_put(p_account text, p_token text, p_blob text, p_expected_version integer default null)
returns integer
language plpgsql security definer set search_path = public, extensions as $$
declare
  current_row public.account_vault;
  token_hash text := encode(extensions.digest(p_token, 'sha256'), 'hex');
begin
  if p_account !~ '^[0-9a-f]{32}$' or p_token !~ '^[0-9a-f]{64}$' or p_blob is null then
    raise exception 'vault_invalid';
  end if;
  if length(p_blob) > 7000000 then raise exception 'vault_too_big'; end if;
  select * into current_row from public.account_vault where account_id = p_account for update;
  if not found then
    -- Security audit HIGH-2: new anonymous accounts are limited per IP and by total table size.
    perform public.take_quota('vault_new', 40, interval '1 day');
    perform public.ensure_table_below('public.account_vault', 300 * 1024 * 1024);
    insert into public.account_vault (account_id, write_hash, blob) values (p_account, token_hash, p_blob);
    return 1;
  end if;
  perform public.take_quota('vault_update', 600, interval '1 hour');
  if current_row.write_hash <> token_hash then raise exception 'vault_forbidden'; end if;
  if p_expected_version is not null and current_row.version <> p_expected_version then raise exception 'vault_conflict'; end if;
  update public.account_vault
     set blob = p_blob, version = current_row.version + 1, updated_at = now()
   where account_id = p_account;
  return current_row.version + 1;
end;
$$;

create or replace function public.vault_delete(p_account text, p_token text)
returns void
language plpgsql security definer set search_path = public, extensions as $$
begin
  delete from public.account_vault
   where account_id = p_account and write_hash = encode(extensions.digest(p_token, 'sha256'), 'hex');
  if not found then raise exception 'vault_forbidden'; end if;
end;
$$;

revoke all on function public.vault_get(text) from public;
revoke all on function public.vault_put(text, text, text, integer) from public;
revoke all on function public.vault_delete(text, text) from public;
grant execute on function public.vault_get(text) to anon, authenticated;
grant execute on function public.vault_put(text, text, text, integer) to anon, authenticated;
grant execute on function public.vault_delete(text, text) to anon, authenticated;
