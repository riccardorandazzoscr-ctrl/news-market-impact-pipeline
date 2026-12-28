# Copia di sicurezza su Google Drive (dal 23/12/2026)

**Quando aprire questo file:** la copia si è fermata, o serve ripristinare l'archivio.

**Dove**: Google Drive di Riccardo, cartella «Copia mercati finanza» (ID nell'indice `~/Claude/CLAUDE.md`,
visibile solo a lui). Una copia sola, sostituita una volta a settimana, di norma la domenica verso le 11:30. Scelta di Riccardo.

**Dentro**: tutta `mercati_finanza/`: giornate di analisi, briefing, database dei prezzi, studi, programmi.
**Fuori**: ciò che si rifà da solo (`venv`, `logs`, `_mattino`, `exports`, cache), `.git` (sta su GitHub), le
vecchie copie `.pre-audit-`. `~/Claude/.env` sta fuori dalla cartella e non entra mai: se una chiave compare
in un file, la copia si ferma.

**Come funziona**
0. Il compito programmato dell'app Claude (`copia-mercati-finanza`) parte ogni giorno alle 11:30. Se
   `ultima_copia.txt` è di domenica scorsa o dopo, si ferma subito (dal 27/12).
1. Altrimenti lancia `copia_archivio.py prepara`: zip con
   copia SQLite integra, poi tagliato in pezzi da 6,5 MB, perché il connettore del Drive rifiuta file oltre ~7 MB.
2. Claude carica i pezzi e lancia `copia_archivio.py fatta <byte> <byte> …`: la data si segna
   (`logs/copia/ultima_copia.txt`) solo se ogni pezzo sul Drive pesa quanto quello sul Mac.
3. Solo dopo cestina i pezzi vecchi, che restano nel cestino del Drive per 30 giorni.

**Se si ferma**: il compito parte solo con l'app Claude aperta e il Mac acceso (se era chiusa recupera alla
riapertura). Senza internet l'app aspetta e parte appena la rete torna (visto il 27/12: rete dalle 14:42:02,
avvio alle 14:42:47). Se la rete cade a metà copia, ci riprova il giorno dopo. Il job della scorecard, il lunedì, avvisa su Telegram se l'ultima copia ha più di 10 giorni.

**Ripristino** (provato il 23/12 dai pezzi sul Mac): scaricare tutti i pezzi con la stessa data in una cartella vuota, poi
nel Terminale, da quella cartella:

```bash
cat "Copia mercati finanza "*.zip.[0-9][0-9] > copia.zip && ditto -x -k copia.zip .
```

Esce la cartella `mercati_finanza/`, da mettere in `~/Claude/`. Poi: ricreare il venv (comando in `CLAUDE.md`),
rimettere le chiavi in `~/Claude/.env`, ricaricare i job ([routine_giornaliera.md](routine_giornaliera.md)).
Il compito programmato si ricrea chiedendolo a Claude.
