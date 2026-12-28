# 09 — Data jobs (scripts and schedules)

How the numbers on `/gold` and `/gold/why` get into Supabase, how to run each job by hand, and
how to check that the scheduled runs are healthy.

All jobs are Python scripts in `/scripts`. They read the Supabase URL and **secret** key from
`.env.local` on your machine, or from GitHub secrets when GitHub runs them on a schedule. Pages
only ever read the data; they never call these sources directly.

## The jobs

| Script | Source | Writes to | Schedule | Run by hand |
| --- | --- | --- | --- | --- |
| `etl_yahoo.py` | Yahoo Finance (`yfinance`) | `commodity_daily`, `commodities` (price, 52-week range), `vehicle_daily`, `miner_etf_daily`, `company_daily`, and the current-price columns of `vehicles`, `miner_etfs`, `companies` (plus total assets, `aum`, for funds) | Weekdays 22:30 UTC | `python scripts\etl_yahoo.py` |
| `fetch_vehicle_nav.py` | Sprott PHYS page + Mint SwapNav JSON | `vehicles.nav_per_share` / `nav_as_of` and matching `vehicle_daily.nav_per_share` for PHYS, PHYS.TO, MNT.TO (Postgres computes premium %) | Weekdays, right after Yahoo | `python scripts\fetch_vehicle_nav.py` |
| `compute_company_nav.py` | Gold closes + curated mines / fundamentals | `companies` dual NAV/P/NAV columns, `company_nav_daily` | Weekdays, after vehicle NAV | `python scripts\compute_company_nav.py` |
| `fetch_fred.py` | FRED public CSV (DFII10, DGS10, T10YIE) | `macro_series`, `macro_observations` | Weekdays, right after Yahoo (+ NAV) | `python scripts\fetch_fred.py` |
| `fetch_imf_gold_reserves.py` | IMF IRFCL API (gold ounces, gold value, total reserves) | `central_bank_gold_reserves` (`source = 'imf'`) | 10th of each month, 09:00 UTC | `python scripts\fetch_imf_gold_reserves.py` |
| `fetch_imf_fiscal.py` | IMF DataMapper API (debt, deficit, GDP) | `country_fiscal` | 10th of each month, after reserves | `python scripts\fetch_imf_fiscal.py` |
| `load_manual_data.py` | Your CSV in `data/manual/` | The table named on the command line | Never (by hand only) | `python scripts\load_manual_data.py central_bank_gold_reserves` |
| `fetch_filings.py` | SEC EDGAR, company IR pages, investor presentations, curated PDF links | `filing_documents` and the file bytes in Cloudflare R2 (or the private Supabase `filings` bucket) | Weekdays 23:30 UTC | `python scripts\fetch_filings.py` |
| `fetch_sec_facts.py` | SEC company-facts JSON | `company_metric_observations` | Weekdays, after the filing download | `python scripts\fetch_sec_facts.py` |
| `extract_filings_gemini.py` | Stored filings, via Gemini | Candidate metrics and events, `filing_summaries` | Weekdays, after SEC facts | `python scripts\extract_filings_gemini.py` |
| `publish_fundamentals.py` | Candidate observations and events | `companies`, `company_fundamentals_history`, `company_events`, `company_holdings`, `royalty_fundamentals` | Weekdays, after extraction | `python scripts\publish_fundamentals.py` |
| `migrate_filings_to_r2.py` | Filing files in Supabase Storage | Cloudflare R2 and `filing_documents.storage_backend` | Never (one-time, by hand) | `python scripts\migrate_filings_to_r2.py` |

On Windows, run them with the project's virtual environment, e.g.
`.venv\Scripts\python.exe scripts\fetch_fred.py`.

### Options

- `etl_yahoo.py --backfill`: loads long history (gold futures since 2003; ETFs, miners, and
  companies for 2 years). Run once. The daily run fetches about 400 days of gold futures (enough
  for the 52-week high and low) and the last 45 days for everything else, so missed days fill in
  automatically.
- `fetch_fred.py --backfill`: loads each series' full history. The daily run fetches the last
  120 days, so a missed day or a FRED revision is picked up automatically.
- `fetch_imf_gold_reserves.py --since 2016`: first year to reload. The default is three years
  back. It deletes our IMF rows from that year onward and reloads them, so rows the cleaning
  rules now skip don't linger.
- `fetch_filings.py --symbol XYZ`: downloads filings for one company only and looks back about
  400 days, so a new ticker can be backfilled on its own.
