# Report della settimana passata — design

Data: 2026-12-28 · Approvato dal maintainer in chat (orario e consegna) · Modello di riferimento:
il report fatto a mano `daily_analysis/_weekly/2026-W52.html`.

**Perché.** I briefing raccontano un giorno alla volta. Serve un racconto unico della settimana, né
breve né lunghissimo (circa dieci minuti), con pochi grafici al posto di molti numeri.

**Decisioni del maintainer.** Lunedì mattina verso le 10:30, dopo l'analisi del giorno; invio
automatico su Telegram e copia sul Mac.

**Approcci.** (A, scelto) numeri, grafici e controlli in Python, testo del modello. (B) tutto al
modello: più semplice, ma un numero sbagliato passerebbe inosservato. (C) solo Python: sicuro, ma
non racconta niente.

**Come funziona.** `weekly_report.py prepara` scrive in `daily_analysis/_weekly/AAAA-Www/` i numeri
(`numeri.json`, `numeri.md`) e le fonti (`fonti/`: otto briefing, dal lunedì al lunedì dopo; sintesi,
schede, calendario). Il modello legge e scrive `testo.md` e `etichette.json`. `valida` controlla
sezioni, lunghezza, etichette e che ogni cifra esista nelle fonti; il modello lo lancia da sé e
corregge. `rendi` disegna i grafici e produce `report.html`. `run_weekly_report.sh` orchestra e spedisce.

**Se qualcosa non torna.** Cifre non ritrovate: il report esce con un avviso in cima. Testo mancante
o sezioni assenti: non esce, si riprova al giro dopo, tre tentativi, poi avviso sul telefono.

**Fuori.** Bozze LinkedIn, ricerca web, nuovi studi, previsioni.
