# Equity Research Toolkit

A Python tool for fundamental analysis and DCF valuation of publicly listed companies.
Pulls live financial statements via [yfinance](https://github.com/ranaroussi/yfinance), runs a 2-stage DCF model, and outputs a formatted text report with a multi-panel chart.

Built as a lightweight alternative to Bloomberg/FactSet screens for quick-turn research on any coverage name.

---

## What It Does

| Module | Output |
|---|---|
| Company overview | Name, sector, market cap, 52W range |
| Valuation multiples | P/E, Forward P/E, EV/EBITDA, P/B, P/S |
| Profitability | Gross / Operating / Net margins, ROE, ROA, ROIC |
| 2-Stage DCF | Intrinsic value/share, upside/(downside) vs. current price |
| Sensitivity table | WACC × FCF Growth matrix (5×5) |
| Chart | 6-panel dashboard — revenue, FCF, price, margins, DCF bar, metrics |

---

## Quick Start

```bash
# 1. Clone and install dependencies
git clone https://github.com/yourusername/equity-research-toolkit.git
cd equity-research-toolkit
pip install -r requirements.txt

# 2. Run a report (text + chart)
python analyzer.py AAPL

# 3. Override DCF assumptions
python analyzer.py MSFT --wacc 0.08 --growth 0.12

# 4. Save chart as PNG
python analyzer.py GOOGL --save-chart
```

---

## CLI Reference

```
python analyzer.py <TICKER> [OPTIONS]

Options:
  --wacc            FLOAT   Discount rate / WACC          (default: 0.09)
  --growth          FLOAT   FCF growth rate, years 1–5    (default: 0.10)
  --terminal-growth FLOAT   Perpetuity growth rate        (default: 0.025)
  --save-chart              Save dashboard as <TICKER>_analysis.png
```

---

## DCF Methodology

The model uses a classic 2-stage structure:

**Stage 1 (Years 1–5):** Higher growth phase. FCFs grow at `--growth`.  
**Stage 2 (Years 6–10):** Decelerating growth. FCFs grow at half the Stage 1 rate by default.  
**Terminal Value:** Gordon Growth Model — `FCF₁₀ × (1 + g) / (WACC − g)` — discounted back to present.

```
Equity Value  =  PV of FCFs (10Y)  +  PV of Terminal Value  −  Net Debt
IV per Share  =  Equity Value / Shares Outstanding
```

**Sensitivity table** varies WACC and FCF growth rate across a ±2% range around base assumptions. Standard output in most sell-side equity research.

---

## Sample Output

```
==========================================================
  Apple Inc.  (AAPL)
  Technology  ·  Consumer Electronics
  Mkt Cap: $3.21T   Price: $213.49   52W: $164.08 – $237.23
==========================================================

  VALUATION MULTIPLES
  ----------------------------------------
    P/E (TTM)              32.18
    EV / EBITDA            24.06
    P / Book               49.23
    ...

  DCF VALUATION  (Base Case)
  ----------------------------------------
    Intrinsic Value/Share            $179.42
    Current Price                    $213.49
    Upside / (Downside)              -15.9%
```

→ See [`examples/sample_output.md`](examples/sample_output.md) for full report and sensitivity table.

---

## Chart Output

Running `--save-chart` generates a dark-theme 6-panel PNG:

- Revenue & Net Income (bar, 4-year)
- Free Cash Flow (bar, 4-year)
- 1-Year price chart with return %
- Margin trends (Gross / Operating / Net)
- DCF: current price vs. intrinsic value
- Key metrics table

---

## Notes & Limitations

- **Data source:** yfinance pulls from Yahoo Finance. Data quality varies by ticker, especially for non-US names and smaller caps.
- **FCF edge cases:** Companies with negative FCF (early-stage, cyclicals at trough) will not return a DCF output. The model flags this explicitly.
- **Tax rate:** ROIC calculation assumes a 21% effective tax rate. Adjust in `_calc_roic()` for non-US companies.
- **This is not investment advice.** Models are only as good as their assumptions. Always validate against SEC filings.

---

## Dependencies

```
yfinance>=0.2.36
pandas>=2.0.0
numpy>=1.24.0
matplotlib>=3.7.0
```

Python 3.9+ recommended.

---

## Roadmap

- [ ] Comparable company analysis (comps table across a peer set)
- [ ] LBO model (returns analysis at various entry multiples and exit years)
- [ ] Macro dashboard — yield curve, credit spreads, sector rotation (FRED API)
- [ ] Export to Excel with formatted output

---

## License

MIT
