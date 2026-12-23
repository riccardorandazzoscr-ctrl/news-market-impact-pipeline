#!/bin/zsh
# test_morning_brief.sh — guardiano sul job che PRODUCE il briefing (07:40).
#
# Perché esiste: fino al 15/09/2026 questo passo non aveva uno script — era una
# routine cloud, poi un task dell'app ChatGPT — quindi non aveva neppure un test.
# Ora gira da solo ogni mattina, prima di tutto il resto: se fallisce in silenzio
# non esce il brief, e senza brief alle 08:15 non c'è analisi. È la testa della
# catena, ed è il posto dove un guasto muto costa di più.
#
# Copre cinque cose:
#   1. idempotenza — briefing già presente e completo → SKIP, nessun doppione
#   2. successo — file pubblicato → DONE, lock rilasciato, .raw ripulito
#   3. fallimento — il modello non pubblica nulla → ERROR ad alta voce, exit ≠0
#   4. briefing scritto a metà → trattato da assente, non accettato per buono
#   5. il prompt viene estratto dal blocco canonico, senza le note italiane
#   6. catena — dopo DONE: prezzi, poi analisi, in quest'ordine; mai su brief fallito
#      o su una data passata
#   7. attendi_rete.sh — esce 0 se l'host risponde, 1 se non risponde entro il tetto
#   8. login scaduto — con la chiave lunga in .env riprova, senza lo dice
#   9. avviso sul telefono — un guasto arriva su Telegram, una volta al giorno
#  10. connettori — il brief può usare solo la ricerca e la lettura di Gmail
#  11. orari — il job riprova da solo durante la mattina
#
# Non distruttivo: tutto dentro una HOME finta in una cartella temporanea.

set -u
PIPE="${0:A:h:h}"
SCRIPT="$PIPE/run_morning_brief.sh"
PASS=0; FAIL=0

# ⚠ Guardia, non un test: senza la sostituzione di $CLAUDE ogni caso qui sotto
# lancerebbe il binario VERO con --permission-mode bypassPermissions — cioè una
# ricerca web a pagamento per ogni run della suite.
if ! grep -q 'CLAUDE=${CLAUDE:-' "$SCRIPT"; then
  print -r -- "ABORT: run_morning_brief.sh non permette di sostituire \$CLAUDE."
  print -r -- "       Senza quella sostituzione questa suite lancerebbe il claude vero."
  exit 1
fi

ok()  { print -r -- "  ✓ $1"; PASS=$((PASS+1)); }
ko()  { print -r -- "  ✗ $1"; print -r -- "      $2"; FAIL=$((FAIL+1)); }
check() { if eval "$1"; then ok "$2"; else ko "$2" "${3:-condizione non soddisfatta: $1}"; fi }

GIORNO="2026-09-15"

