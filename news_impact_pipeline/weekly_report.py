#!/usr/bin/env python3
"""weekly_report.py — il report della settimana passata (lunedì-domenica).

I numeri, i grafici e i controlli stanno qui; il testo lo scrive il modello
(`weekly_report_prompt.md`), lanciato da `run_weekly_report.sh` il lunedì mattina.

  target-week        lunedì della settimana da raccontare (vuoto = fuori finestra)
  prepara LUNEDÌ     numeri.json, numeri.md e fonti/ in daily_analysis/_weekly/AAAA-Www/
  valida CARTELLA    0 = a posto, 1 = da correggere, 2 = il report non può uscire
  rendi CARTELLA     grafici e report.html

Design: docs/superpowers/specs/2026-12-28-report-settimanale-design.md
"""
import argparse
import base64
import html
import json
import re
import sqlite3
import statistics
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import markdown

import cambi_contratto as cc
import forecast_tracking as ft
import parse_briefing as pb
import stile

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "market_data" / "market_data.db"
SCHEDE = ROOT / "daily_analysis"
USCITA = SCHEDE / "_weekly"
ANTEPRIME = ROOT / "weekly_preview"
ROME = ZoneInfo("Europe/Rome")
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
        "settembre", "ottobre", "novembre", "dicembre"]

# (ticker, nome in italiano, gruppo). Il gruppo evita quattro borse nel quadro del mese.
ASSET = [
    ("^GSPC", "S&P 500", "borse"), ("^NDX", "Nasdaq 100", "borse"), ("^STOXX50E", "Area euro (Stoxx 50)", "borse"),
    ("FTSEMIB.MI", "Milano (FTSE MIB)", "borse"), ("^GDAXI", "Germania (DAX)", "borse"), ("^N225", "Giappone (Nikkei)", "borse"),
    ("EWT", "Taiwan", "borse"), ("EWY", "Corea", "borse"), ("KWEB", "Internet cinese", "borse"),
    ("SOXX", "Chip (SOXX)", "settori"), ("ITA", "Difesa USA", "settori"), ("XLE", "Energia USA", "settori"), ("REMX", "Terre rare", "settori"),
    ("BZ=F", "Petrolio Brent", "energia"), ("TTF=F", "Gas europeo", "energia"),
    ("GC=F", "Oro", "metalli"), ("HG=F", "Rame", "metalli"), ("ZW=F", "Grano", "metalli"),
    ("EURUSD=X", "Euro su dollaro", "cambi"), ("JPY=X", "Dollaro su yen", "cambi"), ("BTC-USD", "Bitcoin", "cripto"),
    ("^TNX", "Tasso USA a 10 anni", "tassi"), ("^FVX", "Tasso USA a 5 anni", "tassi"), ("^VIX", "VIX (agitazione attesa in Borsa)", "vix"),
]
TASSI = {"^TNX", "^FVX", "^TYX"}
SPREAD = [("OAT_BUND_SPREAD", "Francia", "#f47230"), ("BTP_BUND_SPREAD", "Italia", "#257de0"), ("BONO_BUND_SPREAD", "Spagna", "#00b894")]
SEZIONI = ["In breve", "I mercati", "Il mercato ha reagito come le altre volte?",
           "Cosa guardare nei prossimi giorni", "Quanto fidarsi"]
PAROLE = (1500, 2700)
ETICHETTA_MAX = 36


# --- Settimana ----------------------------------------------------------------

def settimana_da_fare(adesso: datetime) -> date | None:
    """Lunedì dalle 10:30 (dopo l'analisi del giorno); martedì e mercoledì se il Mac era spento."""
    adesso = adesso.astimezone(ROME)
    g = adesso.date()
    if g.weekday() > 2 or (g.weekday() == 0 and adesso.time() < time(10, 30)):
        return None
    return g - timedelta(days=g.weekday() + 7)


def nome(lunedi: date) -> str:
    a, s, _ = lunedi.isocalendar()
    return f"{a}-W{s:02d}"


