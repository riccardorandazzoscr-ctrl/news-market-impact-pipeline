#!/bin/zsh
# Test del guardiano sull'integrità del briefing in run_daily_analysis.sh
# (guasto del 2026-09-07: run partito su un briefing scritto a metà).
#
#   ./tests/test_briefing_race.sh
#
# COME FUNZIONA, e cosa NON copre.
# Lo script sotto test viene copiato in un $HOME finto e TRONCATO subito dopo la
# riga `log "START..."`: tutto ciò che verifichiamo — controllo di esistenza,
# lock, attesa del completamento, fallimento rumoroso — sta sopra quel punto,
# mentre sotto ci sono il controllo del DB e il lancio di Claude headless, che
# costano soldi e riscriverebbero l'analisi del giorno. La parte troncata NON è
# quindi coperta da questi test; la sua integrità sintattica è verificata a parte
# con `zsh -n` sul file INTERO (caso 0).
# Le costanti di attesa vengono ridotte via ambiente per non stare fermi 10 minuti.

set -u
PIPE="${0:A:h:h}"
SCRIPT="$PIPE/run_daily_analysis.sh"
BRIEF_REALI="$HOME/Claude/mercati_finanza/morning brief"
PASS=0; FAIL=0
MIN_STORIES_ATTESA=1    # una storia verificata è un briefing parziale valido

ok()  { print -r -- "  ✓ $1"; PASS=$((PASS+1)); }
ko()  { print -r -- "  ✗ $1"; print -r -- "      $2"; FAIL=$((FAIL+1)); }
check() { if eval "$1"; then ok "$2"; else ko "$2" "${3:-condizione non soddisfatta: $1}"; fi }

# ---------------------------------------------------------------- ambiente finto
setup() {
  SANDBOX=$(mktemp -d)
  export FAKE_HOME="$SANDBOX/home"
  BDIR="$FAKE_HOME/Claude/mercati_finanza/morning brief"
  DAILY="$FAKE_HOME/Claude/mercati_finanza/daily_analysis"
  FPIPE="$FAKE_HOME/Claude/mercati_finanza/news_impact_pipeline"
  mkdir -p "$BDIR" "$DAILY" "$FPIPE/logs" "$FPIPE/venv/bin"
  # copia troncata dopo lo START: vedi nota in testa
  # Troncata su PRONTO: questa suite prova i CANCELLI in ingresso (briefing
  # completo, prezzi aggiornati), non il lavoro che viene dopo.
  awk '/^log "PRONTO/ { print; print "exit 0"; exit } { print }' \
      "$SCRIPT" > "$FPIPE/run.sh"
  chmod +x "$FPIPE/run.sh"
  # conta_story() lancia il parser vero: gli serve un venv con bs4, non un
  # finto — uno shim che rilancia il python reale del progetto (un symlink
  # nudo non basta: un venv risolve il proprio prefix dal percorso reale
  # dell'eseguibile e si rompe se lo si raggiunge tramite un altro symlink).
  # Il giudizio "briefing completo" e' la fase input_validato di stato_giornata.py:
  # qui si usa quello VERO, perche' il punto di questa suite e' proprio validarlo
  # sui 145 briefing reali in archivio.
  cp "$PIPE/parse_briefing.py" "$PIPE/stato_giornata.py" "$PIPE/pipeline_tools.py" \
     "$PIPE/diagnosi_serie.py" "$PIPE/stile.py" "$PIPE/comune.sh" "$FPIPE/"
  TELEGRAM="$SANDBOX/telegram.txt"; : > "$TELEGRAM"
  { print -r -- '#!/bin/zsh'; print -r -- "print -r -- \"\$*\" >> '$TELEGRAM'" } > "$FPIPE/send_telegram.sh"
  { print -r -- '#!/bin/zsh'; print -r -- "exec \"$PIPE/venv/bin/python\" \"\$@\"" } > "$FPIPE/venv/bin/python"
  chmod +x "$FPIPE/venv/bin/python"
  # Il wrapper non avvia l'analisi finche' i prezzi del giorno non sono aggiornati
  # (R07). Qui serve un DB minimo che soddisfi quella fase: una riga scritta oggi.
  # Poche sedute producono solo un avviso di copertura, che non blocca.
  HOME="$FAKE_HOME" "$PIPE/venv/bin/python" - <<PYDB >/dev/null 2>&1
import sqlite3, sys
sys.path.insert(0, "$PIPE")
from datetime import date
import bootstrap_market_data as b
b.DB_DIR.mkdir(parents=True, exist_ok=True)
c = sqlite3.connect(b.DB_PATH)
b.create_database(c)
c.execute("INSERT OR REPLACE INTO assets (ticker, source) VALUES ('FINTO','yfinance')")
oggi = date.today().isoformat()
c.execute(b.PRICE_INSERT, ('FINTO', oggi, 1.0, 1.0, 1.0, 1.0, 1.0, 1,
                           'yfinance', 'final', oggi + 'T09:00:00'))
c.commit(); c.close()
PYDB
  GIORNO="2026-09-07"
  BRIEF="$BDIR/${GIORNO}-morning-briefing.html"
  LOG="$FPIPE/logs/${GIORNO}.log"
}
teardown() { [[ -n "${SANDBOX:-}" ]] && rm -rf "$SANDBOX"; }

