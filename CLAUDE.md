# Stock Screener — Claude Code Workflow  

## Overview

This is IOWN's stock screening application. It uses the **Return on Intention** framework to analyze stocks across three dimensions (Excellence 50%, AI Resilience 25%, Infinite Game 25%), generates detailed per-stock HTML reports, and deploys to GitHub Pages at https://richacarson.github.io/Stock-Screener/.

## Architecture

**Claude Code generates the analysis** — not a runtime API. The workflow:

1. Claude Code analyzes each stock using the IOWN framework
2. Analysis stored as JSON in `reports/` (e.g., `reports/AAPL.json`)
3. `python3 main.py` builds static HTML from those JSON files
4. Deploy pushes `output/` to GitHub Pages

## Quick Start

```bash
# Build the static site from existing reports
python3 main.py

# Deploy to GitHub Pages
source .env && export GITHUB_PUSH_TOKEN
python3 scripts/deploy.py
```

## IOWN Scoring Framework

Three dimensions. See **SCREENING.md** for the complete scoring rubric with evidence checklists and calibration anchors.

| Dimension | Weight | What It Measures |
|-----------|--------|-----------------|
| Excellence Evaluation | 50% | Innovation + Inspiration + Infrastructure (Think Like an Owner) |
| AI Resilience | 25% | Is AI a threat or an enabler for this business? |
| Infinite Game | 25% | Does this company play to keep playing, or play to win this quarter? |

### Excellence Evaluation — Think Like an Owner (50%)
- **Innovation** (/10): Scored via 5-item evidence checklist (track record, AI deployment, market share, pipeline, R&D intensity)
- **Inspiration** (/10): Mission quality floor (0-4) + evidence adds (community impact, retention, insider buying)
- **Infrastructure** (/10): Calculated mechanically from financial metrics (D/E, ROE, revenue growth, Forward P/E, profit margin, plus dividend or PEG metrics by sleeve, plus three erosion trend inputs — share-count dilution, net-debt trend, FCF-margin trend — for all stocks; see SCREENING.md 1C)
  - **HARD RULE — Liquidity Floor**: If trailing 90-trading-day average daily dollar volume (ADV) < **$100M**, Infrastructure score = **0**. Floor derivation: (Dividend AUM ~$315M × typical 4% position weight) ÷ 15% VWAP participation cap = $84M implied minimum, set at a hard $100M for safety (as of Dec 6, 2026). See SCREENING.md.

### AI Resilience (25%)
- **AI Resilience** (/10): AI Risk Protection (0-9) + AI Opportunity tiebreaker (0-1)

### Infinite Game — Sinek (25%)
- **Overall** (/10): Weighted 3-2-2-2-1 checklist (Just Cause, Courage to Lead, Trusting Teams, Existential Flexibility, Worthy Rivals)
- **Mindset Label**: INFINITE (8-10) / MIXED (5-7) / FINITE (1-4)

