# Routine giornaliera — esecuzione locale su Claude Code

Tutto gira in locale su questo Mac, via `launchd`. Non serve nessuna app aperta:
basta che il Mac sia sveglio. Se era spento all'ora prevista, `launchd` coalizza
l'evento e lo esegue al risveglio — gli script sono idempotenti, quindi un run
in ritardo non produce doppioni.

I job che usano un modello lanciano `claude -p` **headless** con
`--permission-mode bypassPermissions`. Nessuna API key: l'autenticazione è quella
dell'abbonamento Claude (vedi [Accesso](#accesso-e-chiave-lunga)).

| Fase | Orario Europe/Rome | Job launchd | Script | Modello |
|---|---|---|---|---|
| Morning briefing | 07:40, ritentativi 08:20, 09:00, 10:00 e 12:00 | `…newsimpact.brief` | `run_morning_brief.sh` | Opus 5.6, effort medium (ricerca web) |
| Prezzi | 08:00 ogni giorno | `…newsimpact.marketdata-update` | `update_market_data.py` | Nessuno: Python deterministico |
| Analisi | 08:15, ritentativi 09:15 e 10:15 | `…newsimpact.daily` | `run_daily_analysis.sh` | Opus 5.6, effort high |
| Indicizzazione KB | a ogni modifica di `knowledge_base/` | `…newsimpact.indexkb` | `index_studies.sh` | Opus 5.6 |
| Rianalisi dopo una research | subito dopo l'indicizzazione di uno studio nuovo, se la giornata è già consegnata | `…newsimpact.indexkb` | `run_rianalisi_kb.sh` | Opus 5.6, effort high |
| Rianalisi dopo una revisione dei versi | subito dopo `recupero.py promuovi`, se la giornata è già consegnata | nessuno: la lancia `recupero.py` | `run_rianalisi_kb.sh --versi` | Opus 5.6, effort high |
| Scorecard | Lunedì 09:00 | `…newsimpact.scorecard` | `run_scorecard.sh` | Nessuno: Python deterministico |
| Strategia mensile | Giorno 1, 09:30 | `…newsimpact.monthly` | `run_monthly_report.sh` | Opus 5.6 |
| Laboratorio CPI | ogni ora e all'accensione, dopo aver atteso la rete (agisce solo se manca un rilascio) | `…newsimpact.cpilab` | `cpi_lab_auto.py run` | Nessuno: Python deterministico |
| Anteprima settimanale | domenica dalle 18:00 (ripresa lunedì e martedì a Mac spento); gira ogni ora e all'accensione, a vuoto fuori finestra | `…newsimpact.weeklypreview` | `run_weekly_preview.sh` | Opus 5.6, solo per commento e bozze LinkedIn |
| Report della settimana passata | lunedì 10:30, dopo l'analisi del giorno (l'aspetta fino alle 14); ripresa martedì e mercoledì a Mac spento | `…newsimpact.weeklyreport` | `run_weekly_report.sh` | Opus 5.6, effort high, solo per il testo |

**La catena (dal 2026-10-15).** Appena il brief ha scritto `DONE`, `run_morning_brief.sh` prosegue
da solo: `attendi_rete.sh` (aspetta che l'API risponda, tetto 900 s), poi `update_market_data.py`, poi
`run_daily_analysis.sh`. Il motivo: dal 12/10 il Mac non aveva la rete alle 08:15 e il run falliva con
`ENOTFOUND`; subito dopo il brief la rete c'è. Le righe di calendario della tabella (08:00, 08:15, 09:15,
10:15) restano come rete di sicurezza e sono idempotenti. La catena si salta se il brief non è stato prodotto
o se si rilancia una data passata; `CATENA=0` la spegne. Anche `run_daily_analysis.sh` chiama
`attendi_rete.sh` prima di lanciare Claude. Nel log del brief: righe `CATENA:`.

**Il brief riprova da solo (dal 2026-12-23).** Prima di lanciare il modello aspetta la rete
(`attendi_rete.sh`, tetto 900 s) e, se fallisce, riparte all'orario dopo: con il briefing già pubblicato
esce subito. Quando riesce, anche a mezzogiorno, lancia la catena come sempre.

