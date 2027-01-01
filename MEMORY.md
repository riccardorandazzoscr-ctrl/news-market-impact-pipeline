# MEMORY — News-to-Market Impact Pipeline

Stato per filone, max 10 righe a filone, file sotto le 100 righe. Ciò che resta vero per sempre va in
`CLAUDE.md` o in `references/`. Ridotto il 16/12/2026 (originale lungo nella cronologia git e in
`~/Documents/Groningen/University/Courses/docs/memory-backup-2026-12-16/claude/`). ⚠ Le voci
"da verificare" sono del 2026-09/11 e non sono state riverificate a dicembre.

## Impianto generale

- **Stato** — tutte le fasi implementate: market data, knowledge base, classificazione dell'agente,
  event study "Opzione B", analisi giornaliera, report mensile, scorecard. Dal 15/09/2026 l'orchestrazione
  è su Claude Code: job launchd (elenco in `CLAUDE.md`), quelli con modello lanciano `claude -p` su Opus 5.6.
  ⚠ Non descrivere fasi come "da fare". Niente API key Anthropic.
- **Deciso (15/09)** — catena giornaliera a **sei fasi verificabili** (`stato_giornata.py`): il ritentativo
  riparte dalla prima incompleta e non richiama l'agente se mancano solo render o consegna. La verità è il
  disco; `_state.json` tiene solo impronta dell'input e ricevuta. I prezzi sono un cancello bloccante.
- **Deciso (15/10)** — il Mac non ha la rete alle 08:15: a `DONE` il brief lancia `attendi_rete.sh` →
  `update_market_data.py` → `run_daily_analysis.sh`; i job di calendario restano rete di sicurezza.
- **Deciso (16-17/10)** — briefing: prompt v3.2 solo web (Bigdata tolto: 196 crediti a run), fonti a livelli,
  90-150 parole a notizia. Job su Opus 5.6 (dal 22/12, prima 5.5), analisi su effort high dal 17/10.
- **Fatto (23/12)** — tutte le 7 proposte dell'audit: ritentativi, avvisi, connettori, sedute mancanti, `|z|`, copia su
  Drive (`references/copia_drive.md`), reazione nella scorecard, punti base. Chiave annuale attiva: scade a dicembre 2027. Il 24/12: confronto con date a caso (Monte Carlo) in schede e scorecard.
- **Da verificare** — catena in `logs/brief-*.log` (righe `CATENA:`); riuso schede su un ritentativo vero;
  costo su altri giorni (16/09: $3,10 per 20 notizie/2 schede). Vedi `references/routine_giornaliera.md`.

## Costo del run

- **Stato** — misura di agosto $27,9 a run (cache-read 85%, cresce col quadrato dei turni); registro in
  `news_impact_pipeline/logs/usage.csv` (un CSV per job con identità, stato e tentativo; un run fallito
  produce sempre una riga). `usage_report.py` dà $/scheda e $/giornata.
- **Deciso** — ridurre i byte riletti a ogni turno, non le operazioni; runbook con sezione "Economia del run".
  Glossario unico `glossario.md` reso una volta in fondo al report (fatto 11/09).
- **Aperto** — persistere le descrizioni degli episodi in `_episodes.yaml` (oggi il testo si butta).
- **Da verificare** — effetto del glossario sul costo su un run reale. Metodo: `references/economia_del_run.md`.

## Copertura asset

- **Stato** — G10 valutario completo dal 29/08; audit non reattivo (19/08, 29/08).
- **Deciso** — serve un audit quando la stessa classe di scarto si ripete in triage, non per il singolo caso.
  Prima di aggiungere un ETF si misura la correlazione: sopra ~0,85 è un duplicato.
- **Aperto** — rame LME (serve fonte non Comex) ed equipaggiamento di rete/turbine (`GRID` scartato, 0,80 con `SOXX`).
- **Cambi corretti (27/12)** — la chiusura era sfasata di un giorno; storico riscritto, schede e ledger vecchi no → `references/convenzioni_lettura_asset.md`
- Criteri e cronologia: `references/copertura_asset.md`

## Qualità delle previsioni

- **Stato** — revisione precisione applicata il 30/09; verifica con `news_impact_pipeline/run_tests.sh precisione`
  e `forecast_tracking.py audit`. Registrazione giornaliera prima della consegna, valori congelati anche pendenti.
- **Deciso** — analoghi stretti per default, senza ampliare per raggiungere N; conflitti direzionali esclusi;
  scorecard per uso/provenienza e asset/orizzonte con benchmark sugli stessi casi, niente semafori sul 50%.
- **Osservato (02/12)** — bande p25-p75 live sotto il nominale; allargarle è scartato
  (`references/esperimenti_scartati.md`). Con N≈8 domina il rumore. Numeri in `experiments/bande_larghezza/`.
- **In corso** — test in avanti `experiments/bande_larghezza/protocol-2.0.0.json` (righe dal 03/12/2026,
  una sola lettura con ≥40 giorni maturi); valutazione automatica con il task `verifica-test-bande-seguito`
  il **27/01/2027 09:30** (⚠ righe `=X` prima del 27/12: attese dalla serie sfasata, leggerle a parte). Le schede non cambiano finché il maintainer non decide.