setup() {
  SANDBOX=$(mktemp -d)
  FAKE_HOME="$SANDBOX/home"
  BDIR="$FAKE_HOME/Claude/mercati_finanza/morning brief"
  FPIPE="$FAKE_HOME/Claude/mercati_finanza/news_impact_pipeline"
  mkdir -p "$BDIR" "$FPIPE/logs" "$FPIPE/venv/bin" "$FAKE_HOME/Claude/mercati_finanza/market_data"

  BRIEF="$BDIR/${GIORNO}-morning-briefing.html"
  LOG="$FPIPE/logs/brief-${GIORNO}.log"
  LOCK="$FPIPE/logs/.lock_brief"
  RAW="$FPIPE/logs/.raw_brief_${GIORNO}.json"
  VISTO="$SANDBOX/prompt_visto.txt"

  cp "$SCRIPT" "$FPIPE/run.sh"
  cp "$PIPE/news_research_prompt.md" "$FPIPE/news_research_prompt.md"
  cp "$PIPE/record_claude_usage.py" "$FPIPE/record_claude_usage.py"
  cp "$PIPE/parse_briefing.py" "$FPIPE/parse_briefing.py"
  cp "$PIPE/comune.sh" "$PIPE/attendi_rete.sh" "$FPIPE/"
  TELEGRAM="$SANDBOX/telegram.txt"; : > "$TELEGRAM"
  { print -r -- '#!/bin/zsh'; print -r -- "print -r -- \"\$*\" >> '$TELEGRAM'" } > "$FPIPE/send_telegram.sh"
  # Il venv finto passa al python del venv vero: il parser del brief vuole bs4.
  { print -r -- '#!/bin/zsh'; print -r -- "exec '$PIPE/venv/bin/python' \"\$@\"" } > "$FPIPE/venv/bin/python"
  chmod +x "$FPIPE/venv/bin/python"

  # --- finto `claude -p`, pilotato da variabili d'ambiente ---
  # Salva il prompt ricevuto (caso 4) e pubblica o no il file (casi 2 e 3).
  cat > "$SANDBOX/claude_finto" <<'FAKE'
#!/bin/zsh
# l'ultimo argomento non-flag dopo -p è il prompt
print -r -- "$2" > "$FAKE_VISTO"
print -r -- "chiave=${CLAUDE_CODE_OAUTH_TOKEN:-nessuna}" >> "$FAKE_VISTO.lanci"
print -r -- "$*" > "$FAKE_VISTO.args"
if [[ -n "${FAKE_SCADUTO:-}" && -z "${CLAUDE_CODE_OAUTH_TOKEN:-}" ]]; then
  print -r -- '{"result":"Failed to authenticate: OAuth session expired and could not be refreshed","is_error":true,"num_turns":1,"total_cost_usd":0,"duration_ms":10,"usage":{}}'
  exit 1
fi
if [[ -n "${FAKE_PUBBLICA:-}" ]]; then
  { print -r -- "<html><body>"
    for i in 1 2 3; do
      print -r -- "<section><h2>International</h2><div class=\"story\"><h3>N$i</h3><p>T.</p></div></section>"
    done
    print -r -- "</body></html>" } > "$FAKE_BRIEF"
fi
print -r -- '{"result":"fatto","num_turns":3,"total_cost_usd":1.5,"duration_ms":1000,"usage":{"input_tokens":10,"output_tokens":20,"cache_read_input_tokens":0,"cache_creation_input_tokens":0}}'
exit ${FAKE_RC:-0}
FAKE
  chmod +x "$SANDBOX/claude_finto"
}

teardown() { [[ -n "${SANDBOX:-}" ]] && rm -rf "$SANDBOX"; }

esegui() {
  ( unset CLAUDE_CODE_OAUTH_TOKEN
    HOME="$FAKE_HOME" CLAUDE="$SANDBOX/claude_finto" \
    RETE_URL="${RETE_URL:-file:///etc/hosts}" FAKE_SCADUTO="${FAKE_SCADUTO:-}" \
    FAKE_VISTO="$VISTO" FAKE_BRIEF="$BRIEF" \
    FAKE_PUBBLICA="${1:-}" FAKE_RC="${2:-0}" CATENA="${CATENA:-0}" \
    /bin/zsh "$FPIPE/run.sh" "${3:-$GIORNO}" >/dev/null 2>&1 )
  echo $?
}

scrivi_brief_completo() {
  { print -r -- "<html><body>"
    print -r -- "<section><h2>International</h2><div class=\"story\"><h3>Vecchia</h3></div></section>"
    print -r -- "</body></html>" } > "$BRIEF"
}

print -- "\n1. Briefing già presente e completo → SKIP, niente doppioni"
setup
scrivi_brief_completo
PRIMA=$(md5 -q "$BRIEF")
RC=$(esegui pubblica)
check "[[ $RC -eq 0 ]]" "esce 0" "rc=$RC"
check "grep -q 'SKIP' '$LOG'" "logga SKIP"
check "[[ \$(md5 -q '$BRIEF') == '$PRIMA' ]]" "NON riscrive il briefing esistente"
check "[[ ! -f '$VISTO' ]]" "non chiama nemmeno il modello (nessuna spesa a vuoto)"
teardown

print -- "\n2. Nessun briefing → lo produce e lo dichiara"
setup
RC=$(esegui pubblica)
check "[[ $RC -eq 0 ]]" "esce 0" "rc=$RC"
check "[[ -f '$BRIEF' ]]" "il briefing è sul disco"
check "grep -q 'DONE briefing' '$LOG'" "logga DONE"
check "grep -q '3 notizie' '$LOG'" "conta le notizie pubblicate" "$(tail -3 $LOG 2>/dev/null)"
check "[[ ! -d '$LOCK' ]]" "il lock è rilasciato"
check "[[ ! -f '$RAW' ]]" "il .raw temporaneo non resta indietro"
check "grep -q '\[usage\]' '$LOG'" "il consumo del run è registrato"
check "[[ -f '$FPIPE/logs/usage_brief.csv' ]]" "la riga finisce nel CSV dei consumi"
teardown

