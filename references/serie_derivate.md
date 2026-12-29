# Serie derivate: spread BTP-Bund, OAT-Bund e Bono-Bund, crack spread

**Quando aprire questo file:** devi aggiornare `BTP_BUND_SPREAD`, `OAT_BUND_SPREAD` o `BONO_BUND_SPREAD`, o una
scheda tocca lo spread sovrano italiano/francese/spagnolo o i margini di raffinazione.

Sono le tre eccezioni alla regola "gli indicatori calcolati non si persistono": sono
*serie derivate* salvate come ticker, così l'event study le tratta come ogni altro asset.

## BTP_BUND_SPREAD

- **Cos'è**: Italia 10Y − Germania 10Y, in **punti base**, in `close`/`adj_close`.
  OHLC e volume sono NULL — uno spread di rendimento non ha candele.
- **Cadenza**: **giornaliera** dal 2026-06-04. ~8.800 righe dal 1991-11 a oggi.
  In event study i passi T+N sono **giorni di borsa**, come ogni altro asset:
  `event_study.py` rileva da solo la cadenza giornaliera (nessun warning mensile).
- **Uso**: indicatore primario di **frammentazione/rischio** della periferia eurozona.
- ⚠ **Non descriverlo come "non in DB" / "vuoto" / "mensile" / "placeholder".**
- **Fonte**: Stooq, rendimenti benchmark giornalieri (`10YITY.B`, `10YDEY.B`), via
  `fetch_daily_spread.py` (richiede `STOOQ_API_KEY` in `~/Claude/.env`).
- **Legacy**: le serie FRED **mensili** `IRLTLT01ITM156N` / `IRLTLT01DEM156N` erano la
  fonte precedente. Lo script (`fetch_fred_data.py`) è stato tolto il 2026-11-25: non è
  un fallback, darebbe una serie mensile al posto di quella giornaliera.
- **Refresh**: né FRED né Stooq vengono toccati dall'incrementale giornaliero
  `update_market_data.py`. Va rilanciato `fetch_daily_spread.py` a mano.

### 🟡 Il fetch HTTP è morto — procedura manuale (diagnosi 2026-08-19)

Stooq sta dietro a un **proof-of-work JavaScript**: `urllib` prende un 404 senza
User-Agent e la pagina di verifica con uno. Il download automatico di
`fetch_daily_spread.py` **non può funzionare, a prescindere dalla API key**.

Nessun sostituto giornaliero per singolo paese: Eurostat e BCE danno l'Italia solo
mensile; la curva giornaliera BCE copre l'aggregato AAA, non l'Italia.

Procedura di lavoro (aggiornata il 2026-10-13): **da Chrome il CSV completo si scarica**,
ma solo col link della pagina. Un `fetch('/q/d/l/?s=<simbolo>&i=d')` scritto a mano risponde
«Access denied» (verificato il 2026-10-13, anche a pagina caricata); il `href` del link
«Download data in csv file…» in fondo alla pagina `https://stooq.com/q/d/?s=<simbolo>`,
invece, restituisce lo storico intero (e vale per il simbolo della pagina aperta). Quindi,
con l'estensione Chrome:

1. Per ogni simbolo (`10yity.b`, `10ydey.b`, `10yfry.b`, `10yesy.b`) apri la sua pagina, aspetta ~3 s e
   fai il fetch del `href` di quel link
   (`[...document.querySelectorAll('a')].find(a=>/Download data in csv/i.test(a.textContent)).href`;
   non stamparlo: l'estensione blocca l'output con query string), poi salva il testo in
   `localStorage` (stessa origine, sopravvive alla navigazione).
2. Porta i tre CSV su disco attraverso gli appunti: `navigator.clipboard.writeText`
   vuole un clic vero, quindi inietta un bottone e cliccalo; poi `pbpaste > file`.
3. Importa: le righe dopo l'ultima data in DB, mai la seduta di oggi ancora aperta.
   ```bash
   V=news_impact_pipeline/venv/bin/python
   $V news_impact_pipeline/import_spread_csv.py IT.csv DE.csv
   $V news_impact_pipeline/import_spread_csv.py FR.csv DE.csv --ticker OAT_BUND_SPREAD
   $V news_impact_pipeline/import_spread_csv.py ES.csv DE.csv --ticker BONO_BUND_SPREAD
   ```

⚠ **Dal 2026-11-01 anche il `href` del link risponde «Access denied»** (verificato da Chrome).
Per l'incrementale basta la tabella storica della pagina stessa (Date | Open | High | Low |
Close, ~20 sedute visibili): leggi data e `Close` via JS per i tre simboli, scrivi tre CSV
minimi `Date,Close` (bastano poche sedute già in DB come sovrapposizione) e importa come al
punto 3. Lo script prende solo le date dopo l'ultima in DB. Nel browser integrato Stooq mostra
solo il muro di consenso cookie: usa Chrome.

Prima di importare, confronta lo storico ricalcolato con quello in DB: il 2026-10-02
coincidevano 8.883 giorni su 8.884 (scarto massimo 1 pb). Per pochi giorni letti a mano
resta `fetch_daily_spread.py --pairs YYYY-MM-DD,IT,DE ...`, che vuole una data già in DB come
controllo.

La diagnosi del 2026-08-19 ha chiuso anche la via
Stooq per gilt/JGB/ACGB — da lì i proxy ETF aggiunti il 2026-08-18.

