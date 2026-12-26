# Fase 5 — Runbook orchestrazione giornaliera

Procedura che l'agente Claude esegue (manualmente o via `/schedule`) per
processare il morning briefing del giorno e produrre le schede di analisi.

## Input

- Briefing HTML in `~/Claude/mercati_finanza/morning brief/YYYY-MM-DD-morning-briefing.html`
  (N notizie: fino a 10 International e fino a 10 Economics & Finance, + 1 "One Thing to Watch").
- DB mercati in `market_data/market_data.db`.
  ⚠ **L'elenco degli asset NON è scritto qui.** L'unica fonte autorevole è
  `category_asset_map.yaml` (o `pipeline_tools.py list-categories`), che cresce nel
  tempo. Duplicarlo nel runbook lo rendeva stale — questo file ha detto "46 asset"
  fino al 2026-08-21, quando erano 66 — e la copia stale costringeva a rileggere
  comunque lo YAML ogni mattina. Leggi lo YAML **una volta sola** a inizio run, in
  fase di triage, e tienilo a mente per il resto della sessione.

  Le uniche regole di scelta asset che NON si deducono dallo YAML, e che quindi
  stanno qui:
  - **Attacchi/fermi di raffineria e terminali → `CRACK_321` e `HO=F`, non `BZ=F`.**
    Quegli shock colpiscono prodotti e margine; il greggio può perfino *scendere*
    (meno domanda di input) mentre il diesel sale.
  - **Sud-Est asiatico → i 7 proxy ASEAN**, non il solo `EEM`, troppo diluito.
  - **Se il DB risulta vuoto**: `bootstrap_market_data.py`; spread BTP-Bund via
    `fetch_daily_spread.py`, crack via `compute_crack_spread.py`.

## Output

- `~/Claude/mercati_finanza/daily_analysis/YYYY-MM-DD/_index.md` — digest di triage (tutte le N
  notizie con decisione ✅/✖ + motivazione + link alle schede).
- `~/Claude/mercati_finanza/daily_analysis/YYYY-MM-DD/news_NN.md` — una scheda completa per ogni
  notizia tenuta (subset triato: tipicamente 3-6/giorno).

## Economia del run (VINCOLANTE — leggi prima di iniziare)

Il costo di un run cresce **col quadrato del numero di turni**: ogni chiamata di
tool rilegge l'intero contesto accumulato, e il cache-read è l'85% della spesa.
Non si risparmia scrivendo di meno o peggio, si risparmia **facendo meno giri**.
Misure, cronologia degli interventi e proposte aperte:
[references/economia_del_run.md](../references/economia_del_run.md).

Tre regole, in ordine di impatto:

1. **Il CONTENUTO di ogni file lo scrivi UNA VOLTA SOLA, in un unico passaggio.**
   Questo non vieta lo scaffold deterministico (`new-card` crea `news_NN.md`
   pre-popolato di placeholder in un proprio passaggio, separato): vieta di
   rigenerare il corpo a pezzi, sezione per sezione, turno dopo turno. Prima di
   scrivere una scheda, **raccogli tutto**: pool di episodi potato, event study,
   research KB. Poi riempi lo scaffold con un solo
   Edit che sostituisce tutti i placeholder in blocco. Se dopo devi correggere,
   altro Edit chirurgico sulla stringa da cambiare — mai un heredoc che rigenera
   il corpo.
2. **Non rileggere ciò che hai appena scritto per certificarla tu.** Niente
   `cat`/`sed -n` sulla scheda che hai appena generato: se la scrittura non fosse
   riuscita avresti avuto un errore. Questo non vuol dire "nessuna verifica di
   contenuto" — quella esiste, mai a carico dell'agente che scrive: i guardiani
   strutturali a valle (`run_daily_analysis.sh`, le sei fasi di `stato_giornata.py`)
   controllano corrispondenza con le notizie in ingresso, esistenza delle schede e
   link, dopo che il run è finito.
3. **Non lanciare `--help`.** I flag che servono sono documentati sotto.

Nessuna di queste regole tocca il contenuto delle schede: stesso output, meno giri.

## Riferimento comandi (per non lanciare `--help`)

