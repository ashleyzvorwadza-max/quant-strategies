"""Numbers behind the verdict sentences in the log, section 002. Written AFTER run 1. Decides nothing. Development months only."""
import strategy as S

ex = S.load(S.DEV_END)


def base(names=S.ALL, passive=False, cost=S.COST_BPS):
    W, _ = S.targets(ex, S.LOOKBACK, S.TARGET, list(names), passive)
    return S.simulate(ex, W, S.DELAY, cost)["ret"].loc[S.START:S.DEV_END]


r = base()
S.line("all years", S.stats(r))
S.line("without 2008", S.stats(r[r.index.year != 2008]))
S.line("without 2008, 2020, 2022", S.stats(r[~r.index.year.isin([2008, 2020, 2022])]))
S.line("2007 to 2015", S.stats(r[:"2015"]))
S.line("2016 to 2024", S.stats(r["2016":]))
print("\nby year:", "  ".join(f"{y} {((1+g).prod()-1)*100:.1f}%" for y, g in r.groupby(r.index.year)))
print("\neach asset class on its own, same rule:")
for c, v in S.CLASSES.items():
    S.line("  " + c, S.stats(base(v)))
print(f"\nyears needed for t = 2 at this Sharpe (simple estimate): {(2 / S.stats(r)['sharpe']) ** 2:.0f}")
