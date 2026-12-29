#!/usr/bin/env python3
"""
cambi_contratto.py — variazioni del Brent sempre sullo stesso contratto.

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

Uso: `cambi_contratto.py` rileva i cambi recenti, come fa l'aggiornamento quotidiano.
"""
import csv
import sqlite3
from datetime import date, timedelta
from pathlib import Path

FILE = Path(__file__).resolve().with_name("cambi_contratto.csv")
TICKER = "BZ=F"
MESI = "FGHJKMNQUVXZ"       # codici di borsa: F = gennaio … Z = dicembre
FINESTRA = 20               # giorni riesaminati: la fonte puo' ancora riscrivere quelle barre
UGUALE = 0.011              # dollari: la barra E' di quel contratto (la fonte arrotonda al centesimo)
SALTO_MINIMO = 0.0003       # sotto, i due contratti sono lo stesso


def leggi() -> dict:
    """{(ticker, data): (rapporto, fonte)}"""
    if not FILE.exists():
        return {}
    with FILE.open(encoding="utf-8", newline="") as f:
        return {(r["ticker"], r["data"]): (float(r["rapporto"]), r["fonte"]) for r in csv.DictReader(f)}


def salva(righe: dict) -> None:
    provvisorio = FILE.with_suffix(".tmp")
    with provvisorio.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["ticker", "data", "rapporto", "fonte"])
        w.writerows([t, d, f"{k:.6f}", fonte] for (t, d), (k, fonte) in sorted(righe.items()))
    provvisorio.replace(FILE)


def cambi(ticker: str) -> dict[str, float]:
    return {d: k for (t, d), (k, _) in sorted(leggi().items()) if t == ticker} if ticker == TICKER else {}


def fattori(ticker: str, giorni: list[str]) -> list[float]:
    """Per ogni seduta (AAAA-MM-GG, in ordine) il numero per cui moltiplicarne il prezzo.
    L'ultima vale sempre 1: il livello di oggi e' quello vero, si spostano quelli prima."""
    out, f, resto = [], 1.0, [(d, k) for d, k in cambi(ticker).items() if giorni and d <= giorni[-1]]
    for g in reversed(giorni):
        while resto and resto[-1][0] > g:
            f *= resto.pop()[1]
        out.append(f)
    return out[::-1]


def sigle(oggi: date) -> list[str]:
    """I quattro contratti che possono stare in testa alla serie, dal mese prossimo in poi."""
    mesi = [oggi.year * 12 + oggi.month + i for i in range(4)]
    return [f"BZ{MESI[m % 12]}{m // 12 % 100:02d}.NYM" for m in mesi]


def scarica(nomi: list[str], dal: str) -> dict:
    import yfinance as yf
    out = {}
    for n in nomi:
        s = yf.Ticker(n).history(start=dal, auto_adjust=False)
        if not s.empty:
            out[n] = {f"{t:%Y-%m-%d}": float(v) for t, v in s["Close"].dropna().items()}
    return out


def aggiorna(conn, oggi: date | None = None, scarica=scarica) -> list[str]:
    """Riesamina le sedute recenti e riscrive i loro cambi. Restituisce le date con un cambio.

    Solo barre definitive: a mercato aperto Yahoo mostra gia' il contratto successivo e la sera
    torna indietro (28/12/2026: 88,10 la mattina, 90,15 alla fine), quindi non e' un cambio.
    """
    oggi = oggi or date.today()
    dal = (oggi - timedelta(days=FINESTRA)).isoformat()
    barre = conn.execute("SELECT date, close FROM prices WHERE ticker = ? AND date >= ? AND close IS NOT NULL "
                         "AND status IS NOT 'provisional' ORDER BY date", (TICKER, dal)).fetchall()
    contratti = scarica(sigle(oggi - timedelta(days=FINESTRA)) + sigle(oggi)[-1:], dal)
    righe, trovati = leggi(), []
    for (ieri, p_ieri), (g, p) in zip(barre, barre[1:]):
        rapporti = [c[ieri] / p_ieri for c in contratti.values()
                    if ieri in c and abs(c.get(g, float("inf")) - p) < UGUALE]
        if not rapporti:
            continue        # contratto non riconosciuto: quel che si sapeva resta com'e'
        k = min(rapporti, key=lambda k: abs(k - 1))
        righe.pop((TICKER, g), None)
        if abs(k - 1) > SALTO_MINIMO:
            righe[(TICKER, g)] = (k, "contratto")
            trovati.append(g)
    if righe != leggi():
        salva(righe)
    return trovati


if __name__ == "__main__":
    from bootstrap_market_data import DB_PATH
    with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True) as c:
        print("Cambi di contratto recenti:", ", ".join(aggiorna(c)) or "nessuno")
