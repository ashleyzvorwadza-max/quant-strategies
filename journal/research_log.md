# Research log

Append only. One section per idea. The pre-registration is committed before the backtest code exists.

## 001 Faber 10-month moving average timing

### Pre-registration (2026-12-28, before any run)

**Source.** Mebane Faber, "A Quantitative Approach to Tactical Asset Allocation", Journal of Wealth Management, 2007.

**The paper's rule.** Five asset classes, 20% of capital each: US shares, foreign shares, US 10-year bonds, commodities, US property.
At each month end, hold an asset if its monthly price is above its 10-month simple moving average, otherwise hold that 20% in cash.
Checked once a month. No shorting, no leverage.

**Hypothesis.** Compared with always holding the same five funds, the rule gives a better Sharpe ratio and a much smaller worst drop.

**Our departures from the paper.**
1. ETFs replace the indices: SPY, EFA, IEF, GSG, VNQ.
2. The paper trades at the same month-end close the signal uses. We trade at the close of the NEXT trading day.
3. The paper leaves out costs. We charge 10 bps per side (5 fees + 5 slippage) on every trade, for the rule and the benchmark.
4. Weights drift inside the month and are reset to 20% or 0% at each monthly trade. Cash earns the daily risk-free rate.

**Data.** Yahoo adjusted closes (dividends included). Risk-free: Ken French daily RF. No survivorship problem: five whole-market funds.
Yahoo can revise adjusted prices slightly, so a rerun may differ in the last printed digit.

**Months.** Development: 2007-08-01 to 2024-12-31, all after the paper's own sample. Locked: 2025-01-01 to 2026-11-30.

**Benchmark.** The same five funds, 20% each, reset on the same monthly trade days, same costs.

**Attacks, development months only. Every one must pass.** Sharpe is on returns above the risk-free rate.

| # | attack | pass mark |
|---|---|---|
| A1 | Rule against benchmark | Sharpe higher |
| A2 | Worst drop | at least one third smaller than the benchmark's |
| A3 | Trade one more day late (signal + 2 days) | keeps at least 80% of the A1 Sharpe |
| A4 | Double costs (20 bps per side) | Sharpe still above the benchmark's at the same costs |
| A5 | Neighbour settings 8, 9, 11, 12 months | all four above the benchmark's Sharpe |
| A6 | Two halves: to 2015-12-31, from 2016-01-01 | Sharpe above the benchmark's in both |
| A7 | Luck: paired circular block bootstrap of the Sharpe gap, 63-day blocks, 5,000 draws, seed 7 | one-sided p below 0.05 |

**Decision.** Any failure = KILL, and the locked months are not opened. If all pass, the locked months are opened once and
the rule must again beat the benchmark's Sharpe with a smaller worst drop. Even then the verdict is PAPER, never live.
