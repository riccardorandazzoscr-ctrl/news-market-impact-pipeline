#!/usr/bin/env python3
"""
Test fuori campione dell'allargamento delle bande p25-p75 (protocol-1.0.0.json).

Sola lettura: legge il ledger e il DB prezzi, non scrive nulla.
Uso: news_impact_pipeline/venv/bin/python experiments/bande_larghezza/bande.py
"""
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "news_impact_pipeline"))
from event_study import compute_returns, load_price_series  # noqa: E402

PROT = json.loads((Path(__file__).parent / "protocol-1.0.0.json").read_text())
CAL_START, CAL_END, TEST_START = "2026-09-28", "2026-11-08", "2026-11-09"
GRID = np.arange(1.0, 2.5001, 0.25)
HZ = [1, 3, 5, 10]
SEED, NBOOT = 20261202, 10000


def righe(df: pd.DataFrame) -> pd.DataFrame:
    ok = (df.ingestion_status != "quarantine") & ~df.scenario.astype(str).str.contains("@") \
        & df.realized_return.notna() & df.hist_p25.notna() & df.hist_p75.notna() \
        & (df.hist_p75 > df.hist_p25)
    d = df[ok].copy()
    d["m"] = (d.hist_p25 + d.hist_p75) / 2
    d["h"] = (d.hist_p75 - d.hist_p25) / 2
    d["y"] = d.realized_return
    return d


def interval_score(l, u, y):
    return (u - l) + 4 * np.clip(l - y, 0, None) + 4 * np.clip(y - u, 0, None)


def banda_b(conn, cache, asset, made, hz):
    """p25-p75 dei rendimenti a hz sedute con ancora nelle 250 sedute prima di made."""
    key = (asset, made)
    if key not in cache:
        prices = load_price_series(conn, asset)
        prima = prices[prices.index < pd.Timestamp(made)].index[-262:]
        res = compute_returns(conn, asset, [t.date() for t in prima], HZ,
                              as_of=date.fromisoformat(made))
        out = {}
        for h in HZ:
            rs = [e["returns"][h] for e in res["per_event"] if e["returns"].get(h) is not None]
            rs = rs[-250:]
            out[h] = (np.percentile(rs, 25), np.percentile(rs, 75), len(rs)) if len(rs) >= 100 else None
        cache[key] = out
    return cache[key][hz]


def copertura(d, k):
    return float(((d.y >= d.m - k * d.h) & (d.y <= d.m + k * d.h)).mean())


def k_star(d):
    cov = [copertura(d, k) for k in GRID]
    i = int(np.argmin([abs(c - 0.5) + k * 1e-9 for c, k in zip(cov, GRID)]))
    return float(GRID[i]), dict(zip([f"{k:.2f}" for k in GRID], [round(c, 3) for c in cov]))


def per_giorno(d, col):
    return d.groupby("made_date")[col].mean()


