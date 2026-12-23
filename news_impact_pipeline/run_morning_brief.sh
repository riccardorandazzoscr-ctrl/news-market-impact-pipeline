#!/bin/zsh
# run_morning_brief.sh — produce il morning briefing HTML del giorno (07:40).
#
# Fino al 2026-09-15 questo passo NON aveva uno script: era una routine cloud
# (Claude), poi un'attività locale dell'app ChatGPT. Entrambe dipendevano da
# un'app aperta. Qui è un job launchd come gli altri cinque: al Mac basta
# essere sveglio.
#
# Il prompt NON è duplicato qui: si estrae dal blocco `=== PROMPT START/END ===`
# di news_research_prompt.md, che resta la copia canonica e versionata.
#
# È idempotente e auto-protetto, per le stesse ragioni del run giornaliero:
#   - se il briefing di oggi esiste ed è completo → esce (nessun doppione)
#   - lock per evitare run concorrenti (calendario + rilancio a mano)
#   - watchdog: un run appeso viene ucciso invece di occupare il lock per ore
#   - se il file non esce, lo dice ad alta voce (notifica) invece di tacere

set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"

# --- Configurazione --------------------------------------------------------
MODEL="claude-opus-5-6"   # ricerca web + sintesi: stesso modello del run giornaliero
# Esplicito dal 2026-10-16: era già il default dei run headless, ma un default
# può cambiare senza avviso e il costo del brief cambierebbe con lui.
EFFORT="medium"

# Tetto di durata. Il brief è una ricerca web, non un'analisi su molte schede:
# i 138 briefing in archivio (partiti dalle 07:30) sono usciti in 15-21 minuti.
# Da 07:40 la stessa durata porta a 07:55-08:01: 1800s di tetto sta comodamente
# sopra, ma il margine prima dell'analisi delle 08:15 è più stretto di prima
# (spostato da 07:30 il 2026-09-16).
RUN_MAX=${RUN_MAX:-1800}
RUN_KILL_GRACE=${RUN_KILL_GRACE:-20}

PROJECT="$HOME/Claude"
NEWSDIR="$PROJECT/mercati_finanza"
PIPE="$NEWSDIR/news_impact_pipeline"
PY="$PIPE/venv/bin/python"
BRIEF_DIR="$NEWSDIR/morning brief"
LOGDIR="$PIPE/logs"
PROMPT_FILE="$PIPE/news_research_prompt.md"
# Sovrascrivibile perché la suite in tests/ possa metterci un finto `claude`.
# launchd non la imposta.
CLAUDE=${CLAUDE:-/opt/homebrew/bin/claude}
export CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1   # mai l'advisor nei job (2026-11-25): stesso modello del run, ~$1-1,5 a chiamata
export EFFORT_AUTO=0   # l'effort lo decide lo script, non il mod effort-optimizer (2026-12-22)
source "$PIPE/comune.sh"   # Mac sveglio, avvisi sul telefono, chiave lunga
# Il brief legge pagine web qualsiasi e gira con bypassPermissions: dei connettori di
# claude.ai (Gmail, Drive, Notion, Calendar…) può usare solo la ricerca e la lettura di
# Gmail, per le newsletter FT. È un elenco dei permessi, non dei divieti: un connettore
# aggiunto domani resta fuori da solo. Agli altri job basta --strict-mcp-config.
SOLO_GMAIL='{"hooks":{"PreToolUse":[{"matcher":"^mcp__(?!claude_ai_Gmail__(search_threads|get_thread)$).*","hooks":[{"type":"command","command":"echo Connettore non consentito nel briefing. >&2; exit 2"}]}]}}'

mkdir -p "$LOGDIR" "$BRIEF_DIR"
# Come run_daily_analysis.sh: si può passare una data ISO per rigenerare a mano
# un giorno saltato. L'idempotenza vale comunque.
TODAY=${1:-$(date +%Y-%m-%d)}
BRIEF="$BRIEF_DIR/${TODAY}-morning-briefing.html"
LOG="$LOGDIR/brief-${TODAY}.log"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" >> "$LOG"; }

