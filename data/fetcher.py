"""Data fetching from Yahoo Finance via yfinance."""

from datetime import datetime, timedelta

import yfinance as yf


def fetch_stock_data(tickers: list[str]) -> list[dict]:
    """Fetch fundamental and technical data for a list of tickers.

    Returns:
        List of dicts with stock data fields.
    """
    results = []

    # Batch download for efficiency
    data = yf.download(tickers, period="3mo", group_by="ticker", progress=False)

    for ticker in tickers:
        try:
            stock = _fetch_single(ticker, data)
            if stock:
                results.append(stock)
        except Exception as e:
            print(f"  Warning: Failed to fetch {ticker}: {e}")

    return results


def _num(value) -> float | None:
    """Coerce a value to float, returning None for missing/NaN."""
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    if result != result:  # NaN
        return None
    return result


def _row(frame, *names):
    """Return the first matching row of a financial statement as a Series."""
    if frame is None or getattr(frame, "empty", True):
        return None
    for name in names:
        if name in frame.index:
            return frame.loc[name]
    return None


def _annual_dividend_totals(stock) -> dict[int, float]:
    """Sum per-share dividend payments by calendar year."""
    try:
        divs = stock.dividends
    except Exception:
        return {}
    if divs is None or len(divs) == 0:
        return {}
    totals: dict[int, float] = {}
    for date, amount in divs.items():
        value = _num(amount)
        if value is None:
            continue
        totals[date.year] = totals.get(date.year, 0.0) + value
    return totals


def _cagr(totals: dict[int, float], latest_year: int, years: int) -> float | None:
    """Dividend CAGR (%) between latest_year-years and latest_year."""
    base = totals.get(latest_year - years)
    latest = totals.get(latest_year)
    if base is None or latest is None or base <= 0:
        return None
    return round(((latest / base) ** (1 / years) - 1) * 100, 2)


def _dividend_detail(stock, info_dict: dict, price: float | None) -> dict | None:
    """Dividend block for payers; None for non-payers.

    Returns yield (%), payout ratio (%), FCF coverage (x), consecutive
    years paid / of growth, and 5yr / 10yr dividend CAGR (%). CAGR and the
    growth streak use the latest *complete* calendar year of payments.
    """
    totals = _annual_dividend_totals(stock)
    if not totals:
        return None

    years = sorted(totals)
    latest_year = years[-1]
    complete_year = latest_year
    if latest_year >= datetime.now().year and (latest_year - 1) in totals:
        complete_year = latest_year - 1

    # Trailing-12-month cash rate per share -> current yield
    ttm_div = None
    try:
        divs = stock.dividends
        cutoff = divs.index[-1] - timedelta(days=365)
        ttm_div = float(divs[divs.index > cutoff].sum())
    except Exception:
        ttm_div = totals.get(latest_year)
    yield_pct = None
    if ttm_div is not None and price:
        yield_pct = round(ttm_div / price * 100, 2)

    payout = _num(info_dict.get("payoutRatio"))
    payout_pct = round(payout * 100, 2) if payout is not None else None

    # FCF coverage: latest fiscal-year free cash flow / dividends paid
    fcf_coverage = None
    try:
        cashflow = stock.cashflow
        fcf_row = _row(cashflow, "Free Cash Flow")
        paid_row = _row(cashflow, "Cash Dividends Paid",
                        "Common Stock Dividend Paid")
        if fcf_row is not None and paid_row is not None:
            for col in fcf_row.index:
                fcf = _num(fcf_row[col])
                paid = _num(paid_row[col]) if col in paid_row.index else None
                if fcf is not None and paid:
                    fcf_coverage = round(fcf / abs(paid), 2)
                    break
    except Exception:
        pass
    if fcf_coverage is None:
        fcf = _num(info_dict.get("freeCashflow"))
        shares = _num(info_dict.get("sharesOutstanding"))
        if fcf is not None and shares and ttm_div:
            fcf_coverage = round(fcf / (shares * ttm_div), 2)

    years_paid = 0
    year = latest_year
    while year in totals:
        years_paid += 1
        year -= 1

    years_growth = 0
    year = complete_year
    while (year - 1) in totals and totals[year] > totals[year - 1]:
        years_growth += 1
        year -= 1

    return {
        "yield": yield_pct,
        "payout_ratio": payout_pct,
        "fcf_coverage": fcf_coverage,
        "consecutive_years_paid": years_paid,
        "consecutive_years_growth": years_growth,
        "dividend_growth_5yr_cagr": _cagr(totals, complete_year, 5),
        "dividend_growth_10yr_cagr": _cagr(totals, complete_year, 10),
    }