## OAT_BUND_SPREAD

- **Cos'è**: Francia 10Y − Germania 10Y, in **punti base**, come `BTP_BUND_SPREAD`.
  Giornaliero dal 2005-11-28 (inizio di `10YFRY.B` su Stooq). Aggiunto il 2026-10-02.
- **Uso**: rischio fiscale e politico **francese** (cadute di governo, bilanci col 49.3,
  declassamenti). Prima il proxy era `^STOXX50E`, che diluisce la Francia nell'area euro;
  `BTP_BUND_SPREAD` non lo sostituisce, perché il contagio verso l'Italia è ambiguo.
- **Refresh**: stessa procedura manuale del BTP-Bund, qui sopra.

## BONO_BUND_SPREAD

- **Cos'è**: Spagna 10Y − Germania 10Y, in **punti base**, come `BTP_BUND_SPREAD`.
  Giornaliero dal 1995-11-08 (inizio di `10YESY.B` su Stooq). Aggiunto il 2026-11-28, il
  giorno prima del voto spagnolo (scartato dalla scheda perché in DB non c'era nulla di spagnolo).
- **Uso**: rischio fiscale e politico **spagnolo** (elezioni, governi, bilanci). Mappato in
  `fiscal_policy` (primary) e `geopolitical` (secondary, per le elezioni).
  `BTP_BUND_SPREAD` non lo sostituisce: misura il contagio verso l'Italia.
- ⚠ **Fino al 2006-10 lo spread è ≤ 0 in 315 sedute** (1998-04 → 2006-10: convergenza e
  primi anni dell'euro, Spagna a livello o sotto il Bund). Una variazione percentuale lì
  non ha senso: è in punti base, e come per `OAT_BUND_SPREAD` i controlli 1.6, 2.6 e 2.8 di
  `test_asset_universe.py` falliscono per natura (serie `computed`, spread vicino a zero).
- **Refresh**: stessa procedura manuale del BTP-Bund, qui sopra. Dal 2026-11-28 il `href`
  «Download data in csv file…» risponde di nuovo con lo storico intero (provato per 10YESY.B
  e 10YDEY.B), mentre il fetch scritto a mano no.

## CRACK_321

- **Cos'è**: margine di raffinazione 3-2-1, in **USD al barile**, in `close`/`adj_close`
  (OHLC/volume NULL, come lo spread BTP). Aggiunto il 2026-08-11.
- **Formula** (`compute_crack_spread.py`): `(2*RB=F + 1*HO=F) * 42 / 3 − BZ=F`
  — il 42 converte i prodotti da $/gallone a $/barile.
- **Refresh**: ricalcolato **ogni giorno** da `update_market_data.py` partendo da
  ticker già in DB. Nessuna fonte esterna, quindi nessun rischio rate-limit o anti-bot.
  La riga è `provisional` se lo è anche uno solo dei tre ingredienti (seduta ancora aperta).
- **Uso**: **blocchi/attacchi alle raffinerie**. Colpiscono prodotti e margini, non il
  greggio — il Brent da solo può perfino scendere mentre il diesel schizza.
- **Controllo di sanità storico**: mediana ~$9–17 in anni normali, $7 nel 2020
  (crollo domanda COVID), $32 nel 2022 (crisi diesel post-invasione), $43 nel 2026.
- **NB**: accoppia prodotti NYMEX con il **Brent** (non il WTI) di proposito — il
  canale di interesse è europeo/russo.

## Brent e CRACK_321: variazioni sullo stesso contratto (dal 2026-12-29)

- **Problema**: `BZ=F` passa ogni mese al contratto successivo, che ha un altro prezzo. Il 01/12/2026
  la serie faceva −0,91%, il contratto vero +4,81% (come il briefing).
- **Correzione**: `cambi_contratto.csv` tiene un rapporto per cambio; `load_price_series` (event study,
  ledger) e `weekly_report.serie` lo applicano in lettura. La tabella `prices` resta **grezza**: con SQL diretto
  si leggono i prezzi veri, ma le variazioni a cavallo di un cambio sono sbagliate.
- **Aggiornamento**: ogni giorno da `update_market_data.py`, solo su barre `final`. A mercato aperto Yahoo mostra già
  il contratto dopo e la sera torna indietro: la barra provvisoria di fine mese **non** è un cambio.
- ⚠ **Il CSV non si rigenera**: Yahoo cancella i contratti scaduti. È in git, non cancellarlo.
- **Passato**: quasi tutto stimato col fondo BNO e solo sopra l'1% (metodo ed errore nella testata di
  `cambi_contratto.py`). I salti più piccoli restano dentro la serie.
- **`CRACK_321`**: cambiano contratto tutte e tre le gambe. Dal 01/12/2026 il rapporto è esatto (quel giorno la
  serie faceva +22,1%, sullo stesso contratto +4,4%). Prima non è stimabile (manca un fondo sul gasolio): la
  prima seduta di ogni mese e i cambi del Brent sono `non calcolabile` e la loro reazione si scarta. Restano
  grezzi i seguiti T+N passati che le attraversano e la σ delle 60 sedute, quindi gli z vicini sono un po' bassi.
- **Fuori**: gli altri future (`HO=F`, `RB=F`, `TTF=F`, `GC=F`, `ZW=F`, `ZC=F`, `HG=F`) non sono corretti.
  Previsioni e schede già scritte non si toccano: `recheck` può segnalare differenze sul Brent.
