#!/usr/bin/env python3
"""
cambi_contratto.py — variazioni di Brent e margine di raffinazione sempre sullo stesso contratto.

`BZ=F` e' una serie continua: ogni mese passa dal contratto in scadenza a quello dopo, che
costa diverso. In quel giorno la variazione confronta due merci diverse: il 01/12/2026 la
serie faceva -0,91%, il contratto vero +4,81%.

`cambi_contratto.csv` tiene un rapporto per ogni cambio (nuovo contratto / vecchio, alla
chiusura precedente) e chi legge i prezzi moltiplica per quel rapporto le sedute anteriori.
La tabella `prices` resta grezza: la finestra sovrapposta la riscriverebbe comunque. Il file
sta in git perche' Yahoo cancella i contratti scaduti: perso, non si ricostruisce.

Fonti, nella colonna `fonte`:
- `contratto`: rapporto esatto, dal singolo contratto. Ogni giorno, da update_market_data.py.
- `briefing`: passato, dalla variazione ufficiale scritta nel briefing del giorno dopo.
- `stima BNO`: passato, dallo scarto di quel giorno col fondo BNO, che cambia contratto a meta'
  mese. Solo salti oltre l'1%, confermati dalla media di 4 sedute prima e dopo: sotto non si
  distinguono dal rumore e restano come sono. Errore: 0,3 punti in media sui 4 cambi di valore
  noto; lo scarto tipico di un giorno senza cambio e' 0,3-0,5 punti, 0,9 nel 2026.
- `non calcolabile` (rapporto vuoto): solo CRACK_321, passato. Il fondo sul gasolio non esiste
  piu' e la stima non si puo' fare: la reazione di quella seduta (la prima del mese, o un cambio
  del Brent) si scarta. I seguiti T+N del passato che la attraversano restano grezzi.

CRACK_321 cambia quando cambia una qualsiasi delle sue tre gambe: il rapporto e' fra il margine
coi contratti entranti e quello grezzo, alla chiusura precedente. `RB=F` e `HO=F` da soli
non vengono corretti.

Uso: `cambi_contratto.py` rileva i cambi recenti, come fa l'aggiornamento quotidiano.
"""
import csv
import sqlite3
from datetime import date, timedelta
from pathlib import Path

FILE = Path(__file__).resolve().with_name("cambi_contratto.csv")
TICKER = "BZ=F"
MARGINE = "CRACK_321"
# radice dei contratti e scarto (nella moneta del ticker) entro cui la barra E' di quel contratto
GAMBE = {"BZ=F": ("BZ", 0.011), "RB=F": ("RB", 0.00011), "HO=F": ("HO", 0.00011)}
MESI = "FGHJKMNQUVXZ"       # codici di borsa: F = gennaio … Z = dicembre
FINESTRA = 20               # giorni riesaminati: la fonte puo' ancora riscrivere quelle barre
SALTO_MINIMO = 0.0003       # sotto, i due contratti sono lo stesso


def leggi() -> dict:
    """{(ticker, data): (rapporto, fonte)}"""
    if not FILE.exists():
        return {}
    with FILE.open(encoding="utf-8", newline="") as f:
        return {(r["ticker"], r["data"]): (float(r["rapporto"]) if r["rapporto"] else None, r["fonte"]) for r in csv.DictReader(f)}


def salva(righe: dict) -> None:
    provvisorio = FILE.with_suffix(".tmp")
    with provvisorio.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["ticker", "data", "rapporto", "fonte"])
        w.writerows([t, d, "" if k is None else f"{k:.6f}", fonte] for (t, d), (k, fonte) in sorted(righe.items()))
    provvisorio.replace(FILE)


def cambi(ticker: str) -> dict[str, float]:
    if ticker not in (TICKER, MARGINE):
        return {}
    return {d: k for (t, d), (k, _) in sorted(leggi().items()) if t == ticker and k is not None}


def non_calcolabili(ticker: str) -> set[date]:
    """Sedute con un cambio di contratto che non si sa misurare: la loro reazione non vale."""
    if ticker != MARGINE:
        return set()
    return {date.fromisoformat(d) for (t, d), (k, _) in leggi().items() if t == ticker and k is None}


