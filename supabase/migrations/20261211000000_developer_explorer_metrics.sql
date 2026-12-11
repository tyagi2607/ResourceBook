-- =============================================================================
-- ResourceBook — Developer / explorer metrics (study gold, resources)
-- =============================================================================
--
-- HOW TO RUN
--   Supabase Dashboard -> SQL Editor -> paste this file -> Run.
--   Safe to re-run (IF NOT EXISTS / ADD COLUMN IF NOT EXISTS).
--
-- WHAT IT ADDS
--   1. study_gold_price_usd — gold deck used in the filed study NPV
--   2. resources_mi_moz / resources_inferred_moz — company-level resources for EV/oz
--   3. study_stage may include Construction (build underway, not yet producing)
-- =============================================================================

alter table public.companies
  add column if not exists study_gold_price_usd numeric(10, 2);

alter table public.companies
  add column if not exists resources_mi_moz numeric(10, 3);

alter table public.companies
  add column if not exists resources_inferred_moz numeric(10, 3);

-- Relax study_stage to allow Construction (Skeena-class names stay developers).
alter table public.companies drop constraint if exists companies_study_stage_check;
alter table public.companies
  add constraint companies_study_stage_check
  check (study_stage is null or study_stage in ('PEA', 'PFS', 'FS', 'Construction'));

comment on column public.companies.study_gold_price_usd is
  'Gold price (USD/oz) used in the filed technical-report NPV for developers.';
comment on column public.companies.resources_mi_moz is
  'Measured + Indicated gold resources (Moz), company attributable.';
comment on column public.companies.resources_inferred_moz is
  'Inferred gold resources (Moz), company attributable.';