# esegue lo script nella sandbox; le attese sono compresse
run_sut() {
  ( HOME="$FAKE_HOME" WAIT_MAX="${1:-2}" WAIT_STEP="${2:-1}" \
    /bin/zsh "$FPIPE/run.sh" "$GIORNO" >/dev/null 2>&1 )
  echo $?
}

# briefing finto con N notizie; $2=chiuso|aperto
scrivi_brief() {
  local n=$1 chiusura=${2:-chiuso}
  { print -r -- "<html><head><title>Morning Briefing</title></head><body>"
    if (( n > 0 )); then
      for i in $(seq 1 $n); do
        print -r -- "<section><h2>International</h2><div class=\"story\"><span class=\"story-num\">$i</span><h3>Notizia $i</h3><p>Testo.</p></div></section>"
      done
    fi
    [[ "$chiusura" == "chiuso" ]] && print -r -- "</body></html>"
  } > "$BRIEF"
}

print -r -- "=============================================================="
print -r -- "TEST — guardiano sull'integrità del briefing"
print -r -- "=============================================================="

# ---------------------------------------------------------------- 0. sintassi
print -- "\n0. Sintassi dello script INTERO (non solo la parte testata)"
if zsh -n "$SCRIPT" 2>/dev/null; then ok "run_daily_analysis.sh: sintassi valida"
else ko "run_daily_analysis.sh: sintassi valida" "zsh -n fallisce"; fi

# ---------------------------------------------------------------- 1. briefing assente
print -- "\n1. Briefing non ancora arrivato (caso normale delle 08:15)"
setup
RC=$(run_sut)
check "[[ $RC -eq 0 ]]" "esce con 0 senza fare nulla" "rc=$RC"
check "grep -q 'WAIT: briefing' '$LOG'" "logga WAIT"
check "! grep -q 'PRONTO' '$LOG'" "non avvia l'analisi"
check "[[ ! -d '$FPIPE/logs/.lock' ]]" "non lascia lock appesi"
teardown

# ---------------------------------------------------------------- 2. briefing completo
print -- "\n2. Briefing completo (caso felice)"
setup
scrivi_brief 20
RC=$(run_sut)
check "[[ $RC -eq 0 ]]" "esce con 0" "rc=$RC"
check "grep -q 'PRONTO' '$LOG'" "arriva ad avviare l'analisi"
check "! grep -q 'PARZIALE' '$LOG'" "non segnala attesa inutile"
check "[[ ! -d '$FPIPE/logs/.lock' ]]" "rilascia il lock"
teardown

# ---------------------------------------------------------------- 3. LA CORSA
print -- "\n3. Briefing parziale che si completa durante l'attesa (il guasto del 07/09)"
setup
scrivi_brief 0            # solo intestazione, come il file da 2.833 byte
( sleep 2; scrivi_brief 20 ) &   # il generatore finisce dopo 2s
COMPLETER=$!
RC=$(run_sut 20 1)
wait $COMPLETER 2>/dev/null
check "[[ $RC -eq 0 ]]" "esce con 0 dopo aver atteso" "rc=$RC"
check "grep -q 'PARZIALE' '$LOG'" "riconosce il file incompleto"
check "grep -q 'OK: briefing completo dopo' '$LOG'" "rileva il completamento"
check "grep -q 'PRONTO' '$LOG'" "prosegue con l'analisi"
check "! grep -q 'ERROR' '$LOG'" "non segnala errori"
teardown

