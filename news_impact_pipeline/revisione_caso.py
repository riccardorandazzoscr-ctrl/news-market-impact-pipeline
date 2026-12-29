#!/usr/bin/env python3
"""
revisione_caso.py — gli analoghi scelti dalla pipeline valgono più di date pescate a caso?

Revisione Monte Carlo per lo scorecard settimanale, in sola lettura. Due misure:
  - quanti gruppi di analoghi sono insoliti (p < 5%): per puro caso sarebbero 5 su 100;
  - la fascia p25–p75 degli analoghi descrive la reazione del giorno meglio di una fascia
    costruita su altrettante date a caso dello stesso periodo? Si usa l'interval score, un
    errore che punisce sia la fascia troppo larga sia la mossa che cade fuori.
Date, seduta e cutoff si leggono dal comando `event_study.py --reaction` scritto nella scheda.

    venv/bin/python revisione_caso.py        # stampa la sezione dello scorecard
"""
import re
import sqlite3
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from bootstrap_market_data import DB_PATH
from cambi_contratto import non_calcolabili
from diagnosi_serie import sedute_mancanti
from event_study import load_price_series, pool_a_caso, prob_caso, z_valide

ESTRAZIONI = 1000
RICAMPIONI = 4000
SEME = 20261224
_COMANDO_RE = re.compile(r"event_study\.py(.*?)(?=\n#|\n\S*python|```)", re.S)


def _opzione(comando: str, nome: str) -> str:
    m = re.search(rf"--{nome}\s+(?:'([^']*)'|\"([^\"]*)\"|(\S+))", comando)
    return next(filter(None, m.groups()), "") if m else ""


def pool_della_scheda(testo: str) -> list[dict]:
    """Il primo gruppo di analoghi di ogni asset: gli altri sono scenari."""
    out, visti = [], set()
    for m in _COMANDO_RE.finditer(testo):
        c = m.group(1)
        if not re.search(r"--reaction(\s|$)", c):
            continue
        try:
            eventi = [date.fromisoformat(d.strip()) for d in _opzione(c, "events").split(",") if d.strip()]
            as_of = date.fromisoformat(_opzione(c, "as-of"))
            s = _opzione(c, "reaction-session")
            seduta = date.fromisoformat(s) if s else None
        except ValueError:          # comando scritto a metà o segnaposto
            continue
        rif = _opzione(c, "direction-reference")
        for asset in filter(None, (t.strip() for t in _opzione(c, "ticker").split(","))):
            if asset not in visti:
                visti.add(asset)
                out.append({"asset": asset, "eventi": eventi, "as_of": as_of, "seduta": seduta,
                            "riferimento": asset == rif})
    return out


def interval_score(q25, q75, y):
    """Errore della fascia centrale al 50%: larghezza + 4 volte quanto la mossa sta fuori."""
    return (q75 - q25) + 4 * np.maximum(q25 - y, 0) + 4 * np.maximum(y - q75, 0)


def misura(schede: list[Path]) -> dict:
    """{"righe": un gruppo di analoghi per riga, "senza_comando": schede non misurabili}."""
    righe, senza, visti, serie = [], 0, set(), {}
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        for f in schede:
            pools = pool_della_scheda(f.read_text(encoding="utf-8"))
            senza += not pools
            for q in pools:
                t = q["asset"]
                if t not in serie:
                    s = load_price_series(conn, t).dropna()
                    buchi = set() if s.empty else {date.fromisoformat(d) for d in sedute_mancanti(
                        conn, t, *(f"{s.index[i]:%Y-%m-%d}" for i in (0, -1)))} | non_calcolabili(t)
                    serie[t] = (s.index, z_valide(s, buchi))
                idx, z = serie[t]
                fine = int(idx.searchsorted(pd.Timestamp(q["as_of"])))   # niente prezzi dopo la scheda
                idx, z = idx[:fine], z[:fine]
                ancore = sorted({int(idx.searchsorted(pd.Timestamp(d))) for d in q["eventi"]})
                ancore = [a for a in ancore if a < fine and np.isfinite(z[a])]
                a = int(idx.searchsorted(pd.Timestamp(q["seduta"]))) if q["seduta"] else fine
                oggi = {a} if a < fine and idx[a].date() == q["seduta"] else set()
                p = prob_caso(z, ancore, oggi)
                chiave = (q["seduta"], t, tuple(ancore))
                if p is None or chiave in visti:
                    continue
                visti.add(chiave)
                errore = errore_caso = None
                if oggi and np.isfinite(z[a]):
                    errore = float(interval_score(*np.quantile(z[ancore], [.25, .75]), z[a]))
                    caso = pool_a_caso(z, ancore, ESTRAZIONI, oggi)
                    errore_caso = float(interval_score(*np.quantile(caso, [.25, .75], axis=1), z[a]).mean())
                righe.append({"giorno": str(q["seduta"] or q["as_of"]), "asset": t, "n": len(ancore),
                              "ancore": tuple(ancore), "riferimento": q["riferimento"], "p": p,
                              "errore": errore, "errore_caso": errore_caso})
    finally:
        conn.close()
    return {"righe": righe, "senza_comando": senza}


