"""AQR time series momentum (Moskowitz, Ooi, Pedersen 2012), rebuilt from the paper on ETF stand-ins.

Started as a copy of strategies/aqr-tsmom/strategy.py. D-numbers refer to the table in journal/research_log.md, section 002.
    python research/aqr-tsmom/strategy.py                  development months, every test
    python research/aqr-tsmom/strategy.py --open-locked    ONCE, and only if every test passed
The locked months are not even downloaded without --open-locked.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "strategies"))

import numpy as np
import pandas as pd

from _lib import bt, data

CLASSES = {"equity": ["SPY", "EFA", "EEM", "IWM"], "bonds": ["TLT", "IEF"],
           "commodities": ["GLD", "SLV", "USO", "UNG", "DBA"], "currencies": ["FXE", "FXY", "FXB", "FXA", "FXC"]}
ALL = [t for v in CLASSES.values() for t in v]
START, DEV_END = pd.Timestamp("2007-01-01"), pd.Timestamp("2024-12-31")            # D9
LOCK_START, LOCK_END = pd.Timestamp("2025-01-01"), pd.Timestamp("2026-11-30")
LOOKBACK, TARGET, COST_BPS, DELAY = 12, 0.40, 10.0, 1                              # D10, D11


def load(last_day):
    px = data.prices(ALL, "2003-01-01", (last_day + pd.Timedelta(days=1)).strftime("%Y-%m-%d"))[ALL].loc[:last_day]
    rf = data.risk_free_daily(px.index)
    ex = px.pct_change(fill_method=None).sub(rf, axis=0)                           # D2, D3: excess returns
    return ex


def month_ends(index):
    me = data.month_ends(index)                                                    # D8: finished months only
    last = index[-1]
    return me if (last + pd.offsets.BDay(1)).month != last.month else me[:-1]


def targets(ex, lookback, vol_target, names, passive=False):
    ex = ex[names]
    me = month_ends(ex.index)
    level = (1 + ex.fillna(0.0)).cumprod().where(ex.notna()).loc[me]               # D7: month end to month end
    has_year = level.shift(12).notna()                                             # same instruments for every look-back
    past = level / level.shift(lookback) - 1
    sig = np.sign(past.where(past.abs() > 1e-9, 0.0)).where(has_year)              # fix after run 1: an exact zero is no signal, not rounding noise
    vol = bt.ewm_vol(ex).loc[me]                                                   # D4: eq. 1, centre of mass 60 days
    size = vol_target / vol                                                        # D5: no cap
    w = (size.where(has_year) if passive else sig * size)
    n = w.notna().sum(axis=1).replace(0, np.nan)
    return w.div(n, axis=0).dropna(how="all"), int((size.where(has_year) > 10).sum().sum())   # D6: equal average


def simulate(ex, W, delay, cost_bps):
    """Targets set at the close of day d trade at the close of day d + delay and earn from the day after."""
    e = ex[W.columns].fillna(0.0)
    idx, R = e.index, e.values
    trade_on = {}
    for d, row in W.fillna(0.0).iterrows():
        i = idx.get_loc(d) + delay
        if i < len(idx):
            trade_on[i] = row.values
    w, out, turn, lev = np.zeros(R.shape[1]), np.zeros(len(idx)), np.zeros(len(idx)), np.zeros(len(idx))
    for i in range(len(idx)):
        g = float(w @ R[i])
        w = w * (1 + R[i]) / (1 + g)
        if i in trade_on:
            turn[i] = np.abs(trade_on[i] - w).sum()
            g = (1 + g) * (1 - turn[i] * cost_bps / 1e4) - 1
            w = trade_on[i].copy()
        out[i], lev[i] = g, np.abs(w).sum()
    return pd.DataFrame({"ret": out, "turn": turn, "gross": lev}, idx)


def tstat(daily, lags=6):
    m = (1 + daily).groupby([daily.index.year, daily.index.month]).prod().values - 1
    u, n = m - m.mean(), len(m)
    s = u @ u / n + 2 * sum((1 - k / (lags + 1)) * (u[k:] @ u[:-k]) / n for k in range(1, lags + 1))
    return m.mean() / np.sqrt(s / n)


def stats(r):
    eq = np.concatenate([[1.0], (1 + r).cumprod().values])
    return dict(cagr=eq[-1] ** (252 / len(r)) - 1, vol=r.std() * 252 ** 0.5, sharpe=r.mean() / r.std() * 252 ** 0.5,
                dd=(eq / np.maximum.accumulate(eq) - 1).min(), t=tstat(r) if len(r) > 300 else np.nan)


def line(name, s):
    t = "" if np.isnan(s["t"]) else f"{s['t']:8.2f}"
    print(f"{name:34s}{s['cagr']*100:8.2f}%{s['vol']*100:7.2f}%{s['sharpe']:8.3f}{s['dd']*100:9.2f}%{t}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--open-locked", action="store_true", help="open the locked months, once, after every test passed")
    args = ap.parse_args()
    a, b = (LOCK_START, LOCK_END) if args.open_locked else (START, DEV_END)
    ex = load(b)

    def run(lookback=LOOKBACK, target=TARGET, cost=COST_BPS, delay=DELAY, drop=None, passive=False):
        names = [t for c, v in CLASSES.items() if c != drop for t in v]
        W, capped = targets(ex, lookback, target, names, passive)
        return simulate(ex, W, delay, cost).loc[a:b], capped, W

    base, capped, W = run()
    B, P = stats(base["ret"]), stats(run(passive=True)[0]["ret"])
    print(f"{'LOCKED' if args.open_locked else 'DEVELOPMENT'} months {base.index[0].date()} to {base.index[-1].date()}, {len(base)} days. "
          f"Excess returns, {COST_BPS:g} bps per side, next-day close\n")
    print(f"{'':34s}{'CAGR':>9s}{'Vol':>8s}{'Sharpe':>8s}{'MaxDD':>10s}{'t-stat':>8s}")
    line("TSMOM base", B)
    line("Passive long, same sizing", P)
    print(f"instruments {int(W.loc[:a].iloc[-1].notna().sum())} to {int(W.notna().sum(axis=1).max())}, average gross exposure "
          f"{base['gross'].mean():.2f}x (max {base['gross'].max():.2f}x), turnover {base['turn'].sum()/(len(base)/252):.1f}x a year, "
          f"old 10x cap would have bound {capped} times")
    if args.open_locked:
        print("\nLOCKED MONTHS:", "PASS" if B["sharpe"] > 0 and B["sharpe"] > P["sharpe"] else "FAIL")
        return
    print()
    for y in (2008, 2020, 2022):
        line(f"  {y}", stats(base["ret"].loc[str(y)]))
    for lab, kw in (("  info: before costs", dict(cost=0.0)), ("  info: paper's same-close trading", dict(delay=0)),
                    ("  info: same close, before costs", dict(delay=0, cost=0.0))):
        line(lab, stats(run(**kw)[0]["ret"]))

    s, res = B["sharpe"], []

    def attack(name, variants, ok):
        out = {k: stats(run(**kw)[0]["ret"]) for k, kw in variants.items()}
        print()
        for k, v in out.items():
            line(f"  {name} {k}", v)
        res.append((name, ok({k: v["sharpe"] for k, v in out.items()})))

    res.append(("T1 t-stat at least 2.0", B["t"] >= 2.0))
    res.append(("T2 Sharpe above passive", s > P["sharpe"]))
    attack("A1", {f"look-back {k}m": dict(lookback=k) for k in (1, 3, 6, 9, 12)},
           lambda r: min(r.values()) > 0 and r["look-back 9m"] >= 0.5 * s)
    attack("A2", {f"vol target {v:.0%}": dict(target=v) for v in (0.2, 0.4, 0.6)}, lambda r: s > 0 and min(r.values()) >= 0.8 * s)
    attack("A3", {"costs doubled": dict(cost=2 * COST_BPS)}, lambda r: s > 0 and min(r.values()) >= 0.75 * s)
    attack("A4", {f"without {c}": dict(drop=c) for c in CLASSES}, lambda r: s > 0 and min(r.values()) >= 0.5 * s)
    attack("A5", {"one more day late": dict(delay=DELAY + 1)}, lambda r: s > 0 and min(r.values()) >= 0.8 * s)
    print()
    for name, ok in res:
        print("PASS" if ok else "FAIL", "", name)
    n = sum(ok for _, ok in res)
    print(f"\n{n} of {len(res)} passed ->", "open the locked months once" if n == len(res) else "KILL, locked months stay shut")


if __name__ == "__main__":
    main()