# ---------------------------------------------------------------- 4. mai completato
print -- "\n4. Briefing che resta incompleto (fallimento che DEVE farsi sentire)"
setup
scrivi_brief 0
RC=$(run_sut 2 1)
check "[[ $RC -eq 1 ]]" "esce con codice 1" "rc=$RC"
check "grep -q 'ERROR' '$LOG'" "logga ERROR"
check "grep -q 'analisi NON eseguita' '$LOG'" "dice chiaramente cosa non è stato fatto"
check "grep -q 'run_daily_analysis.sh $GIORNO' '$LOG'" "suggerisce come rilanciare"
check "grep -q -- '--messaggio.*incompleto' '$TELEGRAM'" "lo dice anche sul telefono" "$(cat $TELEGRAM)"
check "! grep -q 'PRONTO' '$LOG'" "NON avvia l'analisi sul vuoto"
check "[[ ! -d '$FPIPE/logs/.lock' ]]" "rilascia il lock anche fallendo"
teardown

# ---------------------------------------------------------------- 4b. prezzi fermi
print -- "\n4b. Prezzi non aggiornati oltre l'orario → niente analisi, avviso sul telefono (23/12/2026)"
setup
scrivi_brief 20
/usr/bin/sqlite3 "$FAKE_HOME/Claude/mercati_finanza/market_data/market_data.db" "DELETE FROM prices"
RC=$(DATI_PRONTI_ENTRO=00:00 run_sut 1 1)
check "[[ $RC -eq 1 ]]" "esce con codice 1" "rc=$RC"
check "grep -q -- '--messaggio.*prezzi' '$TELEGRAM'" "avvisa sul telefono" "$(cat $TELEGRAM)"
teardown

# ------------------------------------------------- 5. forme di incompletezza
print -- "\n5. Le varie forme di file a metà"
setup
scrivi_brief 20 aperto     # 20 notizie ma senza </body>
RC=$(run_sut 1 1)
check "[[ $RC -eq 1 ]]" "20 notizie ma tag non chiuso → incompleto" "rc=$RC"
teardown
setup
scrivi_brief 9             # troncato a metà elenco
RC=$(run_sut 1 1)
check "[[ $RC -eq 0 ]]" "9 notizie chiuse → briefing parziale valido" "rc=$RC"
check "grep -q 'PRONTO' '$LOG'" "avvia l'analisi sul briefing parziale valido"
teardown
setup
: > "$BRIEF"               # file vuoto (0 byte)
RC=$(run_sut 1 1)
check "[[ $RC -eq 1 ]]" "file vuoto → incompleto" "rc=$RC"
teardown

# ---------------------------------------------------------------- 6. idempotenza
print -- "\n6. Idempotenza e lock"
setup
scrivi_brief 20
# Dal 2026-09-15 (R07) la giornata è "fatta" solo fino alla CONSEGNA: indice che
# copre tutte le notizie in ingresso, report reso, ricevuta d'invio. Le righe sono
# tutte ✖, così non servono schede. La ricevuta la scrive lo script vero, che è
# l'unico a sapere quale impronta del report ci va dentro.
mkdir -p "$DAILY/$GIORNO"
{ print -r -- "# Daily Analysis — $GIORNO"
  print -r -- "## Triage"
  print -r -- "| # | Sez. | Notizia | Decisione | Tema / Motivazione | Scheda |"
  print -r -- "|---|------|---------|-----------|--------------------|--------|"
  for i in $(seq 1 20); do print -r -- "| $i | intl | Notizia $i | ✖ | fuori universo | — |"; done
  print -r -- "## Sintesi di sessione"
  print -r -- "Giornata senza notizie mappabili."
} > "$DAILY/$GIORNO/_index.md"
print -r -- "<html>report finto</html>" > "$DAILY/$GIORNO/report.html"
HOME="$FAKE_HOME" "$FPIPE/venv/bin/python" "$FPIPE/stato_giornata.py" \
  --date "$GIORNO" --registra-consegna ok >/dev/null 2>&1