def _erosion_detail(stock, info_dict: dict) -> dict:
    """'Avoid Erosion' trend inputs for the Infrastructure calculation.

    share_count_change_pct_annual: diluted share-count change, %/yr over
        the available annual statements (positive = dilution).
    net_debt_trend_pct_revenue: change in net debt from ~3 fiscal years
        ago to latest, expressed as % of latest revenue.
    fcf_margin_trend_pp: latest FCF margin minus the margin ~3 fiscal
        years ago, in percentage points.
    Any input is None when the statements needed are unavailable.
    """
    result = {
        "share_count_change_pct_annual": None,
        "net_debt_trend_pct_revenue": None,
        "fcf_margin_trend_pp": None,
        "net_debt_latest": None,
    }
    try:
        income = stock.income_stmt
        balance = stock.balance_sheet
        cashflow = stock.cashflow
    except Exception:
        return result

    # --- Share-count dilution trend ---
    try:
        shares_row = _row(income, "Diluted Average Shares",
                          "Basic Average Shares")
        if shares_row is not None:
            points = sorted(
                (col, _num(shares_row[col])) for col in shares_row.index
            )
            points = [(d, v) for d, v in points if v]
            if len(points) >= 2:
                (d0, v0), (d1, v1) = points[0], points[-1]
                span = (d1 - d0).days / 365.25
                if span >= 1 and v0 > 0:
                    result["share_count_change_pct_annual"] = round(
                        ((v1 / v0) ** (1 / span) - 1) * 100, 2)
    except Exception:
        pass

    revenue_latest = _num(info_dict.get("totalRevenue"))

    # --- Net-debt trend ---
    try:
        net_debt_row = _row(balance, "Net Debt")
        series = {}
        if net_debt_row is not None:
            for col in net_debt_row.index:
                value = _num(net_debt_row[col])
                if value is not None:
                    series[col] = value
        else:
            debt_row = _row(balance, "Total Debt")
            cash_row = _row(balance, "Cash And Cash Equivalents",
                            "Cash Cash Equivalents And Short Term Investments")
            if debt_row is not None and cash_row is not None:
                for col in debt_row.index:
                    debt = _num(debt_row[col])
                    cash = (_num(cash_row[col])
                            if col in cash_row.index else None)
                    if debt is not None and cash is not None:
                        series[col] = debt - cash
        if len(series) >= 2:
            dates = sorted(series)
            latest_date = dates[-1]
            result["net_debt_latest"] = round(series[latest_date])
            target = latest_date - timedelta(days=3 * 365)
            earlier = [d for d in dates if d <= target]
            base_date = earlier[-1] if earlier else dates[0]
            span_years = (latest_date - base_date).days / 365.25
            if revenue_latest and span_years >= 2:
                result["net_debt_trend_pct_revenue"] = round(
                    (series[latest_date] - series[base_date])
                    / revenue_latest * 100, 2)
    except Exception:
        pass

    # --- FCF margin trend ---
    try:
        fcf_row = _row(cashflow, "Free Cash Flow")
        rev_row = _row(income, "Total Revenue")
        if fcf_row is not None and rev_row is not None:
            margins = {}
            for col in fcf_row.index:
                fcf = _num(fcf_row[col])
                rev = _num(rev_row[col]) if col in rev_row.index else None
                if fcf is not None and rev:
                    margins[col] = fcf / rev * 100
            if len(margins) >= 2:
                dates = sorted(margins)
                latest_date = dates[-1]
                target = latest_date - timedelta(days=3 * 365)
                earlier = [d for d in dates if d <= target]
                base_date = earlier[-1] if earlier else dates[0]
                span_years = (latest_date - base_date).days / 365.25
                if span_years >= 2:
                    result["fcf_margin_trend_pp"] = round(
                        margins[latest_date] - margins[base_date], 2)
    except Exception:
        pass

    return result