```bash
# 1. digest di triage → scaffold _index.md
venv/bin/python pipeline_tools.py digest --date AAAA-MM-GG [--force]

# 2. asset per tema · research KB correlate
venv/bin/python pipeline_tools.py assets <theme> [--level primary|secondary]
venv/bin/python pipeline_tools.py match --theme <t> --keyword <k> --asset <ticker>
venv/bin/python pipeline_tools.py list-categories

# 3. scaffold scheda (auto-numera news_NN.md)
venv/bin/python pipeline_tools.py new-card --date AAAA-MM-GG --slug <slug> \
  --title "<titolo>" --source "Morning Briefing AAAA-MM-GG" --theme <theme> \
  --sub-theme <tok> --sentiment <hawkish|dovish|bullish|bearish|risk-on|risk-off|neutral> \
  --confidence <low|medium|high> --horizon "<es. 1-5 giorni>" --text "<testo notizia>"
#   --sub-theme è ripetibile.

# 4. pool di analoghi dalla libreria
venv/bin/python analogues.py find --theme <t> [--subtheme <tok>]... \
  [--direction pos|neg|neutral --direction-reference TICKER] \
  [--before AAAA-MM-GG] [--min-n N] [--max-pool N] \
  [--match-all] [--since AAAA-MM-GG] [--allow-fallback]
#   --subtheme ripetibile · --max-pool default 30 (0 = nessun tetto)
#   --min-n = avviso di campione piccolo; filtro stretto salvo --allow-fallback
#   --match-all = più --subtheme in INTERSEZIONE (default: unione). Obbligatorio
#     quando uno dei token è GEOGRAFICO (eurozone_release, japan_release,
#     britain_release): in unione il token geografico non filtra nulla e il pool
#     si riempie di release di altre aree. Leggi sempre la nota su stderr: se
#     dichiara il degrado "a livello di documento", l'intersezione NON è garantita.
venv/bin/python analogues.py labels --theme <t>    # copertura per token
venv/bin/python analogues.py stats                 # adozione blocchi dichiarati

# 5. event study — formato delle schede: reazione, reazione di oggi, seguito
venv/bin/python event_study.py --ticker 'T1,T2' --events <date CSV> \
  --windows 1,3,5,10 --as-of AAAA-MM-GG --reaction \
  [--direction pos|neg --direction-reference TICKER] [--reaction-session AAAA-MM-GG] [--no-adj]
#   --reaction stampa per ogni ticker i tre blocchi da incollare com'è nella scheda.
#   --direction/--direction-reference: gli stessi del find → quota di reazioni nel
#     verso dichiarato (solo sull'asset di riferimento).
#   --reaction-session: il campo seduta_reazione della scheda; omettilo se è vuoto.
# 5b. tabella classica con una riga per episodio: SOLO per potare il pool o cacciare
#     outlier, non si incolla nelle schede.
venv/bin/python event_study.py --ticker 'T1' --events <date CSV> --as-of AAAA-MM-GG --markdown --detail
```

## Procedura (tutti i comandi dalla dir `news_impact_pipeline/`)

1. **Parse + scaffold triage.** `pipeline_tools.py digest --date AAAA-MM-GG`
   (comandi e flag: sezione "Riferimento comandi" sopra).

2. **Triage.** Leggi `_index.md`. Per ognuna delle N notizie decidi:
   - ✅ **tieni** se (a) mappa su uno degli asset dell'universo corrente in DB —
     **verifica in `category_asset_map.yaml`, NON a memoria** (letto una volta sola,
     qui in fase di triage) — *e* (b) esiste un
     analogo storico plausibile (stesso theme/sub-theme, direzione sentiment,
     regime confrontabile).
   - ✖ **scarta** altrimenti (geopolitica senza trasmissione asset; corporate su
     ticker non in DB; structural_themes fuori finestra; movimento di mercato non
     riconducibile a uno shock-notizia discreto). Scrivi sempre 1 riga di motivo.
   - **Consolida** notizie sullo stesso tema in un'unica scheda (es. più item
     sull'energia → un solo `news_NN.md`), linkando tutte le righe a quella scheda.
   Compila le colonne Decisione / Motivazione / Scheda della tabella via Edit.