def bootstrap(diff_by_day: pd.Series):
    rng = np.random.default_rng(SEED)
    v = diff_by_day.to_numpy()
    b = rng.choice(v, size=(NBOOT, len(v)), replace=True).mean(axis=1)
    return float(v.mean()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def main():
    df = pd.read_csv(ROOT / "daily_analysis" / "forecast_ledger.csv")
    live = righe(df[(df.uso == "descrittiva") & (df.registration == "live")])
    cal = live[(live.made_date >= CAL_START) & (live.made_date <= CAL_END)
               & (live.target_date < TEST_START)]
    test = live[live.made_date >= TEST_START].copy()

    k1, griglia = k_star(cal)
    kh = {h: k_star(cal[cal.horizon == h])[0] for h in HZ}
    print(f"Calibrazione: {len(cal)} righe, {cal.made_date.nunique()} giorni; "
          f"copertura V0 {copertura(cal, 1):.1%}")
    print(f"  copertura per k: {griglia}")
    print(f"  k* globale = {k1:.2f}; k* per orizzonte = {kh}")
    print(f"Test: {len(test)} righe, {test.made_date.nunique()} giorni "
          f"({test.made_date.min()} → {test.made_date.max()})")

    conn = sqlite3.connect(f"file:{ROOT / 'market_data' / 'market_data.db'}?mode=ro", uri=True)
    cache = {}
    bl, bu, bh = [], [], []
    for r in test.itertuples():
        b = banda_b(conn, cache, r.asset, r.made_date, int(r.horizon))
        bl.append(b[0] if b else np.nan); bu.append(b[1] if b else np.nan)
        bh.append((b[1] - b[0]) / 2 if b else np.nan)
    test["bl"], test["bu"], test["bh"] = bl, bu, bh
    senza_b = int(test.bl.isna().sum())
    t = test[test.bl.notna()].copy()
    print(f"  righe senza banda B (meno di 100 rendimenti): {senza_b} → fuori dal confronto")

    t["kh"] = t.horizon.map(kh)
    h3 = np.where(t.n_analogues < 5, np.maximum(t.h, t.bh), t.h)
    bande = {
        "V0": (t.m - t.h, t.m + t.h),
        "V1": (t.m - k1 * t.h, t.m + k1 * t.h),
        "V2": (t.m - t.kh * t.h, t.m + t.kh * t.h),
        "V3": (t.m - h3, t.m + h3),
        "B": (t.bl, t.bu),
    }
    print("\nTest — per giorno (media delle medie giornaliere):")
    print(f"  {'banda':5} {'IS':>7} {'copertura':>10} {'ampiezza':>9}")
    for nome, (l, u) in bande.items():
        t[f"IS_{nome}"] = interval_score(l, u, t.y)
        t[f"in_{nome}"] = ((t.y >= l) & (t.y <= u)).astype(float)
        t[f"w_{nome}"] = u - l
        print(f"  {nome:5} {per_giorno(t, f'IS_{nome}').mean():7.2f} "
              f"{per_giorno(t, f'in_{nome}').mean():10.1%} {per_giorno(t, f'w_{nome}').mean():9.2f}")

    print("\nDifferenze di IS (negativo = meglio il primo), IC 95% bootstrap per giorno:")
    for a, b in [("V1", "V0"), ("V1", "B"), ("V0", "B"), ("V2", "V0"), ("V3", "V0")]:
        mu, lo, hi = bootstrap(per_giorno(t, f"IS_{a}") - per_giorno(t, f"IS_{b}"))
        print(f"  {a} − {b}: {mu:+.2f}  [{lo:+.2f}, {hi:+.2f}]")

    t["w"] = pd.to_datetime(t.made_date).dt.strftime("%G-W%V")
    print("\nCopertura per settimana nel test:")
    print(t.groupby("w").agg(N=("y", "size"), giorni=("made_date", "nunique"),
                             V0=("in_V0", "mean"), V1=("in_V1", "mean"), B=("in_B", "mean"))
          .round(2).to_string())

    print("\nPer orizzonte nel test (IS per giorno):")
    for h in HZ:
        s = t[t.horizon == h]
        print(f"  T+{h:<2} N={len(s):3}  " + "  ".join(
            f"{n} {per_giorno(s, f'IS_{n}').mean():.2f}" for n in bande))

    leg = righe(df[df.uso.isna() & df.registration.isna()])
    is0 = interval_score(leg.m - leg.h, leg.m + leg.h, leg.y)
    is1 = interval_score(leg.m - k1 * leg.h, leg.m + k1 * leg.h, leg.y)
    leg = leg.assign(is0=is0, is1=is1)
    mu, lo, hi = bootstrap(per_giorno(leg, "is1") - per_giorno(leg, "is0"))
    print(f"\nControllo di regime — 'non dichiarata/legacy': {len(leg)} righe, "
          f"{leg.made_date.nunique()} giorni ({leg.made_date.min()} → {leg.made_date.max()})")
    print(f"  copertura V0 {copertura(leg, 1):.1%}, V1 (k={k1:.2f}) {copertura(leg, k1):.1%}; "
          f"IS V1 − V0 per giorno {mu:+.2f} [{lo:+.2f}, {hi:+.2f}]")


if __name__ == "__main__":
    main()
