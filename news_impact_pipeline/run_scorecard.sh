#!/bin/zsh
# run_scorecard.sh — feedback-loop settimanale del News Impact Pipeline.
# Lanciato da launchd (com.newsimpact.scorecard) ogni lunedì mattina.
# Esegue forecast_tracking.py run = backfill + evaluate + scorecard:
#   - backfill: accoda al ledger le previsioni delle schede della settimana
#   - evaluate: riempie col realizzato (dal DB) le previsioni ormai mature
#   - scorecard: rigenera daily_analysis/_scorecard/AAAA-Www.md
# Maturazione ROLLING: ciò che non è ancora maturo (es. T+10) viene raccolto
# alle esecuzioni successive. Puramente deterministico: nessuna chiamata API.

set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"

PIPE="$HOME/Claude/mercati_finanza/news_impact_pipeline"
PY="$PIPE/venv/bin/python"
LOGDIR="$PIPE/logs"
mkdir -p "$LOGDIR"
source "$PIPE/comune.sh"
LOG="$LOGDIR/scorecard.log"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" >> "$LOG"; }

# Lock anti-concorrenza (run manuale + launchd).
LOCK="$LOGDIR/.lock_scorecard"
# Il run è solo Python e dura secondi: un lock di oltre un'ora è un relitto (kill -9,
# Mac spento) e bloccherebbe la scorecard per sempre (audit 2026-11-25).
if [[ -d "$LOCK" && -n "$(find "$LOCK" -maxdepth 0 -mmin +60)" ]]; then
  rmdir "$LOCK" && log "Lock orfano rimosso (più vecchio di un'ora)."
fi
if ! mkdir "$LOCK" 2>/dev/null; then
  log "SKIP: altro run scorecard in corso (lock presente)."
  exit 0
fi
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

log "START run_scorecard."
cd "$PIPE"
"$PY" forecast_tracking.py run >> "$LOG" 2>&1
RC=$?

# Invio su Telegram (dal 2026-08-24): prima la scorecard veniva rigenerata ma
# restava solo su disco, quindi era indistinguibile da un job non partito.
if [[ $RC -eq 0 ]]; then
  /bin/zsh "$PIPE/send_telegram.sh" --scorecard >> "$LOG" 2>&1 \
    || log "WARN: invio Telegram della scorecard fallito."
else
  guasto "Scorecard" "non prodotta (exit $RC). Dettaglio: logs/scorecard.log"
fi

# La copia su Drive la fa l'app Claude la domenica: qui il lunedì si controlla che ci sia stata.
FERMA="$("$PY" copia_archivio.py avviso 2>> "$LOG")"
[[ -n "$FERMA" ]] && guasto "Copia di sicurezza" "$FERMA"

log "DONE run_scorecard (rc=$RC)."
exit "$RC"