RC=$(run_sut)
check "[[ $RC -eq 0 ]]" "giornata conclusa → esce subito" "rc=$RC"
check "grep -q 'SKIP: giornata' '$LOG'" "logga SKIP"
teardown
setup
scrivi_brief 0
# Lock di un altro run VIVO. Dal 12/09 il lock si porta dentro il PID di chi lo tiene
# e una cartella vuota vale come relitto da rilevare (tests/test_watchdog.sh, casi 5-7):
# per fingere un run davvero in corso serve il PID di un processo vivo, e qui il più
# vivo che ci sia è il processo di test stesso.
mkdir -p "$FPIPE/logs/.lock"; print -r -- $$ > "$FPIPE/logs/.lock/pid"
RC=$(run_sut 1 1)
check "[[ $RC -eq 0 ]]" "lock presente → esce senza aspettare" "rc=$RC"
check "grep -q 'SKIP: altro run' '$LOG'" "logga SKIP per il lock"
check "! grep -q 'PARZIALE' '$LOG'" "non si mette in attesa in parallelo"
teardown

# ------------------------------------------- 6b. il brief sta ancora lavorando
print -- "\n6b. Il file del briefing c'e', ma il job del brief non ha finito (2026-11-12)"
# Il brief scrive il file e poi lo ritocca ancora: partire al primo salvataggio
# analizza un testo che sta per cambiare. Il lock del brief dice "sto lavorando".
setup
scrivi_brief 20
mkdir -p "$FPIPE/logs/.lock_brief"
RC=$(run_sut)
check "[[ $RC -eq 0 ]]" "brief in corso → esce senza errore" "rc=$RC"
check "grep -q 'ATTESA: briefing ancora in lavorazione' '$LOG'" "logga l'attesa"
check "! grep -q 'PRONTO' '$LOG'" "NON parte prima della fine del brief"
rmdir "$FPIPE/logs/.lock_brief"
RC=$(run_sut)
check "grep -q 'PRONTO' '$LOG'" "finito il brief (lock tolto) → parte"
mkdir -p "$FPIPE/logs/.lock_brief"; touch -t 202609010000 "$FPIPE/logs/.lock_brief"
rm -f "$LOG"; RC=$(run_sut)
check "grep -q 'PRONTO' '$LOG'" "lock del brief vecchio di giorni (relitto) → non blocca per sempre"
teardown

# ------------------------------------------- 7. regressione sui briefing veri
print -- "\n7. Regressione: i 138 briefing reali sono tutti riconosciuti completi"
# Ogni file passa per lo SCRIPT VERO, non per una ri-scrittura del controllo:
# un test che ricopia la condizione verificherebbe la mia assunzione, non il codice.
setup
tot=0; accettati=0; storie_min=999; respinti=()
for f in "$BRIEF_REALI"/*.html(N); do
  cp "$f" "$BRIEF"
  rm -f "$LOG"
  n=$(grep -o 'class="story"' "$BRIEF" | wc -l | tr -d ' ')
  (( n < storie_min )) && storie_min=$n
  tot=$((tot+1))
  # WAIT_MAX=0 → nessuna attesa: o è completo subito, o viene respinto
  if [[ "$(run_sut 0 1)" -eq 0 ]] && grep -q 'PRONTO' "$LOG"; then
    accettati=$((accettati+1))
  else
    respinti+=("${f:t} (story=$n)")
  fi
done
check "[[ $tot -gt 100 ]]" "archivio trovato ($tot file)"
check "[[ $accettati -eq $tot ]]" "tutti accettati dallo script vero ($accettati/$tot)" \
      "respinti per errore: ${respinti[*]}"
check "[[ $storie_min -ge $MIN_STORIES_ATTESA ]]" "minimo storico di notizie = $storie_min (soglia $MIN_STORIES_ATTESA)"
teardown

# un briefing reale, passato per intero allo script
print -- "\n8. Un briefing reale, dentro lo script"
setup
cp "$(ls -1t "$BRIEF_REALI"/*.html | head -1)" "$BRIEF"
RC=$(run_sut)
check "[[ $RC -eq 0 ]]" "briefing reale accettato" "rc=$RC"
check "grep -q 'PRONTO' '$LOG'" "arriva ad avviare l'analisi"
check "! grep -q 'PARZIALE\|ERROR' '$LOG'" "nessun falso allarme"
teardown

print -- "\n=============================================================="
print -r -- "PASSATI: $PASS   ·   FALLITI: $FAIL"
print -r -- "=============================================================="
exit $(( FAIL > 0 ? 1 : 0 ))
