#!/usr/bin/env python3
"""
Correzione a monte: analoghi normalizzati per la volatilità della loro epoca (ESPLORATIVO).

Ricostruisce dalle schede live (ottobre-novembre 2026) il pool di analoghi di ogni riga
del ledger: legge i comandi `event_study.py --ticker ... --events ...` nel blocco
"Comando eseguito", ricalcola p25/p75 e tiene la riga solo se coincide con quella
congelata nel ledger (la ricostruzione si autoverifica).

Poi confronta, in unità della banda B dell'asset (vedi montecarlo.py):
  A       banda delle schede (ricostruita)
  A-vol   rendimento di ogni analogo × σ60(oggi) / σ60(epoca dell'analogo)
  B       p25-p75 delle 250 sedute prima di made_date
σ60 = deviazione standard dei rendimenti a 1 seduta con data di arrivo prima dell'ancora
(per l'analogo: prima della sua seduta-ancora; per oggi: prima di made_date).

Sola lettura. Uso: news_impact_pipeline/venv/bin/python experiments/bande_larghezza/analoghi_vol.py
"""
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "news_impact_pipeline"))
sys.path.insert(0, str(Path(__file__).parent))
from event_study import compute_returns  # noqa: E402
from montecarlo import campione_b, is_norm, per_giorno, boot_diff, slope, rng  # noqa: E402

HZ = [1, 3, 5, 10]
CMD_RE = re.compile(r"event_study\.py(.*?)(?=\n\S|\n\n|```|$)", re.S)


def comandi(testo: str):
    out = []
    for blocco in CMD_RE.findall(testo):
        b = blocco.replace("\\\n", " ")
        t = re.search(r"--ticker\s+['\"]?([^'\"\s]+)", b)
        e = re.search(r"--events\s+([0-9,\-]+)", b)
        if t and e:
            out.append((set(t.group(1).split(",")), sorted(set(e.group(1).split(",")))))
    return out


def rendimenti_1(conn, cache, asset):
    """Serie dei rendimenti a 1 seduta (unità di compute_returns), indicizzata per data di arrivo."""
    if asset not in cache:
        from event_study import load_price_series
        p = load_price_series(conn, asset)
        res = compute_returns(conn, asset, [t.date() for t in p.index], [1])
        s = pd.Series({pd.Timestamp(e["targets"][1]["target_date"]): e["returns"][1]
                       for e in res["per_event"] if e["returns"].get(1) is not None}).sort_index()
        cache[asset] = s
    return cache[asset]


def sigma60(r1: pd.Series, prima_di) -> float:
    s = r1[r1.index < pd.Timestamp(prima_di)].iloc[-60:]
    return float(s.std(ddof=1)) if len(s) >= 40 else np.nan