def vantaggio(righe: list[dict]) -> tuple[float, float, float]:
    """Di quanto l'errore degli analoghi è più basso di quello del caso (quota), con l'intervallo
    al 95%. Si ricampionano i giorni: gli asset dello stesso giorno si muovono insieme."""
    g = pd.DataFrame(righe).groupby("giorno")[["errore", "errore_caso"]].mean().to_numpy()
    b = g[np.random.default_rng(SEME).integers(0, len(g), (RICAMPIONI, len(g)))].mean(axis=1)
    lo, hi = np.quantile(1 - b[:, 0] / b[:, 1], [.025, .975])
    m = g.mean(axis=0)
    return float(1 - m[0] / m[1]), float(lo), float(hi)


def verdetto(lo: float, hi: float) -> str:
    return ("meglio del caso" if lo > 0 else "peggio del caso" if hi < 0 else
            "vantaggio non dimostrato")


def sezione(schede: list[Path]) -> list[str]:
    dati = misura(schede)
    out = ["## Analoghi contro date a caso\n",
           "Al posto degli episodi scelti dalla pipeline si pescano mille volte altrettante date a caso, "
           "stesso asset e stesso periodo. **Insoliti** è la quota di gruppi più forti di quasi tutte le "
           "pescate: per puro caso sarebbe 5%. **Vantaggio** dice di quanto la fascia degli analoghi "
           "sbaglia meno, sulla mossa del giorno, di una fascia fatta con date a caso. Se l'intervallo "
           "fra parentesi comprende lo zero, il vantaggio non è dimostrato.\n"]
    if not dati["righe"]:
        return out + ["Nessun gruppo di analoghi misurabile nelle schede.\n"]
    out += ["| Asset | Gruppi | Insoliti | Non distinguibili | Reazioni | Giorni | Vantaggio | Esito |",
            "|---|---:|---:|---:|---:|---:|---:|---|"]
    for nome, filtro in (("Tutti", lambda r: True), ("Di riferimento", lambda r: r["riferimento"]),
                         ("Altri", lambda r: not r["riferimento"])):
        g = [r for r in dati["righe"] if filtro(r)]
        if not g:
            continue
        # lo stesso gruppo usato in giorni diversi è un gruppo solo
        p = np.array(list({(r["asset"], r["ancore"]): r["p"] for r in g}.values()))
        mossi = [r for r in g if r["errore"] is not None]
        giorni = len({r["giorno"] for r in mossi})
        v = lo = hi = None
        if giorni >= 2:
            v, lo, hi = vantaggio(mossi)
        out.append(f"| {nome} | {len(p)} | {(p < .05).mean():.0%} | {(p > .2).mean():.0%} | {len(mossi)} | {giorni} | "
                   + ("n/a | pochi giorni |" if v is None else
                      f"{v:+.0%} [{lo:+.0%}; {hi:+.0%}] | {verdetto(lo, hi)} |"))
    out.append(f"\nSchede fuori dal conto: {dati['senza_comando']}, senza il comando con `--reaction` (in uso dal "
               "12 novembre 2026). "
               "La quota di insoliti è ottimista: molti episodi sono negli studi proprio perché quel "
               "giorno il mercato si mosse. Anche il vantaggio può esserlo: notizia, verso ed episodi si "
               "scelgono la mattina dopo, quando la mossa è già nota. Un «meglio del caso» è quindi un "
               "indizio, non una prova. È una revisione, non una regola: non serve a scegliere le date "
               "di una scheda.\n")
    return out


if __name__ == "__main__":
    from forecast_tracking import discover_cards
    print("\n".join(sezione(discover_cards())))
