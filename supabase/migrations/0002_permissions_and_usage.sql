-- DataStory migration 2 (Phases 3–7)
-- Run in Supabase: SQL Editor -> New query -> paste -> Run. Safe to run more than once.

-- 1. Let signed-in users use the tables at all. Row Level Security (from migration 1)
--    still limits every row to its owner. Some new Supabase projects don't grant this automatically.
grant usage on schema public to authenticated;
grant select, insert, update, delete on all tables in schema public to authenticated;
grant usage, select on all sequences in schema public to authenticated;
alter default privileges in schema public
  grant select, insert, update, delete on tables to authenticated;

-- 2. Allow users to record their own usage (uploads, analyses, questions, reports).
--    Used for the dashboard counters and the daily Ask Your Data limit.
drop policy if exists "own usage insert" on public.usage_events;
create policy "own usage insert" on public.usage_events
  for insert with check ((select auth.uid()) = owner_id);

-- 3. Faster lookups used by the analysis workspace.
create index if not exists analyses_version_idx on public.analyses(dataset_version_id);
create index if not exists reports_analysis_idx on public.reports(analysis_id);
create index if not exists dataset_versions_dataset_idx on public.dataset_versions(dataset_id);