print -- "\n3. Il modello non pubblica nulla → ERROR, non silenzio"
setup
RC=$(esegui "" 0)
check "[[ $RC -ne 0 ]]" "esce ≠0 anche se il modello è uscito 0" "rc=$RC"
check "grep -q 'ERROR' '$LOG'" "logga ERROR"
check "grep -q 'NON prodotto' '$LOG'" "dice esattamente cosa manca"
check "[[ ! -d '$LOCK' ]]" "il lock è rilasciato anche sul fallimento"
teardown

print -- "\n4. Briefing scritto a metà (niente </body>) → trattato da assente"
setup
print -r -- "<html><body><div class=\"story\">" > "$BRIEF"   # nessuna chiusura
RC=$(esegui "" 0)
check "[[ $RC -ne 0 ]]" "non lo accetta come valido" "rc=$RC"
check "[[ -f '$VISTO' ]]" "riprova a produrlo invece di uscire con SKIP"
teardown

print -- "\n4b. Storie fuori da <section>: il parser ne estrae zero → non è un brief valido"
setup
print -r -- '<html><body><div class="story"><h3>X</h3></div></body></html>' > "$BRIEF"
RC=$(esegui "" 0)
check "[[ -f '$VISTO' ]]" "riprova a produrlo invece di uscire con SKIP"
check "! grep -q 'SKIP' '$LOG'" "non lo dichiara già presente"
teardown

print -- "\n5. Il prompt passato è il blocco canonico, non il file intero"
setup
RC=$(esegui pubblica)
check "[[ -f '$VISTO' ]]" "il modello ha ricevuto un prompt"
check "grep -q 'Use web search' '$VISTO'" "contiene il corpo del prompt"
check "grep -q '$GIORNO' '$VISTO'" "la data la fissa lo script, non il modello"
check "! grep -q 'PROMPT START' '$VISTO'" "i marcatori restano fuori"
check "! grep -q 'Changelog' '$VISTO'" "le note italiane di testata restano fuori"
teardown

print -- "\n5b. Lock orfano (kill -9, Mac spento) → rimosso, il brief riparte"
setup
mkdir -p "$LOCK"; touch -t 202609010000 "$LOCK"
RC=$(esegui pubblica)
check "[[ -f '$BRIEF' ]]" "il briefing viene prodotto lo stesso" "rc=$RC"
check "grep -q 'Lock orfano rimosso' '$LOG'" "lo dice nel log"
teardown
setup
mkdir -p "$LOCK"
RC=$(esegui pubblica)
check "[[ ! -f '$BRIEF' ]]" "un lock giovane (run in corso) resta rispettato"
check "grep -q 'SKIP: altro run' '$LOG'" "ed esce con SKIP"
teardown

