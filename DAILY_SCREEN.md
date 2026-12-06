# Daily Stock Screening Task

Screen the next batch of stocks from the queue. This prompt is designed to be run as a scheduled Claude Code task.

## Step 0: Sync Reports from Prior Runs

**CRITICAL:** Each scheduled run creates its own `claude/` branch. Prior runs' reports may not be on this branch yet. Before checking the queue, pull them in:

```bash
# Fetch all remote branches first — without this, we won't see branches from prior scheduled runs
git fetch origin

python3 -c "
import subprocess, os

result = subprocess.run(['git', 'branch', '-r'], capture_output=True, text=True)
branches = [b.strip() for b in result.stdout.splitlines()
            if 'daily-screening' in b and b.strip().startswith('origin/')]
for branch in sorted(branches):
    diff = subprocess.run(['git', 'diff', '--name-only', 'HEAD', branch, '--', 'reports/'],
                          capture_output=True, text=True)
    new = [f for f in diff.stdout.splitlines() if f.startswith('reports/') and f.endswith('.json') and not os.path.exists(f)]
    if new:
        print(f'{branch}: pulling {len(new)} new reports')
        subprocess.run(['git', 'checkout', branch, '--'] + new)
    else:
        print(f'{branch}: no new reports')
"
git add reports/*.json 2>/dev/null
git diff --cached --quiet || git commit -m "Sync reports from prior scheduled screening runs"
```

## Instructions

1. Read `data/screening_queue.csv` to find stocks that don't yet have reports in `reports/`
2. Load `data/inspire_insight_scores.csv` into memory for inspire scores
3. Screen the next **50 stocks** (10 sequential batches of 5)
4. After all batches complete: rebuild site, commit, push, and deploy

## How to Screen Each Batch

For each batch of 5 stocks, launch **one agent at a time** (not parallel!) with this prompt.

**IMPORTANT: Batch size must be 5 (not 10, not 20).** Larger batches cause agents to hit context limits from web search results and fail mid-batch. 5 stocks × 3 web searches = 15 searches, which fits comfortably.

---

You are generating IOWN Return on Intention stock analysis reports. Generate a `reports/{TICKER}.json` file for each of the following stocks. Work through them one at a time.

### STOCKS: {comma-separated list of 5 tickers}

### WORKFLOW FOR EACH STOCK
1. Pull yfinance data: `python3 -c "from data.fetcher import fetch_stock_data; import json; d=fetch_stock_data(['TICKER']); print(json.dumps(d,indent=2))"`
2. Do 3 web searches:
   - `"{Company}" earnings revenue growth 2026` (financials, quarterly results, guidance, margins, FCF)
   - `"{Company}" CEO culture AI innovation Glassdoor AI disruption risk` (culture, AI adoption, AI threat/enabler assessment)
   - `"{Company}" ESG controversy environmental social` (ESG — NOT inspire score, that comes from CSV)
3. Look up the Inspire Impact Score from the pre-loaded inspire CSV data, then check the official site: open `https://inspireinsight.com/{TICKER}/US` and record `inspire_score_site` + `inspire_site_checked_date`. The site value headlines `inspire_impact_score` when obtained (note any discrepancy in `inspire_note`); if the site can't be read, headline the CSV value with `inspire_csv_only: true`. Generic web-search results for Inspire scores are off-limits — CSV and inspireinsight.com are the only sources.
4. Score all three dimensions (Excellence, AI Resilience, Infinite Game) per the framework
5. Write `reports/{TICKER}.json` — match the exact JSON structure of existing reports in `reports/`. Read any existing report (e.g., `reports/AAPL.json`) for the schema.

### INSPIRE SCORES (pre-loaded from CSV)
{Include the inspire score, negative_attributions, and positive_attributions for each ticker in this batch}