# Stessa definizione di "briefing finito" usata da run_daily_analysis.sh:
# il tag di chiusura è il segno della pubblicazione atomica, il conteggio
# distingue un file valido da uno vuoto o scritto a metà.
brief_completo() {
  [[ -f "$BRIEF" ]] || return 1
  grep -q '</body>' "$BRIEF" 2>/dev/null || return 1
  (( $(conta_storie) >= 1 ))
}
# Il parser VERO, come il cancello `input_validato` dell'analisi (audit 2026-11-25): un
# grep su class="story" accettava un HTML senza <section> da cui il parser estrae zero
# notizie, e un rilancio usciva con SKIP invece di rifarlo.
conta_storie() { "$PY" "$PIPE/parse_briefing.py" --file "$BRIEF" --count 2>/dev/null || echo 0; }

if brief_completo; then
  log "SKIP: briefing $TODAY già presente e completo."
  exit 0
fi

# Senza rete `claude -p` muore in 3 minuti: si aspetta PRIMA, e fuori dal lock, che
# altrimenti invecchierebbe oltre i 45 minuti qui sotto. Se non torna si lancia lo stesso:
# l'errore finisce nel log con la sua causa e il job riprova all'orario dopo.
if RETE_S=$(/bin/zsh "$PIPE/attendi_rete.sh"); then
  (( ${RETE_S:-0} > 0 )) && log "RETE: API raggiungibile dopo ${RETE_S}s di attesa."
else
  log "WARN: API non raggiungibile dopo ${ATTESA_RETE_MAX:-900}s: lancio comunque."
fi

LOCK="$LOGDIR/.lock_brief"
# Un run vero sta sotto RUN_MAX + grazia (~31 min): un lock di oltre 45 minuti è rimasto
# da un kill -9 o da un Mac spento, e senza questa pulizia il brief uscirebbe in SKIP
# ogni mattina, in silenzio (audit 2026-11-25). Stessa soglia del cancello dell'analisi.
if [[ -d "$LOCK" && -n "$(find "$LOCK" -maxdepth 0 -mmin +45)" ]]; then
  rmdir "$LOCK" && log "Lock orfano rimosso (più vecchio di 45 minuti)."
fi
if ! mkdir "$LOCK" 2>/dev/null; then
  log "SKIP: altro run del briefing in corso (lock presente)."
  exit 0
fi
PID_HEADLESS=""; PID_GUARDIANO=""
# Il trap ripulisce anche i figli: un kill dello script non deve lasciare in giro
# né il lock né un processo headless orfano. R14: se il grezzo esiste ancora, un
# run interrotto ha comunque un consumo reale — registriamo un tentativo fallito
# prima di toglierlo di mezzo, invece di lasciarlo lì per sempre senza traccia
# nel CSV (stesso difetto già corretto in run_daily_analysis.sh).
trap '[[ -n "$PID_GUARDIANO" ]] && kill "$PID_GUARDIANO" 2>/dev/null
      [[ -n "$PID_HEADLESS" ]] && kill "$PID_HEADLESS" 2>/dev/null
      if [[ -n "${RAW:-}" && -f "${RAW:-}" ]]; then
        "$PY" "$PIPE/record_claude_usage.py" "$RAW" "$LOG" "$LOGDIR/usage_brief.csv" \
          "$TODAY" brief "$MODEL" interrotto 2>/dev/null
        /bin/rm -f "$RAW"
      fi
      rmdir "$LOCK" 2>/dev/null' EXIT INT TERM

# Durante l'attesa della rete un altro run può averlo già fatto.
if brief_completo; then
  log "SKIP: briefing $TODAY già presente e completo."
  exit 0
fi
log "START briefing $TODAY."

if [[ ! -f "$PROMPT_FILE" ]]; then
  log "ERROR: prompt non trovato ($PROMPT_FILE)."
  exit 1
fi

# Solo il blocco fra i marcatori: le note di changelog sopra non fanno parte
# del prompt e ne sporcherebbero il senso (sono in italiano, il brief è in inglese).
PROMPT=$(awk '/^=== PROMPT START ===$/{p=1;next} /^=== PROMPT END ===$/{p=0} p' "$PROMPT_FILE")
if [[ -z "$PROMPT" ]]; then
  log "ERROR: blocco === PROMPT START/END === non trovato in $PROMPT_FILE."
  exit 1
