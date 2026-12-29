#!/bin/zsh
# run_weekly_report.sh — il report della settimana passata, il lunedì mattina.
# Gira ogni ora, alle 10:30 del lunedì e all'accensione, ma lavora solo quando `target-week` dà un
# lunedì: lunedì dalle 10:30, martedì e mercoledì se il Mac era spento. Il lunedì aspetta l'analisi
# del giorno fino alle 14. Numeri e grafici da weekly_report.py, testo da Claude, poi Telegram.
# Idempotente: la ricevuta `_inviato` chiude la settimana; con il report pronto si ritenta solo l'invio.
# A mano: run_weekly_report.sh 2026-12-21 (un lunedì); INVIO=0 lo produce senza spedirlo.

set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"

MODEL="claude-opus-5-6"
EFFORT="high"
PROJECT="$HOME/Claude"
NEWSDIR="${NEWSDIR:-$PROJECT/mercati_finanza}"
PIPE="$NEWSDIR/news_impact_pipeline"
PY="${PY:-$PIPE/venv/bin/python}"
WR="$PIPE/weekly_report.py"
LOGDIR="$PIPE/logs"
CLAUDE="${CLAUDE:-/opt/homebrew/bin/claude}"
RUN_MAX="${RUN_MAX:-2400}"
TENTATIVI=3
export CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1   # mai l'advisor nei job (2026-11-25)
export EFFORT_AUTO=0   # l'effort lo decide lo script, non il mod effort-optimizer (2026-12-22)
source "$PIPE/comune.sh"   # Mac sveglio, avvisi sul telefono, chiave lunga
usa_chiave_lunga
mkdir -p "$LOGDIR"

LUNEDI="${1:-}"
[[ -z "$LUNEDI" ]] && { LUNEDI=$("$PY" "$WR" target-week) || exit 1; }
[[ -z "$LUNEDI" ]] && exit 0      # fuori finestra: giro a vuoto, nessun log

SETT=$(date -j -f %Y-%m-%d "$LUNEDI" +%G-W%V) || exit 1
DIR="$NEWSDIR/daily_analysis/_weekly/$SETT"
LOG="$LOGDIR/weeklyreport-${SETT}.log"
log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" >> "$LOG"; }

[[ -f "$DIR/_inviato" ]] && exit 0
FATTI=$(cat "$DIR/_tentativi" 2>/dev/null || echo 0)
[[ -z "${1:-}" && ! -f "$DIR/report.html" && $FATTI -ge $TENTATIVI ]] && exit 0

LOCK="$LOGDIR/.lock_weeklyreport"
if [[ -d "$LOCK" && -n "$(find "$LOCK" -maxdepth 0 -mmin +180)" ]]; then
  rmdir "$LOCK" && log "Lock orfano rimosso (più vecchio di 3 ore)."
fi
mkdir "$LOCK" 2>/dev/null || { log "SKIP: altro run in corso."; exit 0; }
trap '[[ -n "${RAW:-}" ]] && /bin/rm -f "$RAW"; rmdir "$LOCK" 2>/dev/null' EXIT

spedisci() {
  [[ "${INVIO:-1}" == 0 ]] && { log "DONE: $SETT prodotto, invio spento."; return 0; }
  if /bin/zsh "$PIPE/send_telegram.sh" --settimana "$SETT" >> "$LOG" 2>&1; then
    date '+%Y-%m-%d %H:%M:%S' > "$DIR/_inviato"; log "DONE: $SETT inviato."
  else
    log "WARN: invio fallito, riprovo al giro dopo."; return 1
  fi
}

if [[ -f "$DIR/report.html" ]]; then spedisci; exit $?; fi

# Il lunedì l'analisi del giorno porta le ultime reazioni misurate: si aspetta, ma non per sempre.
if [[ -z "${1:-}" && $(date +%u) == 1 && $(date +%H) -lt 14 ]]; then
  FASE=$("$PY" "$PIPE/stato_giornata.py" --date "$(date +%Y-%m-%d)" --fase 2>>"$LOG")
  [[ "$FASE" == completa ]] || { log "ATTESA: analisi di oggi non ancora completa ($FASE)."; exit 0; }
fi
/bin/zsh "$PIPE/attendi_rete.sh" >/dev/null || { log "SKIP: rete assente, riprovo al giro dopo."; exit 0; }

mkdir -p "$DIR"
echo $((FATTI + 1)) > "$DIR/_tentativi"
log "START $SETT (lunedì $LUNEDI), tentativo $((FATTI + 1)) di $TENTATIVI."
fallito() {
  if (( FATTI + 1 >= TENTATIVI )); then
    guasto "Report della settimana" "$SETT non prodotto dopo $((FATTI + 1)) tentativi: $1. Dettaglio: logs/weeklyreport-$SETT.log"
  else
    log "ERROR: $1. Riprovo al giro dopo."
  fi
  exit 1
}

cd "$NEWSDIR"
"$PY" "$WR" prepara "$LUNEDI" >> "$LOG" 2>&1 || fallito "numeri non calcolati"
rm -f "$DIR/testo.md" "$DIR/etichette.json"
PERIODO="da lunedì $LUNEDI a domenica $(date -j -v+6d -f %Y-%m-%d "$LUNEDI" +%Y-%m-%d)"
PROMPT=$(awk '/^=== PROMPT START ===$/{p=1;next} /^=== PROMPT END ===$/{p=0} p' "$PIPE/weekly_report_prompt.md" \
  | sed "s|{{DIR}}|$DIR|g; s|{{PERIODO}}|$PERIODO|g; s|{{VALIDA}}|$PY $WR valida $DIR|g")
RAW="$LOGDIR/.raw_weeklyreport_${SETT}.json"
"$CLAUDE" -p "$PROMPT" --model "$MODEL" --effort "$EFFORT" --permission-mode bypassPermissions --strict-mcp-config \
  --disallowedTools WebSearch WebFetch --output-format json </dev/null > "$RAW" 2>>"$LOG" &
PID_HEADLESS=$!
( t=0; while (( t < RUN_MAX )); do sleep 1; t=$((t+1)); kill -0 $PID_HEADLESS 2>/dev/null || exit 0; done
  kill -TERM $PID_HEADLESS 2>/dev/null; sleep 20; kill -KILL $PID_HEADLESS 2>/dev/null ) &
wait $PID_HEADLESS
log "Claude exit code $?."
"$PY" "$PIPE/record_claude_usage.py" "$RAW" "$LOG" "$LOGDIR/usage_weeklyreport.csv" "$SETT" weeklyreport "$MODEL" \
  >> "$LOG" 2>&1 || log "WARN: parsing usage fallito."
grep -qE "$ERR_LOGIN" "$RAW" 2>/dev/null && fallito "$(rimedio_login)"

"$PY" "$WR" rendi "$DIR" >> "$LOG" 2>&1 || fallito "testo assente o senza le sezioni obbligatorie"
spedisci
