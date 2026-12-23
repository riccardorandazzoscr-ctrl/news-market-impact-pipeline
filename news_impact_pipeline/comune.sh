# comune.sh — pezzi condivisi dai job che lanciano `claude -p` (2026-12-23).
# Si carica con `source "$PIPE/comune.sh"`, dopo PIPE e LOGDIR; LOG serve solo ad avvisa.

# Mac sveglio finché lo script vive: il riposo scatta dopo un minuto di inattività e
# il 21/12/2026 ha congelato il brief per due ore. Non vale a coperchio chiuso.
/usr/bin/caffeinate -is -w $$ >/dev/null 2>&1 &!

# Accesso senza scadenza breve: la chiave di `claude setup-token` dura un anno, usa
# l'abbonamento (non è una API key) e sta in ~/Claude/.env. Con lei i connettori di
# claude.ai non si vedono: va bene a tutti i job tranne il brief, che la tiene di riserva.
# Vale l'ultima riga scritta, così il rinnovo è una riga in più. Ritorna 1 se non c'è.
usa_chiave_lunga() {
  local k=$(grep -E '^CLAUDE_CODE_OAUTH_TOKEN=' "$HOME/Claude/.env" 2>/dev/null | tail -1 | cut -d= -f2-)
  [[ -n "$k" ]] && export CLAUDE_CODE_OAUTH_TOKEN="$k"
}

# I messaggi con cui Claude dice che l'accesso non vale più (da cercare con grep -E).
ERR_LOGIN='Failed to authenticate|Invalid authentication|API Error: 401|Not logged in|Please run /login'
rimedio_login() {
  if [[ -n "${CLAUDE_CODE_OAUTH_TOKEN:-}" ]]; then
    print -r -- "chiave lunga di Claude rifiutata: rifalla con 'claude setup-token' e aggiornala in ~/Claude/.env"
  else
    print -r -- "login Claude scaduto: esegui 'claude auth login' nel Terminale"
  fi
}

# avvisa TITOLO TESTO — sul Mac e sul telefono. Prima un guasto si vedeva solo sul Mac.
# Lo stesso testo parte una volta al giorno: i job riprovano, il telefono no.
avvisa() {
  local riga="$(date +%Y-%m-%d) $1: $2" fatti="$LOGDIR/avvisi_inviati.txt"
  /usr/bin/osascript -e 'on run a' \
    -e 'display notification (item 2 of a) with title (item 1 of a) sound name "Basso"' \
    -e 'end run' -- "$1" "$2" >/dev/null 2>&1
  grep -Fxqs -- "$riga" "$fatti" && return 0
  /bin/zsh "$PIPE/send_telegram.sh" --messaggio "⚠️ $1: $2" >> "$LOG" 2>&1 \
    && print -r -- "$riga" >> "$fatti"
  return 0
}

# guasto TITOLO TESTO — riga ERROR nel log (la funzione `log` è dello script) e avviso.
guasto() { log "ERROR: $2"; avvisa "$1" "$2"; }