fi
# La data la fissa lo script, non il modello: `date` nel prompt evita che un run
# di backfill scriva il file di oggi al posto di quello del giorno richiesto.
PROMPT="Today's date is $TODAY (Europe/Rome). Use exactly this date for the briefing
title and for the output filename.

$PROMPT"

# Causa di un guasto: solo le righe di questo tentativo (stesso motivo del run giornaliero).
nel_tentativo() { tail -n +$LOG_INIZIO "$LOG" 2>/dev/null | grep "$@"; }
cd "$NEWSDIR"
RAW="$LOGDIR/.raw_brief_${TODAY}.json"
SCADUTO="$LOGDIR/.timeout_brief_${TODAY}"

lancia() {
LOG_INIZIO=$(( $(wc -l < "$LOG" 2>/dev/null || echo 0) + 1 ))
log "Lancio Claude Code headless (model=$MODEL, effort=$EFFORT, tetto ${RUN_MAX}s)."
/bin/rm -f "$SCADUTO"
# Stesso watchdog del run giornaliero (guasto del 2026-08-05): controlla ogni
# secondo e si spegne da sé appena il figlio finisce, invece di dormire in un
# colpo solo e restare appeso per mezz'ora dopo ogni run riuscito.
"$CLAUDE" -p "$PROMPT" --model "$MODEL" --effort "$EFFORT" --permission-mode bypassPermissions \
  --settings "$SOLO_GMAIL" \
  --output-format json </dev/null > "$RAW" 2>>"$LOG" &
PID_HEADLESS=$!
( trascorso=0
  while (( trascorso < RUN_MAX )); do
    sleep 1; trascorso=$(( trascorso + 1 ))
    kill -0 "$PID_HEADLESS" 2>/dev/null || exit 0
  done
  print -r -- "$RUN_MAX" > "$SCADUTO"
  kill -TERM "$PID_HEADLESS" 2>/dev/null
  sleep "$RUN_KILL_GRACE"
  kill -KILL "$PID_HEADLESS" 2>/dev/null ) &
PID_GUARDIANO=$!
wait "$PID_HEADLESS"
RC=$?
kill "$PID_GUARDIANO" 2>/dev/null
PID_GUARDIANO=""; PID_HEADLESS=""
if [[ -f "$SCADUTO" ]]; then
  log "TIMEOUT: Claude non è tornato entro ${RUN_MAX}s, processo ucciso."
  /bin/rm -f "$SCADUTO"
fi
log "Claude exit code $RC."

"$PY" "$PIPE/record_claude_usage.py" "$RAW" "$LOG" "$LOGDIR/usage_brief.csv" "$TODAY" brief "$MODEL" \
  || log "WARN: parsing usage fallito."
rm -f "$RAW"
}
lancia

# Login scaduto (23/10, 21/11, 22/11 e 21/12/2026: il 21/11 la giornata è andata persa).
# La chiave lunga non vede Gmail, quindi non è la prima scelta: il brief esce senza le
# newsletter FT, che il prompt tratta già come facoltative.
if ! brief_completo && nel_tentativo -qiE "$ERR_LOGIN" && usa_chiave_lunga; then
  log "WARN: login Claude rifiutato, riprovo con la chiave lunga (senza le newsletter FT)."
  touch "$LOCK"   # l'età del lock riparte dal secondo tentativo
  lancia
  brief_completo && avvisa "Morning Briefing" "$(unset CLAUDE_CODE_OAUTH_TOKEN; rimedio_login). Il briefing $TODAY è uscito lo stesso, senza le newsletter FT."
fi