print -- "\n6. Catena: dopo DONE gira l'aggiornamento prezzi, poi l'analisi"
OGGI=$(date +%Y-%m-%d)
setup_catena() {
  setup
  ORDINE="$SANDBOX/ordine.txt"; : > "$ORDINE"
  print -r -- "open('$ORDINE','a').write('prezzi\n')" > "$FPIPE/update_market_data.py"
  print -r -- "$1" >> "$FPIPE/update_market_data.py"
  { print -r -- '#!/bin/zsh'; print -r -- "print -r -- \"analisi \$1\" >> '$ORDINE'" } > "$FPIPE/run_daily_analysis.sh"
  LOG="$FPIPE/logs/brief-${OGGI}.log"; BRIEF="$BDIR/${OGGI}-morning-briefing.html"
}
catena() { ( ATTESA_RETE_MAX=2 ATTESA_RETE_STEP=1 RETE_URL=file:///etc/hosts CATENA=1 esegui "$@" ) }

setup_catena ""
RC=$(catena pubblica 0 "$OGGI")
check "[[ $RC -eq 0 ]]" "esce 0" "rc=$RC"
check "[[ \$(tr '\n' ' ' < '$ORDINE') == 'prezzi analisi $OGGI ' ]]" "prima i prezzi, poi l'analisi di oggi" "$(cat $ORDINE)"
check "grep -q 'CATENA: lancio l.analisi' '$LOG'" "lo logga"
teardown

setup_catena "raise SystemExit(1)"
RC=$(catena pubblica 0 "$OGGI")
check "[[ $RC -eq 0 ]]" "prezzi falliti: il brief esce comunque 0" "rc=$RC"
check "[[ \$(tr '\n' ' ' < '$ORDINE') == 'prezzi analisi $OGGI ' ]]" "l'analisi parte lo stesso: decide il suo cancello" "$(cat $ORDINE)"
check "grep -q 'WARN: aggiornamento prezzi' '$LOG'" "il guasto dei prezzi è nel log"
teardown

setup_catena ""
RC=$(catena "" 0 "$OGGI")
check "[[ $RC -ne 0 ]]" "brief non prodotto: esce ≠0" "rc=$RC"
check "[[ ! -s '$ORDINE' ]]" "nessuna catena su un brief fallito" "$(cat $ORDINE)"
teardown

setup_catena ""
RC=$(catena pubblica 0 "2026-09-15")
check "[[ ! -s '$ORDINE' ]]" "rilancio di una data passata: i prezzi non si toccano" "$(cat $ORDINE)"
teardown

setup_catena ""
RC=$( ( ATTESA_RETE_MAX=1 ATTESA_RETE_STEP=1 RETE_URL=http://127.0.0.1:9 CATENA=1 esegui pubblica 0 "$OGGI" ) )
check "[[ \$(tr '\n' ' ' < '$ORDINE') == 'prezzi analisi $OGGI ' ]]" "rete assente: prosegue comunque (l'errore lo dice il run)" "$(cat $ORDINE)"
check "grep -q 'WARN: API non raggiungibile' '$LOG'" "e lo scrive nel log"
teardown

print -- "\n7. attendi_rete.sh"
R="$PIPE/attendi_rete.sh"
OUT=$(RETE_URL=file:///etc/hosts ATTESA_RETE_MAX=5 /bin/zsh "$R"); RC=$?
check "[[ $RC -eq 0 && '$OUT' == 0 ]]" "host raggiungibile: exit 0 senza attese" "rc=$RC out=$OUT"
INIZIO=$SECONDS
RETE_URL=http://127.0.0.1:9 ATTESA_RETE_MAX=2 ATTESA_RETE_STEP=1 /bin/zsh "$R" >/dev/null; RC=$?
check "[[ $RC -eq 1 ]]" "host irraggiungibile: exit 1 allo scadere del tetto" "rc=$RC"
check "(( SECONDS - INIZIO >= 2 && SECONDS - INIZIO < 10 ))" "ha davvero aspettato, ma non oltre il tetto" "$((SECONDS-INIZIO))s"

print -- "\n8. Login scaduto: la chiave lunga di .env salva la mattina"
setup
RC=$(FAKE_SCADUTO=1 esegui pubblica)
check "[[ $RC -ne 0 ]]" "senza chiave: fallisce" "rc=$RC"
check "[[ \$(wc -l < '$VISTO.lanci') -eq 1 ]]" "e non riprova a vuoto" "$(cat $VISTO.lanci)"
check "grep -q 'ERROR: login Claude scaduto' '$LOG'" "dice che è il login, non un guasto generico" "$(grep ERROR $LOG)"
teardown
setup
print -r -- "CLAUDE_CODE_OAUTH_TOKEN=vecchia" > "$FAKE_HOME/Claude/.env"
print -r -- "CLAUDE_CODE_OAUTH_TOKEN=prova-123" >> "$FAKE_HOME/Claude/.env"
RC=$(FAKE_SCADUTO=1 esegui pubblica)
check "[[ $RC -eq 0 && -f '$BRIEF' ]]" "con la chiave: il briefing esce lo stesso" "rc=$RC"
check "[[ \$(tr '\n' ' ' < '$VISTO.lanci') == 'chiave=nessuna chiave=prova-123 ' ]]" \
      "prima il login normale (serve per Gmail), poi l'ultima chiave scritta" "$(cat $VISTO.lanci)"
check "! grep -q 'prova-123' '$LOG'" "la chiave non finisce nel log"
teardown
setup
print -r -- "CLAUDE_CODE_OAUTH_TOKEN=prova-123" > "$FAKE_HOME/Claude/.env"
RC=$(esegui "" 0)
check "[[ \$(wc -l < '$VISTO.lanci') -eq 1 ]]" "un fallimento che non è il login non si ripaga due volte" "$(cat $VISTO.lanci)"
teardown

print -- "\n9. Il guasto arriva sul telefono, una volta sola"
setup
esegui "" 0 >/dev/null; esegui "" 0 >/dev/null
check "[[ \$(grep -c -- '--messaggio' '$TELEGRAM') -eq 1 ]]" "due tentativi falliti uguali → un messaggio" "$(cat $TELEGRAM)"
check "grep -q 'NON prodotto' '$TELEGRAM'" "il messaggio dice cosa manca" "$(cat $TELEGRAM)"
teardown
setup
GIORNO=$(date +%Y-%m-%d); LOG="$FPIPE/logs/brief-${GIORNO}.log"   # solo oggi il job riprova
ULTIMO_TENTATIVO=2400 esegui "" 0 >/dev/null
check "grep -q 'Riprova da solo' '$TELEGRAM'" "prima dell'ultimo orario: dice che riprova da solo" "$(cat $TELEGRAM)"
: > "$TELEGRAM"; ULTIMO_TENTATIVO=0 esegui "" 0 >/dev/null
check "grep -q 'NON prodotto' '$TELEGRAM' && ! grep -q 'Riprova da solo' '$TELEGRAM'" \
      "dopo l'ultimo: arriva l'avviso definitivo" "$(cat $TELEGRAM)"
teardown
setup
RC=$(esegui pubblica)
check "[[ ! -s '$TELEGRAM' ]]" "a briefing riuscito nessun avviso" "$(cat $TELEGRAM)"
teardown

print -- "\n10. Rete e connettori prima del lancio"
setup
RC=$(ATTESA_RETE_MAX=1 ATTESA_RETE_STEP=1 RETE_URL=http://127.0.0.1:9 esegui pubblica)
check "awk '/API non raggiungibile/{a=NR} /Lancio Claude/{b=NR} END{exit !(a && b && a<b)}' '$LOG'" \
      "aspetta la rete PRIMA di lanciare il modello" "$(cat $LOG)"
MATCHER=$(grep -o '"matcher":"[^"]*"' "$VISTO.args" | cut -d'"' -f4)
passa() { "$PIPE/venv/bin/python" -c 'import re,sys; sys.exit(0 if re.search(sys.argv[1], sys.argv[2]) else 1)' "$MATCHER" "$1" }
check "[[ -n '$MATCHER' ]]" "il lancio porta con sé il blocco dei connettori" "$(cat $VISTO.args | tail -c 400)"
for T in mcp__claude_ai_Gmail__send_message mcp__claude_ai_Gmail__trash_thread mcp__claude_ai_Gmail__get_thread_x \
         mcp__claude_ai_Google_Drive__share_file mcp__claude_ai_Notion__notion-delete-pages mcp__nuovo__qualsiasi; do
  check "passa $T" "bloccato: $T"
done
for T in mcp__claude_ai_Gmail__search_threads mcp__claude_ai_Gmail__get_thread Bash WebSearch Agent Write; do
  check "! passa $T" "permesso: $T"
done
teardown

print -- "\n11. Orari del job"
ORE=$(/usr/bin/plutil -extract StartCalendarInterval json -o - "$PIPE/launchd/com.riccardo.newsimpact.brief.plist" \
      | "$PIPE/venv/bin/python" -c 'import json,sys; d=json.load(sys.stdin); d=d if isinstance(d,list) else [d]; print(" ".join("%02d:%02d"%(x["Hour"],x["Minute"]) for x in d))')
check "[[ '$ORE' == 07:40* ]]" "il primo tentativo resta alle 07:40" "$ORE"
check "(( $(print -r -- $ORE | wc -w) >= 4 ))" "almeno altri tre tentativi in mattinata" "$ORE"

print -- "\n$(printf '=%.0s' {1..60})"
print -r -- "morning brief: $PASS passati, $FAIL falliti"
print -r -- "$(printf '=%.0s' {1..60})"
exit $(( FAIL > 0 ))
