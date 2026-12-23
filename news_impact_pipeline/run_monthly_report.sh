#!/bin/zsh
# run_monthly_report.sh — wrapper launchd (Fase 6 / Layer 6).
# Una volta al mese (1° del mese) produce il Report Strategico Mensile del mese
# appena concluso: genera la bozza aggregata, lancia Claude headless per compilare
# le sezioni (PHASE6_RUNBOOK.md), poi rende l'HTML. Idempotente (sentinella .done).

set -u
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"

MODEL="claude-opus-5-6"
PROJECT="$HOME/Claude"
NEWSDIR="$PROJECT/mercati_finanza"
PIPE="$NEWSDIR/news_impact_pipeline"
PY="$PIPE/venv/bin/python"
MONTHLY="$NEWSDIR/daily_analysis/_monthly"
LOGDIR="$PIPE/logs"
CLAUDE="/opt/homebrew/bin/claude"
export CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1   # mai l'advisor nei job (2026-11-25): stesso modello del run, ~$1-1,5 a chiamata
export EFFORT_AUTO=0   # l'effort lo decide lo script, non il mod effort-optimizer (2026-12-22)
source "$PIPE/comune.sh"   # Mac sveglio, avvisi sul telefono, chiave lunga
usa_chiave_lunga

mkdir -p "$LOGDIR" "$MONTHLY"
MONTH=$(date -v-1m +%Y-%m)          # mese appena concluso (BSD date, macOS)
LOG="$LOGDIR/monthly-${MONTH}.log"
DONE="$MONTHLY/.done-${MONTH}"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" >> "$LOG"; }

if [[ -f "$DONE" ]]; then
  log "SKIP: report $MONTH già prodotto."
  exit 0
fi

LOCK="$LOGDIR/.lock_monthly"
# Lock di oltre 3 ore = relitto di un kill -9 o di un Mac spento (audit 2026-11-25),
# come in run_weekly_preview.sh: senza pulizia il mensile uscirebbe in SKIP per sempre.
if [[ -d "$LOCK" && -n "$(find "$LOCK" -maxdepth 0 -mmin +180)" ]]; then
  rmdir "$LOCK" && log "Lock orfano rimosso (più vecchio di 3 ore)."
fi
if ! mkdir "$LOCK" 2>/dev/null; then
  log "SKIP: altro run mensile in corso (lock presente)."
  exit 0
fi
# R14: prima il mensile non lasciava traccia di consumo (unico dei tre job col
# modello a non usare record_claude_usage.py). Se il grezzo esiste ancora quando
# il trap scatta, un'interruzione ha comunque un consumo reale da registrare.
trap 'if [[ -n "${RAW:-}" && -f "${RAW:-}" ]]; then
        "$PY" "$PIPE/record_claude_usage.py" "$RAW" "$LOG" "$LOGDIR/usage_monthly.csv" \
          "$MONTH" monthly "$MODEL" interrotto 2>/dev/null
        /bin/rm -f "$RAW"
      fi
      rmdir "$LOCK" 2>/dev/null' EXIT

log "START report mensile $MONTH."

# 1) Bozza aggregata (input per l'agente).
"$PY" "$PIPE/monthly_digest.py" --month "$MONTH" --force >> "$LOG" 2>&1 || {
  guasto "Report mensile" "$MONTH: bozza aggregata non prodotta. Dettaglio: logs/monthly-$MONTH.log"
  exit 1
}

# 2) Compilazione sezioni via Claude headless.
read -r -d '' PROMPT <<EOF
Produci il Report Strategico Mensile per $MONTH seguendo ESATTAMENTE il runbook
$PIPE/PHASE6_RUNBOOK.md. La bozza aggregata è già in
$MONTHLY/$MONTH.md (NON modificare la sezione "Materiale aggregato"). Compila via
Edit le 6 sezioni: 1) regimi attivi 2) bilancio rischi cross-asset 3) calendario
catalizzatori 4) scenari condizionali 5) lettura pesata dalla scorecard 6) 3-4
previsioni falsificabili (tabella). Apri con un breve consuntivo delle previsioni
falsificabili del mese precedente se esiste. Rispetta lo stile (espandi le sigle,
spiega i meccanismi, interpreta i numeri a parole) e la disciplina della scorecard:
dai peso ai temi/asset con IC positivo nell'estratto scorecard della bozza (sez.
5/5-bis) e NIENTE magnitudo su quelli a IC ≈0 o negativo — leggi l'estratto, non
un elenco fisso di temi. Output in chat: regimi dominanti + le previsioni
falsificabili.
EOF

cd "$NEWSDIR"
# Un solo tentativo al mese: il 2026-11-01 è morto con ENOTFOUND.
/bin/zsh "$PIPE/attendi_rete.sh" >/dev/null || log "WARN: API non raggiungibile, lancio comunque."
RAW="$LOGDIR/.raw_monthly_${MONTH}.json"
"$CLAUDE" -p "$PROMPT" --model "$MODEL" --permission-mode bypassPermissions --strict-mcp-config \
  --output-format json </dev/null > "$RAW" 2>>"$LOG"
RC=$?
log "Claude exit code $RC."

# Estrae il testo finale (nel log, come prima) e accoda una riga al CSV dei consumi.
"$PY" "$PIPE/record_claude_usage.py" "$RAW" "$LOG" "$LOGDIR/usage_monthly.csv" "$MONTH" monthly "$MODEL" \
  || log "WARN: parsing usage fallito."
rm -f "$RAW"

if (( RC != 0 )); then
  guasto "Report mensile" "$MONTH non compilato (exit $RC). Rilancia: run_monthly_report.sh. Dettaglio: logs/monthly-$MONTH.log"
  exit "$RC"
fi

"$PY" "$PIPE/validate_monthly_report.py" "$MONTHLY/$MONTH.md" >> "$LOG" 2>&1 || {
  guasto "Report mensile" "$MONTH ancora incompleto. Rilancia: run_monthly_report.sh. Dettaglio: logs/monthly-$MONTH.log"
  exit 1
}

# 3) Render HTML del report compilato.
"$PY" "$PIPE/monthly_digest.py" --month "$MONTH" --render-only >> "$LOG" 2>&1 || {
  guasto "Report mensile" "$MONTH: HTML non prodotto. Dettaglio: logs/monthly-$MONTH.log"
  exit 1
}
log "HTML report mensile generato: $MONTHLY/$MONTH.html"

touch "$DONE"
log "DONE report mensile $MONTH."
exit 0