### SCORING RULES
- Labels: STRONG/SAFE/LOW RISK = 7+, DEVELOPING/MODERATE/NEUTRAL = 4-6, WEAK/AT RISK/HIGH RISK = 1-3
- Overall score (0-100): `avg(innovation, inspiration, infrastructure) / 10 * 50 + ai_resilience / 10 * 25 + infinite_game_overall / 10 * 25`
- Faith Alignment: displayed on report but carries **0% weight** in overall score
- Recommendation (fit labels): Great Fit 80+, Good Fit 60-79, Potential Fit 40-59, Not a Fit <40 — subject to the expected-return gate (next bullet)
- **Expected-return gate**: copy the fetcher's expected-return fields into a top-level `expected_return` object on every report. 80+ is Great Fit only when `buy_gate_pass` is true (analyst target exists AND expected_return_pct ≥ 15%); otherwise cap at Good Fit and set `recommendation_note` (null when the gate did not bind). See SCREENING.md.
- Sleeve: Current IOWN holdings forced from `data/portfolios.json`; others: Dividend (pays a dividend with a dividend-growth record — 5+ consecutive years of payments, positive 5yr dividend CAGR; no minimum yield), Growth (everything else including revenue growth >15%)
- **Dividend block**: payers carry `metrics.dividend` = fetcher `dividend_detail` (incl. fcf_coverage, dividend_growth_10yr_cagr); non-payers `dividend: null`
- **Erosion metrics**: copy fetcher `erosion` into `metrics.erosion` and include its 3 trend inputs in the Infrastructure calculation (SCREENING.md 1C)
- **Inspire flag**: `faith_alignment.inspire_below_buy_floor` = true when the Inspire score is below −49
- **LIQUIDITY FLOOR**: If trailing 90-trading-day average daily dollar volume (ADV) < **$100M**, Infrastructure score = 0. Floor derivation: (Dividend AUM ~$315M × typical 4% position weight) ÷ 15% VWAP participation cap = $84M implied minimum, set at a hard $100M for safety (as of Dec 6, 2026). See SCREENING.md. Every report also records `adv_90d_shares` and `adv_90d_usd` in its Infrastructure metrics.
- **Infrastructure is calculated mechanically** from financial metrics — see SCREENING.md for the full algorithm
- Faith alignment labels: ALIGNED (>25), MIXED (-25 to 25), MISALIGNED (<-25)
- **Source references**: Use `[1]`, `[2]` etc. in analysis text. `sources` array is 1-indexed.
- **screen_date**: Use today's date in YYYY-MM-DD format.

### QUALITY STANDARDS
- Every score MUST cite specific evidence. Analysis: 2-3 dense sentences, no filler.
- Use the FULL scoring range honestly — not every company deserves 7+.
- If yfinance fails, proceed with web research only. Use null for metrics you can't find.
- Write each report to /home/user/Stock-Screener/reports/{TICKER}.json
- Process ALL 5 stocks in your batch — do not skip any.

---

## After All 10 Batches Complete

```bash
# Rebuild site
python3 main.py

# Commit reports to the current branch
git add reports/*.json
git commit -m "Daily screening: add {N} new reports"
git push -u origin HEAD
```

## Deploy to GitHub Pages

**IMPORTANT:** Use the GitHub Git Data API to deploy — do NOT push directly to `gh-pages` or commit report files there. The `gh-pages` branch should only contain built output files (HTML, manifest.json, and copied report JSONs under `output/reports/`). Source report JSONs belong in `reports/` on the working branch.

```bash
source .env && export GITHUB_PUSH_TOKEN
python3 scripts/deploy.py
```

If `scripts/deploy.py` fails (e.g., in a sandboxed environment), use the Git Data API method documented in CLAUDE.md to deploy the contents of `output/` to `gh-pages`.

## Queue Management

The queue at `data/screening_queue.csv` has columns `symbol` and `avg_daily_volume`, sorted by volume descending. Use `scripts/select_batch.py` to pick the next batch — it handles both modes:

```bash
python3 scripts/select_batch.py --count 50          # human-readable
python3 scripts/select_batch.py --count 50 --json   # {"mode": ..., "tickers": [...]}
```

- **NEW** — symbols in the queue without a file in `reports/`, in volume order (most liquid first).
- **REFRESH** — once all queued stocks are screened, the **full report set** ranked by oldest `screen_date` first.

> REFRESH ranks **every** report, not just queue members. Seed/portfolio tickers that were screened before the queue was built (NVDA, TSM, AMD, QCOM, …) are never in `screening_queue.csv`; ranking only queue members would leave them stuck on stale dates forever. Ranking the full set keeps the entire universe cycling.