- `extract_filings_gemini.py --summaries-only`: adds summaries to documents that were extracted
  before summaries existed. See [Filing summaries](#filing-summaries).
- `migrate_filings_to_r2.py --delete-supabase-copies`: after copying, deletes the Supabase copies
  of files whose R2 copy matches the stored hash.
- All jobs are **safe to re-run**: they upsert (insert or update) on each table's key.

### Gemini filing extracts and resuming

`extract_filings_gemini.py` reads up to 40 stored filings per run with `gemini-3.5-flash-lite`,
investor presentations first and then the rest newest first. It spaces reads at least 10 seconds apart to stay under the per-minute limit.

- Each run picks up `pending` documents and `error` documents whose `extract_message` records a
  quota or temporary failure (`429`, `RESOURCE_EXHAUSTED`, a timeout, or a 5xx server error).
  Temporary failures from this job are stored with a `retryable:` prefix.
- When Gemini reports that the quota is used up, that document stays `pending` and the job
  stops. Extracts already saved in that run are kept, and the next run carries on from there.
- An invalid API key or unknown model also stops the job and leaves the document `pending`.
- A document that cannot be parsed or saved is marked `error` with a `permanent:` prefix and is
  not retried automatically. Set its `extract_status` back to `pending` to try it again.
- The daily Gemini limit resets at **midnight Pacific time**.

`fetch_filings.py` skips URLs it already knows and files whose contents are already stored, and
it never sets an existing document back to `pending`.

`fetch_sec_facts.py` leaves an SEC fact alone when its value has not changed. A new fact is
stored as `candidate`, and a restated value replaces its old row with a new `candidate` so the
publish checks run again.

### Filing archive setup (Cloudflare R2)

Supabase keeps the catalog of filings and the extracted numbers. Cloudflare R2 holds the file
bytes. The bucket stays private, and the site keeps linking to the original filing URL.

1. In the Cloudflare dashboard, turn on **R2** and create a bucket, for example
   `resourcebook-filings`. Leave public access off.
2. Under **R2 → Manage API tokens**, create an API token with **Object Read & Write** access
   limited to that bucket. Copy the Access Key ID and Secret Access Key, and note your Account ID.
3. Add `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, and `R2_BUCKET` to
   `.env.local` and to the GitHub Actions secrets.
4. Run `supabase/migrations/20261228000000_filing_archive.sql` in the Supabase SQL Editor.
5. Re-run `python scripts/seed_database.py` to load the presentation URLs.
6. Run `python scripts/migrate_filings_to_r2.py`. It copies each stored file to R2, checks the
   copy against `content_hash`, and sets `storage_backend` to `r2`. It is safe to re-run.
7. Optionally, once a filings run has worked with R2, run
   `python scripts/migrate_filings_to_r2.py --delete-supabase-copies` to free the Supabase space.

Apply the migration before the filings workflow runs this code. With all four R2 settings blank,
new files keep going to Supabase Storage. Once any file is in R2, keep the four settings in place
wherever the scripts run.

### Filing summaries

The Gemini call that extracts numbers also returns a short summary and a list of points. Each
point has a topic (`results`, `guidance`, `projects`, `risks`, or `deals`) and a quote from the
document. Points without a quote are dropped, and a document with nothing useful gets no summary.

Summaries are stored in `filing_summaries`, one row per document. The table is private to the
scripts. `filing_documents.summary_checked_at` records that a document was checked.

`python scripts/extract_filings_gemini.py --summaries-only` fills in summaries for documents
extracted before this existed. It uses the same 40-document limit and quota handling, and it
leaves existing observations and events unchanged.

### Investor presentations

`company_filing_sources.presentations_url` points at a company's presentations page. For sites
hosted by Q4, whose pages block scripts, it points at the company's public
`/rss/presentation.aspx` feed. Each `fetch_filings.py` run stores the newest presentation PDF as
`form_type = PRESENTATION` unless that URL is already stored. A failing presentations page is
logged and the run continues.

Numbers read from a presentation are stored in `company_metric_observations` with
`source_kind = presentation` and `status = narrative`. They are never published and never update
`companies`, `royalty_fundamentals`, or `company_holdings`. Deals mentioned in a presentation
appear only in its summary.

### Adding a ticker

1. Add a row to `data/seed/companies.csv`. `symbol` is the Yahoo symbol, such as `SGD.TO`.
2. Add a row with the same `symbol` to `data/seed/company_filing_sources.csv`: the SEC `cik`
   (blank if the company does not file with the SEC), `ir_index_url` for its news page,
   `sedar_search_url` for Canadian issuers, and `presentations_url` for its presentations page.
3. Run `python scripts/seed_database.py`.
4. Run `python scripts/fetch_filings.py --symbol XYZ` to backfill that company.

The next filings run picks up its SEC facts and extracts the stored documents.

## Every run is logged

Each script ends by writing one row to `data_refresh_log`:

| Column | Meaning |
| --- | --- |
| `job` | `yahoo_daily`, `vehicle_nav_daily`, `company_nav_daily`, `fred`, `imf_gold_reserves`, `imf_fiscal`, or `manual_<table>` |
| `ran_at` | When it finished |
| `status` | `ok` or `error` |
| `rows_written` | How many rows it upserted |
| `message` | The error text when `status = 'error'` |

The "Updated <date>" lines on `/gold/why` come from the latest `ok` row per job. To spot a broken
job, run this in the Supabase SQL Editor:

```sql
select job, ran_at, status, rows_written, message
from data_refresh_log
order by ran_at desc
limit 20;
```

## Scheduled runs (GitHub Actions)

Two workflow files in `.github/workflows/`:

- `data-daily.yml`: Yahoo, then issuer vehicle NAVs (PHYS/MNT), then company NAV, then FRED.
  FRED runs even if Yahoo failed.
- `data-monthly.yml`: IMF reserves, then IMF fiscal.
- `data-filings.yml`: filing download, SEC company facts, Gemini extract, publish checks, then company NAV.

These workflows can also be started by hand: GitHub → the repo → **Actions** → pick the workflow →
**Run workflow**. A failed run shows a red ✗ there, and GitHub emails you. The first filing
download should be run with `python scripts/fetch_filings.py --backfill` so the latest annual
and quarterly documents are stored, not only the last three weeks.

### One-time setup: add the two secrets

The workflows need the same two values that are in your `.env.local`. Add them in GitHub, never
in code or chat:

1. Open the repo on GitHub → **Settings** → **Secrets and variables** → **Actions**.
2. **New repository secret** → name `NEXT_PUBLIC_SUPABASE_URL` → paste the value from
   `.env.local`.
3. **New repository secret** → name `SUPABASE_SECRET_KEY` → paste the `sb_secret_...` value from
   `.env.local`.
4. For the filings workflow, also add `GEMINI_API_KEY` and `SEC_USER_AGENT`, plus the four R2
   secrets from [Filing archive setup](#filing-archive-setup-cloudflare-r2).
5. Go to **Actions** → "Data refresh (daily)" → **Run workflow** to test. It should finish green
   in a few minutes, and a new `yahoo_daily` row appears in `data_refresh_log`.

Schedules only run from the default branch, so the workflows start once these files are pushed
to `main`.

## When the site shows the new data

Pages rebuild at most once an hour (`revalidate = 3600`), so fresh data appears within an hour of
a job finishing. In local development (`npm run dev`) the server can keep an earlier fetch for a
while; restart it if you need to see a reload immediately.

## Data-quality rules (central bank reserves)

The IMF publishes what each country reports. A few reports have unit errors, so the reserves
script cleans them and prints what it did:

| Rule | Example | What the script does |
| --- | --- | --- |
| Gold booked at a historical price | The US values its gold at $42.22/oz | Revalue at that month's market price (the median price implied by other countries' reports) and recompute % of reserves |
| Volume reported 1,000× too large | Brazil, Angola | Divide by 1,000 when the volume and value only agree that way |
| Volume and value contradict each other | Chile 2026, Costa Rica 2016 | Skip that month |
| Stale reporter | Latest report more than 6 months old | Shown nowhere in the tables (filtered when the page loads) |

The page states these transformations under the central bank section, as the IMF's terms
require.

## Known issues

- Fixed 2026-10-10: `ODV` is now `OGG` (Osisko Development, NYSE) and `SGD.V` is now `SGD.TO`
  (Snowline Gold, now on the TSX). If Yahoo stops finding a symbol, the ETL prints a warning and
  skips it; fix the symbol in the seed CSV and re-run `seed_database.py`.
- Yahoo reports fund assets for most funds but not for KILO, ZGLD, or PHYS; those show "—".
- Yahoo also reports a fund NAV, but without a date, and it didn't match any recent close. We
  don't store it; dated issuer NAVs for PHYS and MNT come from `fetch_vehicle_nav.py`
  instead — see [doc 10](./10-gold-physical.md#nav-and-premium-discount).
- Yahoo is an unofficial source. Replace it with a licensed feed before any commercial launch
  (the tables stay the same).
