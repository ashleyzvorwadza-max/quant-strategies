"""Faber (2007) 10-month moving average timing on five whole-market ETFs.

Rules, months and pass marks are fixed in journal/research_log.md, section 001. Run from the repo root:
    python research/faber-sma10/backtest.py                  development months, all attacks
    python research/faber-sma10/backtest.py --open-locked    ONCE, and only if every attack passed
The locked months are not even downloaded without --open-locked.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "strategies"))

import numpy as np
import pandas as pd

from _lib import data

TICKERS = ["SPY", "EFA", "IEF", "GSG", "VNQ"]
START, DEV_END = pd.Timestamp("2007-08-01"), pd.Timestamp("2024-12-31")
LOCK_START, LOCK_END = pd.Timestamp("2025-01-01"), pd.Timestamp("2026-11-30")
HALF = pd.Timestamp("2015-12-31")
MONTHS, COST_BPS, DELAY = 10, 10.0, 1


def load(last_day):
    px = data.prices(TICKERS, "2006-07-01", (last_day + pd.Timedelta(days=1)).strftime("%Y-%m-%d"))[TICKERS]
    px = px.loc[:last_day].dropna()               # days on which all five funds have a price
    return px, data.risk_free_daily(px.index)


def signals(px, months):
    """1 if the month-end price is above the average of the last `months` month-end prices (this one included)."""
    me = data.month_ends(px.index)
    if me[-1] < px.index[-1] or (px.index[-1] + pd.offsets.BDay(1)).month == px.index[-1].month:
        me = me[me < px.index[-1]]                # an unfinished last month is not a month end
    m = px.loc[me]
    avg = m.rolling(months).mean()
    return (m > avg).astype(float)[avg.notna().all(axis=1)]


def simulate(px, rf, targets, delay, cost_bps):
    """Targets decided at the close of day d are traded at the close of day d + delay and earn from the day after."""
    idx = px.index
    r, cash = px.pct_change().fillna(0.0).values, rf.values
    trade_on = {}
    for d, row in targets.iterrows():
        i = idx.get_loc(d) + delay
        if i < len(idx):
            trade_on[i] = row.values
    w, out, turn = np.zeros(px.shape[1]), np.zeros(len(idx)), np.zeros(len(idx))
    for i in range(len(idx)):
        g = float(w @ r[i]) + (1.0 - w.sum()) * cash[i]
        w = w * (1 + r[i]) / (1 + g)
        if i in trade_on:
            turn[i] = np.abs(trade_on[i] - w).sum()
            g = (1 + g) * (1 - turn[i] * cost_bps / 1e4) - 1
            w = trade_on[i].copy()
        out[i] = g
    return pd.Series(out, idx), pd.Series(turn, idx)


def stats(ret, rf):
    x = ret - rf.reindex(ret.index)
    eq = pd.concat([pd.Series([1.0]), (1 + ret).cumprod()])
    return dict(cagr=eq.iloc[-1] ** (252 / len(ret)) - 1, vol=ret.std() * 252 ** 0.5,
                sharpe=x.mean() / x.std() * 252 ** 0.5, dd=(eq / eq.cummax() - 1).min())


def boot_p(a, b, rf, block=63, draws=5000, seed=7):
    """One-sided p that the rule's Sharpe is not above the benchmark's (paired circular blocks)."""
    x = np.column_stack([(a - rf.reindex(a.index)).values, (b - rf.reindex(b.index)).values])
    rng, n = np.random.default_rng(seed), len(x)
    k = int(np.ceil(n / block))
    gaps = np.empty(draws)
    for j in range(draws):
        ix = ((rng.integers(0, n, k)[:, None] + np.arange(block)) % n).ravel()[:n]
        s = x[ix].mean(0) / x[ix].std(0, ddof=1)
        gaps[j] = s[0] - s[1]
    return float((gaps <= 0).mean())


def line(name, s, turn=None):
    t = "" if turn is None else f"{turn:7.2f}x"
    print(f"{name:34s}{s['cagr']*100:7.2f}%{s['vol']*100:7.2f}%{s['sharpe']:8.3f}{s['dd']*100:8.2f}%{t}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--open-locked", action="store_true", help="open the locked months, once, after every attack passed")
    args = ap.parse_args()
    a, b = (LOCK_START, LOCK_END) if args.open_locked else (START, DEV_END)
    px, rf = load(b)

    def run(months=MONTHS, delay=DELAY, cost=COST_BPS, hold=False, lo=a, hi=b):
        sig = signals(px, months)
        if hold:
            sig = sig * 0 + 1.0
        ret, turn = simulate(px, rf, sig * 0.20, delay, cost)
        ret, turn = ret.loc[lo:hi], turn.loc[lo:hi]
        return ret, stats(ret, rf), turn.sum() / (len(ret) / 252)

    rule, rs, rt = run()
    bench, bs, bt = run(hold=True)
    print(f"{'LOCKED' if args.open_locked else 'DEVELOPMENT'} months, {rule.index[0].date()} to {rule.index[-1].date()}, "
          f"{len(rule)} days, {COST_BPS:g} bps per side, trade {DELAY} day after the signal\n")
    print(f"{'':34s}{'CAGR':>8s}{'Vol':>8s}{'Sharpe':>8s}{'MaxDD':>9s}{'Turn/yr':>8s}")
    line("Faber 10-month rule", rs, rt)
    line("Benchmark: always hold all five", bs, bt)
    if args.open_locked:
        ok = rs["sharpe"] > bs["sharpe"] and rs["dd"] > bs["dd"]
        print("\nLOCKED MONTHS:", "PASS" if ok else "FAIL")
        return

    res = []
    res.append(("A1 Sharpe against benchmark", rs["sharpe"] > bs["sharpe"], f"{rs['sharpe']:.3f} vs {bs['sharpe']:.3f}"))
    res.append(("A2 worst drop a third smaller", abs(rs["dd"]) <= abs(bs["dd"]) * 2 / 3, f"{rs['dd']*100:.2f}% vs {bs['dd']*100:.2f}%"))
    late = run(delay=DELAY + 1)[1]["sharpe"]
    res.append(("A3 one more day late", late >= 0.8 * rs["sharpe"], f"{late:.3f}, needs {0.8*rs['sharpe']:.3f}"))
    c1, c0 = run(cost=2 * COST_BPS)[1]["sharpe"], run(cost=2 * COST_BPS, hold=True)[1]["sharpe"]
    res.append(("A4 double costs", c1 > c0, f"{c1:.3f} vs {c0:.3f}"))
    nb = {m: run(months=m)[1]["sharpe"] for m in (8, 9, 11, 12)}
    res.append(("A5 neighbours 8, 9, 11, 12", all(v > bs["sharpe"] for v in nb.values()),
                " ".join(f"{m}m {v:.3f}" for m, v in nb.items())))
    h = [(run(lo=lo, hi=hi)[1]["sharpe"], run(lo=lo, hi=hi, hold=True)[1]["sharpe"])
         for lo, hi in ((a, HALF), (HALF + pd.Timedelta(days=1), b))]
    res.append(("A6 both halves", all(x > y for x, y in h), "; ".join(f"{x:.3f} vs {y:.3f}" for x, y in h)))
    p = boot_p(rule, bench, rf)
    res.append(("A7 luck (bootstrap)", p < 0.05, f"p = {p:.3f}"))
    print()
    for name, ok, txt in res:
        print(f"{'PASS' if ok else 'FAIL'}  {name:32s}{txt}")
    n = sum(ok for _, ok, _ in res)
    print(f"\n{n} of {len(res)} attacks passed ->", "open the locked months once" if n == len(res) else "KILL, locked months stay shut")


if __name__ == "__main__":
    main()
