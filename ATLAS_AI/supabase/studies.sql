create table if not exists public.atlas_studies (
  study_date date primary key,
  topic text not null,
  report text not null,
  sources jsonb not null default '[]'::jsonb,
  model text not null,
  created_at timestamptz not null default now()
);
alter table public.atlas_studies enable row level security;
-- No anon/authenticated policies: browser clients cannot read or write this table.
-- The scheduled GitHub worker accesses it only with SUPABASE_SERVICE_ROLE_KEY
-- stored as a GitHub Actions secret. Never put that key in the desktop app or repository.
