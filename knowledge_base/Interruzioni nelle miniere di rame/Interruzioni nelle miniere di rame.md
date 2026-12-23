# Interruzioni nelle miniere di rame: scioperi, incidenti, blocchi e riaperture — regime ed episodi storici (2011–presente)

Compilato da Claude il 23 dicembre 2026 su richiesta esplicita di Riccardo, per chiudere la lacuna `interruzioni-miniere-rame` segnalata il 22 dicembre 2026.

Quando una grande miniera di rame si ferma, il canale verso il prezzo è chiaro: meno offerta, pressione al rialzo. Ma nei 22 episodi di fermo misurabili qui il rame Comex si è mosso nel giorno di appena +0,13% in mediana, con oscillazioni non più ampie di quelle di un giorno qualsiasi. Il segno atteso è quindi solido, l'effetto medio no: quasi sempre la notizia è piccola, già attesa o coperta da altro.

## §1 Sintesi esecutiva

Primo punto: la singola notizia di miniera di solito non muove il rame. Su 22 fermi, 12 hanno avuto una reazione nel verso atteso: poco più di una moneta lanciata in aria. L'ampiezza tipica (|z| mediano 0,55, cioè quante volte il movimento supera la normale oscillazione) non supera quella di un giorno comune (0,67).

Secondo punto: le reazioni ampie esistono e hanno un tratto comune. I due rialzi maggiori sono la dichiarazione di forza maggiore (l'azienda avvisa i clienti che non potrà consegnare) a Escondida nel febbraio 2017 (+4,3%) e a Grasberg nel settembre 2025 (+3,7%).\[1\]\[2\] Anche le altre due dichiarazioni di forza maggiore a Grasberg, nel 2011 e nel 2013, hanno coinciso con un rialzo (+2,0% e +1,0%).\[3\]\[4\] Sono quattro casi su quattro, ma N=4 e il gruppo è stato riconosciuto dopo aver visto i prezzi: è un'ipotesi da verificare sui casi futuri, non un risultato.

Terzo punto: contano la dimensione e la durata. Escondida vale circa il 5% del rame mondiale,\[1\] Grasberg circa il 3%,\[5\] Las Bambas circa il 2%.\[6\] Un fermo di dieci giorni in una miniera da 164.600 tonnellate l'anno, come Los Bronces nel dicembre 2026,\[7\] toglie circa 4.500 tonnellate: una frazione minima dell'offerta annua.

Quarto punto: le riaperture non sono lo specchio dei fermi. Su 9 casi la reazione mediana è −0,28%, con 6 su 9 nel verso atteso (N<10, INDICATIVE ONLY).

**Dove l'event study è affidabile:** nel dire quanto poco pesa, in media, una notizia di miniera nel giorno in cui esce. **Dove non lo è:** nel prevedere il seguito a più giorni, dominato da dollaro, Cina e dazi, e nel misurare le riaperture, che sono troppo poche.

## §2 Tassonomia dei canali di trasmissione

**Canale A — Fermo della produzione (direzionale, al rialzo).** Incidente, sciopero o blocco → la miniera estrae meno → meno concentrato (il minerale lavorato che va alle fonderie) → pressione al rialzo su `HG=F`. Deve essere vero che il fermo non era già atteso e che le scorte non bastano a coprirlo. Se una delle due manca, il prezzo resta fermo.

**Canale B — Forza maggiore (direzionale, al rialzo).** Dichiarazione formale → i clienti devono cercare rame altrove → il fermo diventa un ammanco certo. È il passaggio da "forse perderemo produzione" a "consegne sospese". Che muova il prezzo più del canale A è solo un'ipotesi (§1).

**Canale C — Riapertura o accordo (direzionale, al ribasso).** Fine dello sciopero, permesso di ripartire, accordo evitato all'ultimo → torna l'offerta attesa → pressione al ribasso su `HG=F`. Spesso il mercato non aveva mai prezzato del tutto il fermo, quindi c'è poco da restituire.

**Canale D — Decisione politica (direzionale).** Sentenza, ordine del governo o negoziato → cambia la probabilità che la miniera produca per anni, non per giorni. Cobre Panamá è il caso di riferimento.

**Amplificatori (cambiano l'ampiezza, non il segno).** Quota della miniera sull'offerta mondiale; durata prevista; scorte nei magazzini delle borse; tassi di trattamento delle fonderie già bassi, segno che il concentrato scarseggia.

**Confondenti.** Il rame risponde molto a Cina, dollaro e politica commerciale. Il caso estremo è il 2025: fra febbraio e luglio l'attesa dei dazi americani ha gonfiato il prezzo di New York rispetto a Londra, e il 31 luglio `HG=F` ha perso il 22% in una seduta per l'esclusione del rame raffinato dai dazi.

**Asset in database.** Solo `HG=F` ha un legame diretto e viene usato come riferimento. Peso cileno, sol peruviano e azioni delle miniere di rame non sono nel database.

## §3 Catalogo di episodi-ancora datati

Il verso segue una regola fissa, decisa dal tipo di evento e non dal prezzo: fermo, sciopero, voto di sciopero o forza maggiore = `pos`; riapertura, accordo o negoziato per riaprire = `neg`. La data è la prima seduta Comex in cui la notizia era pubblica prima della chiusura ufficiale (circa le 17:00 UTC). Tutte le righe portano `supply_disruption` e `mine_disruption`: il secondo distingue il rame dal petrolio (vedi §6).

| Data | Asset | Verso | Meccanismo | Evento | Note |
|---|---|---|---|---|---|
| 2011-10-26 | HG=F | pos | supply_disruption, mine_disruption, mine_strike | Freeport dichiara forza maggiore a Grasberg (Indonesia) durante lo sciopero | Pubblicata alle 07:07 UTC, prima della seduta americana.\[3\] Sciopero iniziato a metà settembre, quindi in parte atteso. |
| 2013-04-11 | HG=F | pos | supply_disruption, mine_disruption, mine_accident | Frana a Bingham Canyon (Stati Uniti) | Frana la sera precedente, circa 21:30 ora locale; nessun ferito.\[8\] La società aveva già evacuato: rischio in parte noto. |
| 2013-05-15 | HG=F | pos | supply_disruption, mine_disruption, mine_accident | Grasberg fermata dopo il crollo di una galleria | Crollo il giorno prima. La società calcola la produzione persa a partire da questa data.\[4\] Le fonti divergono sul momento esatto dello stop. |
| 2013-06-12 | HG=F | pos | supply_disruption, mine_disruption, mine_accident | Freeport dichiara forza maggiore a Grasberg | Circa 1.360 tonnellate al giorno in meno; 80 milioni di libbre perse dal 15 maggio.\[4\] |
| 2017-02-09 | HG=F | pos | supply_disruption, mine_disruption, mine_strike | Inizia lo sciopero a Escondida (Cile) | Trattativa già fallita: evento in gran parte atteso.\[1\] |
| 2017-02-10 | HG=F | pos | supply_disruption, mine_disruption, mine_strike | BHP dichiara forza maggiore a Escondida | Impianti completamente fermi secondo il sindacato.\[1\] Stesso evento della riga precedente: non è un caso indipendente. |
| 2017-03-23 | HG=F | neg | supply_disruption, mine_disruption, mine_strike, mine_restart | Il sindacato di Escondida annuncia la fine dello sciopero | Notizia alle 16:07 UTC, prima della chiusura.\[9\] I lavoratori tornano al vecchio contratto: disputa rinviata di 18 mesi. |
| 2018-08-16 | HG=F | neg | supply_disruption, mine_disruption, mine_strike, mine_restart | Accordo a Escondida, sciopero evitato | Notizia del 15 agosto dopo la chiusura.\[10\] Il giorno prima il rame era crollato per la crisi turca: rimbalzo tecnico probabile. |
| 2019-06-14 | HG=F | pos | supply_disruption, mine_disruption, mine_strike | Inizia lo sciopero a Chuquicamata (Cile) | Miniera rimasta sopra il 60% della capacità.\[11\] |
| 2019-06-28 | HG=F | neg | supply_disruption, mine_disruption, mine_strike, mine_restart | I lavoratori di Chuquicamata rientrano dopo 14 giorni | Voto la sera prima. Produzione persa stimata in 7.000 tonnellate.\[11\] |
| 2021-08-02 | HG=F | pos | supply_disruption, mine_disruption, mine_strike | Il sindacato di Escondida rifiuta l'offerta e vota lo sciopero | Voto chiuso nel fine settimana.\[12\] È una minaccia: mancava ancora la mediazione obbligatoria. |
| 2022-04-20 | HG=F | pos | supply_disruption, mine_disruption, mine_politics | Las Bambas (Perù) cessa la produzione per l'occupazione dei terreni | Stop annunciato con anticipo dalla società: in parte atteso.\[6\] |
| 2022-06-10 | HG=F | neg | supply_disruption, mine_disruption, mine_politics, mine_restart | Le comunità concedono una tregua, Las Bambas può ripartire | Notizia del 9 giugno alle 20:14 UTC, dopo la chiusura.\[13\] Stesso giorno del dato americano sull'inflazione: confondente forte. |
| 2022-06-22 | HG=F | pos | supply_disruption, mine_disruption, mine_strike | Sciopero nazionale alla Codelco (Cile) | Protesta contro la chiusura della fonderia Ventanas.\[14\] Timori di recessione dominanti in quei giorni. |
| 2022-12-16 | HG=F | pos | supply_disruption, mine_disruption, mine_politics | Panama ordina di sospendere le operazioni a Cobre Panamá | Notizia alle 01:02 UTC.\[15\] Ordine rimasto senza effetto immediato sulla produzione. |
| 2023-11-24 | HG=F | pos | supply_disruption, mine_disruption, mine_politics | First Quantum sospende la produzione a Cobre Panamá per il blocco del porto | Notizia nel giorno del Ringraziamento americano, mercato quasi chiuso.\[16\] |
| 2023-11-28 | HG=F | pos | supply_disruption, mine_disruption, mine_politics | La Corte suprema di Panama dichiara incostituzionale il contratto | Notizia alle 11:05 UTC.\[17\] Il fermo, prima legato al blocco del porto, diventa potenzialmente permanente. Vicina alla riga precedente. |
| 2024-08-13 | HG=F | pos | supply_disruption, mine_disruption, mine_strike | Inizia lo sciopero a Escondida | BHP continua a produrre con un piano di emergenza; domanda cinese debole.\[18\] |
| 2024-08-16 | HG=F | neg | supply_disruption, mine_disruption, mine_strike, mine_restart | Accordo fra BHP e sindacato, sciopero sospeso | Notizia alle 13:53 UTC.\[19\] Sciopero durato tre giorni. |
| 2025-05-27 | HG=F | pos | supply_disruption, mine_disruption, mine_accident | Ivanhoe ritira le stime di produzione di Kakula (Congo) dopo le scosse | Annuncio del 26 maggio, giorno festivo negli Stati Uniti.\[20\] Fase dei dazi: prezzo di New York distorto. |
| 2025-08-01 | HG=F | pos | supply_disruption, mine_disruption, mine_accident | Crollo a El Teniente (Cile), attività sotterranee fermate | Crollo del 31 luglio.\[21\] Il giorno prima `HG=F` aveva perso il 22% per i dazi: reazione non attribuibile. |
| 2025-08-11 | HG=F | neg | supply_disruption, mine_disruption, mine_accident, mine_restart | Autorizzata la riapertura parziale di El Teniente | Via libera nel fine settimana, solo per le aree non colpite.\[22\] |
| 2025-09-09 | HG=F | pos | supply_disruption, mine_disruption, mine_accident | Colata di fango a Grasberg, sette lavoratori bloccati, estrazione sospesa | Durata del fermo ancora ignota.\[23\] |
| 2025-09-24 | HG=F | pos | supply_disruption, mine_disruption, mine_accident | Freeport dichiara forza maggiore a Grasberg | Notizia alle 14:58 UTC.\[2\] Stesso incidente della riga precedente, ma informazione nuova e molto più grave. |
| 2026-09-24 | HG=F | pos | supply_disruption, mine_disruption, mine_accident | Escondida fermata dopo la morte di un lavoratore | Notizia del 23 settembre dopo le 18:00 UTC, quindi dopo la chiusura.\[24\] Prezzo già a livelli record.\[25\] |
| 2026-09-25 | HG=F | neg | supply_disruption, mine_disruption, mine_accident, mine_restart | Escondida riprende gradualmente l'attività | Reuters la pubblica alle 00:22 UTC del 25, dopo la chiusura del 24.\[33\] Fermo durato circa un giorno: caso legato alla riga precedente. |
| 2026-09-29 | HG=F | pos | supply_disruption, mine_disruption, mine_strike | I sindacati di Centinela (Cile) votano lo sciopero | Voto del giorno prima, 98,73% a favore; mediazione ancora da fare.\[26\] |
| 2026-10-07 | HG=F | pos | supply_disruption, mine_disruption, mine_strike | Inizia lo sciopero a Centinela | Poco più di 700 lavoratori. La società dirà poi di aver mantenuto la produzione normale.\[27\] |
| 2026-10-12 | HG=F | pos | supply_disruption, mine_disruption, mine_accident | Valanga a El Teniente, due morti | Avvenuta domenica 11.\[28\] Bloomberg attribuisce il rialzo anche alle attese sui tassi.\[29\] |
| 2026-10-19 | HG=F | neg | supply_disruption, mine_disruption, mine_strike, mine_restart | Ratificato l'accordo a Centinela, fine dello sciopero | Annuncio di domenica 18.\[27\] |
| 2026-11-17 | HG=F | neg | supply_disruption, mine_disruption, mine_politics, mine_restart | Panama annuncia negoziati formali per riaprire Cobre Panamá | Annuncio nella tarda serata del 16.\[30\] È un aumento di probabilità, non una riapertura. |
| 2026-12-21 | HG=F | pos | supply_disruption, mine_disruption, mine_accident | Los Bronces (Cile) sospesa per 10 giorni dopo gli sversamenti | Sospensione del fine settimana.\[7\]\[31\] Circa 4.500 tonnellate: evento piccolo. Seguito non ancora osservabile. |

**Episodi considerati e lasciati fuori dalla tabella.** Il blackout cileno del 25 e 26 febbraio 2025: fermo e ripartenza cadono nella stessa seduta. L'accordo che ha chiuso lo sciopero della Codelco nel giugno 2022: non è chiaro in quale seduta sia diventato pubblico. Il fermo iniziale di Kakula nel maggio 2025 e l'accordo con i supervisori di Escondida del 14 ottobre 2026: stesso motivo. Lo sciopero di Mantoverde del gennaio 2026: fonte non consultabile. Il rinvio di Grasberg al 2028 circolato nel maggio 2026: smentito dalla casa madre pochi giorni dopo.\[32\]

## §4 Statistiche indicative

Reazione del giorno su `HG=F`, misurata con `event_study.py` sui prezzi del database fino al 22 dicembre 2026. Los Bronces è in catalogo ma non in questi conti, perché mancano le sedute successive.

| Gruppo | N | Gruppi indipendenti | Reazione mediana | Quartili | Nel verso atteso |
|---|---|---|---|---|---|
| Fermi (`pos`) | 22 | 17 | +0,13% | da −0,65% a +0,96% | 12 su 22 |
| Riaperture (`neg`) | 9 | 9 | −0,28% | da −0,36% a +0,11% | 6 su 9, INDICATIVE ONLY |

I "gruppi indipendenti" contano una volta sola gli eventi distanti meno di dieci sedute l'uno dall'altro, perché i loro risultati si sovrappongono. L'autunno 2026 cileno, per esempio, vale quattro righe ma un solo gruppo.

Il seguito a T+1, T+3, T+5 e T+10 oscilla attorno a zero e non si distingue da quello di giorni qualsiasi. Dopo i fermi la mediana a T+5 è +0,88% e a T+10 −0,14%. È una descrizione, non una previsione.

Per rifare i conti: `analogues.py find --theme commodity_energy --subtheme mine_disruption --direction pos --direction-reference HG=F`, poi `event_study.py` sulle date ottenute.

## §5 Fasi di regime

**2011–2015, offerta in crescita.** Prezzi in discesa dai massimi e nuove miniere in arrivo. I fermi, anche lunghi, sono assorbiti.

**2016–2019, stagione dei contratti.** Il rischio principale sono i rinnovi sindacali cileni. Sono date note in anticipo, quindi la sorpresa è piccola.

**2020–2023, pandemia e politica.** Il rischio si sposta verso comunità locali e governi: Perù e Panama. La perdita di Cobre Panamá è la prima chiusura di lunga durata del campione.

**2024–presente, concentrato scarso.** Fonderie in concorrenza per il minerale, incidenti gravi in miniere grandi, prezzo americano distorto dai dazi per parte del 2025.

## §6 Caveat metodologici

**Come distinguere rame e petrolio.** Il token `supply_disruption` raccoglie soprattutto petrolio e gas. Per il rame va usato `mine_disruption`, che esiste solo in questo studio. I token `mine_strike`, `mine_accident`, `mine_politics` e `mine_restart` restringono ancora, ma riducono N.

**Ricerche sul petrolio.** Le righe di questo studio non entrano nei gruppi del petrolio quando si indicano verso e asset di riferimento. Una ricerca con il solo `supply_disruption`, senza direzione, mescola invece rame e petrolio: va sempre precisata.

**Il verso è un'attesa, non un esito.** È assegnato con la regola di §3 anche quando il prezzo è andato dalla parte opposta. Un verso `pos` con reazione negativa resta in tabella.

**Selezione.** Gli episodi sono scelti per evento, ma partendo da ciò che la stampa specializzata in inglese ha raccontato. I fermi piccoli e ignorati mancano. Se ci fossero, l'effetto medio sarebbe probabilmente ancora più debole.

**Attese non misurate.** Non esiste una serie che dica quanto di uno sciopero fosse già nel prezzo. Le note segnalano i casi evidenti.

**Fonti.** Le pagine principali sono state aperte e controllate. Per lo sciopero di Escondida del 2024 e la frana di Bingham Canyon ci si è basati anche sui riassunti dei risultati di ricerca.

```yaml
---
title: "Interruzioni nelle miniere di rame: scioperi, incidenti, blocchi e riaperture — regime ed episodi storici (2011–presente)"
date_compiled: 2026-12-23
primary_theme: commodity_energy
sub_themes: [mine_disruption, supply_disruption, mine_strike, mine_accident, mine_politics, mine_restart]
relevant_assets: [HG=F]
external_assets_mentioned:
  - "Rame LME a tre mesi — riferimento mondiale, non distorto dai dazi americani"
  - "Azioni Freeport-McMoRan, BHP, Antofagasta, Anglo American, First Quantum, Ivanhoe — esposizione diretta alla miniera colpita"
  - "Peso cileno e sol peruviano — valute dei maggiori produttori"
time_window:
  start: 2011-01-03
  end: present
regime_phases:
  - supply_growth_absorbs_outages: 2011-01-03 to 2015-12-31
  - scheduled_labour_risk: 2016-01-01 to 2019-12-31
  - pandemic_and_political_risk: 2020-01-01 to 2023-12-31
  - concentrate_scarcity: 2024-01-01 to present
keywords: [rame, copper, miniera, miniere, mine, mining, sciopero, strike, forza maggiore, force majeure, sospensione, suspension, incidente in miniera, frana, valanga, Cile, Chile, Perù, Panama, Indonesia, Escondida, Grasberg, Los Bronces, El Teniente, Chuquicamata, Centinela, Las Bambas, Cobre Panamá, Kakula, Codelco, BHP, Freeport, Anglo American, Antofagasta, First Quantum, concentrato di rame, LME, Comex]
```

## Sources

1. [Copper price surges on BHP force majeure](https://www.mining.com/?p=876470)
2. [Copper price spikes on Freeport's Grasberg force majeure](https://www.mining.com/copper-price-spikes-on-freeports-grasberg-force-majeure)
3. [Freeport-McMoRan Declares Force Majeure in Grasberg Strike](https://www.ibtimes.com/freeport-mcmoran-declares-force-majeure-grasberg-strike-361376)
4. [Copper soars after Freeport McMoRan declares force majeure on Grasberg mine](https://mining.com/copper-soars-after-freeport-mcmoran-declares-force-majeure-on-grasberg-mine-45750/)
5. [Freeport pushes Grasberg mine restart to 2028 as copper market tightens](https://theoregongroup.com/commodities/copper/freeport-pushes-grasberg-mine-restart-to-2028-as-copper-market-tightens/)
6. [Las Bambas: How much does the paralysis of Peru's largest mine represent in losses](https://www.infobae.com/en/2022/04/20/las-bambas-how-much-does-the-paralysis-of-perus-largest-mine-represent-in-losses)
7. [Operations at Anglo American's Los Bronces copper mine suspended for 10 days](https://www.archyde.com/operations-anglo-americans-los-bronces-copper-mine-chile-suspended/)
8. [Bingham Canyon's Manefay Landslides and the Future of the Mine](https://geology.utah.gov/map-pub/survey-notes/bingham-canyon-manefay-landslides/)
9. [Workers say Escondida strike to end as they opt to return to old contract](https://uk.finance.yahoo.com/news/workers-escondida-strike-end-opt-160751851.html)
10. [Copper price: BHP averts strike at Escondida](https://www.mining.com/?p=937713)
11. [Chuquicamata strike to dent Chile's copper output](https://www.mining.com/chuquicamata-strike-to-dent-chiles-copper-output/)
12. [Escondida Cu mine union rejects offer, votes for strike](https://argusmedia.com/en/news/2240264-escondida-cu-mine-union-rejects-offer-votes-for-strike)
13. [Peru communities to allow Las Bambas copper mine restart after 51-day shutdown](https://www.mining.com/web/peru-communities-say-will-grant-truce-allow-las-bambas-mine-restart/)
14. [Workers Strike At World's Largest Copper Producer, Chile's Codelco](https://www.ibtimes.com/workers-strike-worlds-largest-copper-producer-chiles-codelco-3548646)
15. [First Quantum Minerals ordered to suspend operations at Cobre Panama copper mine](https://www.mining.com/web/first-quantum-minerals-ordered-to-suspend-operations-at-cobre-panama-copper-mine)
16. [First Quantum suspends copper production in Panama amid blockade](https://www.mining.com/web/panama-copper-mine-is-winding-down-amid-blockade-union-says/)
17. [Panama court says First Quantum contract unconstitutional](https://www.mining.com/panamas-top-court-rules-first-quantum-contract-unconstitutional/)
18. [Labor Strike Jolts World's Biggest Copper Mine](https://catherwood.library.cornell.edu/wit/labor-strike-jolts-worlds-biggest-copper-mine/)
19. [BHP and workers reach deal to end strike at Escondida](https://www.mining.com/?p=1158167)
20. [Ivanhoe withdraws production guidance at Kakula, shares dive](https://www.mining.com/ivanhoe-withdraws-production-guidance-at-kakula-shares-dive/)
21. [Copper market to feel impact of accident in Chile as plants shut](https://www.mining.com/web/copper-market-to-feel-impact-of-accident-in-chile-as-plants-shut)
22. [Codelco gets approval from labor inspector to restart El Teniente operations](https://www.kitco.com/news/off-the-wire/2025-08-11/codelco-gets-approval-labor-inspector-restart-el-teniente-operations)
23. [Freeport shares sink after workers trapped at Grasberg](https://www.mining.com/freeport-shares-sink-after-workers-trapped-at-grasberg-mine/)
24. [BHP halts operations at Escondida following fatal accident](https://www.mining.com/fatal-accident-reported-at-bhps-escondida-mine/)
25. [BHP's Escondida restart eases tight copper market](https://www.mining.com/bhps-escondida-restart-eases-tight-copper-market/)
26. [Copper Holds Near $14,450 as Workers at Chile's Centinela Mine Vote to Strike](https://metalscost.com/news/centinela-copper-mine-unions-vote-strike)
27. [Antofagasta's Centinela strike ends after deal with unions](https://www.mining.com/web/antofagastas-centinela-strike-ends-after-deal-with-unions/)
28. [Codelco suffers new fatalities as avalanche hits copper mine](https://www.mining.com/web/codelco-suffers-new-fatalities-as-avalanche-hits-copper-mine/)
29. [Copper Hits Two-Week High on Rates and Chile Mine Fatalities](https://aegis-hedging.com/insights/metals/daily-first-look/2026-10-12)
30. [Panama, First Quantum to launch formal Cobre Panama talks](https://www.mining.com/panama-first-quantum-launch-formal-cobre-panama-talks/)
31. [Market analysis: copper firm on Los Bronces suspension](https://www.newsquawk.com/headlines/market-analysis-crude-fades-its-early-gains-ttf-slumps-as-weather-models-turn-milder-for-christmas-copper-firm-on-los-bronces-suspension)
32. [Freeport says Grasberg recovery not delayed until 2028, stands by 2027 forecast](https://www.miningweekly.com/article/freeport-says-grasberg-recovery-not-delayed-until-2028-stands-by-2027-forecast-2026-05-12)
33. [Chile's Escondida mine gradually resumes operations after fatal accident (Reuters)](https://d2233.cms.socastsrm.com/2026/09/24/chiles-escondida-mine-gradually-resumes-operations-after-fatal-accident/)