# --- Esito -----------------------------------------------------------------
# Il segnale di successo NON è l'exit code ma il file pubblicato: il prompt
# prevede esplicitamente il caso "nessuna notizia nuova verificabile → non
# pubblicare", che esce 0 senza file. Va distinto da un guasto, ma nessuno dei
# due deve passare in silenzio: senza brief, alle 08:15 non c'è analisi.
if ! brief_completo; then
  MSG="briefing $TODAY NON prodotto (exit $RC)."
  if nel_tentativo -q "TIMEOUT:"; then
    MSG="Claude appeso oltre ${RUN_MAX}s e ucciso dal watchdog: briefing $TODAY non prodotto. Rilancia: run_morning_brief.sh $TODAY"
  elif nel_tentativo -qiE "$ERR_LOGIN"; then
    MSG="$(rimedio_login). Briefing $TODAY non prodotto."
  elif nel_tentativo -qi "session limit\|usage limit"; then
    MSG="limite di sessione Claude: briefing $TODAY non prodotto. Rilancia dopo il reset: run_morning_brief.sh $TODAY"
  elif nel_tentativo -qi "529\|Overloaded\|rate.limit\|500 Internal\|503"; then
    MSG="API sovraccarica (529/5xx): briefing $TODAY non prodotto. Rilancia: run_morning_brief.sh $TODAY"
  fi
  # Il job riparte agli orari del plist: dirlo evita un rilancio a mano inutile. All'ultimo
  # il testo cambia, quindi arriva un secondo avviso: quello definitivo.
  if [[ "$TODAY" == "$(date +%Y-%m-%d)" ]] && (( $(date +%H%M) < ${ULTIMO_TENTATIVO:-1200} )); then
    MSG="${MSG%% Rilancia*} Riprova da solo fino alle 12:00."
  fi
  log "ERROR: $MSG"
  avvisa "Morning Briefing" "$MSG"
  exit 1
fi

# Stile unico della pipeline (stile.py): sostituisce solo il <style> del modello; tag,
# classi e testo restano identici, quindi l'impronta del briefing non cambia.
"$PY" "$PIPE/stile.py" brief "$BRIEF" >> "$LOG" 2>&1 || log "WARN: stile non applicato (brief valido comunque)."
STORIE=$(conta_storie)
log "DONE briefing $TODAY pubblicato ($STORIE notizie): $BRIEF"

# --- Catena: prezzi, poi analisi ---------------------------------------------
# Il brief ha appena usato la rete con successo: è il momento in cui l'analisi ha più
# probabilità di trovarla (dal 12/10/2026 alle 08:15 non c'era e il run falliva con
# ENOTFOUND). Quindi si prosegue qui invece di aspettare l'orologio:
# aggiornamento prezzi, poi analisi. I job di calendario (08:00, 08:15, 09:15, 10:15)
# restano come rete di sicurezza: sono idempotenti, escono se il lavoro c'è già.
# Il WatchPaths del job daily scatta comunque al landing del file, ma prima dei prezzi
# esce con ATTESA (cancello `dati_pronti`); il lock evita run sovrapposti.
# Solo per oggi: rilanciare a mano una data passata non deve toccare i prezzi.
# CATENA=0 la spegne (la suite in tests/ la usa per non lanciare i job veri).
# Un prezzo non aggiornato non ferma l'analisi da qui: decide il cancello dell'analisi.
# Il lock del brief si toglie QUI, a file finito e stilizzato: da questo momento
# l'analisi può partire (il suo cancello la fa aspettare finché il lock c'è).
rmdir "$LOCK" 2>/dev/null
if [[ "${CATENA:-1}" != 0 && "$TODAY" == "$(date +%Y-%m-%d)" ]]; then
  if RETE_S=$(/bin/zsh "$PIPE/attendi_rete.sh"); then
    (( ${RETE_S:-0} > 0 )) && log "CATENA: rete tornata dopo ${RETE_S}s."
  else
    log "WARN: API non raggiungibile dopo ${ATTESA_RETE_MAX:-900}s: proseguo comunque."
  fi
  log "CATENA: aggiorno i prezzi."
  ( cd "$PIPE" && "$PY" "$PIPE/update_market_data.py" \
      >> "$NEWSDIR/market_data/update.log" 2>> "$NEWSDIR/market_data/update.error.log" ) \
    || log "WARN: aggiornamento prezzi uscito con errore: decide il cancello dell'analisi."
  log "CATENA: lancio l'analisi."
  /bin/zsh "$PIPE/run_daily_analysis.sh" "$TODAY" >> "$LOGDIR/launchd.out.log" 2>&1 \
    || log "WARN: analisi uscita con errore (dettaglio in logs/$TODAY.log)."
fi
exit 0
