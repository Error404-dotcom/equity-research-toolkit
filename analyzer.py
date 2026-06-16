"""
Equity Research Toolkit
-----------------------
Fundamental analysis and DCF valuation for publicly listed companies.
Pulls live financial data via yfinance and outputs a formatted report + chart.

Usage:
    python analyzer.py AAPL
    python analyzer.py MSFT --wacc 0.08 --growth 0.12 --save-chart
"""

import argparse
import warnings
from datetime import datetime

import matplotlib.gridspec as gridspec
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yfinance as yf

warnings.filterwarnings("ignore")


# ──────────────────────────────────────────────────────────────────────────────
# Core Analyzer Class
# ──────────────────────────────────────────────────────────────────────────────

class EquityAnalyzer:
    """
    Wraps yfinance data access and implements:
      - Company overview
      - Valuation multiples (P/E, EV/EBITDA, P/B, P/S)
      - Profitability metrics (margins, ROE, ROA, ROIC)
      - 2-stage DCF model with sensitivity table
      - Multi-panel matplotlib chart
    """

    def __init__(self, ticker: str):
        self.ticker = ticker.upper()
        print(f"  Fetching data for {self.ticker}...")
        self.stock   = yf.Ticker(self.ticker)
        self.info    = self.stock.info
        self.fin     = self.stock.financials      # income statement (annual)
        self.bs      = self.stock.balance_sheet   # balance sheet (annual)
        self.cf      = self.stock.cashflow        # cash flow statement (annual)

    # ── Overview ──────────────────────────────────────────────────────────────

    def get_overview(self) -> dict:
        i = self.info
        return {
            "Name":        i.get("longName", self.ticker),
            "Sector":      i.get("sector",   "N/A"),
            "Industry":    i.get("industry", "N/A"),
            "Market Cap":  self._fmt(i.get("marketCap", 0)),
            "Price":       f"${i.get('currentPrice', i.get('regularMarketPrice', 0)):.2f}",
            "Currency":    i.get("currency", "USD"),
            "Exchange":    i.get("exchange", "N/A"),
            "52W Range":   f"${i.get('fiftyTwoWeekLow', 0):.2f} – ${i.get('fiftyTwoWeekHigh', 0):.2f}",
        }

    # ── Valuation Multiples ───────────────────────────────────────────────────

    def get_multiples(self) -> dict:
        i = self.info
        market_cap = i.get("marketCap", 0) or 0
        total_debt = i.get("totalDebt",  0) or 0
        cash       = i.get("totalCash",  0) or 0
        ebitda     = i.get("ebitda",     None)
        ev         = market_cap + total_debt - cash

        return {
            "P/E (TTM)":    self._safe_round(i.get("trailingPE")),
            "Forward P/E":  self._safe_round(i.get("forwardPE")),
            "EV/EBITDA":    self._safe_round(ev / ebitda) if ebitda and ebitda > 0 else "N/A",
            "P/B":          self._safe_round(i.get("priceToBook")),
            "P/S (TTM)":    self._safe_round(i.get("priceToSalesTrailing12Months")),
            "EV":           self._fmt(ev),
            "_ev_raw":      ev,
        }

    # ── Profitability ─────────────────────────────────────────────────────────

    def get_profitability(self) -> dict:
        i = self.info
        return {
            "Gross Margin":     self._pct(i.get("grossMargins")),
            "Operating Margin": self._pct(i.get("operatingMargins")),
            "Net Margin":       self._pct(i.get("profitMargins")),
            "ROE":              self._pct(i.get("returnOnEquity")),
            "ROA":              self._pct(i.get("returnOnAssets")),
            "ROIC":             self._calc_roic(),
        }

    def _calc_roic(self) -> str:
        try:
            i            = self.info
            nopat        = (i.get("operatingCashflow") or 0) * (1 - 0.21)
            equity       = (i.get("bookValue") or 0) * (i.get("sharesOutstanding") or 0)
            debt         = i.get("totalDebt") or 0
            inv_capital  = equity + debt
            if inv_capital > 0:
                return self._pct(nopat / inv_capital)
        except Exception:
            pass
        return "N/A"

    # ── 2-Stage DCF Model ─────────────────────────────────────────────────────

    def run_dcf(
        self,
        growth_stage1: float = 0.10,   # FCF growth, years 1–5
        growth_stage2: float = 0.06,   # FCF growth, years 6–10
        terminal_growth: float = 0.025,
        wacc: float = 0.09,
    ) -> dict:
        """
        2-Stage Discounted Cash Flow model.

        Stage 1 (Y1-5)  : higher near-term growth
        Stage 2 (Y6-10) : tapering growth toward terminal rate
        Terminal value  : Gordon Growth Model in perpetuity

        Returns a dict with summary metrics and raw data for charting.
        """
        i        = self.info
        fcf      = i.get("freeCashflow")
        shares   = i.get("sharesOutstanding", 1)
        price    = i.get("currentPrice", i.get("regularMarketPrice", 0))
        net_debt = (i.get("totalDebt") or 0) - (i.get("totalCash") or 0)

        if not fcf or fcf <= 0:
            return {"error": "Negative or unavailable FCF — DCF not applicable"}

        if wacc <= terminal_growth:
            return {"error": "WACC must exceed terminal growth rate"}

        # Project and discount FCFs
        pv_fcfs     = []
        current_fcf = fcf
        for yr in range(1, 11):
            g            = growth_stage1 if yr <= 5 else growth_stage2
            current_fcf *= (1 + g)
            pv_fcfs.append(current_fcf / (1 + wacc) ** yr)

        # Terminal value (on undiscounted Y10 FCF)
        fcf_y10_undiscounted = pv_fcfs[-1] * (1 + wacc) ** 10
        tv    = (fcf_y10_undiscounted * (1 + terminal_growth)) / (wacc - terminal_growth)
        pv_tv = tv / (1 + wacc) ** 10

        # Intrinsic value
        sum_pv_fcfs = sum(pv_fcfs)
        eq_value    = (sum_pv_fcfs + pv_tv) - net_debt
        iv          = eq_value / shares
        upside      = (iv - price) / price * 100

        return {
            "Base FCF (TTM)":       self._fmt(fcf),
            "PV of FCFs (10Y)":     self._fmt(sum_pv_fcfs),
            "PV of Terminal Value": self._fmt(pv_tv),
            "TV as % of Total":     f"{pv_tv / (sum_pv_fcfs + pv_tv) * 100:.0f}%",
            "Equity Value":         self._fmt(eq_value),
            "Intrinsic Value/Share":f"${iv:.2f}",
            "Current Price":        f"${price:.2f}",
            "Upside / (Downside)":  f"{upside:+.1f}%",
            "Assumptions": {
                "WACC":             f"{wacc * 100:.1f}%",
                "FCF Growth Y1-5":  f"{growth_stage1 * 100:.1f}%",
                "FCF Growth Y6-10": f"{growth_stage2 * 100:.1f}%",
                "Terminal Growth":  f"{terminal_growth * 100:.1f}%",
            },
            "_raw": {
                "intrinsic_value": iv,
                "current_price":   price,
                "pv_fcfs":         pv_fcfs,
                "pv_tv":           pv_tv,
            },
        }

    # ── Sensitivity Table ─────────────────────────────────────────────────────

    def sensitivity_table(
        self,
        base_wacc: float  = 0.09,
        base_growth: float = 0.10,
    ) -> pd.DataFrame:
        """
        WACC (columns) vs. FCF Growth Y1-5 (rows) sensitivity matrix.
        Each cell shows estimated intrinsic value per share.
        """
        wacc_range   = [base_wacc   + d for d in [-0.02, -0.01, 0, 0.01, 0.02]]
        growth_range = [base_growth + d for d in [-0.04, -0.02, 0, 0.02, 0.04]]

        data = {}
        for g in growth_range:
            row = {}
            for w in wacc_range:
                result = self.run_dcf(growth_stage1=g, wacc=w)
                row[f"{w*100:.0f}%"] = result.get("Intrinsic Value/Share", "N/A")
            data[f"{g*100:.0f}%"] = row

        df = pd.DataFrame(data).T
        df.index.name   = "Growth Y1-5 ↓  WACC →"
        return df

    # ── Chart ─────────────────────────────────────────────────────────────────

    def plot(self, save_path: str = None):
        """
        6-panel dark-theme chart:
          [0,0] Revenue & Net Income bars
          [0,1] Free Cash Flow bars
          [0,2] 1-Year price chart
          [1,0] Margin trends (line)
          [1,1] DCF current vs intrinsic value
          [1,2] Key metrics table
        """
        # ── Palette
        BG       = "#0d1117"
        PANEL    = "#161b22"
        BORDER   = "#30363d"
        TEXT     = "#e6edf3"
        MUTED    = "#8b949e"
        GREEN    = "#3fb950"
        RED      = "#f85149"
        BLUE     = "#58a6ff"
        AMBER    = "#d2a679"

        fig = plt.figure(figsize=(17, 10), facecolor=BG)
        gs  = gridspec.GridSpec(2, 3, figure=fig, hspace=0.42, wspace=0.32)

        name  = self.info.get("longName", self.ticker)
        price = self.info.get("currentPrice", self.info.get("regularMarketPrice", 0))
        fig.suptitle(
            f"{name}  ({self.ticker})  ·  ${price:.2f}",
            color=TEXT, fontsize=15, fontweight="bold", y=0.99,
        )

        def _style(ax):
            ax.set_facecolor(PANEL)
            ax.tick_params(colors=MUTED, labelsize=8)
            for spine in ax.spines.values():
                spine.set_edgecolor(BORDER)

        # ── [0,0] Revenue & Net Income ────────────────────────────────────────
        ax0 = fig.add_subplot(gs[0, 0])
        _style(ax0)
        try:
            rev = (self.fin.loc["Total Revenue"].dropna()[::-1]   / 1e9)
            ni  = (self.fin.loc["Net Income"].dropna()[::-1]       / 1e9)
            yrs = [str(d.year) for d in rev.index]
            x   = np.arange(len(yrs))
            ax0.bar(x - 0.2, rev.values, 0.38, color=BLUE,  alpha=0.85, label="Revenue")
            ax0.bar(x + 0.2, ni.values,  0.38,
                    color=[GREEN if v >= 0 else RED for v in ni.values],
                    alpha=0.85, label="Net Income")
            ax0.set_xticks(x); ax0.set_xticklabels(yrs, color=MUTED, fontsize=8)
            ax0.legend(fontsize=7, labelcolor=TEXT, facecolor=PANEL, edgecolor="none")
        except Exception:
            ax0.text(0.5, 0.5, "Data unavailable", ha="center", va="center", color=MUTED, transform=ax0.transAxes)
        ax0.set_title("Revenue & Net Income ($B)", color=TEXT, fontsize=9, pad=7)

        # ── [0,1] Free Cash Flow ──────────────────────────────────────────────
        ax1 = fig.add_subplot(gs[0, 1])
        _style(ax1)
        try:
            if "Free Cash Flow" in self.cf.index:
                fcf_s = self.cf.loc["Free Cash Flow"].dropna()[::-1] / 1e9
            else:
                op  = self.cf.loc["Operating Cash Flow"].dropna()[::-1] / 1e9
                cap = self.cf.loc["Capital Expenditure"].dropna()[::-1] / 1e9
                fcf_s = op + cap
            yrs = [str(d.year) for d in fcf_s.index]
            ax1.bar(yrs, fcf_s.values,
                    color=[GREEN if v >= 0 else RED for v in fcf_s.values], alpha=0.85)
            ax1.axhline(0, color=MUTED, linewidth=0.5, linestyle="--")
        except Exception:
            ax1.text(0.5, 0.5, "Data unavailable", ha="center", va="center", color=MUTED, transform=ax1.transAxes)
        ax1.set_title("Free Cash Flow ($B)", color=TEXT, fontsize=9, pad=7)

        # ── [0,2] 1-Year Price ────────────────────────────────────────────────
        ax2 = fig.add_subplot(gs[0, 2])
        _style(ax2)
        try:
            hist  = self.stock.history(period="1y")["Close"]
            color = GREEN if hist.iloc[-1] >= hist.iloc[0] else RED
            ret   = (hist.iloc[-1] / hist.iloc[0] - 1) * 100
            ax2.plot(hist.index, hist.values, color=color, linewidth=1.2)
            ax2.fill_between(hist.index, hist.values, hist.min(), alpha=0.12, color=color)
            ax2.set_title(f"Price — 1 Year  ({ret:+.1f}%)", color=TEXT, fontsize=9, pad=7)
            ax2.tick_params(axis="x", labelsize=7, rotation=15)
        except Exception:
            ax2.text(0.5, 0.5, "Data unavailable", ha="center", va="center", color=MUTED, transform=ax2.transAxes)

        # ── [1,0] Margin Trends ───────────────────────────────────────────────
        ax3 = fig.add_subplot(gs[1, 0])
        _style(ax3)
        try:
            rev   = self.fin.loc["Total Revenue"]
            gross = (self.fin.loc["Gross Profit"]    / rev * 100).dropna()[::-1]
            op    = (self.fin.loc["Operating Income"] / rev * 100).dropna()[::-1]
            net   = (self.fin.loc["Net Income"]       / rev * 100).dropna()[::-1]
            yrs   = [str(d.year) for d in gross.index]
            ax3.plot(yrs, gross.values, "o-", color=BLUE,  lw=1.5, ms=4, label="Gross")
            ax3.plot(yrs, op.values,    "s-", color=AMBER, lw=1.5, ms=4, label="Operating")
            ax3.plot(yrs, net.values,   "^-", color=GREEN, lw=1.5, ms=4, label="Net")
            ax3.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0f}%"))
            ax3.legend(fontsize=7, labelcolor=TEXT, facecolor=PANEL, edgecolor="none")
        except Exception:
            ax3.text(0.5, 0.5, "Data unavailable", ha="center", va="center", color=MUTED, transform=ax3.transAxes)
        ax3.set_title("Margin Trends", color=TEXT, fontsize=9, pad=7)

        # ── [1,1] DCF Bar ─────────────────────────────────────────────────────
        ax4 = fig.add_subplot(gs[1, 1])
        _style(ax4)
        dcf = self.run_dcf()
        if "error" not in dcf:
            raw = dcf["_raw"]
            iv, cp = raw["intrinsic_value"], raw["current_price"]
            ax4.bar(["Current\nPrice", "Intrinsic\nValue"],
                    [cp, iv],
                    color=[MUTED, GREEN if iv > cp else RED],
                    alpha=0.85, width=0.4)
            for val, label in zip([cp, iv], ["Current\nPrice", "Intrinsic\nValue"]):
                ax4.text(["Current\nPrice", "Intrinsic\nValue"].index(label),
                         val + max(cp, iv) * 0.025,
                         f"${val:.2f}", ha="center", va="bottom",
                         color=TEXT, fontsize=10, fontweight="bold")
            ax4.set_ylim(0, max(cp, iv) * 1.2)
            ax4.set_title(f"DCF Valuation  ·  {dcf['Upside / (Downside)']}",
                          color=TEXT, fontsize=9, pad=7)
        else:
            ax4.text(0.5, 0.5, dcf.get("error", "DCF N/A"),
                     ha="center", va="center", color=MUTED, fontsize=8, wrap=True,
                     transform=ax4.transAxes)
            ax4.set_title("DCF Valuation", color=TEXT, fontsize=9, pad=7)

        # ── [1,2] Metrics Table ───────────────────────────────────────────────
        ax5 = fig.add_subplot(gs[1, 2])
        _style(ax5)
        ax5.axis("off")
        multiples  = self.get_multiples()
        profit     = self.get_profitability()
        rows = [
            ("P/E (TTM)",       multiples.get("P/E (TTM)")),
            ("EV / EBITDA",     multiples.get("EV/EBITDA")),
            ("P / Book",        multiples.get("P/B")),
            ("P / Sales",       multiples.get("P/S (TTM)")),
            ("Gross Margin",    profit.get("Gross Margin")),
            ("Op. Margin",      profit.get("Operating Margin")),
            ("Net Margin",      profit.get("Net Margin")),
            ("ROE",             profit.get("ROE")),
            ("ROA",             profit.get("ROA")),
            ("ROIC",            profit.get("ROIC")),
        ]
        ax5.text(0.5, 1.03, "Key Metrics", ha="center", va="top",
                 color=TEXT, fontsize=9, fontweight="bold", transform=ax5.transAxes)
        y = 0.93
        for i, (label, value) in enumerate(rows):
            row_bg = PANEL if i % 2 == 0 else "#1c2128"
            ax5.add_patch(plt.Rectangle((0, y - 0.09), 1, 0.095,
                          facecolor=row_bg, transform=ax5.transAxes, clip_on=False))
            ax5.text(0.04, y - 0.042, label, ha="left",  va="center",
                     color=MUTED, fontsize=8, transform=ax5.transAxes)
            ax5.text(0.96, y - 0.042, str(value), ha="right", va="center",
                     color=TEXT, fontsize=8, fontweight="bold", transform=ax5.transAxes)
            y -= 0.093

        # ── Footer
        fig.text(0.99, 0.005,
                 f"Generated {datetime.now().strftime('%Y-%m-%d')}  ·  github.com/Error404-dotcom/equity-research-toolkit",
                 ha="right", fontsize=6, color=BORDER)

        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches="tight", facecolor=BG)
            print(f"  Chart saved → {save_path}")
        else:
            plt.show()

        return fig

    # ── Text Report ───────────────────────────────────────────────────────────

    def print_report(self):
        SEP = "=" * 58

        ov = self.get_company_overview = self.get_overview()
        print(f"\n{SEP}")
        print(f"  {ov['Name']}  ({self.ticker})")
        print(f"  {ov['Sector']}  ·  {ov['Industry']}")
        print(f"  Mkt Cap: {ov['Market Cap']}   Price: {ov['Price']}   52W: {ov['52W Range']}")
        print(SEP)

        print("\n  VALUATION MULTIPLES")
        print("  " + "-" * 38)
        for k, v in self.get_multiples().items():
            if not k.startswith("_"):
                print(f"    {k:<22} {v}")

        print("\n  PROFITABILITY")
        print("  " + "-" * 38)
        for k, v in self.get_profitability().items():
            print(f"    {k:<22} {v}")

        print("\n  DCF VALUATION  (Base Case)")
        print("  " + "-" * 38)
        dcf = self.run_dcf()
        if "error" not in dcf:
            for k, v in dcf.items():
                if k not in ("Assumptions", "_raw"):
                    print(f"    {k:<30} {v}")
            print("\n  Assumptions:")
            for k, v in dcf["Assumptions"].items():
                print(f"    {k:<30} {v}")

            print("\n  SENSITIVITY  —  Intrinsic Value / Share")
            print("  " + "-" * 38)
            try:
                print(self.sensitivity_table().to_string())
            except Exception:
                print("  Sensitivity table unavailable")
        else:
            print(f"  {dcf['error']}")

        print(f"\n{SEP}\n")

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _fmt(n) -> str:
        if not n:
            return "N/A"
        n = abs(n)
        if n >= 1e12: return f"${n/1e12:.2f}T"
        if n >= 1e9:  return f"${n/1e9:.2f}B"
        if n >= 1e6:  return f"${n/1e6:.2f}M"
        return f"${n:,.0f}"

    @staticmethod
    def _safe_round(v, decimals=2):
        try:
            return round(v, decimals) if v else "N/A"
        except Exception:
            return "N/A"

    @staticmethod
    def _pct(v) -> str:
        try:
            return f"{v * 100:.1f}%" if v is not None else "N/A"
        except Exception:
            return "N/A"


