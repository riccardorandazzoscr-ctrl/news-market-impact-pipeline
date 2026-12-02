#!/usr/bin/env python3
"""
Bande p25-p75 delle schede: il difetto sta a monte (processo) o nelle stime? (ESPLORATIVO)

Sola lettura. Tutto il ledger è già stato visto: nessun risultato qui è un test
fuori campione. Ciò che sopravvive va pre-registrato su righe dopo il 2026-12-02.

Unità: per ogni riga si standardizza con la banda B dell'asset (p25-p75 dei
rendimenti a h sedute con ancora nelle 250 sedute prima di made_date):
  z = (x − mB) / hB,  mB = centro di B, hB = mezza ampiezza di B.
In queste unità B è circa [−1, 1] e l'interval score normalizzato è IS / (2 hB).

Parte 1 — copertura attesa per puro effetto di N (formula chiusa): con N estrazioni
  iid e quantili interpolati linearmente (pandas), E[copertura p25-p75] = ½(N−1)/(N+1).
Parte 2 — scala Monte Carlo che attribuisce lo scarto dal 50%:
  L0 analoghi e realizzato dalla stessa distribuzione (solo errore di stima, N piccolo)
  L1 + realizzato dalla distribuzione osservata in unità di B (oggi ≠ ultime 250 sedute)
  L2 + centro e ampiezza degli analoghi più dispersi del solo campionamento (selezione
     degli analoghi), tarati sull'eccesso osservato, senza informazione sul realizzato
Parte 3 — gli analoghi informano? Pendenza di (y−mB)/hB su (mA−mB)/hB (centro) e di
  log|y−mB|/hB su log(hA/hB) (ampiezza), IC bootstrap per giorno.
Parte 4 — correzioni candidate, IS normalizzato per giorno, tre periodi.

Uso: news_impact_pipeline/venv/bin/python experiments/bande_larghezza/montecarlo.py
"""
import sqlite3
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "news_impact_pipeline"))
from event_study import compute_returns, load_price_series  # noqa: E402

HZ = [1, 3, 5, 10]
SEED = 20261202
R = 200            # repliche Monte Carlo per riga
NBOOT = 4000
rng = np.random.default_rng(SEED)


# ----------------------------------------------------------------------------- dati
def campione_b(conn, cache, asset, made):
    """{h: array dei rendimenti a h sedute, ancore nelle 250 sedute prima} + σ20/σ250."""
    key = (asset, made)
    if key not in cache:
        prices = load_price_series(conn, asset)
        prima = prices[prices.index < pd.Timestamp(made)].index[-262:]
        res = compute_returns(conn, asset, [t.date() for t in prima], HZ,
                              as_of=date.fromisoformat(made))
        ev = sorted(res["per_event"], key=lambda e: e["anchor_date"])
        out = {}
        for h in HZ:
            rs = np.array([e["returns"][h] for e in ev if e["returns"].get(h) is not None])[-250:]
            out[h] = rs if len(rs) >= 100 else None
        r1 = out[1]
        out["vol"] = (np.std(r1[-20:], ddof=1) / np.std(r1, ddof=1)) if r1 is not None else np.nan
        cache[key] = out
    return cache[key]


