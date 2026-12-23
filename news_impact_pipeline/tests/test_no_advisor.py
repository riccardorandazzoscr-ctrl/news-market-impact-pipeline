#!/usr/bin/env python3
"""Regole che ogni job con `claude -p` deve rispettare prima della chiamata.

1. Advisor spento (decisione 2026-11-25). Rilegge l'intero contesto con lo stesso modello
   del run (Opus 5.5) e costava ~$1-1,5 a chiamata (+40-50% sul run giornaliero) senza un
   beneficio dimostrato. `advisorModel` sta nel settings utente, che i `claude -p` di
   launchd leggono: l'unica difesa è la variabile d'ambiente nello script.
2. EFFORT_AUTO=0 (2026-12-22): senza, il mod effort-optimizer del settings utente scavalca
   `--effort` (dal 2026-12-01 brief e analisi giravano a high/xhigh).
3. Niente connettori (2026-12-23). Con bypassPermissions un job può inviare email, cestinare
   file su Drive, cancellare pagine Notion, e il brief legge pagine web qualsiasi. Tutti
   usano --strict-mcp-config; il brief, che cerca le newsletter FT su Gmail, usa invece il
   blocco selettivo SOLO_GMAIL (provato in test_morning_brief.sh).
4. comune.sh caricato: Mac sveglio, avvisi sul telefono, chiave lunga per l'accesso.

Non distruttivo: legge solo gli script.
"""
import re
import sys
from pathlib import Path

PIPE = Path(__file__).resolve().parents[1]
PRIMA = {"advisor": re.compile(r"^export CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1\b", re.M),
         "effort": re.compile(r"^export EFFORT_AUTO=0\b", re.M),
         "comune.sh": re.compile(r'^source "\$PIPE/comune\.sh"', re.M)}
# La chiamata vera con le sue righe di continuazione, non i commenti.
CALL = re.compile(r'^[^#\n]*"\$CLAUDE" -p(?:[^\n]*\\\n)*[^\n]*', re.M)

job = [p for p in sorted(PIPE.glob("*.sh")) if CALL.search(p.read_text())]
assert len(job) >= 6, f"trovati solo {[p.name for p in job]}: il glob non vede i job?"
rotti = 0
for p in job:
    t = p.read_text()
    c = CALL.search(t)
    manca = [n for n, x in PRIMA.items() if not (e := x.search(t)) or e.start() > c.start()]
    blocco = '--settings "$SOLO_GMAIL"' if p.name == "run_morning_brief.sh" else "--strict-mcp-config"
    manca += ["connettori"] if any(blocco not in m[0] for m in CALL.finditer(t)) else []
    rotti += bool(manca)
    print(f"  {'✗' if manca else '✓'} {p.name}{' — manca: ' + ', '.join(manca) if manca else ''}")
print(f"\nregole dei job: {len(job) - rotti} passati, {rotti} falliti")
sys.exit(1 if rotti else 0)