def _expected_return(info_dict: dict, price: float | None,
                     dividend_yield_pct: float | None) -> dict:
    """Analyst-target expected return and the Great Fit gate outcome.

    expected_return_pct = target_upside_pct + dividend_yield_pct.
    Analyst targets are ~12-month; the sum is the annualized estimate.
    The gate passes only when a mean target exists and the estimate
    clears the 15% bar. With no target the gate is UNVERIFIABLE and
    cannot pass.
    """
    target_mean = _num(info_dict.get("targetMeanPrice"))
    analyst_count = info_dict.get("numberOfAnalystOpinions")
    analyst_count = int(analyst_count) if _num(analyst_count) else None

    upside = None
    if target_mean is not None and price:
        upside = round((target_mean / price - 1) * 100, 2)

    expected = None
    if upside is not None:
        expected = round(upside + (dividend_yield_pct or 0.0), 2)

    if expected is None:
        gate_status = "UNVERIFIABLE"
        gate_pass = False
    elif expected >= 15:
        gate_status = "PASS"
        gate_pass = True
    else:
        gate_status = "FAIL"
        gate_pass = False

    return {
        "analyst_target_mean": round(target_mean, 2)
        if target_mean is not None else None,
        "analyst_count": analyst_count,
        "target_upside_pct": upside,
        "dividend_yield_pct": dividend_yield_pct,
        "expected_return_pct": expected,
        "buy_gate_pass": gate_pass,
        "gate_status": gate_status,
    }


def _fetch_single(ticker: str, price_data) -> dict | None:
    """Fetch data for a single ticker."""
    info = yf.Ticker(ticker)

    try:
        fast_info = info.fast_info
        hist = info.history(period="3mo")
    except Exception:
        return None

    if hist.empty:
        return None

    price = hist["Close"].iloc[-1] if not hist.empty else None
    sma_50 = hist["Close"].rolling(50).mean().iloc[-1] if len(hist) >= 50 else None
    avg_volume = hist["Volume"].mean() if not hist.empty else None
    recent_volume = hist["Volume"].iloc[-5:].mean() if len(hist) >= 5 else avg_volume

    # Trailing 90-trading-day ADV (shares and dollars) — needs ~6 months of
    # history, more than the 3mo window above, so fetch it separately.
    adv_90d_shares = None
    adv_90d_usd = None
    try:
        hist_6mo = info.history(period="6mo")
        if not hist_6mo.empty:
            tail = hist_6mo.tail(90)
            adv_90d_shares = float(tail["Volume"].mean())
            adv_90d_usd = float((tail["Close"] * tail["Volume"]).mean())
    except Exception:
        pass

    try:
        info_dict = info.info
    except Exception:
        info_dict = {}

    price_val = float(price) if price else None
    dividend_detail = _dividend_detail(info, info_dict, price_val)
    erosion = _erosion_detail(info, info_dict)
    expected = _expected_return(
        info_dict, price_val,
        dividend_detail["yield"] if dividend_detail else 0.0)

    return {
        "ticker": ticker,
        "name": info_dict.get("shortName", ticker),
        "price": round(price_val, 2) if price_val else None,
        "market_cap": fast_info.get("marketCap") if hasattr(fast_info, "get") else info_dict.get("marketCap"),
        "pe_ratio": info_dict.get("trailingPE"),
        "forward_pe": info_dict.get("forwardPE"),
        "revenue_growth": info_dict.get("revenueGrowth"),
        "earnings_growth": info_dict.get("earningsGrowth"),
        "profit_margin": info_dict.get("profitMargins"),
        "return_on_equity": info_dict.get("returnOnEquity"),
        "debt_to_equity": info_dict.get("debtToEquity"),
        "avg_volume": round(float(avg_volume)) if avg_volume else None,
        "recent_volume": round(float(recent_volume)) if recent_volume else None,
        "adv_90d_shares": round(adv_90d_shares) if adv_90d_shares else None,
        "adv_90d_usd": round(adv_90d_usd) if adv_90d_usd else None,
        "sma_50": round(float(sma_50), 2) if sma_50 else None,
        "sector": info_dict.get("sector", "Unknown"),
        "industry": info_dict.get("industry", "Unknown"),
        # Expected-return / Great Fit gate (see SCREENING.md)
        "analyst_target_mean": expected["analyst_target_mean"],
        "analyst_count": expected["analyst_count"],
        "target_upside_pct": expected["target_upside_pct"],
        "dividend_yield_pct": expected["dividend_yield_pct"],
        "expected_return_pct": expected["expected_return_pct"],
        "buy_gate_pass": expected["buy_gate_pass"],
        "gate_status": expected["gate_status"],
        # Dividend block for payers (None for non-payers)
        "dividend_detail": dividend_detail,
        # Erosion trend inputs for Infrastructure (see SCREENING.md)
        "erosion": erosion,
    }