3. **Per ogni notizia tenuta**, esegui il flusso Fasi 3-4 nell'ordine
   `assets` → `match` → `new-card` → `analogues find` → `event_study` (sintassi
   nella sezione "Riferimento comandi").

   ⚠ **Raccogli PRIMA, scrivi DOPO.** Esegui tutti e cinque i comandi, decidi la
   potatura del pool, poi scrivi la scheda **in un solo passaggio**. Non scrivere
   una sezione per volta: è la causa n.1 del costo del run (vedi "Economia del run").

   ⚠ **Correzioni dei giorni precedenti.** Prima del primo `find`, una sola volta per run:
   ```bash
   grep -H "verifica successiva" $(ls ../daily_analysis/20*/_index.md | tail -14)
   ```
   Sono le lacune che una sessione successiva ha verificato e trovato **mal diagnosticate**
   (pool che esisteva con un altro verso o un altro ticker di riferimento). Se una riguarda
   il tema di una scheda di oggi, usa il pool che indica e non riannotare la stessa lacuna.
   Regola del 2026-10-28: il 27/10 la correzione sul voto israeliano (`--direction neutral`,
   non `pos`) era scritta in `_index.md`, ma il run del 28/10 non la leggeva e ha ripetuto
   l'errore.

   Il `find` recupera gli **episodi storici analoghi dalla libreria** (Opzione B —
   pool ampio invece di 5 a mano), filtrando per sotto-tema, **direzione** e con il
   **no-look-ahead** (`--before` = la data della notizia).
   **Passa SEMPRE `--direction` e `--direction-reference TICKER`** e, sui temi a pool largo (`geopolitical`,
   `commodity_energy`), **anche `--subtheme`**: senza filtri il pool si gonfia e
   diluisce il segnale (scorecard W28→W30: IC eroso proprio su quei temi). La libreria
   applica già un **tetto di recency** (default: 30 episodi più recenti, non una garanzia di regime
   confrontabile; regolabile con `--max-pool`), ma i filtri restano la prima difesa.

   I token di `--subtheme` sono quelli canonici di `subtheme_taxonomy.yaml`.
   Il CLI usa soltanto etichette date-locali: un sotto-tema richiesto resta un
   vincolo anche sotto `--min-n`. Più token sono in unione salvo `--match-all`:
   usa l'intersezione per famiglia + geografia e per requisiti tutti necessari.
   `--min-n` segnala campione piccolo, non impone di raggiungerlo. Non rimuovere
   un vincolo e non aggiungere date soltanto per aumentare N. Eventi manuali
   sono ammessi solo con fonte e motivazione verificabili, stessi vincoli.
   La data di una riunione Fed, BCE o BoJ scritta a mano si controlla in
   `calendari_riunioni.yaml` (data della decisione), mai a memoria: a giugno-settembre 2026
   24 righe di scheda mettevano riunioni BoJ e BCE nei giorni FOMC.
   `--allow-fallback` abilita il vecchio allargamento solo per un confronto
   dichiarato come tale nella scheda. Annota il motivo del vuoto:
   famiglia, geografia, sorpresa, riferimento, regime o prezzi mancanti.

   Il regime deve influire sulla selezione: controlla i singoli episodi prima
   del calcolo, escludi quelli incompatibili e documenta la regola usata.
   `--since AAAA-MM-GG` permette di limitare alla fase temporale scelta dalla KB;
   un intervallo di date o i 30 eventi più recenti non provano equivalenza economica.
   Se non resta un campione confrontabile si dichiara astensione. Non inventare etichette di regime dai rendimenti.

   Passa **sempre `--as-of DATA_ANALISI` a `event_study.py`**, anche nei rilanci
   storici: usa solo chiusure anteriori a quel giorno ed esclude per ogni
   orizzonte gli esiti ancora immaturi. Non prova la disponibilità all'epoca
   delle etichette: anche le fonti degli episodi devono essere contemporanee.

   **Reazione, non seguito (dal 2026-11-12).** Lancia `event_study.py` con `--reaction`
   (comando 5): per ogni ticker stampa tre blocchi che incolli **com'è** — reazione
   degli analoghi nella seduta della notizia, reazione di oggi, seguito T+1…T+10
   accanto al comportamento normale dell'asset. L'informazione di una notizia sta
   nella seduta in cui esce; sul seguito il segno storico vale quanto una moneta
   (misura rieseguibile: `quant_reazione.py replay`). Per questo la tabella del
   seguito è sempre `[descrittiva]` e non ci si costruisce una direzione attesa.

   **`seduta_reazione`.** Nella Classificazione scrivi la seduta, già chiusa prima
   della data analisi, in cui i mercati hanno reagito alla notizia (di solito ieri)
   e passala a `--reaction-session`. Lasciala vuota — e ometti il flag — se l'evento
   è in calendario, in corso o uscito a mercati chiusi: in quel caso il blocco
   «Reazione degli analoghi» è la distribuzione attesa della reazione (con due pool,
   `--direction pos` e `neg`, i due rami «se sopra le attese / se sotto»). Se il
   blocco «Reazione di oggi» dice «non ancora disponibile», quell'asset non aveva
   una chiusura in quella seduta: non sostituirla con un'altra data. Se dice «non
   calcolabile», alla fonte manca la seduta prima: riporta la frase com'è e non
   calcolare il numero a mano, coprirebbe due sedute.

   **Riga «Con date a caso».** Sotto la tabella degli analoghi il tool stampa quante volte
   su 100 altrettante sedute pescate a caso, stesso asset e stesso periodo, si muovono
   altrettanto. Incollala com'è e tienine conto nel testo: con «non distinguibile dal caso»
   non scrivere che la notizia muove quell'asset, scrivi che gli episodi non lo mostrano
   (con pochi episodi può essere solo il campione piccolo). Con «episodi insoliti» parli
   degli episodi passati, non della forza attesa oggi (e molti sono negli studi proprio
   perché quel giorno il mercato si mosse). ⚠ **Non serve a scegliere, potare o
   rifare il pool, né a scartare una scheda**: cambiare le date finché il numero scende
   lo rende falso. Il pool si decide prima, sul contenuto degli episodi.

   Se devi potare il pool o capire un outlier, usa il comando 5b. Poi scrivi la
   scheda **completa in un passaggio** — blocchi e sezioni qualitative insieme
   (motivazione classificazione, asset, regime, episodi+motivazione, lettura
   sintetica, caveat). Se min(N) < 10 → la scheda riporta già "INDICATIVE ONLY".

   **Convenzione Verso dal 2026-09-13.** Passa `--direction-reference TICKER`
   insieme a `--direction`. Il verso indica la pressione sul prezzo dell'asset
   di riferimento (pos rialzo, neg ribasso, neutral nessuna pressione), basata sul
   meccanismo noto all'evento, mai sul rendimento successivo. Per bond: prezzo,
   non yield; per FX: quotazione del ticker. Non significa evento buono/cattivo.
   La scheda deve contenere nella classificazione la riga
   ``| `direction_reference` | BZ=F |`` con il ticker scelto per tutti i suoi episodi.
   Compila `Data | Verso | Meccanismo | Descrizione` come nel template.
   `find` usa esclusivamente dichiarazioni con quel riferimento; esclude versi
   conflittuali e dichiarazioni legacy prive di riferimento, conservando le fonti
   in libreria. Nessun fallback direzionale, neppure sotto `--min-n`.
   Senza riferimento il risultato è vuoto con diagnostica esplicita. Con campione
   insufficiente integra episodi verificati a mano e dichiara N; non reinterpretare
   automaticamente le etichette legacy. Il registro
   `knowledge_base/_direction_reviews.yaml` conserva scheda d'origine, asset e
   motivazione. Il `build` incorpora anche i veti: una data dubbia resta esclusa
   pur se una scheda recente le attribuiva un verso. Quali temi hanno già una
   revisione (cresce col recupero delle research): comando in
   [references/etichette_date_locali.md](../references/etichette_date_locali.md), non
   un elenco fisso qui — è già stato sbagliato una volta.
   Per confrontare altri asset puoi usare lo stesso evento, ma non attribuire loro
   il verso del riferimento senza una classificazione separata.

   ⚠ **Dichiara la geografia sulle release non americane**: se l'episodio è un dato
   o una decisione dell'**area euro** o del **Regno Unito**, metti
   `eurozone_release` / `britain_release` fra i meccanismi. L'euristica sul testo
   produce falsi positivi (dettaglio e caso reale:
   [references/etichette_date_locali.md](../references/etichette_date_locali.md)):
   **solo il campo dichiarato è affidabile**.

   **Nella prosa, nomina comunque il VERSO e il MECCANISMO, non solo il fatto.** La
   libreria costruisce le etichette date-locali dal testo *attorno alla data*: se
   la riga dice solo «2017-12-22 — Trump firma il TCJA», l'episodio nasce senza
   etichetta di canale. Scrivendo «…TCJA: espansione fiscale non finanziata →
   premio a termine» l'episodio diventa pescabile (caso reale — `term_premium`:
   [references/etichette_date_locali.md](../references/etichette_date_locali.md)).

   ⚠ **Segno misto sui bond.** `^TNX` e `^TYX` sono **rendimenti** (salgono nel
   selloff); `IGLT.L`, `1482.T`, `VGB.AX`, `EXX6.DE`, `IEF` sono **prezzi** (scendono
   nel selloff). In un selloff globale la tabella mostra i primi positivi e i secondi
   negativi: è coerenza, non divergenza — va detto esplicitamente nella scheda.

   ⚠ **Rendimenti e spread in punti base.** Su `^TNX`, `^FVX`, `^TYX` e sugli spread
   sovrani il tool stampa la reazione già in punti base (`bp`), e sotto il «Seguito» la
   mediana in bp. Nella prosa usa quei numeri: non convertire a mano le percentuali della
   tabella «Seguito», si gonfiano per gli episodi partiti da tassi bassi.