def carica():
    df = pd.read_csv(ROOT / "daily_analysis" / "forecast_ledger.csv")
    ok = (df.ingestion_status != "quarantine") & ~df.scenario.astype(str).str.contains("@") \
        & df.realized_return.notna() & df.hist_p25.notna() & df.hist_p75.notna() \
        & (df.hist_p75 > df.hist_p25) & df.n_analogues.notna()
    df = df[ok].copy()
    live = (df.uso == "descrittiva") & (df.registration == "live")
    df["periodo"] = np.select(
        [df.uso.isna() & df.registration.isna(),
         live & (df.made_date < "2026-11-09"), live & (df.made_date >= "2026-11-09")],
        ["legacy (mag-set)", "live W40-W45", "live test W46+"], "")
    df = df[df.periodo != ""].copy()
    conn = sqlite3.connect(f"file:{ROOT / 'market_data' / 'market_data.db'}?mode=ro", uri=True)
    cache, mB, hB, vol, Z = {}, [], [], [], []
    for r in df.itertuples():
        try:
            c = campione_b(conn, cache, r.asset, r.made_date)
        except Exception:
            c = None
        s = c[int(r.horizon)] if c else None
        if s is None:
            mB.append(np.nan); hB.append(np.nan); vol.append(np.nan); Z.append(None)
            continue
        q25, q75 = np.quantile(s, [.25, .75])
        m, h = (q25 + q75) / 2, (q75 - q25) / 2
        mB.append(m); hB.append(h); vol.append(c["vol"])
        Z.append((s - m) / h if h > 0 else None)
    df["mB"], df["hB"], df["vol"], df["Zb"] = mB, hB, vol, Z
    df = df[df.hB > 0].copy()
    df["N"] = df.n_analogues.astype(int)
    df["mA"] = (df.hist_p25 + df.hist_p75) / 2
    df["hA"] = (df.hist_p75 - df.hist_p25) / 2
    df["y"] = df.realized_return
    # unità di B
    df["dm"] = (df.mA - df.mB) / df.hB          # centro degli analoghi
    df["lw"] = np.log(df.hA / df.hB)            # ampiezza degli analoghi
    df["yz"] = (df.y - df.mB) / df.hB           # realizzato
    return df


# ----------------------------------------------------------------------------- utilità
def is_norm(c, h, yz):
    """IS della banda centrale al 50% in unità di B, diviso per 2 (=ampiezza di B)."""
    l, u = c - h, c + h
    return ((u - l) + 4 * np.clip(l - yz, 0, None) + 4 * np.clip(yz - u, 0, None)) / 2


def per_giorno(d, col):
    return d.groupby("made_date")[col].mean()


