# Sample Output — `python analyzer.py AAPL --save-chart`

```
==========================================================
  Apple Inc.  (AAPL)
  Technology  ·  Consumer Electronics
  Mkt Cap: $3.21T   Price: $213.49   52W: $164.08 – $237.23
==========================================================

  VALUATION MULTIPLES
  ----------------------------------------
    P/E (TTM)              32.18
    Forward P/E            28.91
    EV / EBITDA            24.06
    P / Book               49.23
    P / Sales              8.12
    EV                     $3.18T

  PROFITABILITY
  ----------------------------------------
    Gross Margin           46.2%
    Operating Margin       31.5%
    Net Margin             25.3%
    ROE                    147.9%
    ROA                    22.1%
    ROIC                   38.6%

  DCF VALUATION  (Base Case)
  ----------------------------------------
    Base FCF (TTM)                   $98.51B
    PV of FCFs (10Y)                 $619.32B
    PV of Terminal Value             $2.14T
    TV as % of Total                 78%
    Equity Value                     $2.71T
    Intrinsic Value/Share            $179.42
    Current Price                    $213.49
    Upside / (Downside)              -15.9%

  Assumptions:
    WACC                             9.0%
    FCF Growth Y1-5                  10.0%
    FCF Growth Y6-10                 6.0%
    Terminal Growth                  2.5%

  SENSITIVITY  —  Intrinsic Value / Share
  ----------------------------------------
  Growth Y1-5 ↓  WACC →     7%       8%       9%      10%      11%
  6%                      $238.14  $201.33  $172.06  $148.41  $129.01
  8%                      $266.92  $224.57  $191.19  $164.40  $142.62
  10%                     $299.71  $250.88  $212.87  $182.46  $157.88
  12%                     $337.54  $281.04  $237.41  $202.71  $174.91
  14%                     $381.19  $316.01  $265.67  $225.91  $194.27
```

> *Note: figures above are illustrative. Run the script for live data.*

The `--save-chart` flag also generates a 6-panel PNG dashboard (Revenue, FCF, Price history, Margins, DCF bar, Key metrics).
