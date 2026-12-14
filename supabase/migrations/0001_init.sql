-- DataStory initial schema (SRS v1.1 section 7)
-- Run in Supabase: SQL Editor -> New query -> paste -> Run.
-- Users live in Supabase's auth.users table; `profiles` holds app-level details.
-- Row Level Security (RLS) makes every table owner-only.

create extension if not exists "pgcrypto";

-- ---------- profiles ----------
create table public.profiles (
  id           uuid primary key references auth.users(id) on delete cascade,
  display_name text,
  date_format  text not null default 'DD/MM/YYYY',
  created_at   timestamptz not null default now()
);

-- Create a profile automatically when someone signs up
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer set search_path = ''
as $$
begin
  insert into public.profiles (id, display_name)
  values (new.id, new.raw_user_meta_data ->> 'display_name');
  return new;
end;
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- ---------- datasets (the original upload; never modified) ----------
create table public.datasets (
  id           uuid primary key default gen_random_uuid(),
  owner_id     uuid not null references auth.users(id) on delete cascade,
  file_name    text not null,
  file_type    text not null check (file_type in ('csv', 'xlsx', 'xls')),
  size_bytes   bigint not null check (size_bytes > 0),
  row_count    integer,
  column_count integer,
  storage_key  text not null,
  status       text not null default 'uploaded'
               check (status in ('uploaded', 'processing', 'ready', 'failed')),
  error_code   text,
  created_at   timestamptz not null default now()
);
create index datasets_owner_idx on public.datasets(owner_id);

-- ---------- dataset_versions (version 1 = original, later versions = cleaned copies) ----------
create table public.dataset_versions (
  id                 uuid primary key default gen_random_uuid(),
  dataset_id         uuid not null references public.datasets(id) on delete cascade,
  owner_id           uuid not null references auth.users(id) on delete cascade,
  version_number     integer not null,
  parent_version_id  uuid references public.dataset_versions(id) on delete set null,
  storage_key        text not null,
  transformation_log jsonb not null default '[]'::jsonb,
  created_at         timestamptz not null default now(),
  unique (dataset_id, version_number)
);
create index dataset_versions_owner_idx on public.dataset_versions(owner_id);

-- ---------- analyses ----------
create table public.analyses (
  id                 uuid primary key default gen_random_uuid(),
  owner_id           uuid not null references auth.users(id) on delete cascade,
  dataset_version_id uuid not null references public.dataset_versions(id) on delete cascade,
  name               text not null,
  status             text not null default 'pending'
                     check (status in ('pending', 'running', 'ready', 'failed')),
  profile_json       jsonb,
  metrics_json       jsonb,
  created_at         timestamptz not null default now(),
  updated_at         timestamptz not null default now()
);
create index analyses_owner_idx on public.analyses(owner_id);

-- ---------- chat_messages (Ask Your Data) ----------
create table public.chat_messages (
  id            uuid primary key default gen_random_uuid(),
  analysis_id   uuid not null references public.analyses(id) on delete cascade,
  owner_id      uuid not null references auth.users(id) on delete cascade,
  role          text not null check (role in ('user', 'assistant')),
  content       text not null,
  evidence_json jsonb,
  created_at    timestamptz not null default now()
);
create index chat_messages_analysis_idx on public.chat_messages(analysis_id);

-- ---------- reports ----------
create table public.reports (
  id          uuid primary key default gen_random_uuid(),
  analysis_id uuid not null references public.analyses(id) on delete cascade,
  owner_id    uuid not null references auth.users(id) on delete cascade,
  name        text not null,
  format      text not null check (format in ('pdf', 'csv')),
  storage_key text,
  status      text not null default 'pending'
              check (status in ('pending', 'ready', 'failed')),
  created_at  timestamptz not null default now()
);
create index reports_owner_idx on public.reports(owner_id);

-- ---------- dashboard_configs ----------
create table public.dashboard_configs (
  id          uuid primary key default gen_random_uuid(),
  analysis_id uuid not null unique references public.analyses(id) on delete cascade,
  owner_id    uuid not null references auth.users(id) on delete cascade,
  config_json jsonb not null default '{}'::jsonb,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

-- ---------- usage counters (for rate limits on AI questions) ----------
create table public.usage_events (
  id         bigint generated always as identity primary key,
  owner_id   uuid not null references auth.users(id) on delete cascade,
  kind       text not null check (kind in ('upload', 'analysis', 'question', 'report')),
  created_at timestamptz not null default now()
);
create index usage_events_owner_time_idx on public.usage_events(owner_id, created_at);

-- ---------- Row Level Security: each user sees only their own rows ----------
alter table public.profiles          enable row level security;
alter table public.datasets          enable row level security;
alter table public.dataset_versions  enable row level security;
alter table public.analyses          enable row level security;
alter table public.chat_messages     enable row level security;
alter table public.reports           enable row level security;
alter table public.dashboard_configs enable row level security;
alter table public.usage_events      enable row level security;

create policy "own profile" on public.profiles
  for all using ((select auth.uid()) = id) with check ((select auth.uid()) = id);

create policy "own datasets" on public.datasets
  for all using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);

create policy "own dataset versions" on public.dataset_versions
  for all using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);

create policy "own analyses" on public.analyses
  for all using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);

create policy "own chat messages" on public.chat_messages
  for all using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);

create policy "own reports" on public.reports
  for all using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);

create policy "own dashboard configs" on public.dashboard_configs
  for all using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);

create policy "own usage (read only)" on public.usage_events
  for select using ((select auth.uid()) = owner_id);

-- ---------- Private storage bucket for uploads, cleaned versions and reports ----------
-- Files are stored under <user_id>/..., and users can only touch their own folder.
insert into storage.buckets (id, name, public)
values ('datasets', 'datasets', false)
on conflict (id) do nothing;

create policy "own files read" on storage.objects
  for select using (bucket_id = 'datasets' and (storage.foldername(name))[1] = (select auth.uid())::text);

create policy "own files write" on storage.objects
  for insert with check (bucket_id = 'datasets' and (storage.foldername(name))[1] = (select auth.uid())::text);

create policy "own files delete" on storage.objects
  for delete using (bucket_id = 'datasets' and (storage.foldername(name))[1] = (select auth.uid())::text);