def boot_giorni(d, f):
    """IC 95% di f(d) ricampionando i giorni."""
    giorni = d.made_date.unique()
    g = {k: v for k, v in d.groupby("made_date")}
    vals = []
    for _ in range(NBOOT // 4):
        pick = rng.choice(giorni, len(giorni), replace=True)
        vals.append(f(pd.concat([g[k] for k in pick])))
    return np.percentile(vals, [2.5, 97.5])


def boot_diff(s: pd.Series):
    v = s.to_numpy()
    b = rng.choice(v, size=(NBOOT, len(v)), replace=True).mean(1)
    return v.mean(), *np.percentile(b, [2.5, 97.5])


def slope(x, y):
    x, y = np.asarray(x), np.asarray(y)
    x = x - x.mean()
    return float((x * (y - y.mean())).sum() / (x * x).sum())


def k_n(N):
    """Fattore che porta a ½ la copertura attesa con N analoghi (forma normale)."""
    qhi = (0.75 * (N + 1) - 1) / (N - 1)
    inv = np.vectorize(NormalDist().inv_cdf)
    return inv(np.clip(qhi, 0.5001, 0.9999)) / NormalDist().inv_cdf(0.75)


# ----------------------------------------------------------------------------- Monte Carlo
def simula(d, livello, tau_c=0.0, mu_w=0.0, tau_w=0.0, ypool=None):
    """Media su R repliche di: copertura A, copertura B, IS_A − IS_B, dm, lw (unità di B)."""
    cov_a, cov_b, dis, dms, lws = [], [], [], [], []
    for N, g in d.groupby("N"):
        Zb = np.stack([z[:250] if len(z) >= 250 else np.resize(z, 250) for z in g.Zb])
        n = len(g)
        idx = rng.integers(0, 250, size=(n, R, N))
        an = np.take_along_axis(Zb[:, None, :], idx.reshape(n, R * N)[:, None, :], 2)
        an = an.reshape(n, R, N)
        q25, q75 = np.quantile(an, [.25, .75], axis=2)
        # pavimento: con N piccolo e serie con valori ripetuti q25 può coincidere con q75
        c, h = (q25 + q75) / 2, np.maximum((q75 - q25) / 2, 0.02)
        if livello >= 2:
            c = c + rng.normal(0, tau_c, size=c.shape)
            h = h * np.exp(rng.normal(mu_w, tau_w, size=h.shape))
        if livello == 0:
            yz = np.take_along_axis(Zb, rng.integers(0, 250, size=(n, R)), 1)
        else:
            yz = np.stack([rng.choice(ypool[hh], R) for hh in g.horizon.astype(int)])
        bq25, bq75 = np.quantile(Zb, [.25, .75], axis=1)
        bc, bh = ((bq25 + bq75) / 2)[:, None], ((bq75 - bq25) / 2)[:, None]
        cov_a.append(((yz >= c - h) & (yz <= c + h)).mean(1))
        cov_b.append(((yz >= bc - bh) & (yz <= bc + bh)).mean(1))
        dis.append((is_norm(c, h, yz) - is_norm(bc, bh, yz)).mean(1))
        dms.append(c.ravel()); lws.append(np.log(h.ravel() / np.repeat(bh, R, 1).ravel()))
    dm, lw = np.concatenate(dms), np.concatenate(lws)
    return dict(covA=np.concatenate(cov_a).mean(), covB=np.concatenate(cov_b).mean(),
                dIS=np.concatenate(dis).mean(), dm_sd=dm.std(), lw_mean=lw.mean(), lw_sd=lw.std())


# ----------------------------------------------------------------------------- main
def main():
    d = carica()
    d["inA"] = ((d.y >= d.hist_p25) & (d.y <= d.hist_p75)).astype(float)
    d["inB"] = ((d.yz >= -1) & (d.yz <= 1)).astype(float)
    d["isA"] = is_norm(d.dm, np.exp(d.lw), d.yz)
    d["isB"] = is_norm(0, 1, d.yz)
    d["covN"] = 0.5 * (d.N - 1) / (d.N + 1)
    periodi = ["legacy (mag-set)", "live W40-W45", "live test W46+"]

    print("PARTE 1 — copertura osservata contro quella attesa per il solo N (½(N−1)/(N+1))")
    for p in periodi:
        s = d[d.periodo == p]
        lo, hi = boot_giorni(s, lambda x: x.inA.mean())
        print(f"\n  {p}: {len(s)} righe, {s.made_date.nunique()} giorni, N mediano {s.N.median():.0f}")
        print(f"    A osservata {s.inA.mean():.1%} [{lo:.1%}, {hi:.1%}]  attesa da N {s.covN.mean():.1%}"
              f"   |  B osservata {s.inB.mean():.1%} (attesa 49,6%)")
        t = s.groupby("horizon").agg(N_med=("N", "median"), A=("inA", "mean"),
                                     atteso=("covN", "mean"), B=("inB", "mean"))
        print("    per orizzonte:\n" + t.round(2).to_string().replace("\n", "\n      "))
        t = s.groupby(pd.cut(s.N, [0, 4, 7, 10, 15, 99])).agg(
            righe=("N", "size"), A=("inA", "mean"), atteso=("covN", "mean"), B=("inB", "mean"))
        print("    per N:\n" + t.round(2).to_string().replace("\n", "\n      "))

    print("\n\nPARTE 2 — scala Monte Carlo (medie su", R, "repliche per riga)")
    print("  osservato: IC 95% bootstrap per giorno. dIS = IS_A − IS_B normalizzato (>0: B meglio)")
    for p in periodi:
        s = d[d.periodo == p]
        ypool = {h: s[s.horizon == h].yz.to_numpy() for h in HZ}
        l0 = simula(s, 0)
        l1 = simula(s, 1, ypool=ypool)
        tau_c = np.sqrt(max(0.0, s.dm.var() - l0["dm_sd"] ** 2))
        mu_w = s.lw.mean() - l0["lw_mean"]
        tau_w = np.sqrt(max(0.0, s.lw.var() - l0["lw_sd"] ** 2))
        l2 = simula(s, 2, tau_c, mu_w, tau_w, ypool)
        obs = dict(covA=s.inA.mean(), covB=s.inB.mean(), dIS=per_giorno(s.assign(x=s.isA - s.isB), "x").mean(),
                   dm_sd=s.dm.std(), lw_mean=s.lw.mean(), lw_sd=s.lw.std())
        ci = {k: boot_giorni(s, f) for k, f in [
            ("covA", lambda x: x.inA.mean()), ("covB", lambda x: x.inB.mean()),
            ("dIS", lambda x: (x.isA - x.isB).groupby(x.made_date).mean().mean()),
            ("dm_sd", lambda x: x.dm.std()), ("lw_mean", lambda x: x.lw.mean()),
            ("lw_sd", lambda x: x.lw.std())]}
        print(f"\n  {p}   (eccesso tarato in L2: sd centro {tau_c:.2f}, ampiezza ×{np.exp(mu_w):.2f}, sd log-ampiezza {tau_w:.2f})")
        print(f"    {'':10} {'L0 solo N':>10} {'L1 +oggi':>10} {'L2 +analoghi':>13} {'osservato':>10} {'IC 95%':>17}")
        for k, lab in [("covA", "copertura A"), ("covB", "copertura B"), ("dIS", "IS A − B"),
                       ("dm_sd", "sd centro A"), ("lw_mean", "log ampiezza"), ("lw_sd", "sd log ampiezza")]:
            print(f"    {lab:15} {l0[k]:6.3f} {l1[k]:10.3f} {l2[k]:12.3f} {obs[k]:10.3f}   [{ci[k][0]:.3f}, {ci[k][1]:.3f}]")

    print("\n\nPARTE 3 — il centro e l'ampiezza degli analoghi informano sul realizzato?")
    print("  pendenza 0 = nessuna informazione oltre B, 1 = informazione piena. IC bootstrap per giorno.")
    d["lres"] = np.log(np.abs(d.yz) + 1e-6)
    for p in periodi:
        s = d[(d.periodo == p) & (d.dm.abs() < 10) & (d.yz.abs() < 20)]
        bc = slope(s.dm, s.yz); ci_c = boot_giorni(s, lambda x: slope(x.dm, x.yz))
        bw = slope(s.lw, s.lres); ci_w = boot_giorni(s, lambda x: slope(x.lw, x.lres))
        print(f"  {p:18} centro {bc:+.2f} [{ci_c[0]:+.2f}, {ci_c[1]:+.2f}]   ampiezza {bw:+.2f} [{ci_w[0]:+.2f}, {ci_w[1]:+.2f}]")

    print("\n\nPARTE 4 — correzioni candidate (IS normalizzato per giorno; differenza da B, IC per giorno)")
    cal = d[d.periodo != "live test W46+"]
    cal = cal[(cal.dm.abs() < 10) & (cal.yz.abs() < 20)]
    b_c, b_w = slope(cal.dm, cal.yz), slope(cal.lw, cal.lres)
    print(f"  pesi di shrinkage stimati su legacy + W40-W45: centro {b_c:+.2f}, ampiezza {b_w:+.2f}")
    kn = k_n(d.N.to_numpy())
    cand = {
        "A attuale": (d.dm, np.exp(d.lw)),
        "A con k(N)": (d.dm, np.exp(d.lw) * kn),
        "centro B, ampiezza A·k(N)": (0 * d.dm, np.exp(d.lw) * kn),
        "shrinkage verso B": (b_c * d.dm, np.exp(b_w * d.lw)),
        "B": (0 * d.dm, 1 + 0 * d.dm),
        "B ×1,25": (0 * d.dm, 1.25 + 0 * d.dm),
        "B scalata σ20/σ250": (0 * d.dm, d.vol.clip(0.3, 4)),
    }
    for nome, (c, h) in cand.items():
        d["is_" + nome] = is_norm(c, h, d.yz)
        d["in_" + nome] = ((d.yz >= c - h) & (d.yz <= c + h)).astype(float)
    for p in periodi:
        s = d[d.periodo == p]
        print(f"\n  {p}")
        print(f"    {'banda':27} {'copertura':>9} {'IS':>7} {'IS − B':>8} {'IC 95%':>17}")
        for nome in cand:
            m, lo, hi = boot_diff(per_giorno(s, "is_" + nome) - per_giorno(s, "is_B"))
            print(f"    {nome:27} {s['in_' + nome].mean():9.1%} {per_giorno(s, 'is_' + nome).mean():7.3f} "
                  f"{m:+8.3f}   [{lo:+.3f}, {hi:+.3f}]")


if __name__ == "__main__":
    main()
