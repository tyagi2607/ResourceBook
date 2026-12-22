-- =============================================================================
-- ResourceBook — filing documents, metric history, events, and holdings
-- =============================================================================
--
-- HOW TO RUN
--   Supabase Dashboard -> SQL Editor -> New query -> paste this whole file -> Run.
--   Safe to re-run. Apply after the earlier company migrations, then:
--     python scripts/seed_database.py
--
-- WHAT IT ADDS
--   1. Latest-quarter earnings / free cash flow columns on companies
--   2. Wider company_fundamentals_history (quarter and year are separate rows)
--   3. company_filing_sources  — CIK and IR / SEDAR watch URLs
--   4. filing_documents       — downloaded SEC / IR / SEDAR files
--   5. company_metric_observations — one extracted number per document
--   6. company_events / company_holdings — deals such as a strategic stake
--   7. royalty_fundamentals   — numeric royalty metrics the pages read
--   8. Private storage bucket `filings` for the extractor copies
--
-- Public visitors can read published rows. Scripts write with the secret key.
-- Candidate and rejected extracts stay hidden from the publishable key.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. companies: latest quarter snapshot the detail page can show
-- -----------------------------------------------------------------------------
alter table public.companies add column if not exists quarter_end date;
alter table public.companies add column if not exists quarter_net_income_musd numeric(14, 2);
alter table public.companies add column if not exists quarter_operating_cash_flow_musd numeric(14, 2);
alter table public.companies add column if not exists quarter_capex_musd numeric(14, 2);
alter table public.companies add column if not exists quarter_fcf_musd numeric(14, 2);
alter table public.companies add column if not exists quarter_fcf_basis text;
alter table public.companies add column if not exists quarter_source text;

alter table public.companies drop constraint if exists companies_quarter_fcf_basis_check;
alter table public.companies
  add constraint companies_quarter_fcf_basis_check
  check (quarter_fcf_basis is null or quarter_fcf_basis in ('derived', 'reported'));

-- -----------------------------------------------------------------------------
-- 2. Fundamentals history: one accepted row per company, period, and period type
-- -----------------------------------------------------------------------------
alter table public.company_fundamentals_history
  add column if not exists period_type text not null default 'year';
alter table public.company_fundamentals_history
  add column if not exists cash_musd numeric(14, 2);
alter table public.company_fundamentals_history
  add column if not exists debt_musd numeric(14, 2);
alter table public.company_fundamentals_history
  add column if not exists shares_outstanding_m numeric(14, 4);
alter table public.company_fundamentals_history
  add column if not exists revenue_musd numeric(14, 2);
alter table public.company_fundamentals_history
  add column if not exists net_income_musd numeric(14, 2);
alter table public.company_fundamentals_history
  add column if not exists operating_cash_flow_musd numeric(14, 2);
alter table public.company_fundamentals_history
  add column if not exists capex_musd numeric(14, 2);
alter table public.company_fundamentals_history
  add column if not exists free_cash_flow_derived_musd numeric(14, 2);
alter table public.company_fundamentals_history
  add column if not exists free_cash_flow_reported_musd numeric(14, 2);
alter table public.company_fundamentals_history
  add column if not exists resources_mi_moz numeric(10, 3);
alter table public.company_fundamentals_history
  add column if not exists resources_inferred_moz numeric(10, 3);
alter table public.company_fundamentals_history
  add column if not exists initial_capex_musd numeric(14, 2);
alter table public.company_fundamentals_history
  add column if not exists geo_sold numeric(14, 3);
alter table public.company_fundamentals_history
  add column if not exists cash_cost_per_geo numeric(10, 2);
alter table public.company_fundamentals_history
  add column if not exists source_url text;
alter table public.company_fundamentals_history
  add column if not exists document_id bigint;

alter table public.company_fundamentals_history
  drop constraint if exists company_fundamentals_history_period_type_check;
alter table public.company_fundamentals_history
  add constraint company_fundamentals_history_period_type_check
  check (period_type in ('quarter', 'year', 'point_in_time'));

-- The original primary key was (symbol, as_of_date). Quarter and year can share
-- a period-end date (Q4 vs full year), so the key includes period_type.
alter table public.company_fundamentals_history
  drop constraint if exists company_fundamentals_history_pkey;
alter table public.company_fundamentals_history
  add primary key (symbol, as_of_date, period_type);

