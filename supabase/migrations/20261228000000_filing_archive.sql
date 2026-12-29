-- =============================================================================
-- ResourceBook — filing archive storage, filing summaries, and presentations
-- =============================================================================
--
-- HOW TO RUN
--   Supabase Dashboard -> SQL Editor -> New query -> paste this whole file -> Run.
--   Safe to re-run. Apply after 20261222000000_filing_fundamentals.sql, then:
--     python scripts/seed_database.py
--     python scripts/migrate_filings_to_r2.py
--
-- WHAT IT ADDS
--   1. filing_documents.storage_backend — where the file bytes live (supabase or r2)
--   2. filing_documents.summary_checked_at — set once Gemini has been asked for a summary
--   3. filing_summaries — one private summary per document
--   4. company_filing_sources.presentations_url — investor presentations page or feed
--   5. Narrative-only presentation observations that can never be published
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1 and 2. filing_documents
-- -----------------------------------------------------------------------------
alter table public.filing_documents
  add column if not exists storage_backend text not null default 'supabase';
alter table public.filing_documents
  add column if not exists summary_checked_at timestamptz;

do $$
begin
  if not exists (
    select 1 from pg_constraint
    where conname = 'filing_documents_storage_backend_check'
      and conrelid = 'public.filing_documents'::regclass
  ) then
    alter table public.filing_documents
      add constraint filing_documents_storage_backend_check
      check (storage_backend in ('supabase', 'r2'));
  end if;
end $$;

create index if not exists filing_documents_presentation_idx
  on public.filing_documents (filed_date desc nulls last, id desc)
  where form_type = 'PRESENTATION';

create index if not exists filing_documents_summary_pending_idx
  on public.filing_documents (filed_date desc nulls last, id desc)
  where extract_status = 'extracted' and summary_checked_at is null;

-- -----------------------------------------------------------------------------
-- 3. filing_summaries: private to the scripts
-- -----------------------------------------------------------------------------
create table if not exists public.filing_summaries (
  document_id     bigint primary key references public.filing_documents (id) on delete cascade,
  company_symbol  text not null references public.companies (symbol) on delete cascade,
  period_end      date,
  period_type     text check (period_type is null or period_type in ('quarter', 'year', 'point_in_time')),
  summary         text not null check (length(btrim(summary)) > 0),
  -- [{"topic": "results|guidance|projects|risks|deals", "point": "...", "quote": "..."}]
  points          jsonb not null,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now(),
  constraint filing_summaries_points_check check (
    case when jsonb_typeof(points) = 'array' then jsonb_array_length(points) > 0 else false end
    and jsonb_typeof(points) = 'array'
    and not jsonb_path_exists(
      points,
      '$[*] ? (!exists(@.quote ? (@.type() == "string" && @ like_regex "\\S")) || !exists(@.topic ? (@ == "results" || @ == "guidance" || @ == "projects" || @ == "risks" || @ == "deals")))'
    )
  )
);

create index if not exists filing_summaries_company_idx
  on public.filing_summaries (company_symbol, period_end desc);

drop trigger if exists filing_summaries_set_updated_at on public.filing_summaries;
create trigger filing_summaries_set_updated_at
  before update on public.filing_summaries
  for each row execute function public.set_updated_at();

alter table public.filing_summaries enable row level security;
revoke all on public.filing_summaries from public, anon, authenticated;
grant select, insert, update, delete on public.filing_summaries to service_role;

-- -----------------------------------------------------------------------------
-- 4. Investor presentations
-- -----------------------------------------------------------------------------
alter table public.company_filing_sources
  add column if not exists presentations_url text;

-- -----------------------------------------------------------------------------
-- 5. Presentation observations are narrative only
-- -----------------------------------------------------------------------------
alter table public.company_metric_observations
  drop constraint if exists company_metric_observations_source_kind_check;
alter table public.company_metric_observations
  add constraint company_metric_observations_source_kind_check
  check (source_kind in ('sec_xbrl', 'gemini', 'derived', 'presentation'));

alter table public.company_metric_observations
  drop constraint if exists company_metric_observations_status_check;
alter table public.company_metric_observations
  add constraint company_metric_observations_status_check
  check (status in ('candidate', 'published', 'rejected', 'narrative'));

-- Curated company_sources presentations were already stored as PRESENTATION.
update public.company_metric_observations o
set source_kind = 'presentation',
    status = 'narrative',
    reject_reason = null
from public.filing_documents d
where o.document_id = d.id
  and d.form_type = 'PRESENTATION'
  and (o.source_kind <> 'presentation' or o.status <> 'narrative');

update public.company_events e
set publish_status = 'rejected'
from public.filing_documents d
where e.document_id = d.id
  and d.form_type = 'PRESENTATION'
  and e.publish_status = 'candidate';

do $$
begin
  if not exists (
    select 1 from pg_constraint
    where conname = 'company_metric_observations_presentation_check'
      and conrelid = 'public.company_metric_observations'::regclass
  ) then
    alter table public.company_metric_observations
      add constraint company_metric_observations_presentation_check
      check ((source_kind = 'presentation') = (status = 'narrative'));
  end if;
end $$;

notify pgrst, 'reload schema';