def fattori(ticker: str, giorni: list[str]) -> list[float]:
    """Per ogni seduta (AAAA-MM-GG, in ordine) il numero per cui moltiplicarne il prezzo.
    L'ultima vale sempre 1: il livello di oggi e' quello vero, si spostano quelli prima."""
    out, f, resto = [], 1.0, [(d, k) for d, k in cambi(ticker).items() if giorni and d <= giorni[-1]]
    for g in reversed(giorni):
        while resto and resto[-1][0] > g:
            f *= resto.pop()[1]
        out.append(f)
    return out[::-1]


def sigle(oggi: date, radice: str = "BZ") -> list[str]:
    """I quattro contratti che possono stare in testa alla serie, dal mese prossimo in poi."""
    mesi = [oggi.year * 12 + oggi.month + i for i in range(4)]
    return [f"{radice}{MESI[m % 12]}{m // 12 % 100:02d}.NYM" for m in mesi]


def scarica(nomi: list[str], dal: str) -> dict:
    import yfinance as yf
    out = {}
    for n in nomi:
        s = yf.Ticker(n).history(start=dal, auto_adjust=False)
        if not s.empty:
            out[n] = {f"{t:%Y-%m-%d}": float(v) for t, v in s["Close"].dropna().items()}
    return out


def rapporti(barre: list[tuple[str, float]], contratti: dict, uguale: float) -> dict[str, float]:
    """{seduta: contratto di quel giorno / serie, alla chiusura prima}: 1 se non e' cambiato.
    Manca la seduta in cui il contratto non si riconosce."""
    out = {}
    for (ieri, p_ieri), (g, p) in zip(barre, barre[1:]):
        k = [c[ieri] / p_ieri for c in contratti.values() if ieri in c and abs(c.get(g, float("inf")) - p) < uguale]
        if k:
            out[g] = min(k, key=lambda k: abs(k - 1))
    return out


def aggiorna(conn, oggi: date | None = None, scarica=scarica) -> list[str]:
    """Riesamina le sedute recenti e riscrive i loro cambi. Restituisce «ticker data» di ognuno.

    Solo barre definitive: a mercato aperto Yahoo mostra gia' il contratto successivo e la sera
    torna indietro (28/12/2026: 88,10 la mattina, 90,15 alla fine), quindi non e' un cambio.
    Un contratto non riconosciuto lascia com'era quel che si sapeva della seduta.
    """
    oggi = oggi or date.today()
    inizio = oggi - timedelta(days=FINESTRA)
    barre, contratti = {}, {}
    for t, (radice, _) in GAMBE.items():
        barre[t] = dict(conn.execute(
            "SELECT date, close FROM prices WHERE ticker = ? AND date >= ? AND close IS NOT NULL "
            "AND status IS NOT 'provisional' ORDER BY date", (t, inizio.isoformat())).fetchall())
        contratti[t] = scarica(sigle(inizio, radice) + sigle(oggi, radice)[-1:], inizio.isoformat())
    nuovi = {TICKER: rapporti(list(barre[TICKER].items()), contratti[TICKER], GAMBE[TICKER][1])}

    # Il margine esiste solo nelle sedute comuni alle tre gambe.
    comuni = sorted(set.intersection(*(set(b) for b in barre.values())))
    k = {t: rapporti([(g, barre[t][g]) for g in comuni], contratti[t], GAMBE[t][1]) for t in GAMBE}
    nuovi[MARGINE] = {}
    for ieri, g in zip(comuni, comuni[1:]):
        if all(g in k[t] for t in GAMBE):
            rb, ho, bz = (barre[t][ieri] for t in ("RB=F", "HO=F", "BZ=F"))
            grezzo = (2 * rb + ho) * 14 - bz
            entrante = (2 * rb * k["RB=F"][g] + ho * k["HO=F"][g]) * 14 - bz * k["BZ=F"][g]
            if grezzo > 0 and entrante > 0:
                nuovi[MARGINE][g] = entrante / grezzo

    righe, trovati = leggi(), []
    for t, per_seduta in nuovi.items():
        for g, rapporto in per_seduta.items():
            righe.pop((t, g), None)
            if abs(rapporto - 1) > SALTO_MINIMO:
                righe[(t, g)] = (rapporto, "contratto")
                trovati.append(f"{t} {g}")
    if righe != leggi():
        salva(righe)
    return trovati


if __name__ == "__main__":
    from bootstrap_market_data import DB_PATH
    with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True) as c:
        print("Cambi di contratto recenti:", ", ".join(aggiorna(c)) or "nessuno")
