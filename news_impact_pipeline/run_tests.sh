#!/bin/bash
# Esegue tutte le suite di test del progetto. Un solo comando, un solo esito.
#
#   ./run_tests.sh              # tutto
#   ./run_tests.sh asset        # solo l'universo asset
#   ./run_tests.sh briefing     # solo il guardiano sul briefing in ingresso
#   ./run_tests.sh analisi      # solo il guardiano sull'analisi in uscita
#   ./run_tests.sh stato        # solo le sei fasi di completamento della giornata
#   ./run_tests.sh watchdog     # solo il tetto di durata e il lock
#   ./run_tests.sh rianalisi    # solo la rianalisi dopo una research (dati congelati al brief)
#   ./run_tests.sh analogues    # solo il filtro sotto-tema di analogues.py
#   ./run_tests.sh copia        # solo la copia settimanale su Google Drive
#   ./run_tests.sh forecast     # solo ledger delle previsioni (R09)
#   ./run_tests.sh usage        # solo il parser dei consumi del run headless
#   ./run_tests.sh prezzi       # solo finestra, stato della barra e diagnosi serie
#   ./run_tests.sh brief        # solo il job che produce il briefing (07:40)
#   ./run_tests.sh quant        # solo il Run 11: definizioni del protocollo e replay esplorativo
#   ./run_tests.sh caso         # solo il confronto degli analoghi con date a caso
#   ./run_tests.sh anteprima    # solo l'anteprima settimanale dal calendario
#   ./run_tests.sh settimana    # solo il report della settimana passata
#
# I test sono NON distruttivi: leggono il DB e lanciano i tool in sola lettura.
# L'unica eccezione è `update_market_data.py`, rilanciato per verificare che sia
# idempotente — cioè che NON aggiunga righe se non ce ne sono di nuove.
set -uo pipefail
cd "$(dirname "$0")"
V=venv/bin/python
FILTRO="${1:-tutto}"
FALLITE=0

run() {   # run <etichetta> <file> [args...] — .py col venv, .sh con zsh
  echo
  echo "############################################################"
  echo "# $1"
  echo "############################################################"
  case "$2" in
    *.sh) INTERPRETE=(/bin/zsh) ;;
    *)    INTERPRETE=($V) ;;
  esac
  if "${INTERPRETE[@]}" "$2" "${@:3}"; then
    echo "→ $1: OK"
  else
    echo "→ $1: FALLITA"
    FALLITE=$((FALLITE + 1))
  fi
}

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "caso" ] && \
  run "date a caso — riga nelle schede e revisione nello scorecard" tests/test_date_a_caso.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "analogues" ] && \
  run "analogues.py — filtro sotto-tema (unione vs --match-all)" \
      tests/test_analogues_match_all.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "analogues" ] && \
  run "analogues.py — verso e riferimento" tests/test_analogues_direction.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "analogues" ] && \
  run "analogues.py — eventi distinti nella stessa data (R02)" tests/test_analogues_events.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "analogues" ] && \
  run "analogues.py — date di una scheda escluse dalla libreria" tests/test_analogues_card_exclusions.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "stato" ] && \
  run "stato giornata — le sei fasi, il riuso delle schede, la ricevuta di consegna" \
      tests/test_stato_giornata.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "cpi" ] && \
  run "CPI lab — protocollo, calendario, replay e ricevuta" tests/test_cpi_lab.py
[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "cpi" ] && \
  run "CPI lab — giro automatico: calendario MarketWatch, BLS, record verificato o escluso" tests/test_cpi_lab_auto.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "anteprima" ] && \
  run "Anteprima settimanale — calendario, scenari, validatore, render" tests/test_weekly_preview.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "settimana" ] && \
  run "Report della settimana — finestra, numeri, validatore, render" tests/test_weekly_report.py
[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "settimana" ] && \
  run "Report della settimana — il job: attese, tentativi, ricevuta" tests/test_run_weekly_report.sh

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "quant" ] && \
  run "quant — Run 11: definizioni del protocollo e replay esplorativo (sola lettura)" \
      tests/test_quant_reazione.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "quant" ] && \
  run "quant — Run 11b: reazione, reazione di oggi e seguito contro il normale in event_study.py" \
      tests/test_event_study_reazione.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "forecast" ] && \
  run "forecast — uso dichiarato, scenario, correzioni e valutazione congelata (R09)" \
      tests/test_forecast_tracking.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "copia" ] && \
  run "copia — zip settimanale per Google Drive: cosa entra, chiavi, pezzi, ricevuta" \
      tests/test_copia_archivio.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "precisione" ] && \
  run "precisione — ingestione, benchmark, cutoff e filtri" tests/test_precisione.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "monthly" ] && \
  run "mensile — regimi e scorecard scelti per data del report, non ultimi in assoluto (R12)" \
      tests/test_monthly_digest.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "usage" ] && \
  run "consumi — parser del grezzo di claude -p (registro unico, R14)" tests/test_record_usage.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "usage" ] && \
  run "consumi — $/scheda utile e $/giornata completata (R14)" tests/test_usage_report.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "usage" ] && \
  run "consumi — nessun job lancia claude -p senza spegnere l'advisor" tests/test_no_advisor.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "prezzi" ] && \
  run "prezzi — cambio di contratto di Brent e margine" tests/test_cambi_contratto.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "prezzi" ] && \
  run "prezzi — finestra sovrapposta, barra provvisoria, freschezza e buchi" \
      tests/test_price_updates.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "asset" ] && \
  run "universo asset — registro, dati, mappa, integrazione, regressione" \
      tests/test_asset_universe.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "brief" ] && \
  run "morning brief — il job che PRODUCE il briefing delle 07:40" \
      tests/test_morning_brief.sh

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "briefing" ] && \
  run "briefing — guardiano contro il run su file scritto a metà" \
      tests/test_briefing_race.sh

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "parser" ] && \
  run "parse_briefing/render_report — corpo multi-paragrafo, fonti con URL, link interni" \
      tests/test_parse_briefing.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "kb" ] && \
  run "kb — parser unico dei metadati, schema validato, scanner dell'indice" \
      tests/test_kb_index.py

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "kb" ] && \
  run "kb — recupero: dalle proposte approvate alle righe del registro" \
      recupero.py --check

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "kb" ] && \
  run "kb — lacune: etichette, chiusura e riapertura, episodi senza verso" lacune.py --check
[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "kb" ] && \
  run "kb — calendari delle riunioni: date BoJ/BCE su riunioni di altre banche" calendari_riunioni.py --check

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "analisi" ] && \
  run "analisi — guardiano contro il run interrotto a metà" \
      tests/test_index_incompleto.sh

[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "watchdog" ] && \
  run "watchdog — tetto sul run appeso e lock a prova di kill" \
      tests/test_watchdog.sh
[ "$FILTRO" = "tutto" ] || [ "$FILTRO" = "rianalisi" ] && \
  run "rianalisi — research in giornata, dati congelati al brief" \
      tests/test_rianalisi_kb.sh

echo
echo "============================================================"
if [ "$FALLITE" -eq 0 ]; then
  echo "TUTTE LE SUITE VERDI"
else
  echo "SUITE FALLITE: $FALLITE"
fi
echo "============================================================"
exit "$FALLITE"
