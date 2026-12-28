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

### Run 1 (2026-12-28), development months, code at commit c939ff1

`python research/faber-sma10/backtest.py`: 2007-08-01 to 2024-12-31, 4,385 days, 10 bps per side, traded the day after the signal.

| | CAGR | Vol | Sharpe | MaxDD | Turnover a year |
|---|---|---|---|---|---|
| Faber 10-month rule | 3.54% | 8.21% | 0.321 | -15.17% | 2.11x |
| Benchmark, always hold all five | 4.61% | 15.35% | 0.294 | -49.25% | 0.33x |

| # | result | numbers |
|---|---|---|
| A1 | PASS | Sharpe 0.321 vs 0.294 |
| A2 | PASS | worst drop -15.17% vs -49.25% |
| A3 | PASS | one more day late 0.351, needed 0.257 |
| A4 | PASS | double costs 0.296 vs 0.292 |
| A5 | **FAIL** | 8m 0.328, 9m 0.395, 11m 0.275 (below 0.294), 12m 0.343 |
| A6 | **FAIL** | to 2015: 0.278 vs 0.189. From 2016: 0.384 vs 0.450 |
| A7 | **FAIL** | p = 0.469 |

### Verdict: KILL (4 of 7 attacks passed). Locked months NOT opened.

The much smaller drop is real in these years, but the return per unit of risk is no better than always holding the funds: the gap is
0.027 and could easily be luck (p = 0.469). The advantage comes from 2008; since 2016 the rule has done worse than the benchmark.
No setting was changed after seeing results. Runs so far: 1.

### Correction after the critic's review (2026-12-28). Verdict unchanged: KILL.

The critic reran the published code and wrote its own version. Every number matched. Two sentences in the verdict above were not supported as written:

1. "The advantage comes from 2008" had no computed number behind it. The critic computed it: without calendar 2008 the Sharpe is
   0.377 for the rule vs 0.483 for the benchmark. In 2008 the rule returned -3.31% and the benchmark -28.22%. The claim holds.
2. "No better than always holding the funds" was too strong. p = 0.469 means NOT SHOWN to be better. The standard error of the Sharpe gap
   is about 0.18, so 17 years of data can only detect a large gap.

Also not disclosed above: we measure Sharpe and worst drop on daily returns, the paper works with monthly data. On monthly returns the
critic gets Sharpe 0.366 vs 0.319 and worst drop -12.23% vs -45.91%. From 2016 the rule still trails, 0.406 vs 0.462.