-- -----------------------------------------------------------------------------
-- 3. Where each company files
-- -----------------------------------------------------------------------------
create table if not exists public.company_filing_sources (
  symbol            text primary key references public.companies (symbol) on delete cascade,
  cik               text,
  ir_index_url      text,
  sedar_search_url  text,
  notes             text,
  updated_at        timestamptz not null default now()
);

-- -----------------------------------------------------------------------------
-- 4. Downloaded filings
-- -----------------------------------------------------------------------------
create table if not exists public.filing_documents (
  id               bigint generated always as identity primary key,
  company_symbol   text not null references public.companies (symbol) on delete cascade,
  source_system    text not null check (source_system in ('sec', 'ir', 'sedar')),
  form_type        text,
  accession        text,
  source_url       text not null,
  title            text,
  period_end       date,
  filed_date       date,
  content_hash     text not null,
  storage_path     text,
  mime_type        text,
  extract_status   text not null default 'pending'
                     check (extract_status in ('pending', 'extracted', 'skipped', 'error')),
  extract_message  text,
  fetched_at       timestamptz not null default now(),
  unique (company_symbol, source_url),
  unique (content_hash)
);

create index if not exists filing_documents_company_idx
  on public.filing_documents (company_symbol, filed_date desc);
create index if not exists filing_documents_status_idx
  on public.filing_documents (extract_status);

-- -----------------------------------------------------------------------------
-- 5. Extracted metric observations
-- -----------------------------------------------------------------------------
create table if not exists public.company_metric_observations (
  id               bigint generated always as identity primary key,
  company_symbol   text not null references public.companies (symbol) on delete cascade,
  document_id      bigint references public.filing_documents (id) on delete set null,
  metric           text not null,
  value            numeric(20, 6) not null,
  unit             text not null,
  currency         text,
  period_end       date not null,
  period_type      text not null check (period_type in ('quarter', 'year', 'point_in_time', 'ytd')),
  basis            text,
  source_kind      text not null check (source_kind in ('sec_xbrl', 'gemini', 'derived')),
  source_url       text not null,
  source_quote     text not null,
  status           text not null default 'candidate'
                     check (status in ('candidate', 'published', 'rejected')),
  reject_reason    text,
  created_at       timestamptz not null default now(),
  unique (company_symbol, metric, period_end, period_type, source_kind, document_id)
);

-- XBRL rows have no document_id. Postgres treats NULLs as distinct, so this
-- partial index is what keeps one candidate fact per period.
create unique index if not exists company_metric_observations_xbrl_uidx
  on public.company_metric_observations (company_symbol, metric, period_end, period_type, source_kind)
  where document_id is null;

create index if not exists company_metric_observations_lookup_idx
  on public.company_metric_observations (company_symbol, metric, period_end desc);

-- -----------------------------------------------------------------------------
-- 6. Corporate events and current holdings
-- -----------------------------------------------------------------------------
create table if not exists public.company_events (
  id                      bigint generated always as identity primary key,
  company_symbol          text not null references public.companies (symbol) on delete cascade,
  document_id             bigint references public.filing_documents (id) on delete set null,
  deal_key                text not null,
  event_type              text not null
                            check (event_type in (
                              'equity_investment', 'acquisition', 'asset_sale',
                              'royalty_purchase', 'equity_financing', 'debt_issuance', 'other'
                            )),
  status                  text not null check (status in ('announced', 'closed', 'cancelled')),
  announced_date          date,
  closed_date             date,
  counterparty_name       text,
  counterparty_ticker     text,
  headline                text not null,
  cash_amount             numeric(18, 2),
  currency                text,
  shares                  numeric(20, 2),
  warrants                numeric(20, 2),
  ownership_basic_pct     numeric(8, 4),
  ownership_diluted_pct   numeric(8, 4),
  project_name            text,
  jurisdiction            text,
  source_url              text not null,
  source_quote            text not null,
  publish_status          text not null default 'candidate'
                            check (publish_status in ('candidate', 'published', 'rejected')),
  created_at              timestamptz not null default now(),
  unique (company_symbol, deal_key, status)
);

create index if not exists company_events_company_idx
  on public.company_events (company_symbol, announced_date desc);