def main():
    df = pd.read_csv(ROOT / "daily_analysis" / "forecast_ledger.csv")
    ok = (df.uso == "descrittiva") & (df.registration == "live") & (df.ingestion_status != "quarantine") \
        & ~df.scenario.astype(str).str.contains("@") & df.realized_return.notna() \
        & (df.hist_p75 > df.hist_p25)
    df = df[ok].copy()
    conn = sqlite3.connect(f"file:{ROOT / 'market_data' / 'market_data.db'}?mode=ro", uri=True)
    cache_b, cache_r1, cache_ev = {}, {}, {}
    righe = []
    for r in df.itertuples():
        testo = (ROOT / "daily_analysis" / r.card_path).read_text(encoding="utf-8")
        h = int(r.horizon)
        trovata = None
        for tick, eventi in comandi(testo):
            if r.asset not in tick:
                continue
            key = (r.asset, tuple(eventi), r.made_date)
            if key not in cache_ev:
                res = compute_returns(conn, r.asset, [date.fromisoformat(e) for e in eventi], HZ,
                                      as_of=date.fromisoformat(r.made_date))
                cache_ev[key] = res["per_event"]
            pe = [e for e in cache_ev[key] if e["returns"].get(h) is not None]
            if len(pe) < 2:
                continue
            x = np.array([e["returns"][h] for e in pe])
            q25, q75 = np.quantile(x, [.25, .75])
            if abs(q25 - r.hist_p25) < 0.015 + 0.01 * abs(r.hist_p25) and \
               abs(q75 - r.hist_p75) < 0.015 + 0.01 * abs(r.hist_p75):
                trovata = pe
                break
        if trovata is None:
            continue
        r1 = rendimenti_1(conn, cache_r1, r.asset)
        s_oggi = sigma60(r1, r.made_date)
        s_ep = np.array([sigma60(r1, e["anchor_date"]) for e in trovata])
        x = np.array([e["returns"][h] for e in trovata])
        good = np.isfinite(s_ep) & (s_ep > 0)
        if not np.isfinite(s_oggi) or good.sum() < 2:
            continue
        xv = x[good] * s_oggi / s_ep[good]
        b = campione_b(conn, cache_b, r.asset, r.made_date)[h]
        if b is None:
            continue
        bq25, bq75 = np.quantile(b, [.25, .75])
        mB, hB = (bq25 + bq75) / 2, (bq75 - bq25) / 2
        if hB <= 0:
            continue
        v25, v75 = np.quantile(xv, [.25, .75])
        righe.append(dict(made_date=r.made_date, asset=r.asset, horizon=h, N=len(x),
                          periodo="test W46+" if r.made_date >= "2026-11-09" else "W40-W45",
                          yz=(r.realized_return - mB) / hB,
                          dmA=((r.hist_p25 + r.hist_p75) / 2 - mB) / hB, hA=(r.hist_p75 - r.hist_p25) / 2 / hB,
                          dmV=((v25 + v75) / 2 - mB) / hB, hV=(v75 - v25) / 2 / hB,
                          rapp_vol=float(np.median(s_oggi / s_ep[good])),
                          # raggruppamento: mesi distinti / N, e quota di coppie a meno di 30 giorni
                          mesi=len({str(e["anchor_date"])[:7] for e in trovata}) / len(trovata),
                          vicine=float(np.mean([abs((a["anchor_date"] - b["anchor_date"]).days) <= 30
                                                for i, a in enumerate(trovata) for b in trovata[i + 1:]])),
                          recenti=float(np.mean([(date.fromisoformat(r.made_date) - e["anchor_date"]).days <= 365
                                                 for e in trovata]))))
    d = pd.DataFrame(righe)
    print(f"Righe live: {len(df)}; ricostruite con p25/p75 coincidenti: {len(d)} "
          f"({len(d) / len(df):.0%}), {d.made_date.nunique()} giorni")
    print(f"σ60 oggi / σ60 dell'analogo, mediana per riga: {d.rapp_vol.median():.2f} "
          f"(p25 {d.rapp_vol.quantile(.25):.2f}, p75 {d.rapp_vol.quantile(.75):.2f})")
    cand = {"A": (d.dmA, d.hA), "A-vol": (d.dmV, d.hV), "centro B, ampiezza A-vol": (0 * d.dmV, d.hV),
            "B": (0 * d.dmV, 1 + 0 * d.hV)}
    for k, (c, h) in cand.items():
        d["is_" + k] = is_norm(c, h, d.yz)
        d["in_" + k] = ((d.yz >= c - h) & (d.yz <= c + h)).astype(float)
    for p in ["W40-W45", "test W46+", None]:
        s = d if p is None else d[d.periodo == p]
        print(f"\n  {p or 'tutto ottobre-novembre'}: {len(s)} righe, {s.made_date.nunique()} giorni")
        print(f"    sd centro: A {s.dmA.std():.2f}, A-vol {s.dmV.std():.2f}   |   "
              f"pendenza centro A {slope(s.dmA, s.yz):+.2f}, A-vol {slope(s.dmV, s.yz):+.2f}")
        for k in cand:
            m, lo, hi = boot_diff(per_giorno(s, "is_" + k) - per_giorno(s, "is_B"))
            print(f"    {k:26} copertura {s['in_' + k].mean():6.1%}  IS {per_giorno(s, 'is_' + k).mean():6.3f}"
                  f"  IS − B {m:+.3f} [{lo:+.3f}, {hi:+.3f}]")
    raggruppamento(d)
    return d


def raggruppamento(d):
    print("\n  Raggruppamento nel tempo degli analoghi (tutto ottobre-novembre)")
    print(f"    mediana per riga: mesi distinti/N {d.mesi.median():.2f}, coppie a ≤30 giorni "
          f"{d.vicine.median():.0%}, analoghi dell'ultimo anno {d.recenti.median():.0%}")
    d["gruppo"] = pd.qcut(d.vicine.rank(method="first"), 3, labels=["sparsi", "medi", "raggruppati"])
    t = d.groupby("gruppo", observed=True).apply(lambda s: pd.Series(dict(
        righe=len(s), giorni=s.made_date.nunique(), coppie_vicine=s.vicine.median(),
        sd_centro=s.dmA.std(), pendenza=slope(s.dmA, s.yz), copertura=s["in_A"].mean(),
        IS_meno_B=(per_giorno(s, "is_A") - per_giorno(s, "is_B")).mean())))
    print(t.round(2).to_string().replace("\n", "\n    "))
    print("    asset più frequenti fra gli 'sparsi':", d[d.gruppo == "sparsi"].asset.value_counts().head(5).to_dict())
    d["epoca"] = pd.cut(d.recenti, [-0.01, 0.2, 0.7, 1.0], labels=["≤20% ultimo anno", "20-70%", ">70% ultimo anno"])
    t = d.groupby("epoca", observed=True).apply(lambda s: pd.Series(dict(
        righe=len(s), giorni=s.made_date.nunique(), sd_centro=s.dmA.std(), sd_centro_vol=s.dmV.std(),
        copertura=s["in_A"].mean(), IS_meno_B=(per_giorno(s, "is_A") - per_giorno(s, "is_B")).mean(),
        IS_vol_meno_B=(per_giorno(s, "is_A-vol") - per_giorno(s, "is_B")).mean())))
    print("\n  Per epoca degli analoghi")
    print(t.round(2).to_string().replace("\n", "\n    "))


if __name__ == "__main__":
    main()
