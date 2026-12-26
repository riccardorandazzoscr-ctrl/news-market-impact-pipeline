# {{TITLE}}

**Data analisi**: {{DATE}}
**Fonte**: {{SOURCE}}
**Slug**: {{SLUG}}

---

## Testo notizia (originale)

> {{NEWS_TEXT}}

---

## In breve (in parole semplici)

<!-- 2-4 frasi PRIMA del gergo: cos'è successo, perché conta per i mercati, e quale
     domanda ci poniamo. Niente sigle non linkate al glossario qui (vedi in fondo
     alla scheda). Pensa a un lettore sveglio ma non specialista. Es: "La banca
     centrale europea sta per alzare il costo del denaro mentre l'economia rallenta:
     una mossa rischiosa. Ci chiediamo come hanno reagito i mercati in situazioni
     simili del passato." -->

---

## Classificazione

| Campo | Valore |
|---|---|
| `primary_theme` | {{PRIMARY_THEME}} |
| `sub_themes` | {{SUB_THEMES}} |
| `direction_reference` |  |
| `seduta_reazione` |  |
| `sentiment` | {{SENTIMENT}} <!-- hawkish/dovish, bullish/bearish, risk-on/risk-off, neutral --> |
| `confidence` | {{CONFIDENCE}} <!-- low / medium / high --> |
| `horizon` | {{HORIZON}} <!-- da category_asset_map.yaml --> |

<!-- Compila direction_reference col ticker del prezzo cui si riferiscono TUTTE
     le righe Verso della scheda, prima di costruire gli analoghi direzionali.
     seduta_reazione = AAAA-MM-GG della seduta, GIÀ CHIUSA prima della data analisi,
     in cui i mercati hanno reagito alla notizia (di solito ieri). Lasciala vuota se
     l'evento è in calendario, in corso, o uscito a mercati chiusi: la reazione non
     è ancora osservabile. -->

**Motivazione classificazione**: <!-- 1-3 frasi: perché questo theme, sentiment e confidence. -->

---

## Asset rilevanti

### Primary (canale diretto)
<!-- da `pipeline_tools.py assets <theme> --level primary`, poi filtra/aggiungi -->
- TICKER1 — motivo
- TICKER2 — motivo

### Secondary (effetti indiretti)
- TICKER3 — motivo
- TICKER4 — motivo

---

## Knowledge Base — research correlate

<!-- da `pipeline_tools.py match --theme X --keyword ... --asset ...` -->

- [score=NN] `nome_file.md` — Titolo della research
  - Perché è rilevante: <!-- 1 frase. -->

---

## Regime storico identificato

<!-- Quale `regime_phase` della research correlata mappa il momento attuale?
     Citare la fase (es. "post_brexit / reset_starmer"). Se nessuna research
     correlata, descrivere il regime in base alla conoscenza generale. -->

- Regime: <!-- nome fase + range date -->
- Caratterizzazione: <!-- 2-3 righe sul perché siamo in questo regime. -->

---

## Event study

### Episodi storici analoghi selezionati

<!-- L'analista (Claude o utente) propone gli episodi confrontabili in base a:
     theme + sub-theme, regime macro, sentiment direzionale.
     Giustificare brevemente per ciascuno PERCHÉ è analogo.
     Ricordare il vincolo no-look-ahead bias (§7 Design Doc):
     usare solo info disponibile alla data dell'episodio. -->

**Blocco dichiarato** (obbligatorio dal 2026-08-19). La libreria legge QUESTA tabella:
i campi qui sono presi come sono, senza che `analogues.py` debba dedurli dalla prosa.
È la correzione a monte del difetto che generava una lacuna quasi ogni giorno.

- Nella classificazione compila ``| `direction_reference` | BZ=F |`` (sostituisci BZ=F con il ticker scelto). Un solo asset di riferimento per tutti i blocchi storici della scheda.
- `Verso`: pressione attesa del meccanismo sul **prezzo dell'asset di riferimento** usando le informazioni disponibili all'evento: `pos` al rialzo, `neg` al ribasso, `neutral` senza pressione direzionale. Non è un giudizio positivo/negativo sull'evento, né il segno del rendimento misurato a posteriori. **Conta la sorpresa rispetto a quanto il mercato aveva già prezzato, non il meccanismo in astratto** (deciso dal maintainer il 2026-09-23): un rialzo interamente scontato accompagnato da una guidance accomodante è `pos` su `JPY=X` (yen più debole), non `neg`. Se il già-prezzato non si sa ricostruire con le informazioni dell'epoca, il verso è ambiguo. Per i bond è il prezzo, non il rendimento; per FX è la quotazione del ticker.
- Se il verso è ambiguo, `pos, neg` esclude l'episodio dai pool direzionali. Senza riferimento esplicito le vecchie etichette non sono ammesse. Per asset diversi usa dichiarazioni separate; non trasferire automaticamente il segno.
- `Meccanismo`: uno o più token canonici di `subtheme_taxonomy.yaml`, separati da virgola.
  Verifica la copertura con `analogues.py labels --theme <t>` prima di sceglierli.