create table if not exists public.company_holdings (
  company_symbol          text not null references public.companies (symbol) on delete cascade,
  counterparty_name       text not null,
  counterparty_ticker     text,
  shares                  numeric(20, 2),
  warrants                numeric(20, 2),
  ownership_basic_pct     numeric(8, 4),
  ownership_diluted_pct   numeric(8, 4),
  cost_amount             numeric(18, 2),
  currency                text,
  project_name            text,
  jurisdiction            text,
  as_of_date              date not null,
  source_event_id         bigint references public.company_events (id) on delete set null,
  source_url              text,
  updated_at              timestamptz not null default now(),
  primary key (company_symbol, counterparty_name)
);

-- -----------------------------------------------------------------------------
-- 7. Royalty numeric fundamentals (narrative stays in the content file)
-- -----------------------------------------------------------------------------
create table if not exists public.royalty_fundamentals (
  symbol                 text primary key references public.companies (symbol) on delete cascade,
  geo_sold               numeric(14, 3),
  geo_label              text,
  cash_cost_per_geo      numeric(10, 2),
  cash_cost_note         text,
  margin_per_geo         numeric(12, 2),
  revenue_musd           numeric(14, 2),
  depletion_musd         numeric(14, 2),
  royalty_book_musd      numeric(14, 2),
  portfolio_life_years   numeric(8, 2),
  dividend_yield_pct     numeric(8, 4),
  net_debt_to_ev         numeric(10, 4),
  ev_ebitda              numeric(10, 2),
  p_fcf                  numeric(10, 2),
  fundamentals_as_of     date,
  fundamentals_source    text,
  updated_at             timestamptz not null default now()
);

-- -----------------------------------------------------------------------------
-- 8. Private filing copies for extraction (not a public download library)
-- -----------------------------------------------------------------------------
insert into storage.buckets (id, name, public, file_size_limit)
values ('filings', 'filings', false, 52428800)
on conflict (id) do update
  set public = false,
      file_size_limit = excluded.file_size_limit;

-- -----------------------------------------------------------------------------
-- updated_at
-- -----------------------------------------------------------------------------
drop trigger if exists company_filing_sources_set_updated_at on public.company_filing_sources;
create trigger company_filing_sources_set_updated_at
  before update on public.company_filing_sources
  for each row execute function public.set_updated_at();

drop trigger if exists company_holdings_set_updated_at on public.company_holdings;
create trigger company_holdings_set_updated_at
  before update on public.company_holdings
  for each row execute function public.set_updated_at();

drop trigger if exists royalty_fundamentals_set_updated_at on public.royalty_fundamentals;
create trigger royalty_fundamentals_set_updated_at
  before update on public.royalty_fundamentals
  for each row execute function public.set_updated_at();

-- -----------------------------------------------------------------------------
-- Security: explicit grants (new tables are not exposed automatically), RLS on.
-- -----------------------------------------------------------------------------
do $$
declare
  t text;
begin
  foreach t in array array[
    'company_filing_sources',
    'filing_documents',
    'company_metric_observations',
    'company_events',
    'company_holdings',
    'royalty_fundamentals'
  ]
  loop
    execute format('alter table public.%I enable row level security', t);
    execute format('grant select on public.%I to anon, authenticated', t);
    execute format('revoke insert, update, delete on public.%I from anon, authenticated', t);
    execute format('grant all on public.%I to service_role', t);
  end loop;
end $$;

grant usage, select on all sequences in schema public to service_role;

drop policy if exists "Public read access" on public.company_filing_sources;
create policy "Public read access" on public.company_filing_sources
  for select to anon, authenticated using (true);

drop policy if exists "Public read access" on public.filing_documents;
create policy "Public read access" on public.filing_documents
  for select to anon, authenticated using (true);

drop policy if exists "Public read published observations" on public.company_metric_observations;
create policy "Public read published observations" on public.company_metric_observations
  for select to anon, authenticated using (status = 'published');

drop policy if exists "Public read published events" on public.company_events;
create policy "Public read published events" on public.company_events
  for select to anon, authenticated using (publish_status = 'published');

drop policy if exists "Public read access" on public.company_holdings;
create policy "Public read access" on public.company_holdings
  for select to anon, authenticated using (true);

drop policy if exists "Public read access" on public.royalty_fundamentals;
create policy "Public read access" on public.royalty_fundamentals
  for select to anon, authenticated using (true);