- **Aperto** — coorti live mature; regimi strutturati e identità univoca delle release. Metodo:
  `references/leggere_lo_scorecard.md`

## Qualità delle etichette

- **Stato** — quarto livello `directions_declared` (29/08): 356 episodi con verso dichiarato (36,2%), 235 netti.
  Il 10/09 aggiunte `inflation_upside`/`inflation_downside` in `subtheme_taxonomy.yaml`.
- **Deciso** — il verso dichiarato a mano batte ogni euristica e cresce da solo; il verso è la **sorpresa**
  rispetto al già prezzato (23/09). Versi delle research nel registro `_direction_reviews.yaml` (11 research);
  le schede di agosto non si recuperano. Verso del *dato* macro = sotto-tema regex date-locale, non il formato.
- **Prossimo passo** — per `inflation_print` usare `--subtheme inflation_upside/downside` invece di `--direction`
  quando la domanda è sul dato. Meccanica: `references/etichette_date_locali.md`

## Laboratorio CPI

- **Stato** — archivio dal 2015 e calendario XNYS completi, aggiornati dal job `cpilab` (dal 17/10, ogni ora e
  all'accensione, recupera i rilasci persi); conteggi con `cpi_lab.py validate`, esiti con `replay` + `report`.
- **Deciso** — consenso solo «Median Forecast» MarketWatch da snapshot Wayback; dal settembre 2026 il calendario
  è Onclusive/Dow Jones: serie a sé, un fornitore per serie (`consensus_providers`).
- **Esiti (04/10)** — su `^GSPC` né il condizionato né gli analoghi battono il riferimento; su `IEF` la sorpresa
  indica il verso del giorno nel 59-66% dei casi, l'ampiezza no, nulla regge la correzione per 12 test;
  inversione a 5 sedute (protocollo 3.0.0) non sostenuta sul campione A (27/48, p=0,235).
- **Prossimo passo** — nessuno manuale: campione B a 30 rilasci (circa fine 2028); prossimo rilascio con
  `grep "prossimo rilascio" news_impact_pipeline/logs/cpilab.log | tail -1`. Metodo: `references/laboratorio_cpi.md`

## Quantitativo «reazione, non seguito» (Run 11)

- **Deciso (07/10)** — il segno del seguito T+h non ha informazione (~50%): **niente previsioni sul seguito**
  (il cancello |z|≥2 non batteva la regola cieca); protocollo 1.0.0 mai eseguito, 11e annullato.
- **Fatto (11/11)** — 11b-11d: `event_study.py --reaction` stampa reazione degli analoghi, di oggi e seguito
  `[descrittiva]`; il ledger rifiuta `[previsione]` sul seguito; template, runbook e prompt aggiornati,
  campo `seduta_reazione`, via la regola della 5-bis. Spec in `PIANO_REVISIONE_PIPELINE.md` (Run 11).
- **Da verificare (12/11)** — primo run col formato nuovo (blocchi incollati, `seduta_reazione`, nessuna
  quarantena, costo in `usage.csv`); poi decidere il numero di testa della scorecard.

## Cambio di contratto di Brent e margine di raffinazione (29/12)

- **Fatto** — variazioni di `BZ=F` e `CRACK_321` sullo stesso contratto, corrette in lettura. Metodo: `references/serie_derivate.md`.
- **Verificato (01/01/2027)** — primo cambio rilevato da solo: 31/12, Brent +7,13% (chiusura ufficiale +7%; grezza +3,79%), margine −4,9% (grezzo +6,9%). Benzina e gasolio quel giorno non erano ancora cambiati: il loro passaggio è atteso il 04/01.

## Sfruttare la knowledge base (dal 17/10)

- **Stato** — la KB si usa solo in modo reattivo (17/10: 10 studi su 36 non citati da un mese, 19 asset su 81
  assenti dalle ultime 90 schede). Strada 1 fatta: **anteprima settimanale** dal calendario (job `weeklypreview`,
  domenica 18:00, bozza LinkedIn in inglese). Spec e piano in `docs/superpowers/` (non committati).
- **Report della settimana passata (28/12)** — job `weeklyreport`, lunedì 10:30, spedito su Telegram; primo giro automatico
  il 04/01/2027. Spec in `docs/superpowers/specs/2026-12-28-report-settimanale-design.md`.
- **Deciso** — BCE e BoE hanno pool direzionali quasi vuoti: escono come lacune nell'anteprima.
- **Prossimo passo** — strada 2 (event study su tutti gli asset di una research in ogni scheda) e strada 3
  (tabelle delle research come fonte di verso per asset), ciascuna col suo design.
- **Pendente** — research «Spread BTP-Bund e OAT-Bund»: checklist del prompt
  `knowledge_base/_prompts/spread-btp-bund-crisi-italiane-bce.md` e sua cancellazione.