4. **Sintesi di sessione.** In coda a `_index.md`, compila la sezione "Sintesi di
   sessione": temi dominanti del giorno, letture trasversali, lacune KB emerse.

   **Se emerge una lacuna di Knowledge Base: descrivila in `_index.md` e basta.**
   Nel run giornaliero **non** si scrive la research e **non** si scrive nemmeno il
   prompt di deep research. La lacuna va solo annotata in "Lacune emerse", con
   abbastanza dettaglio da poterci tornare (tema canonico, asset coinvolti, perché
   il pool attuale non basta, quante volte è già ricorsa). Prima di scrivere «0 episodi»
   o «senza riferimento», prova il `find` anche con gli altri ticker della stessa classe
   (es. `^FVX` oltre a `^TNX`) e con `--direction neutral`: le revisioni dichiarano il
   verso su un solo ticker.

   **Etichetta fissa (dal 2026-11-01).** Ogni lacuna chiude la sua riga con
   `` `#lacuna <slug> tipo=studio|verso|asset tema=<tema> sotto=<tok,tok> rif=<ticker>` ``,
   e la riga di triage ✖ che ne dipende cita `` `#lacuna <slug>` ``. Prima di inventare
   uno slug, **una volta per run** `venv/bin/python lacune.py`: se la lacuna c'è già, riusa
   il suo slug (è così che si contano le ricorrenze). Il tipo decide chi la chiude:
   `verso` = gli episodi ci sono ma senza verso su `rif` (si chiude col registro dei versi,
   non con una research), `studio` = mancano gli episodi, `asset` = manca il ticker.
   Una lacuna colmata riceve `` `#lacuna <slug> stato=chiusa` `` sulla riga che lo dice.

   Una lacuna verificata in seguito, in sessione interattiva, si corregge sotto la riga
   originale con il marcatore `*Correzione (verifica successiva): …*` (o `*Precisazione
   (verifica successiva): …*`), **su una sola riga**: è ciò che il `grep` del passo 3 raccoglie.

   Il prompt in `knowledge_base/_prompts/` si scrive **solo se il maintainer lo chiede
   esplicitamente**, in una sessione interattiva. Regola corretta il 2026-08-18:
   la versione precedente lo rendeva un passo automatico del run giornaliero e la
   cartella si riempiva da sola. Convenzioni: `_prompts/README.md`.