### Faith Alignment — Display Only (0% weight)
- **Inspire Impact Score**: -100 to +100. Two sources only: `data/inspire_insight_scores.csv` and the official Inspire Insight site (`inspireinsight.com/{TICKER}/US`), checked at screening time. The site value is fresher and headlines the report when obtained; the CSV is the fallback (flagged `inspire_csv_only`). Generic web-search results for Inspire scores are off-limits; never estimate a score.
- Label: ALIGNED (>25), MIXED (-25 to 25), MISALIGNED (<-25)
- Displayed on report but does NOT factor into overall score
- `inspire_below_buy_floor`: true when the score is below **−49** (IOWN's buy floor) — displayed as a flag on the report; still 0% weight

### Overall Score Formula
```
overall_score = avg(innovation, inspiration, infrastructure) / 10 * 50
              + ai_resilience / 10 * 25
              + infinite_game_overall / 10 * 25
```
Recommendation (fit labels): **Great Fit** 80+, **Good Fit** 60-79, **Potential Fit** 40-59, **Not a Fit** <40

**Expected-Return Gate**: A score of 80+ earns **Great Fit** only when the report's `expected_return.expected_return_pct` (analyst target upside + dividend yield) is ≥ 15% — IOWN's ~double-in-5-years bar. Below 15%, or when no analyst target exists (gate UNVERIFIABLE), the recommendation is capped at **Good Fit** and `recommendation_note` records the gate as the reason. See SCREENING.md.

Plus: Investment Thesis, Key Catalysts, Key Risks.

## Report JSON Schema

Each `reports/{TICKER}.json` follows this structure:

```json
{
  "ticker": "GIS",
  "name": "General Mills, Inc.",
  "sleeve": "Dividend",
  "recommendation": "Good Fit",
  "recommendation_note": null,
  "screen_date": "2026-03-09",
  "overall_score": 62,
  "expected_return": {
    "current_price": 55.20,
    "analyst_target_mean": 61.40,
    "analyst_count": 18,
    "target_upside_pct": 11.23,
    "dividend_yield_pct": 5.47,
    "expected_return_pct": 16.70,
    "buy_gate_pass": true,
    "gate_status": "PASS"
  },
  "profile": { "sector": "...", "industry": "...", "exchange": "NYSE", "country": "...", "website": "...", "employees": 33000, "description": "..." },
  "excellence_evaluation": {
    "innovation": { "score": 7, "label": "STRONG", "analysis": "..." },
    "inspiration": { "score": 6, "label": "DEVELOPING", "analysis": "..." },
    "infrastructure": {
      "score": 6, "label": "DEVELOPING", "analysis": "...",
      "metrics": {
        "stock_price": 55.20,
        "pe_ratio": 9.7, "forward_pe": 13.2, "peg_ratio": 2.1,
        "debt_to_equity": 147.0, "return_on_equity": 26.8,
        "profit_margin": 12.5,
        "eps_growth_yoy": -4.0, "eps_growth_5yr_cagr": 2.1,
        "revenue_growth_yoy": -1.2, "revenue_growth_5yr_cagr": 3.4,
        "avg_daily_volume": 4200000,
        "adv_90d_shares": 4200000,
        "adv_90d_usd": 231840000,
        "dividend": {
          "yield": 5.47, "payout_ratio": 52.0, "fcf_coverage": 1.9,
          "consecutive_years_paid": 127, "consecutive_years_growth": 5,
          "dividend_growth_5yr_cagr": 3.8, "dividend_growth_10yr_cagr": 4.6
        },
        "erosion": {
          "share_count_change_pct_annual": -0.8,
          "net_debt_trend_pct_revenue": 4.2,
          "fcf_margin_trend_pp": -1.5,
          "net_debt_latest": 13500000000
        }
      }
    }
  },
  "ai_resilience": { "score": 7, "label": "LOW RISK", "analysis": "..." },
  "infinite_game": {
    "mindset": "MIXED",
    "overall": 6,
    "summary": "...",
    "just_cause": { "score": 5, "analysis": "..." },
    "trusting_teams": { "score": 5, "analysis": "..." },
    "worthy_rivals": { "score": 6, "analysis": "..." },
    "existential_flexibility": { "score": 7, "analysis": "..." },
    "courage_to_lead": { "score": 5, "analysis": "..." }
  },
  "faith_alignment": { "inspire_impact_score": -49, "label": "MIXED", "inspire_below_buy_floor": false, "inspire_score_csv": -49, "inspire_score_site": -45, "inspire_site_checked_date": "2026-12-06", "inspire_csv_only": false, "inspire_note": "Site score -45 (checked 2026-12-06) differs from CSV score -49; headline uses the site value.", "negative_attributions": ["..."], "positive_attributions": ["..."], "source": "Inspire Insight" },
  "investment_thesis": "...",
  "thesis_continued": "...",
  "key_catalysts": ["...", "...", "..."],
  "key_risks": ["...", "...", "..."],
  "backlog": {
    "total_backlog": 194000000000,
    "funded_backlog": 165000000000,
    "funded_pct": 85,
    "ttm_book_to_bill": 1.2,
    "backlog_to_revenue_quarters": 4.2,
    "backlog_trend": "accelerating|stable|decelerating",
    "signal": "green|yellow|red",
    "note": "Brief context on backlog composition or major contract wins"
  },
  "sources": [
    "Company Q1 FY2026 Earnings Release, January 2026",
    "Yahoo Finance — TICKER key statistics, accessed March 2026",
    "Analyst Report: Morgan Stanley, 'Company Name Initiation', February 2026"
  ]
}
```

**ADV fields**: `adv_90d_shares` and `adv_90d_usd` in the Infrastructure `metrics` record the trailing 90-trading-day average daily share volume and dollar volume at screening time, computed from the fetcher's price/volume history (`data/fetcher.py` returns both). `adv_90d_usd` is the figure tested against the $100M liquidity floor. Every report must carry both fields.

**Expected-return fields**: The top-level `expected_return` object is copied from the fetcher's output (`analyst_target_mean`, `analyst_count`, `target_upside_pct`, `dividend_yield_pct`, `expected_return_pct`, `buy_gate_pass`, `gate_status`) plus `current_price` from the fetcher's `price`. `buy_gate_pass` is true only when a mean analyst target exists and `expected_return_pct` ≥ 15. Apply the gate when assigning `recommendation` (see the gate note under the score formula above) and set `recommendation_note` when it caps an 80+ score at Good Fit.

**Dividend fields**: For payers, `metrics.dividend` is the fetcher's `dividend_detail` (yield, payout_ratio, fcf_coverage, consecutive_years_paid, consecutive_years_growth, dividend_growth_5yr_cagr, dividend_growth_10yr_cagr). Non-payers: `dividend: null`. Sleeve classification uses the dividend-growth record (5+ years of payments with positive 5yr CAGR) — there is no minimum-yield test.

**Erosion fields**: `metrics.erosion` is copied from the fetcher's `erosion` output and feeds the Infrastructure calculation (SCREENING.md 1C). Any input may be `null` when statements are unavailable; nulls are excluded from the weighted Infrastructure sum like any other missing metric.

**Inspire buy-floor flag**: `faith_alignment.inspire_below_buy_floor` is `true` when `inspire_impact_score` < −49, otherwise `false` (including when the score is null).

**Inspire provenance fields**: `inspire_impact_score` is the headline value — the inspireinsight.com site value when the screening-time check obtained one, otherwise the CSV value. `inspire_score_csv` and `inspire_score_site` preserve both readings, `inspire_site_checked_date` dates the site check, `inspire_csv_only` flags reports where the site could not be read, and `inspire_note` records any site-vs-CSV discrepancy (`null` when they agree or the site was not read).

**Removed fields**: `risk_moat_erosion`, `social_arbitrage`, `income_quality` — these dimensions no longer exist. `ai_resilience` is now a top-level field.

### Backlog / Book-to-Bill (optional field)
Include the `backlog` object for stocks in **defense, aerospace, industrials, capital goods, semiconductor equipment, and connectors** — any business where order backlogs are a leading indicator of future revenue. Set to `null` for stocks where backlog is not applicable (consumer staples, financials, pharma, etc.).

**Signal thresholds:**
- **Green**: TTM book-to-bill > 1.2 OR record backlog
- **Yellow**: TTM book-to-bill 1.0–1.2
- **Red**: TTM book-to-bill < 1.0 for 2+ quarters

**Important distinctions:**
- Use **funded backlog** (binding commitments) not IDIQ contract ceilings
- Always use **TTM book-to-bill**, not single-quarter (too noisy)
- Backlog-to-revenue ratio measures visibility: >3x quarters = strong, <2x = low visibility
- A very high backlog-to-revenue ratio (>8x) can signal capacity constraints or execution risk

### Source References
Analysis text should include bracketed superscript numbers like `[1]`, `[2]` to cite specific sources. The `sources` array is 1-indexed — `[1]` refers to `sources[0]`. Include sources for all key claims: financial data, analyst quotes, management commentary, product announcements. The template renders these as styled superscripts with a "Resources" page at the end of the PDF.

### Score Labels
- Sub-scores /10: **STRONG/SAFE/LOW RISK** = 7+, **DEVELOPING/MODERATE/NEUTRAL** = 4-6, **WEAK/AT RISK/HIGH RISK** = 1-3
- Sleeve: **Dividend** or **Growth**

## Generating Reports

See **SCREENING.md** for the complete step-by-step workflow. In short:

1. Pull yfinance data
2. Web research: financials, culture/leadership, AI disruption risk
3. Score all three IOWN dimensions (Excellence, AI Resilience, Infinite Game) with specific evidence
4. Calculate overall score (0-100) using 50/25/25 weights, assign recommendation
5. Assign sleeve (Dividend / Growth)
6. Write `reports/{TICKER}.json`
7. Run `python3 main.py` to rebuild the site
8. Deploy

## Project Structure

```
Stock-Screener/
├── CLAUDE.md              # This file — workflow instructions
├── main.py                # Builds static site from reports/ JSON
├── requirements.txt       # Python dependencies
├── .env                   # GITHUB_PUSH_TOKEN (not committed)
├── reports/               # Pre-generated IOWN analysis (one JSON per stock)
│   ├── GIS.json
│   └── ...
├── screener/
│   ├── __init__.py
│   ├── filters.py         # Screening criteria and filters
│   └── rankings.py        # Sorting logic
├── data/
│   ├── __init__.py
│   └── fetcher.py         # Data fetching from Yahoo Finance
├── templates/
│   ├── report.html        # Index page — searchable stock list
│   └── stock_report.html  # Per-stock detailed IOWN report
├── output/                # Generated static site (gitignored on main)
│   ├── index.html
│   ├── {TICKER}.html
│   ├── manifest.json
│   └── reports/{TICKER}.json
├── scripts/
│   └── deploy.py          # GitHub Pages deployment script
└── .github/
    └── workflows/
        └── screen.yml     # GitHub Actions workflow
```

## Deploying to GitHub Pages

**Primary method**: Use the GitHub Git Data API to update the `gh-pages` branch directly. This bypasses `git push` restrictions in sandboxed environments (e.g., Claude Code sessions where only `claude/` branches can be pushed).

```bash
source .env && export GITHUB_PUSH_TOKEN
REPO="richacarson/Stock-Screener"
TOKEN="$GITHUB_PUSH_TOKEN"
API="https://api.github.com/repos/$REPO"

# 1. Create blobs for each output file
INDEX_CONTENT=$(base64 -w 0 output/index.html)
INDEX_SHA=$(curl -s -X POST -H "Authorization: token $TOKEN" \
  "$API/git/blobs" -d "{\"content\":\"$INDEX_CONTENT\",\"encoding\":\"base64\"}" \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['sha'])")

RESULTS_CONTENT=$(base64 -w 0 output/results.json)
RESULTS_SHA=$(curl -s -X POST -H "Authorization: token $TOKEN" \
  "$API/git/blobs" -d "{\"content\":\"$RESULTS_CONTENT\",\"encoding\":\"base64\"}" \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['sha'])")

# 2. Create tree
TREE_SHA=$(curl -s -X POST -H "Authorization: token $TOKEN" \
  "$API/git/trees" \
  -d "{\"tree\":[{\"path\":\"index.html\",\"mode\":\"100644\",\"type\":\"blob\",\"sha\":\"$INDEX_SHA\"},{\"path\":\"results.json\",\"mode\":\"100644\",\"type\":\"blob\",\"sha\":\"$RESULTS_SHA\"}]}" \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['sha'])")

# 3. Get current gh-pages commit (parent)
PARENT_SHA=$(curl -s -H "Authorization: token $TOKEN" \
  "$API/git/ref/heads/gh-pages" \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['object']['sha'])")

# 4. Create commit
COMMIT_SHA=$(curl -s -X POST -H "Authorization: token $TOKEN" \
  "$API/git/commits" \
  -d "{\"message\":\"Deploy screener results\",\"tree\":\"$TREE_SHA\",\"parents\":[\"$PARENT_SHA\"]}" \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['sha'])")

# 5. Update gh-pages ref
curl -s -X PATCH -H "Authorization: token $TOKEN" \
  "$API/git/refs/heads/gh-pages" \
  -d "{\"sha\":\"$COMMIT_SHA\",\"force\":true}"
```

**Fallback method**: `python3 scripts/deploy.py` — works in local/CI environments where `git push` to `gh-pages` is allowed.

Live site: https://richacarson.github.io/Stock-Screener/

## UI Changes

Before making any UI changes to Stock-Screener, read `design.md` in the repo root. It defines the design system — follow it exactly.

## Code Style

- Python 3.10+
- Follow PEP 8
- Use type hints for function signatures
- Keep functions focused and under 50 lines where practical

## Development

```bash
# Install dependencies
pip install -r requirements.txt

# Build site
python3 main.py

# Run tests
pytest

# Format code
black .

# Lint
ruff check .
```