Il job `daily` non ha più `WatchPaths` (tolto il 2026-11-12): scattava al primo salvataggio del
file, mentre il modello del brief lo ritoccava ancora, e l'analisi lavorava su un testo poi cambiato.
Ora l'analisi parte solo quando il brief ha finito: la catena sopra, che toglie il lock del brief
(`logs/.lock_brief`) prima di lanciarla. Se un run di calendario trova quel lock (più giovane di 45
minuti) esce con `ATTESA: briefing ancora in lavorazione`. I ritentativi delle 09:15 e 10:15 coprono
il run **fallito a metà**. Entrambi escono subito se la giornata è già conclusa, e altrimenti
riprendono dalla **prima fase incompleta**: se mancano solo il report o l'invio
non richiamano l'agente. A che punto sia una giornata lo dice
`stato_giornata.py --date AAAA-MM-GG` (tabella delle sei fasi in
[quando_si_rompe.md](quando_si_rompe.md)).

Eccezione (dal 2026-10-28): una giornata già consegnata completa, con lo stesso briefing,
**non si rispedisce** anche se dopo l'invio `_index.md` o il report sono stati corretti a
mano. Senza questa regola ogni correzione manuale (o un trigger spurio, come l'apertura di un
brief quando c'era `WatchPaths`) rispediva su Telegram.
Per rispedire apposta: `REINVIA=1 news_impact_pipeline/run_daily_analysis.sh AAAA-MM-GG`.

⚠ Il brief delle 07:40 può far scattare l'analisi **prima** dell'aggiornamento
prezzi delle 08:00. Prima delle 08:30 quel run esce in silenzio (`ATTESA:` nel
log) e lascia fare a quello di calendario; dopo, i prezzi mancanti sono un
guasto e il run si ferma con un allarme invece di analizzare su dati vecchi.

Il brief segue `news_impact_pipeline/news_research_prompt.md` (lo script estrae
il blocco fra `=== PROMPT START/END ===`, non ne tiene una copia propria);
l'analisi segue `PHASE5_RUNBOOK.md`; il mensile `PHASE6_RUNBOOK.md`.

⚠ **Un solo scrittore del briefing.** Dal 22/09 al 16/10/2026 una seconda routine scriveva
nella stessa cartella alle 07:40: il vecchio task Cowork `daily-morning-briefing` (Sonnet,
copia propria e vecchia del prompt), che l'app aveva migrato da sola a routine remota
(`trig_01QzsVxe7SN16s8qcR7TejJu`, legata a Claude Desktop di questo Mac) mentre Cowork lo
mostrava "disabilitato". Finiva in ~2 minuti, quindi dal 1/10 pubblicava sempre lei e il job
scartava la propria bozza ("another run wrote…" nel log del brief). Spenta il 16/10. Se quella
frase ricompare nel log, cercare un altro produttore fra le routine claude.ai
(`RemoteTrigger list`) prima di toccare lo script.

## Report della settimana (dal 2026-12-28)

`weekly_report.py` calcola numeri, grafici e reazioni; il modello scrive solo `testo.md` ed `etichette.json`
seguendo `weekly_report_prompt.md` (tono e struttura si cambiano lì). Il controllo sulle cifre dice che un
numero **esiste** nelle fonti, non che sia usato bene: ferma quelli inventati, non un numero vero al posto
sbagliato. Tre tentativi, poi avviso; con il report pronto si ritenta solo l'invio. Il grafico degli spread esce
solo se sono aggiornati alla settimana ([serie_derivate.md](serie_derivate.md)).

```bash
INVIO=0 news_impact_pipeline/run_weekly_report.sh 2026-12-21   # un lunedì; INVIO=0 non spedisce
```

Per rifarne uno: cancellare prima `report.html` e `_inviato` dalla cartella della settimana.

## Accesso e chiave lunga

Il login normale (`claude auth login`) scade e nei job headless a volte non si rinnova: fra ottobre e
dicembre 2026 è successo quattro volte. Il rimedio è una chiave che dura **un anno**, legata
all'abbonamento e non a una API key. La genera Riccardo dal suo Terminale e sta in `~/Claude/.env`, alla
riga `CLAUDE_CODE_OAUTH_TOKEN=`: mai in un plist né nel repo, che è pubblico.

```bash
claude setup-token
```

```bash
read -rs "T?Incolla la chiave e premi Invio: "; echo; if [[ -n "$T" ]]; then print -r -- "CLAUDE_CODE_OAUTH_TOKEN=$T" >> ~/Claude/.env && chmod 600 ~/Claude/.env && echo "chiave salvata"; else echo "niente da salvare"; fi; unset T
```

```bash
K=$(grep '^CLAUDE_CODE_OAUTH_TOKEN=' ~/Claude/.env | tail -1 | cut -d= -f2-); if [[ -n "$K" ]]; then CLAUDE_CODE_OAUTH_TOKEN="$K" claude -p "Rispondi solo: la chiave funziona" --model haiku; else echo "chiave assente"; fi; unset K
```

Se la prova fallisce, di solito la chiave è stata copiata a metà perché nel Terminale andava a capo: allargare
la finestra e rifare i tre passi. Vale l'ultima riga scritta, quindi il rinnovo è lo stesso comando. Con la chiave i connettori di claude.ai
non si vedono. Per questo **tutti i job la usano sempre, tranne il brief**, che prova prima il login
normale (gli serve Gmail per le newsletter FT) e passa alla chiave solo se il login è rifiutato: quel
giorno il briefing esce senza FT e arriva un avviso. Senza chiave tutto funziona come prima.

## Cosa possono toccare i job

`bypassPermissions` significa che nessuno chiede conferma, quindi si toglie a monte ciò che non serve
(dal 2026-12-23). Analisi, rianalisi, indice, mensile e settimanale girano con `--strict-mcp-config`:
zero connettori. Il brief legge pagine web qualsiasi e può usare solo la **ricerca e la lettura di Gmail**
(`SOLO_GMAIL` in `run_morning_brief.sh`): è un elenco dei permessi, quindi un connettore aggiunto domani
resta fuori da solo. Lo tengono fermo `tests/test_no_advisor.py` e `tests/test_morning_brief.sh`.

## Mac sveglio e avvisi

`comune.sh`, caricato da tutti i job in shell, tiene sveglio il Mac finché il job lavora (`caffeinate`).
Non basta a **coperchio chiuso**, e non sveglia un Mac che dorme già. La sua funzione `avvisa` manda ogni
blocco sul Mac **e su Telegram**, lo stesso testo una volta al giorno (registro: `logs/avvisi_inviati.txt`).
Quello del brief dice se il job riprova da solo; se fallisce anche alle 12:00 ne arriva uno definitivo.

## Rianalisi dopo una research (dal 2026-11-01)

Quando una research entra nel catalogo **dopo** la consegna del mattino, `index_studies.sh`
lancia `run_rianalisi_kb.sh` con gli studi nuovi (non con quelli solo corretti). La domanda:
che cosa avrebbe scritto il run del mattino se lo studio fosse già esistito? Quindi:

- **dati fermi al brief**: il run del mattino salva una copia dei prezzi in
  `market_data/_mattino/AAAA-MM-GG.db` (ne restano 7) e in `daily_analysis/<giorno>/_mattino.json`
  la scorecard più recente in quel momento. La rianalisi legge i prezzi da lì (`NEWSIMPACT_DB`),
  gira senza web né MCP e usa solo il brief del mattino;
- **perimetro**: solo le notizie di oggi che lo studio serve. Una riga scartata per lacuna
  diventa una scheda, una scheda esistente si rifà nello stesso file; il resto non si tocca;
- **ledger**: `forecast_tracking.py register --revisione revHHMM`. L'originale resta congelato
  (la sua versione è in `_forecast_sources/`); la scheda rifatta entra come scenario
  `<scenario>@revHHMM`, provenienza `rianalisi_kb`, fuori dalle metriche per asset e
  confrontata col mattino nella sezione 0-ter della scorecard;
- **Telegram**: un messaggio breve con le schede nuove o rifatte, non il report rispedito.

Solo la giornata in corso. Esce senza fare nulla se la giornata non è consegnata (lo studio lo
userà il run normale) o se manca la fotografia del mattino. Log: `logs/rianalisi-AAAA-MM-GG.log`.
A mano: `news_impact_pipeline/run_rianalisi_kb.sh "<source_file dello studio>"`.
Il backstop del run giornaliero chiama `index_studies.sh` con `RIANALISI=0`.

**Dopo una revisione dei versi (dal 2026-11-03).** `recupero.py promuovi` lancia in background
`run_rianalisi_kb.sh --versi <proposta>`, con gli stessi dati fermi al brief, lo stesso ledger e
lo stesso Telegram. Cambia il perimetro, che decide lo script e non l'agente
(`recupero.py schede <giornata> <proposta>`): le schede di oggi con il `primary_theme` di una
voce promossa che ne citano l'asset. In quelle si rilanciano i `find`; se il pool non cambia la
scheda resta com'è, se cambia si aggiornano solo pool, N, potature, event study e lettura.
`RIANALISI=0 recupero.py promuovi …` la spegne. A mano:
`news_impact_pipeline/run_rianalisi_kb.sh --versi "knowledge_base/_recupero/<proposta>.yaml"`.

## I plist stanno in due posti

La copia **versionata** è in `news_impact_pipeline/launchd/`. La copia **viva**,
quella che `launchd` legge davvero, è in `~/Library/LaunchAgents/`.
Modificare la prima non ha alcun effetto finché non la copi e ricarichi il job:

```bash
cp news_impact_pipeline/launchd/com.riccardo.newsimpact.daily.plist ~/Library/LaunchAgents/
launchctl bootout gui/$(id -u)/com.riccardo.newsimpact.daily 2>/dev/null
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.riccardo.newsimpact.daily.plist
```

## Verifiche operative

Dalla cartella `/Users/riccardo/Claude/mercati_finanza`:

```bash
claude --version                                        # la CLI c'è
launchctl list | grep newsimpact                        # i 9 job sono caricati
tail -30 news_impact_pipeline/logs/brief-$(date +%F).log # il brief è uscito?
tail -30 news_impact_pipeline/logs/$(date +%F).log       # l'analisi è uscita?
ls -l "morning brief/$(date +%F)-morning-briefing.html"
tail -3 news_impact_pipeline/logs/usage.csv             # costo degli ultimi run
```

Nella seconda colonna di `launchctl list` c'è l'ultimo exit code: `0` è
normale, un numero diverso dice che l'ultimo run è fallito. Un job assente
dall'elenco non è "a riposo", è **scaricato**: non partirà.

## Rilanciare a mano

Ogni script accetta una data ISO per rigenerare un giorno saltato, ed è
idempotente: se il lavoro di quel giorno c'è già **fino alla consegna**, esce
senza rifarlo; se è rimasto a metà, riprende da dove si era fermato senza
rifare le schede già valide.

```bash
/bin/zsh news_impact_pipeline/run_morning_brief.sh   2026-09-15
/bin/zsh news_impact_pipeline/run_daily_analysis.sh  2026-09-15
```

## Storia

Fino al 13/09/2026 l'orchestrazione è stata spostata sui task locali dell'app
ChatGPT (Codex). Rientrata su Claude Code il **15/09/2026**: stessi script,
stessi orari, stessi guardiani; è cambiato solo chi fa il lavoro. Due differenze
rispetto all'assetto ChatGPT, entrambe tenute:

- i **ritentativi 09:15/10:15** sull'analisi, che prima erano tre task separati
  e ora sono tre orari dello stesso job;
- il **morning brief**, che prima non aveva uno script locale (era una routine
  cloud, poi un task dell'app) e ora è un job come gli altri.

⚠ Se i vecchi task ChatGPT sono ancora programmati vanno **cancellati a mano**
dall'app: girerebbero sugli stessi script, e il risultato sarebbe un doppio
invio Telegram — non un doppio lavoro, perché i lock e le sentinelle reggono,
ma il rumore sì.