# ──────────────────────────────────────────────────────────────────────────────
# CLI Entry Point
# ──────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Equity Research Toolkit — Fundamental Analysis & DCF Valuation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python analyzer.py AAPL
  python analyzer.py MSFT --wacc 0.08 --growth 0.12
  python analyzer.py GOOGL --save-chart
  python analyzer.py AMZN --wacc 0.09 --growth 0.15 --save-chart
        """,
    )
    parser.add_argument("ticker",          type=str,   help="Ticker symbol (e.g. AAPL)")
    parser.add_argument("--wacc",          type=float, default=0.09,  help="WACC (default 0.09)")
    parser.add_argument("--growth",        type=float, default=0.10,  help="FCF growth Y1-5 (default 0.10)")
    parser.add_argument("--terminal-growth", type=float, default=0.025, help="Terminal growth (default 0.025)")
    parser.add_argument("--save-chart",    action="store_true",        help="Save chart as PNG")

    args = parser.parse_args()

    try:
        a = EquityAnalyzer(args.ticker)
        a.print_report()
        save = f"{args.ticker.upper()}_analysis.png" if args.save_chart else None
        a.plot(save_path=save)
    except Exception as e:
        print(f"\n  Error: {e}")
        print("  Check the ticker symbol and your internet connection.\n")


if __name__ == "__main__":
    main()
