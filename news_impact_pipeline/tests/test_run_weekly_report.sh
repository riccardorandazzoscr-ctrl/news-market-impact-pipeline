#!/bin/zsh
# Test di run_weekly_report.sh: finestra, attesa dell'analisi, tentativi, ricevuta, solo invio.
# Gira lo script VERO in un $HOME finto; `claude`, python, date e Telegram sono finti: niente
# rete, niente modello, nessun messaggio spedito.
set -u
PIPE="${0:A:h:h}"
SCRIPT="$PIPE/run_weekly_report.sh"
PASS=0; FAIL=0
check() { if eval "$1"; then print -r -- "  ✓ $2"; PASS=$((PASS+1)); else print -r -- "  ✗ $2"; FAIL=$((FAIL+1)); fi }

setup() {
  S=$(mktemp -d); H="$S/home"; N="$H/Claude/mercati_finanza"; P="$N/news_impact_pipeline"
  D="$N/daily_analysis/_weekly/2026-W52"; LOG="$P/logs/weeklyreport-2026-W52.log"
  mkdir -p "$P/logs" "$D"
  cp "$PIPE/comune.sh" "$PIPE/weekly_report_prompt.md" "$P/"
  print '#!/bin/zsh\nexit 0' > "$P/attendi_rete.sh"
  print "#!/bin/zsh\nprint -r -- \"\$*\" >> $S/telegram.txt\nexit \${FAKE_TG:-0}" > "$P/send_telegram.sh"
  cat > "$S/python" <<EOF
#!/bin/zsh
print -r -- "\${1:t} \${*:2}" >> "$S/calls.txt"
case "\${1:t} \${2:-}" in
  "weekly_report.py target-week") print -r -- "\${FAKE_LUNEDI-2026-12-21}" ;;
  "weekly_report.py rendi") [[ -f "$D/testo.md" ]] || exit 1; print x > "$D/report.html" ;;
  "stato_giornata.py --date") print -r -- "\${FAKE_FASE:-completa}" ;;
esac
exit 0
EOF
  cat > "$S/claude" <<EOF
#!/bin/zsh
print -r -- "\$*" > "$S/claude.txt"
[[ "\${FAKE_MODO:-ok}" == ok ]] && print testo > "$D/testo.md"
print '{"result":"ok"}'
EOF
  chmod +x "$S/python" "$S/claude"
}
# Il lunedì prima delle 14 lo script guarda l'orologio: un `date` finto lo rende ripetibile.
run() {
  mkdir -p "$S/bin"
  print "#!/bin/zsh\ncase \"\$*\" in +%u) print \${FAKE_DOW:-1};; +%H) print \${FAKE_ORA:-11};; *) exec /bin/date \"\$@\";; esac" > "$S/bin/date"
  chmod +x "$S/bin/date"
  sed "s|^export PATH=.*|export PATH=\"$S/bin:/usr/bin:/bin\"|" "$SCRIPT" > "$P/run_weekly_report.sh"
  HOME="$H" PY="$S/python" CLAUDE="$S/claude" zsh "$P/run_weekly_report.sh" "$@" >/dev/null 2>&1
}
osservati() { cat "$S/telegram.txt" 2>/dev/null; }

print "1. fuori finestra: nessun lavoro e nessun log"
setup; FAKE_LUNEDI="" run
check '[[ ! -f "$S/claude.txt" && ! -f "$LOG" ]]' "esce subito"

print "2. giro buono: prompt completo, invio, ricevuta; il giro dopo non rifà niente"
setup; run
check '[[ "$(osservati)" == "--settimana 2026-W52" && -f "$D/_inviato" ]]' "spedito una volta con ricevuta"
check '! grep -q "{{" "$S/claude.txt" && grep -q "da lunedì 2026-12-21 a domenica 2026-12-27" "$S/claude.txt"' "segnaposto sostituiti"
check 'grep -q -- "--disallowedTools WebSearch WebFetch" "$S/claude.txt"' "niente web"
rm "$S/claude.txt"; run
check '[[ ! -f "$S/claude.txt" && $(osservati | wc -l) -eq 1 ]]' "idempotente"

print "3. lunedì con analisi del giorno a metà: aspetta fino alle 14, poi va lo stesso"
setup; FAKE_FASE=schede run
check '[[ ! -f "$S/claude.txt" && ! -f "$D/_tentativi" ]]' "aspetta senza consumare tentativi"
FAKE_FASE=schede FAKE_ORA=14 run
check '[[ -f "$D/_inviato" ]]' "alle 14 parte"

print "4. invio fallito: il giro dopo rispedisce senza richiamare il modello"
setup; FAKE_TG=1 run
check '[[ -f "$D/report.html" && ! -f "$D/_inviato" ]]' "nessuna ricevuta"
rm "$S/claude.txt"; run
check '[[ -f "$D/_inviato" && ! -f "$S/claude.txt" ]]' "solo invio"

print "5. testo mai scritto: tre tentativi, un avviso, poi silenzio"
setup; FAKE_MODO=vuoto run; FAKE_MODO=vuoto run
check '[[ -z "$(osservati)" ]]' "i primi due non avvisano"
FAKE_MODO=vuoto run
check '[[ "$(osservati)" == *"--messaggio"*"2026-W52 non prodotto dopo 3 tentativi"* ]]' "al terzo avvisa"
rm "$S/claude.txt"; FAKE_MODO=vuoto run
check '[[ ! -f "$S/claude.txt" ]]' "poi si ferma"

print "6. INVIO=0: report prodotto e niente Telegram"
setup; INVIO=0 run 2026-12-21
check '[[ -f "$D/report.html" && -z "$(osservati)" && ! -f "$D/_inviato" ]]' "non spedisce"

print "7. send_telegram.sh --settimana VERO, con curl finto e credenziali finte"
setup
mkdir -p "$S/bin"; print "TELEGRAM_BOT_TOKEN=finto\nTELEGRAM_CHAT_ID=1" > "$H/Claude/.env"
print "#!/bin/zsh\nprint -r -- \"\$*\" >> $S/curl.txt\nprint -r -- \"\$FAKE_CORPO\"\nprint -rn -- 200" > "$S/bin/curl"
chmod +x "$S/bin/curl"
invia() { HOME="$H" PATH="$S/bin:$PATH" zsh "$PIPE/send_telegram.sh" --settimana "${1:-}" >/dev/null 2>&1; }
check '! FAKE_CORPO="{\"ok\":true}" invia 2026-W52 && [[ ! -f "$S/curl.txt" ]]' "senza report: errore e nessuna chiamata"
print x > "$D/report.html"
check 'FAKE_CORPO="{\"ok\":true}" invia 2026-W52 && grep -q "document=@$D/report.html;filename=settimana-2026-W52.html" "$S/curl.txt"' "spedisce il documento giusto"
check '! FAKE_CORPO="{\"ok\":false}" invia 2026-W52' "un rifiuto di Telegram è un errore"

print "\nrun_weekly_report: $PASS passati, $FAIL falliti"
exit $(( FAIL > 0 ))