5. **Audit e registrazione.** Prima della consegna:
   ```bash
   venv/bin/python forecast_tracking.py register --date YYYY-MM-DD
   ```
   Il wrapper lo esegue dopo Claude, senza un altro turno del modello. In sessione
   manuale eseguilo dopo aver completato le schede. Una tabella ambigua esclude
   la sua scheda dal ledger (le altre si registrano, il report parte comunque con
   un avviso): correggi il formato, senza modificare statistiche per superare il
   controllo, poi rilancia `register`. I risultati registrati restano congelati anche prima della
   maturazione; correzioni successive sono segnalate, non sostituiscono l'originale.

6. **Render HTML.** Genera la versione sfogliabile nel browser:
   ```bash
   venv/bin/python render_report.py --date YYYY-MM-DD
   ```
   Produce `daily_analysis/YYYY-MM-DD/report.html` (indice + tutte le schede +
   glossario comune in fondo, da `glossario.md`, in un'unica pagina). Nel job
   automatico questo passo è eseguito dal wrapper dopo Claude, quindi non serve
   farlo a mano lì.

## Note metodologiche (vincolanti — cfr. CLAUDE.md e Design Doc §7)

- Riporta SEMPRE N accanto alle statistiche; N<10 → "indicative only".
- **Nessuna previsione sul seguito** (deciso dal maintainer il 2026-10-07, in vigore
  nelle schede dal 2026-11-12). La tabella «Seguito» è descrittiva: non trarne una
  direzione attesa e non citare percentuali della scorecard nelle schede. Quello che
  la scheda può dire con i numeri è: quanto si muove di solito l'asset il giorno di
  una notizia così, quanto si è già mosso stavolta, e che il seguito non si distingue
  dal comportamento normale. Le Considerazioni qualitative spiegano il meccanismo e
  non contraddicono i blocchi senza dirlo. Un secondo pool dello stesso asset va
  marcato `[scenario: nome]` (dettagli nel template, sezione Risultati).
  Conserva anche le astensioni nella sintesi con il motivo, per misurare la copertura.
- Selezione analoghi: solo info disponibile alla data dell'episodio (no look-ahead).
- La segmentazione per regime è la difesa principale contro il mixing di contesti
  macro strutturalmente diversi: dichiara sempre se gli analoghi appartengono a
  regimi differenti.
- Nessun indicatore (rendimenti, vol, medie) è persistito: tutto calcolato on-the-fly.

## Stile e chiarezza (VINCOLANTE — vale per le schede e per la sintesi)

Il lettore è competente di finanza ma **in apprendimento**: non dà per scontate le
sigle né i meccanismi (per le sigle, vedi la regola sul glossario comune sotto).
Meglio una scheda più lunga e limpida che una corta e criptica. La lunghezza non è
un problema; l'oscurità sì. Regole:

1. **Non ridefinire una sigla/ticker/termine dentro la scheda: linka il glossario
   comune.** Vale per dati macro, strumenti di policy e ticker (`CPI`, `NFP`, `TPI`,
   `^TNX`, `BTP_BUND_SPREAD`, ecc.). Ogni scheda chiude con
   `→ [Glossario di sigle e termini](#doc-glossario)`, reso una volta sola in fondo
   al report da `render_report.py`. **Se il termine che ti serve non c'è ancora nel
   glossario** (`glossario.md`), aggiungilo lì — una riga, nella sezione più adatta,
   ordine alfabetico — invece di spiegarlo inline: così la prossima scheda lo trova
   già pronto e non lo riscrive. Stessa regola già in `news_card_template.md`; tiene
   bassi i byte riscritti a ogni turno (vedi "Economia del run" sotto).

2. **Spiega il meccanismo, non solo l'esito.** Invece di "ECB hawkish → equity giù",
   scrivi *perché*: "se la banca centrale alza i tassi, indebitarsi costa di più,
   gli utili futuri delle aziende valgono meno se scontati a tassi più alti, e quindi
   i prezzi azionari tendono a scendere". Una frase di catena causale per ogni nesso
   non ovvio.

3. **Non dare per scontato il contesto.** Se citi un episodio storico (es. "l'errore
   di Trichet del 2011"), aggiungi mezza riga su cosa fu e perché è rilevante.

4. **Interpreta i numeri dell'event study a parole.** Sotto i blocchi dell'asset di
   riferimento, una riga del tipo: "In pratica: nei 13 episodi simili il Brent si è
   mosso di +2,2% nel giorno della notizia, 9 volte su 13 nel verso atteso; ieri ha
   fatto +2,8%, più degli analoghi → la notizia è già nei prezzi. Sul seguito il pool
   non si distingue dal normale." Se non c'è niente da dire, dillo in quella riga con
   il numero. Ricorda sempre cosa significano la reazione (seduta della notizia contro
   la chiusura precedente), T+1/T+5/T+10 (giorni di borsa dopo), la mediana, e perché
   N piccolo = indicativo.

5. **Tono**: didattico, non accademico. Frasi piane. Va benissimo una parentesi
   esplicativa in più. Evita il gergo non spiegato e le catene di sigle senza link
   al glossario.

## Prompt suggerito per la routine `/schedule`

> Processa il morning briefing di oggi seguendo
> `~/Claude/mercati_finanza/news_impact_pipeline/PHASE5_RUNBOOK.md`: genera il digest di triage,
> tria tutte le notizie presenti (subset triato), e produci una scheda di event study completa
> per ciascuna notizia tenuta in `~/Claude/mercati_finanza/daily_analysis/<oggi>/`. Se il DB mercati
> è vuoto, ricostruiscilo prima con bootstrap + spread daily (MAI le serie FRED mensili,
> vedi `references/quando_si_rompe.md`). **Rispetta la sezione "Stile e chiarezza" del
> runbook: linka le sigle al glossario comune (aggiungendo lì quelle nuove), spiega i
> meccanismi causali, interpreta i numeri a parole — preferisci la chiarezza alla
> brevità.** Riporta in chat un riepilogo: quante notizie tenute/scartate e i temi
> delle schede prodotte.

Se non esiste alcun pool utilizzabile, ometti le tabelle e scrivi `**Motivo astensione**: <ragione concreta>`. Una tabella malformata resta un errore anche con questo campo.