def giorno(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {MESI[d.month - 1]}"


def titolo(lunedi: date) -> str:
    dom = lunedi + timedelta(days=6)
    inizio = str(lunedi.day)
    if lunedi.month != dom.month:
        inizio += f" {MESI[lunedi.month - 1]}" + (f" {lunedi.year}" if lunedi.year != dom.year else "")
    return f"Dal {inizio} al {dom.day} {MESI[dom.month - 1]} {dom.year}"


# --- Numeri -------------------------------------------------------------------

def serie(c, ticker: str, dal: date, al: date, grezza: bool = False) -> list[tuple[str, float]]:
    """Con `grezza` i prezzi visti sul mercato, senza la correzione dei cambi di contratto."""
    righe = c.execute("SELECT date, COALESCE(adj_close, close) FROM prices WHERE ticker=? AND date BETWEEN ? AND ? "
                      "AND COALESCE(adj_close, close) IS NOT NULL ORDER BY date",
                      (ticker, dal.isoformat(), al.isoformat())).fetchall()
    return righe if grezza else [(d, v * f) for (d, v), f in zip(righe, cc.fattori(ticker, [d for d, _ in righe]))]


def variazione(ticker: str, prima: float, dopo: float) -> float:
    return 100 * (dopo - prima) if ticker in TASSI else 100 * (dopo / prima - 1)


def mosse(c, lunedi: date) -> list[dict]:
    """Dall'ultima chiusura prima di lunedì all'ultima della settimana. `z` dice quanto è insolita
    rispetto alle finestre di cinque sedute dell'ultimo anno: serve a scegliere i grafici."""
    out, dom = [], lunedi + timedelta(days=6)
    for t, n, g in ASSET:
        s = serie(c, t, lunedi - timedelta(days=370), dom)
        dentro = [(d, v) for d, v in s if d >= lunedi.isoformat()]
        fuori = [(d, v) for d, v in s if d < lunedi.isoformat()]
        if not dentro or not fuori:
            continue
        var = variazione(t, fuori[-1][1], dentro[-1][1])
        val = [v for _, v in fuori]
        storia = [variazione(t, a, b) for a, b in zip(val, val[5:])]
        sd = statistics.pstdev(storia) if len(storia) >= 60 else 0
        visti = dict(serie(c, t, lunedi - timedelta(days=370), dom, grezza=True))
        anno = [(d, v) for d, v in s if d < f"{lunedi.year}-01-01"]    # un anno solo per tutti, anche a Capodanno
        out.append({"ticker": t, "nome": n, "gruppo": g, "unita": "pb" if t in TASSI else "%", "dal": fuori[-1][0],
                    "al": dentro[-1][0], "prima": visti[fuori[-1][0]], "dopo": dentro[-1][1], "var": var,
                    "z": var / sd if sd else 0.0, "percorso": [(d, visti[d]) for d, _ in dentro],
                    "cambio": [d for d in cc.cambi(t) if fuori[-1][0] < d <= dentro[-1][0]],
                    "da_inizio_anno": variazione(t, anno[-1][1], dentro[-1][1]) if anno else None})
    return out


def scelti(m: list[dict], quanti: int = 4) -> list[str]:
    """Riserva se il modello non sceglie il grafico del mese: i movimenti più insoliti, uno per gruppo."""
    out, gruppi = [], set()
    for x in sorted(m, key=lambda x: -abs(x["z"])):
        if x["gruppo"] not in gruppi:
            gruppi.add(x["gruppo"])
            out.append(x["ticker"])
    return out[:quanti]


def quadro(c, lunedi: date, tickers: list[str]) -> dict:
    return {t: serie(c, t, lunedi - timedelta(days=24), lunedi + timedelta(days=6)) for t in tickers}


def giudizio(r0: float, p25: float, p75: float, mediana: float) -> str:
    if p25 <= r0 <= p75:
        return "nella fascia"
    if r0 * mediana < 0:
        return "opposta"
    return "più forte" if r0 > max(p75, 0) or r0 < min(p25, 0) else "più debole"


def _campo(testo: str, campo: str) -> str:
    m = re.search(rf"\|\s*`{campo}`\s*\|\s*`?([^`|\s]*)", testo)
    return m.group(1) if m else ""


def reazioni(c, lunedi: date, radice: Path = SCHEDE) -> list[dict]:
    """Una riga per scheda: la reazione dell'asset di riferimento contro gli analoghi.
    La misura congelata nella scheda vince su quella ricalcolata, perché i prezzi si rivedono.
    Seduta non dichiarata = la prima dal giorno della scheda in poi."""
    lun, dom, righe = lunedi.isoformat(), (lunedi + timedelta(days=6)).isoformat(), []
    for i in range(8):
        g = (lunedi + timedelta(days=i)).isoformat()
        for card in sorted((radice / g).glob("news_*.md")):
            testo = card.read_text(encoding="utf-8")
            rif, dichiarata = _campo(testo, "direction_reference"), _campo(testo, "seduta_reazione")
            teste = list(ft._REAZIONE_RE.finditer(testo))
            k = next((j for j, t in enumerate(teste) if t.group(1) == rif), None)
            if k is None:
                continue
            blocco = testo[teste[k].start():teste[k + 1].start() if k + 1 < len(teste) else len(testo)]
            fascia, oggi = ft._FASCIA_RE.search(blocco), ft._OGGI_RE.search(blocco)
            s = serie(c, rif, lunedi - timedelta(days=15), lunedi + timedelta(days=6))
            date_s = [d for d, _ in s]
            seduta = dichiarata or next((d for d in date_s if d >= g), "")
            if not fascia or seduta not in date_s[1:] or not lun <= seduta <= dom:
                continue
            j = date_s.index(seduta)
            med, p25, p75 = map(float, fascia.groups())
            r0 = variazione(rif, s[j - 1][1], s[j][1])
            in_bp = " bp " in fascia.group(0)
            if rif in TASSI and not in_bp:      # vecchio formato: % del rendimento → punti base
                med, p25, p75 = (x * s[j - 1][1] for x in (med, p25, p75))
            elif oggi and oggi.group(1) == seduta:
                r0 = float(oggi.group(2))
            righe.append({"chiave": f"{g}/{card.stem}", "titolo": testo.splitlines()[0].lstrip("# "), "asset": rif,
                          "nome": next((n for t, n, _ in ASSET if t == rif), rif), "seduta": seduta,
                          "dichiarata": bool(dichiarata), "unita": "pb" if rif in TASSI else "%", "mediana": med,
                          "p25": p25, "p75": p75, "n": int(teste[k].group(2)), "r0": r0, "giudizio": giudizio(r0, p25, p75, med)})
    fatte, out = {(r["asset"], r["seduta"]) for r in righe if r["dichiarata"]}, []
    for r in righe:
        if not r["dichiarata"] and (r["asset"], r["seduta"]) in fatte:
            continue                            # la stessa seduta riletta il giorno dopo
        if any((o["asset"], o["seduta"], o["mediana"], o["n"]) == (r["asset"], r["seduta"], r["mediana"], r["n"]) for o in out):
            continue
        out.append(r)
    return sorted(out, key=lambda r: (r["seduta"], r["chiave"]))


def it(v: float, dec: int = 1, segno: bool = True) -> str:
    v = round(v, dec)
    s = f"{v or 0:{'+' if segno and v else ''},.{dec}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".").replace("-", "−")


def _livello(v: float, ticker: str = "") -> str:
    if ticker in TASSI:
        return it(v, 2, False) + "%"
    return it(v, 0 if v >= 1000 else 1 if v >= 10 else 3, False)


def numeri_md(d: dict) -> str:
    r = ["# Numeri della settimana", "", "Dall'ultima chiusura prima di lunedì all'ultima della settimana. pb = punti base.", "",
         f"| Asset | Da | A | Variazione | Da inizio {d['lunedi'][:4]} | Chiusure della settimana |", "|---|---|---|---|---|---|"]
    for m in d["mosse"]:
        u = " pb" if m["unita"] == "pb" else "%"
        anno = it(m["da_inizio_anno"]) + u if m["da_inizio_anno"] is not None else "—"
        r.append(f"| {m['nome']} | {_livello(m['prima'], m['ticker'])} ({giorno(m['dal'])}) | {_livello(m['dopo'], m['ticker'])} ({giorno(m['al'])}) | {it(m['var'])}{u} | "
                 f"{anno} | " + ", ".join(f"{int(g[-2:])}: {_livello(v)}" for g, v in m["percorso"]) + " |")
    for m in d["mosse"]:
        if m.get("cambio"):
            r += ["", f"⚠ {m['nome']}: il {' e il '.join(map(giorno, m['cambio']))} la quotazione è passata al contratto del mese dopo, che ha "
                  "un prezzo diverso. La variazione qui sopra è già calcolata sullo stesso contratto e quindi non coincide con la "
                  "differenza fra i due livelli: usa la variazione e spiega il perché in mezza riga. Nel quadro dell'ultimo mese "
                  "i livelli precedenti sono riportati al contratto nuovo."]
    r += ["", "Taiwan, Corea, Internet cinese, chip, difesa, energia e terre rare sono fondi quotati a New York.", "",
          "## L'ultimo mese", ""]
    for t, s in d["quadro"].items():
        lo, hi = min(s, key=lambda x: x[1]), max(s, key=lambda x: x[1])
        n = next(m["nome"] for m in d["mosse"] if m["ticker"] == t)
        r.append(f"- `{t}` {n}: il {giorno(s[0][0])} era {_livello(s[0][1], t)}; minimo {_livello(lo[1], t)} il {giorno(lo[0])}, "
                 f"massimo {_livello(hi[1], t)} il {giorno(hi[0])}; ultimo {_livello(s[-1][1], t)}.")
    r += ["", "## Spread con la Germania, titoli a 10 anni", ""]
    r += [f"- {s['nome']}: {it(s['prima'], 0, False)} → {it(s['dopo'], 0, False)} punti base (dato del {giorno(s['al'])})." for s in d["spread"]] \
        or ["Non aggiornati questa settimana: niente grafico, e non scriverne i valori."]
    r += ["", "## Reazioni misurate contro i casi simili del passato", "",
          "Fascia = dove è caduta la metà centrale dei casi passati.", "",
          "| Chiave | Scheda | Asset | Seduta | Quel giorno | Mediana passata | Fascia | N | Giudizio |", "|---|---|---|---|---|---|---|---|---|"]
    for x in d["reazioni"]:
        u = " pb" if x["unita"] == "pb" else "%"
        r.append(f"| {x['chiave']} | {x['titolo'].replace('|', '/')} | {x['nome']} | {giorno(x['seduta'])}{'' if x['dichiarata'] else ' (presunta)'} | "
                 f"{it(x['r0'])}{u} | {it(x['mediana'])}{u} | da {it(x['p25'])}{u} a {it(x['p75'])}{u} | {x['n']} | {x['giudizio']} |")
    if d["mancano"]:
        r += ["", "⚠ Briefing mancanti: " + ", ".join(giorno(g) for g in d["mancano"]) + ". Va detto in «Quanto fidarsi»."]
    return "\n".join(r) + "\n"


# --- Fonti per il modello -------------------------------------------------------

def testo_briefing(g: date) -> str | None:
    p = pb.briefing_path(g)
    if not p.exists():
        return None
    return "\n".join(r for r in pb.format_listing(pb.parse_briefing(p)).splitlines() if not r.startswith("    — "))


def _parte(testo: str, inizio: str, fine: str) -> str:
    m = re.search(rf"^## {re.escape(inizio)}[^\n]*\n(.*?)(?=^{fine}|\Z)", testo, re.M | re.S)
    return m.group(1).strip() if m else ""


def scrivi_fonti(lunedi: date, out: Path, radice: Path = SCHEDE) -> list[str]:
    mancano, sintesi, schede = [], [], []
    for i in range(8):
        g = lunedi + timedelta(days=i)
        t = testo_briefing(g)
        if t:
            (out / f"briefing-{g}.md").write_text(t, encoding="utf-8")
        else:
            mancano.append(g.isoformat())
        idx = radice / g.isoformat() / "_index.md"
        if idx.exists():
            sintesi.append(f"# {g}\n\n" + _parte(idx.read_text(encoding="utf-8"), "Sintesi di sessione", "### Lacune"))
        for card in sorted((radice / g.isoformat()).glob("news_*.md")):
            c = card.read_text(encoding="utf-8")
            schede.append(f"# {g}/{card.stem} — {c.splitlines()[0].lstrip('# ')}\n\n{_parte(c, 'In breve', '---')}\n\n"
                          f"{_parte(c, 'Considerazioni qualitative', '---')}")
    (out / "sintesi.md").write_text("\n\n".join(sintesi), encoding="utf-8")
    (out / "schede.md").write_text("\n\n".join(schede), encoding="utf-8")
    prossima = ANTEPRIME / nome(lunedi + timedelta(days=7)) / "tabelle.json"
    if prossima.exists():
        ev = json.loads(prossima.read_text())["events"]
        if ev:
            (out / "calendario.md").write_text("Appuntamenti della settimana che comincia:\n" + "\n".join(
            f"- {giorno(e['reaction_session'])}: {e['label']}" for e in ev), encoding="utf-8")
    scorsa = USCITA / nome(lunedi - timedelta(days=7)) / "testo.md"
    if scorsa.exists():
        (out / "report-precedente.md").write_text(scorsa.read_text(encoding="utf-8"), encoding="utf-8")
    return mancano


def prepara(lunedi: date, uscita: Path = USCITA) -> Path:
    out = uscita / nome(lunedi)
    fonti = out / "fonti"
    fonti.mkdir(parents=True, exist_ok=True)
    for f in fonti.glob("*.md"):
        f.unlink()
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        d = {"lunedi": lunedi.isoformat(), "mosse": mosse(c, lunedi), "reazioni": reazioni(c, lunedi), "spread": []}
        if not d["mosse"]:
            sys.exit("nessun prezzo per la settimana: aggiornare market_data.db")
        d["quadro"] = quadro(c, lunedi, [m["ticker"] for m in d["mosse"]])
        for t, n, _ in SPREAD:                  # si aggiornano a mano: fermi = fuori dal report
            s = serie(c, t, lunedi - timedelta(days=49), lunedi + timedelta(days=6))
            prima = [v for g, v in s if g < d["lunedi"]]
            if s and s[-1][0] >= d["lunedi"] and prima:
                d["spread"].append({"ticker": t, "nome": n, "prima": prima[-1], "dopo": s[-1][1], "al": s[-1][0], "serie": s})
    finally:
        c.close()
    d["mancano"] = scrivi_fonti(lunedi, fonti)
    (out / "numeri.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "numeri.md").write_text(numeri_md(d), encoding="utf-8")
    return out


# --- Controlli sul testo ----------------------------------------------------------

_NUM = re.compile(r"\d+(?:[.,]\d+)*")
_PERC = re.compile(r"(\d+(?:[.,]\d+)*)(?:\s?%| per ?cent| pb| bp| basis points| punti base)")
_MESE = re.compile(r"\s*(?:°\s*)?(?:e \d+ )?(?:" + "|".join(MESI) + ")")


def _cifre(s: str) -> str:
    """Solo le cifre che contano: 151.700 (miliardi) e 151.7 (trillion) sono lo stesso numero."""
    return re.sub(r"\D", "", s).strip("0")


def ammesse(numeri: list[str]) -> set[str]:
    out = set()
    for s in {re.sub(r"\D", "", x).lstrip("0") for x in numeri}:
        out.add(s.rstrip("0"))
        for k in range(1, min(len(s), 15)):     # troncato e arrotondato a k cifre
            out |= {s[:k].rstrip("0"), str(int(s[:k]) + (s[k] >= "5")).rstrip("0")}
    return out


def cifre_ignote(testo: str, fonti: str) -> list[str]:
    """Le cifre del testo che le fonti non contengono, nemmeno arrotondate. Una percentuale si cerca
    solo fra percentuali e punti base. Non prova che la cifra sia usata bene: esclude le inventate."""
    tutte, perc, out = ammesse(_NUM.findall(fonti)), ammesse(_PERC.findall(fonti)), []
    for m in _NUM.finditer(testo):
        n, dopo = m.group(0), testo[m.end():m.end() + 14]
        intero = n.isdigit()
        if len(_cifre(n)) < 2 or _MESE.match(dopo) or (intero and 1900 <= int(n) <= 2100):
            continue
        # Un intero fino a 31 senza unità è quasi sempre un giorno («il 21 e il 22»).
        if intero and int(n) <= 31 and not re.match(r"\s*(?:%|punti|mil|dollar|euro)", dopo):
            continue
        if _cifre(n) not in (perc if re.match(r"\s*%", dopo) else tutte) and n not in out:
            out.append(n)
    return out


def valida(testo: str, etichette: dict, reaz: list[dict], fonti: str) -> tuple[list[str], list[str]]:
    """(gravi, lievi). Con un problema grave il report non esce; con uno lieve esce con un avviso."""
    gravi, lievi = [], []
    teste = re.findall(r"^## (.+?)\s*$", testo, re.M)
    if [t for t in teste if t in SEZIONI] != SEZIONI or teste[:2] != SEZIONI[:2] or teste[-3:] != SEZIONI[2:]:
        gravi.append(f"sezioni obbligatorie mancanti, doppie o fuori posto: servono, in quest'ordine, {SEZIONI}")
    elif len(teste) < len(SEZIONI) + 2:
        gravi.append("servono almeno due sezioni a tema fra «I mercati» e «Il mercato ha reagito…»")
    n = len(testo.split())
    if not PAROLE[0] <= n <= PAROLE[1]:
        lievi.append(f"{n} parole: devono stare fra {PAROLE[0]} e {PAROLE[1]}")
    ignote = cifre_ignote(testo, fonti)
    if ignote:
        lievi.append("cifre non ritrovate nelle fonti: " + ", ".join(ignote))
    for r in reaz:
        k = r["chiave"]
        if k not in etichette:
            lievi.append(f"etichette.json: manca {k}")
        elif etichette[k] is not None and not (isinstance(etichette[k], str) and 0 < len(etichette[k]) <= ETICHETTA_MAX):
            lievi.append(f"etichette.json: {k} deve essere un testo fino a {ETICHETTA_MAX} caratteri, oppure null")
    mese = etichette.get("_mese")
    if mese is not None and not (isinstance(mese, list) and len(set(map(str, mese))) == 4 and set(map(str, mese)) <= {a[0] for a in ASSET}):
        lievi.append("etichette.json: «_mese» deve elencare quattro ticker diversi della tabella dei numeri")
    return gravi, lievi


def leggi(cartella: Path) -> tuple[dict, str, dict, str]:
    d = json.loads((cartella / "numeri.json").read_text(encoding="utf-8"))
    p = cartella / "testo.md"
    testo = p.read_text(encoding="utf-8") if p.exists() else ""
    try:
        eti = json.loads((cartella / "etichette.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        eti = {}
    fonti = "\n".join(f.read_text(encoding="utf-8") for f in [cartella / "numeri.md", *sorted((cartella / "fonti").glob("*.md"))])
    return d, testo, eti if isinstance(eti, dict) else {}, fonti


# --- Grafici ------------------------------------------------------------------------

BLU, ARANCIO, ROSSO, INK, SOFT, GRID = "#257de0", "#f47230", "#ec4647", "#191919", "#666666", "#e6e4df"


def grafici(d: dict, eti: dict, out: Path) -> dict[str, str]:
    """Disegna i PNG e restituisce le didascalie, per nome del grafico."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": ["Helvetica", "Arial", "DejaVu Sans"], "font.size": 11, "text.color": INK, "xtick.color": SOFT,
                         "ytick.color": SOFT, "axes.edgecolor": GRID, "figure.facecolor": "white", "savefig.dpi": 180})
    for f in out.glob("grafico-*.png"):
        f.unlink()
    did = {}

    def pulisci(ax):
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, labelsize=9.5)

    def salva(fig, quale):
        fig.tight_layout()
        fig.savefig(out / f"grafico-{quale}.png")
        plt.close(fig)

    lun = date.fromisoformat(d["lunedi"])
    g_mese = lambda iso: f"{int(iso[-2:])} {MESI[int(iso[5:7]) - 1][:3]}"

    v = sorted([m for m in d["mosse"] if m["unita"] == "%" and m["gruppo"] != "vix"], key=lambda m: m["var"])
    fig, ax = plt.subplots(figsize=(7.6, .8 + .3 * len(v)))
    ax.barh([m["nome"] for m in v], [m["var"] for m in v], color=[BLU if m["var"] >= 0 else ROSSO for m in v], height=.62)
    lo, hi = min(0, v[0]["var"]), max(0, v[-1]["var"])
    largo = (hi - lo) or 1
    for i, m in enumerate(v):
        ax.text(m["var"] + (.012 if m["var"] >= 0 else -.012) * largo, i, it(m["var"]) + "%", va="center",
                ha="left" if m["var"] >= 0 else "right", fontsize=10)
    ax.axvline(0, color=SOFT, lw=.8)
    ax.set_xlim(lo - .13 * largo, hi + .13 * largo)
    ax.set_ylim(-.6, len(v) - .4)
    ax.set_xticks([])
    pulisci(ax)
    salva(fig, "settimana")
    did["settimana"] = ("Variazione dall'ultima chiusura prima di lunedì all'ultima della settimana. Taiwan, Corea, Internet cinese, chip, "
                        "difesa, energia e terre rare sono fondi quotati a New York, non le Borse locali.")

    fig, assi = plt.subplots(2, 2, figsize=(7.6, 5.4))
    nomi = {m["ticker"]: m["nome"] for m in d["mosse"]}
    mese = [t for t in eti.get("_mese") or [] if t in d["quadro"]] if isinstance(eti.get("_mese"), list) else []
    mese = mese[:4] if len(mese) >= 4 else scelti(d["mosse"])
    for ax, t in zip(assi.flat, mese):
        s = d["quadro"][t]
        x = [(date.fromisoformat(g) - lun).days for g, _ in s]
        y = [w for _, w in s]
        ax.axvspan(-.5, x[-1] + .3, color="#f1efe9", zorder=0)
        ax.plot(x, y, color=BLU, lw=2)
        ax.plot(x[-1], y[-1], "o", color=BLU, ms=6)
        ax.annotate(_livello(y[-1], t), (x[-1], y[-1]), xytext=(6, 0), textcoords="offset points", va="center", fontsize=10)
        ax.set_title(nomi[t], fontsize=11, loc="left", color=INK)
        ax.set_xlim(-25, 12)
        ax.set_xticks([-21, -14, -7, 0], [g_mese((lun + timedelta(days=k)).isoformat()) for k in (-21, -14, -7, 0)])
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda w, _: f"{w:,.10g}".replace(",", "§").replace(".", ",").replace("§", ".")))
        ax.grid(axis="y", color=GRID, lw=.8)
        pulisci(ax)
    for ax in assi.flat[len(mese):]:
        ax.set_visible(False)
    salva(fig, "mese")
    did["mese"] = "Le ultime quattro settimane. La fascia chiara è la settimana di cui parliamo."

    if d["spread"]:
        fig, ax = plt.subplots(figsize=(7.6, 3.6))
        colori = {t: col for t, _, col in SPREAD}
        for s in d["spread"]:
            x = [(date.fromisoformat(g) - lun).days for g, _ in s["serie"]]
            y = [w for _, w in s["serie"]]
            ax.plot(x, y, color=colori[s["ticker"]], lw=2)
            ax.plot(x[-1], y[-1], "o", color=colori[s["ticker"]], ms=6)
            ax.annotate(f"{s['nome']} {y[-1]:.0f}", (x[-1], y[-1]), xytext=(7, 0), textcoords="offset points", va="center", fontsize=10)
        ax.set_xlim(-49, 16)
        ax.set_ylim(0)
        ax.set_xticks([-42, -28, -14, 0], [g_mese((lun + timedelta(days=k)).isoformat()) for k in (-42, -28, -14, 0)])
        ax.grid(axis="y", color=GRID, lw=.8)
        pulisci(ax)
        salva(fig, "spread")
        did["spread"] = ("Quanto pagano in più della Germania i titoli a 10 anni, in punti base: 100 punti sono un punto percentuale. "
                         f"Dati fino al {giorno(max(s['al'] for s in d['spread']))}.")

    r = [x for x in d["reazioni"] if eti.get(x["chiave"], x["nome"]) is not None]
    righe = [x for x in r if x["unita"] == "%"]
    if righe:
        fig, ax = plt.subplots(figsize=(7.6, 1.2 + .4 * len(righe)))
        for i, x in enumerate(righe[::-1]):
            ax.plot([x["p25"], x["p75"]], [i, i], color="#d5d2ca", lw=9, solid_capstyle="round", zorder=1,
                    label="metà centrale dei casi passati" if i == 0 else None)
            ax.plot(x["mediana"], i, "|", ms=13, mew=2.4, color=ARANCIO, zorder=2, label="caso di mezzo" if i == 0 else None)
            ax.plot(x["r0"], i, "o", ms=9, color=BLU, mec="white", mew=1.2, zorder=3, label="quel giorno" if i == 0 else None)
        testo = lambda x: eti.get(x["chiave"]) if isinstance(eti.get(x["chiave"]), str) else x["nome"]
        ax.set_yticks(range(len(righe)), [f"{testo(x)[:ETICHETTA_MAX]} ({int(x['seduta'][-2:])})  N={x['n']}" for x in righe[::-1]])
        ax.set_ylim(-.6, len(righe) - .4)
        ax.axvline(0, color=SOFT, lw=.8)
        ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda w, _: f"{w:+.4g}%".replace(".", ",").replace("-", "−") if w else "0"))
        ax.grid(axis="x", color=GRID, lw=.8)
        pulisci(ax)
        fig.legend(*ax.get_legend_handles_labels(), frameon=False, ncol=3, fontsize=9.5, loc="upper center")
        fig.tight_layout(rect=(0, 0, 1, 1 - .35 / fig.get_figheight()))
        fig.savefig(out / "grafico-reazioni.png")
        plt.close(fig)
    if r:
        conta = {g: sum(x["giudizio"] == g for x in r) for g in ("nella fascia", "più debole", "opposta", "più forte")}
        tassi = "; ".join(f"{(eti.get(x['chiave']) or x['nome'])} ({int(x['seduta'][-2:])}): {it(x['r0'])} punti base contro {it(x['mediana'])} "
                          f"(N={x['n']})" for x in r if x["unita"] == "pb")
        did["reazioni"] = (f"Reazioni misurate: {len(r)}. Dentro la fascia normale {conta['nella fascia']}, più deboli {conta['più debole']}, "
                           f"di segno opposto {conta['opposta']}, più forti {conta['più forte']}. Il numero fra parentesi è il giorno, N quanti "
                           "casi passati ci sono: sotto 10 è solo un'indicazione." + (f" Tassi, fuori dal grafico: {tassi}." if tassi else ""))
    return did


def rendi(cartella: Path) -> Path:
    d, testo, eti, fonti = leggi(cartella)
    gravi, lievi = valida(testo, eti, d["reazioni"], fonti)
    if gravi:
        sys.exit("report non prodotto: " + "; ".join(gravi))
    did, lun = grafici(d, eti, cartella), date.fromisoformat(d["lunedi"])

    def figura(quale):
        if quale not in did:
            return ""
        p = cartella / f"grafico-{quale}.png"
        img = f"<img alt='Grafico: {quale}' src='data:image/png;base64,{base64.b64encode(p.read_bytes()).decode()}'>" if p.exists() else ""
        return f"<figure>{img}<figcaption>{html.escape(did[quale])}</figcaption></figure>"

    pezzi = []
    for t, corpo in re.findall(r"^## (.+?)\s*$\n(.*?)(?=^## |\Z)", testo, re.M | re.S):
        # Le fonti vengono dal web: l'HTML del testo si mostra, non si esegue.
        h = f"<h2>{html.escape(t)}</h2>" + markdown.markdown(html.escape(corpo, quote=False), extensions=["sane_lists"])
        pezzi.append(h + {"I mercati": figura("settimana") + figura("mese") + figura("spread"),
                          SEZIONI[2]: figura("reazioni")}.get(t, ""))
    ignote = cifre_ignote(testo, fonti)
    avviso = (f"<blockquote><p>Da controllare: queste cifre non risultano nelle fonti della settimana: {html.escape(', '.join(ignote))}.</p>"
              "</blockquote>") if ignote else ""
    css = stile.REPORT + ("figure{margin:18px 0}figure img{display:block;width:100%;background:#fff;padding:8px}"
                          "figcaption{font-size:14px;line-height:1.45;color:var(--soft);margin-top:6px}")
    minuti = round(len(testo.split()) / 220)
    pagina = (f"<!DOCTYPE html><html lang='it'><head><meta charset='UTF-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
              f"<title>La settimana {nome(lun)}</title><style>{css}</style></head><body><header class='report-head'>"
              f"<div class='date-label'>La settimana in un report</div><h1>{titolo(lun)}</h1><p class='subtitle'>Circa {minuti} minuti di lettura</p>"
              f"</header>{avviso}<section class='doc'>{''.join(pezzi)}</section><footer>Racconto di ciò che è successo, non una previsione né un "
              "consiglio su cosa comprare o vendere. Prezzi: Yahoo Finance; spread: Stooq.</footer></body></html>")
    out = cartella / "report.html"
    out.write_text(pagina, encoding="utf-8")
    for x in lievi:
        print("AVVISO:", x, file=sys.stderr)
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("target-week")
    a = sub.add_parser("prepara")
    a.add_argument("lunedi", type=date.fromisoformat)
    a.add_argument("--uscita", type=Path, default=USCITA)
    for c in ("valida", "rendi"):
        sub.add_parser(c).add_argument("cartella", type=Path)
    a = p.parse_args(argv)
    if a.cmd == "target-week":
        print(settimana_da_fare(datetime.now(ROME)) or "")
    elif a.cmd == "prepara":
        if a.lunedi.weekday():
            sys.exit("serve la data di un lunedì")
        print(prepara(a.lunedi, a.uscita))
    elif a.cmd == "rendi":
        print(rendi(a.cartella))
    else:
        d, testo, eti, fonti = leggi(a.cartella)
        gravi, lievi = valida(testo, eti, d["reazioni"], fonti)
        print("\n".join([f"GRAVE: {x}" for x in gravi] + [f"DA CORREGGERE: {x}" for x in lievi]) or "OK")
        return 2 if gravi else 1 if lievi else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