- **Geografia della release**: se l'episodio è una pubblicazione di dati o una
  decisione **dell'area euro** o **del Regno Unito**, aggiungi fra i meccanismi il
  token `eurozone_release` o `britain_release`. Serve perché l'euristica sul testo
  non basta (caso reale: `../references/etichette_date_locali.md`).
  I campi dichiarati vincono sull'euristica, quindi è qui che la geografia diventa
  affidabile. Non esiste `us_release`: gli USA sono il default implicito del campione.
- Righe con verso non riconoscibile sono escluse dal filtro direzionale; nessun ripiego euristico.

| Data | Verso | Meccanismo | Descrizione |
|---|---|---|---|
| `YYYY-MM-DD` | neg | token_canonico | evento in una riga — perché è analogo |
| `YYYY-MM-DD` | pos | token_a, token_b | ... |

### Comando eseguito

```bash
venv/bin/python event_study.py \
  --ticker 'TICKER1,TICKER2' \
  --events YYYY-MM-DD,YYYY-MM-DD,... \
  --windows 1,3,5,10 --as-of {{DATE}} \
  --reaction --direction pos --direction-reference TICKER1 \
  --reaction-session YYYY-MM-DD
```
<!-- --direction e --direction-reference: gli stessi passati ad analogues.py find.
     --reaction-session: il valore di seduta_reazione; omettilo se il campo è vuoto. -->

### Risultati

<!-- Incolla qui l'output di event_study.py --reaction COM'È: titoli, righe di
     conclusione e tabelle li stampa il tool, non riscriverli e non ricalcolarli.
     Il sistema flagga automaticamente "INDICATIVE ONLY" se N<10. -->

Per ogni ticker il tool stampa tre blocchi (formato dal 2026-11-12, Run 11):

- `### Reazione degli analoghi — `TICKER`` — quanto si è mosso l'asset nella seduta
  della notizia negli episodi del pool, e in quanti casi nel verso dichiarato
  (solo sul `direction_reference`). Rendimenti e spread escono in punti base (`bp`).
  Sotto la tabella, la riga «Con date a caso»: quante volte su 100 sedute pescate a caso
  fanno altrettanto. Non usarla per cambiare le date del pool.
- `### Reazione di oggi — `TICKER`` — solo con `--reaction-session`: la mossa di quella
  seduta e se è più forte, in linea o più debole degli analoghi. È il «già prezzato».
- `### Seguito — `TICKER` [descrittiva]` — T+1…T+10 accanto alla mediana normale
  dell'asset. **Non è una previsione**: il segno del seguito non ha informazione
  (misurato: `quant_reazione.py replay`). `forecast_tracking.py` registra la tabella
  come descrittiva e **rifiuta `[previsione]`** su un titolo «Seguito».

Se lo stesso asset compare in due tabelle (secondo pool, sotto-campione), nella
seconda sostituisci `[descrittiva]` con `[scenario: nome-breve]`: il nome distingue
le righe nel ledger, altrimenti la scheda è segnalata come ambigua e non registrata.

Sotto i blocchi dell'asset di riferimento scrivi **una riga «In pratica: …»** con i
numeri della reazione (esempio nel runbook, «Stile e chiarezza» punto 4). Se non c'è
niente da dire, dillo in quella riga, con il numero. Non citare percentuali della
scorecard.

_Una tabella per ticker: non accorpare più asset o p25/p75 in una cella. Il parser
di registrazione controlla completezza, valori finiti, quartili e duplicati._

---

## Considerazioni qualitative

<!-- Sintesi narrativa: cosa ci dice questa notizia letta attraverso la lente
     della research correlata e del regime corrente. Tono DIDATTICO e accessibile:
     spiega i meccanismi causali (non solo gli esiti), linka le sigle al glossario
     comune invece di ridefinirle, interpreta i numeri dell'event study a parole
     (cfr. runbook §"Stile e chiarezza"). Nessun cap di lunghezza: la chiarezza
     viene prima della brevità. Materia prima per
     post LinkedIn. -->

---

## Caveat

<!-- Quali limiti metodologici applicare alla lettura di questa scheda.
     Ricordare: correlation ≠ causation; regime-dependence; campione limitato;
     se l'event study (quando ci sarà) è basato su N piccolo, flaggarlo qui. -->

---

## Provenance

- Generata da: Claude Code session (manual classification)
- Tool versions: pipeline_tools.py / build_catalog.py (project news_impact_pipeline)
- Catalog timestamp: {{CATALOG_TIMESTAMP}}

---

<!-- Non ridefinire sigle/ticker qui: vanno nel glossario comune
     (news_impact_pipeline/glossario.md), una volta sola per tutto il report.
     Se questa scheda usa un termine che lì non c'è ancora, aggiungilo tu —
     una riga, nella sezione più adatta, ordine alfabetico — invece di
     spiegarlo in questa scheda. -->

→ [Glossario di sigle e termini](#doc-glossario) (in fondo al report)

Se non esiste alcun pool utilizzabile, ometti le tabelle e scrivi `**Motivo astensione**: <ragione concreta>`. Una tabella malformata resta un errore anche con questo campo.
