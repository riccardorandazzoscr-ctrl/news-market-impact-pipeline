# Convenzioni di lettura degli asset

**Quando aprire questo file:** stai scrivendo una scheda che tocca obbligazionario,
small cap, oro/minatori, spesa AI o consumo USA. Sono i casi in cui **il livello di
un asset da solo dice la cosa sbagliata.**

## ⚠ Obbligazionario: la convenzione di segno è mista, di proposito

**Rendimenti** (salgono in un selloff): `^TNX` 10Y, `^FVX` 5Y, `^TYX` 30Y.

**Prezzi di ETF** (scendono nello stesso selloff): `IEF`, `IEAG.AS`, `EXX6.DE`,
`IGLT.L` (gilt), `2561.T` (JGB), `VGB.AX` (ACGB).

Un selloff obbligazionario globale sincronizzato stampa quindi `^TYX` **positivo** e
gli altri **negativi**: è **accordo, non divergenza**. Ogni scheda che ne tocca due
deve dirlo esplicitamente.

**Unità (dal 2026-12-23).** La reazione di rendimenti e spread si misura in **punti base**, cioè
in differenza (`PUNTI_BASE` in `event_study.py`). In percentuale lo stesso movimento si gonfia quando
i tassi partono bassi: la scheda del 21/12 dava ~+14 bp su `^FVX`, la mediana vera è +9,1. La tabella
«Seguito» resta in % perché la leggono il ledger e il test in corso sulle bande. z, percentili e
giudizio «più forte / più debole» usano i log-rendimenti e non cambiano.

## ⚠ Tre asset da leggere come SPREAD, non come livello

Dal 2026-08-29.

| coppia | cosa misura | perché il livello non basta |
|---|---|---|
| `IWM`/`^GSPC` | fattore dimensione | `IWM` correla **0,87** con l'indice: da solo non dice nulla. Lo spread ha dev.std 0,81%/giorno e supera l'1% nel 19% delle sedute |
| `GDX`/`GC=F` | leva dei minatori sull'oro | β **1,58**. Agosto 2026: oro +15,6%, `GDX` +36,3% |
| `SOXX`/`XLU` | dove va la spesa AI: chip o rete elettrica | `XLU` è ortogonale al tech (0,31; residuo −0,21 al netto del mercato) |

**Il caso `GDX` ha un secondo livello**: in un vero deleveraging `GDX` è **equity** e
può scendere col mercato invece che col metallo. Quella divergenza **è essa stessa il
segnale**, non un errore di lettura.

`GRID` è stato valutato e **scartato** il 2026-08-29: correlava 0,80 con `SOXX`, cioè
confondeva i due canali invece di separarli.

## ⚠ Consumo USA: leggi il RAPPORTO, non il livello

Dal 2026-08-27. La rotazione difensiva sta in **`XLY`/`XLP`** — i livelli sono
dominati dal beta di mercato.

- `XLY` è cap-weighted e dominato da Amazon+Tesla: **correla 0,89 con `^GSPC`**. Da
  solo non è il consumatore, è mezzo mega-cap tech.
- `XRT` (retail, pesi distribuiti) correla 0,76 con `XLY` e 0,71 con `^GSPC`. È la
  **correzione di quella distorsione, non un duplicato**: su una notizia di spesa
  delle famiglie usali insieme e commenta la divergenza.
- `XLY` e `XLP` correlano solo **0,54** fra loro — sono davvero due cose diverse.

## 🔴 Rame: la dislocazione tariffaria non è misurabile

`HG=F` è **Comex**, il lato interno alla dislocazione. Manca il riferimento LME.
Dettaglio e candidati già scartati in [copertura_asset.md](copertura_asset.md).

## ⚠ Cambi (`=X`): la chiusura la calcoliamo noi, e la mossa sta in R0

Dal 2026-12-27. Yahoo dà giusti apertura, massimo e minimo dei cambi, ma come chiusura
ripete il prezzo di **inizio** giornata. Prima della correzione il crollo del franco del
15/01/2015 (−16%) risultava il 16. Ora `chiusure_fx()` in `bootstrap_market_data.py`
rimette il prezzo di fine giornata a ogni download, e tutto lo storico è stato riscritto.

- **Non compensare più a mano**: niente letture a T+1 «perché la barra è sfasata».
- Le schede fino al 27/12/2026 e il ledger **non sono stati riscritti**: sui cambi la loro
  «reazione del giorno» misura la seduta prima della notizia. Non confrontarle con le nuove.
- La giornata finisce a mezzanotte di Londra. Una notizia di Tokyo uscita alle 8:30 locali
  (23:30 di Londra, in inverno) cade per mezz'ora nella barra del giorno prima.
- Il venerdì vale l'ultimo prezzo orario; oltre i due anni la fonte non lo dà e si usa
  l'apertura del lunedì tenuta dentro minimo e massimo del venerdì. Errore tipico 0,07%.
- Restano deboli due serie, per colpa della fonte: `IDR=X` (i prezzi giornalieri e orari di
  Yahoo non concordano) e `CNY=X`, che a volte resta fermo per giorni (18–23/12/2026: stesso
  prezzo). Se la chiusura è identica alla precedente, la reazione non è misurabile.
- `DX-Y.NYB` era ed è giusto.
- Previsioni registrate prima del 27/12 e ancora in attesa (47 righe): l'attesa viene dalla
  serie vecchia, l'esito dalla nuova. Lo stesso vale per le righe sui cambi dei test in avanti.
- Prezzi di prima: `~/Claude/_backups/cambi-20261227/`.
