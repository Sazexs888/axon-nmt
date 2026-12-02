-- AXON Email+Password Cloud Progress — Supabase schema.
-- Allows authenticated users (Email + Password) to save and restore their full progress across devices.

create table if not exists public.user_progress (
  user_id uuid primary key references auth.users(id) on delete cascade,
  email text not null default '',
  payload jsonb not null,
  updated_at timestamptz not null default now()
);

alter table public.user_progress enable row level security;

drop policy if exists own_progress_all on public.user_progress;
create policy own_progress_all on public.user_progress
  for all to authenticated
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

grant select, insert, update, delete on public.user_progress to authenticated;

-- Security audit HIGH-2: one account's backup must stay bounded (sign-ups themselves are limited in
-- Supabase Auth settings: e-mail confirmation, CAPTCHA, rate limits).
do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'user_progress_payload_size') then
    alter table public.user_progress
      add constraint user_progress_payload_size check (pg_column_size(payload) < 2000000) not valid;
  end if;
end $$;
