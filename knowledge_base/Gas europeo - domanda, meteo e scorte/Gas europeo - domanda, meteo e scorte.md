# Gas europeo dal lato della domanda: ondate di freddo, inverni miti e livello delle scorte — regime ed episodi storici (2017–presente)

Compilato da Claude il 23 dicembre 2026 su richiesta esplicita di Riccardo, per chiudere la lacuna `gas-europeo-scorte-domanda` segnalata il 22 dicembre 2026. Completa lo studio "Gas europeo e shock di offerta di GNL", che copre solo l'offerta.

Quando cambiano le previsioni del tempo in inverno, il TTF (il prezzo di riferimento del gas in Europa) si muove nel verso intuitivo: su col freddo, giù col mite. Le reazioni documentate sono ampie, con mediana +4,65% nei giorni di freddo e −6,71% in quelli miti. Questi numeri però vanno letti come misura dell'ampiezza, non come prova che il meteo permetta di prevedere il prezzo (§6).

## §1 Sintesi esecutiva

Primo punto: esistono due domande diverse. "Quanto gas serve oggi?" dipende dal meteo. "Quanto ne resterà a fine inverno?" dipende dalle scorte. Il meteo di solito dà il segno al movimento; le scorte possono rafforzarlo, frenarlo o, in casi estremi, ribaltarlo.

Secondo punto: il freddo con scorte piene può non bastare. L'8 gennaio 2024 l'Europa era sotto un'ondata di gelo, ma le scorte erano alte e il TTF è sceso dell'8,6%.\[1\] È l'esempio più netto del campione, ed è classificato come ambiguo.

Terzo punto: il ribasso da clima mite può funzionare anche con scorte basse. Il 21 dicembre 2026 gli stoccaggi erano al 55,73%, circa 12 punti sotto l'anno prima, eppure le previsioni miti per Natale hanno portato il TTF giù del 4,6% in chiusura.\[2\] Lo stesso è successo a febbraio 2026 con scorte attorno al 40%.\[3\]

Quarto punto: i rialzi da freddo tendono a rientrare, i ribassi da clima mite no. Il giorno dopo il freddo il TTF è sceso in 8 casi su 12 (mediana −2,50%). Il giorno dopo il mite ha continuato a scendere in 8 casi su 13 (mediana −4,91%). Il campione è piccolo e copre soprattutto inverni finiti in discesa, quindi è una descrizione. Il caso più chiaro è il 12 gennaio 2021: +18% in una seduta, −18% in quella dopo.

**Dove l'event study è affidabile:** nel descrivere quanto è ampia una reazione al meteo quando il meteo è il tema del giorno. **Dove non lo è:** nel dire quanto spesso il meteo muove il prezzo, perché i giorni in cui le previsioni cambiarono senza effetti non finiscono sui giornali, e nel misurare il seguito, che dipende dalle previsioni successive.

## §2 Tassonomia dei canali di trasmissione

**Canale A — Previsione più fredda (direzionale, al rialzo).** Modelli meteo più freddi → più riscaldamento e più elettricità da gas → prelievi più rapidi dalle scorte → `TTF=F` su. Deve essere vero che la previsione è cambiata rispetto a ieri: un freddo già previsto è già nel prezzo.

**Canale B — Previsione più mite (direzionale, al ribasso).** Modelli più caldi o ventosi → meno riscaldamento, più eolico → prelievi lenti → `TTF=F` giù.

**Canale C — Livello delle scorte (direzionale quando supera una soglia, altrimenti amplificatore).** Scorte sotto una soglia osservata da tutti, come il 60% a inizio dicembre 2026,\[4\] → timore di non arrivare a fine inverno → `TTF=F` su. Scorte quasi piene, come a novembre 2023,\[5\] → il gas in arrivo non sa dove andare → `TTF=F` giù.

**Canale D — Meteo degli altri (direzionale).** Un inverno mite negli Stati Uniti o in Asia libera carichi di gas liquefatto per l'Europa → `TTF=F` giù. Un'ondata di gelo in quelle aree fa il contrario. È al confine con l'offerta: nelle note è segnalato.

**Amplificatori.** Scorte basse per la stagione; posizioni scommettitrici molto sbilanciate, come a gennaio 2026, quando i fondi erano fortemente ribassisti e hanno dovuto ricomprare in fretta;\[6\] distanza dalla fine dell'inverno.

**Confondenti.** Notizie dal Medio Oriente, manutenzioni in Norvegia, tetto europeo al prezzo. E un fatto tecnico: a fine mese il contratto di riferimento passa al mese successivo, e il cambio può creare un salto che non dipende dalle notizie.

**Asset in database.** Il riferimento è `TTF=F`. Il canale prosegue verso chimica e servizi pubblici europei, ma in modo più debole e non documentato episodio per episodio: qui non sono in tabella.

## §3 Catalogo di episodi-ancora datati

Il verso segue una regola fissa, decisa dalla notizia e non dal prezzo: previsione più fredda o scorte sotto soglia = `pos`; previsione più mite o scorte abbondanti = `neg`; le due cose insieme in direzioni opposte = `pos, neg`, cioè ambiguo ed escluso dai calcoli. La data è la prima seduta europea in cui la notizia era pubblica.

| Data | Asset | Verso | Meccanismo | Evento | Note |
|---|---|---|---|---|---|
| 2021-01-12 | TTF=F | pos | weather_demand | Freddo invernale in Europa e in Asia, prezzo ai massimi storici dell'epoca | Concausa: gas liquefatto dirottato verso l'Asia.\[7\]\[8\] |
| 2021-12-23 | TTF=F | neg | weather_demand | Previsioni più miti a ridosso di Natale | Concause: più gas liquefatto in arrivo e prese di profitto dopo i record.\[9\] |
| 2022-10-24 | TTF=F | neg | weather_demand, storage_level | Autunno insolitamente caldo, scorte ancora in aumento | TTF sotto 100 euro per la prima volta da giugno.\[10\]\[11\] |
| 2022-12-07 | TTF=F | pos | weather_demand | Prime temperature sotto zero nel Nord Europa | Scorte al 90,93%.\[12\] In discussione il tetto europeo al prezzo. |
| 2022-12-20 | TTF=F | neg | weather_demand | Previsioni miti estese fino a fine dicembre | Il giorno prima i ministri europei avevano approvato il tetto a 180 euro.\[13\] Scorte all'83,82%. |
| 2022-12-30 | TTF=F | neg | weather_demand | Temperature primaverili attese per Capodanno | Consumi tedeschi del 25% sotto la media.\[14\] Fine mese: possibile effetto del cambio di contratto. |
| 2023-01-03 | TTF=F | neg | weather_demand | Record di caldo invernale in mezza Europa | \[15\] Stesso inverno mite delle righe vicine: caso non indipendente. |
| 2023-01-04 | TTF=F | neg | weather_demand, storage_level | Il caldo record continua, scorte intatte | TTF sotto 65 euro.\[16\] Caso non indipendente. |
| 2023-01-10 | TTF=F | neg | weather_demand, storage_level | Scorte ferme da tre settimane grazie al clima mite | In mattinata il prezzo era salito, poi l'inversione.\[17\] Caso non indipendente. |
| 2023-11-06 | TTF=F | neg | weather_demand, storage_level | Clima mite e scorte sopra il 99% | Concausa: riprendono i flussi di gas da Israele all'Egitto.\[5\] |
| 2023-12-04 | TTF=F | neg | weather_demand, storage_level | Torna il clima mite dopo una breve ondata di freddo | Scorte a livelli record per la stagione.\[18\] |
| 2024-01-03 | TTF=F | pos | weather_demand | Attesa un'ondata di gelo dalla settimana successiva | Scorte all'86,5%.\[19\] |
| 2024-01-08 | TTF=F | pos, neg | weather_demand, storage_level | Gelo in arrivo ma scorte abbondanti | I due canali spingono in direzioni opposte: verso ambiguo.\[1\] |
| 2025-02-10 | TTF=F | pos | weather_demand, storage_level | Freddo previsto fino a fine mese, prezzo ai massimi da due anni | Primo inverno senza il gas russo via Ucraina.\[20\] |
| 2025-10-06 | TTF=F | pos | weather_demand | Previsto un mese più freddo del normale | Data ricavata da "inizio della settimana" in una nota del giorno dopo. Concausa: manutenzioni in Norvegia.\[21\] |
| 2025-11-17 | TTF=F | pos | weather_demand, storage_level | Fronte freddo improvviso, scorte all'82% contro il 91% dell'anno prima | \[22\] |
| 2026-01-02 | TTF=F | pos | weather_demand | Prima metà di gennaio prevista più fredda del normale | Prima seduta dell'anno.\[23\] |
| 2026-01-07 | TTF=F | pos | weather_demand, storage_level | Freddo e previsioni ancora più fredde, scorte al 58% | Media a cinque anni: 72%.\[24\] |
| 2026-01-16 | TTF=F | pos | weather_demand, storage_level | Scorte al 50% e fine gennaio prevista fredda | Ampiezza gonfiata dalle ricoperture dei fondi ribassisti.\[6\]\[25\] |
| 2026-01-23 | TTF=F | pos | weather_demand, storage_level | Prelievi più rapidi degli ultimi cinque anni, gelo anche negli Stati Uniti | Concausa: gas americano trattenuto per la domanda interna.\[26\] |
| 2026-02-02 | TTF=F | neg | weather_demand | Previsioni più miti in Europa e negli Stati Uniti | Scorte al 41,1%.\[3\]\[27\] Concausa: distensione fra Stati Uniti e Iran. |
| 2026-02-09 | TTF=F | neg | weather_demand | Nord-ovest europeo previsto più mite entro venerdì | \[28\] Vicina alla riga precedente. |
| 2026-02-18 | TTF=F | neg | weather_demand | Previsioni miti e ventose per il resto del mese | Scorte al 33%. Concausa: premio geopolitico in calo.\[29\] Dieci sedute dopo c'è già la crisi di Hormuz: seguito a T+10 inutilizzabile. |
| 2026-11-23 | TTF=F | pos | weather_demand, storage_level | Ondata di freddo in arrivo con scorte ai minimi stagionali da oltre dieci anni | Apertura in rialzo di oltre l'8%, in gran parte restituito in giornata.\[30\] |
| 2026-12-10 | TTF=F | pos | storage_level, weather_demand | Scorte europee sotto il 60% | Poco vento e prelievi del 45% sopra la media.\[4\] |
| 2026-12-16 | TTF=F | neg | weather_demand | Clima mite e forte arrivo di gas liquefatto | Domanda e offerta spingono insieme.\[31\] |
| 2026-12-21 | TTF=F | neg | weather_demand, storage_level | Natale previsto sopra la media, prelievi più lenti | Scorte al 55,73%.\[2\] Seguito non ancora osservabile. |

**Episodi considerati e lasciati fuori dalla tabella.** Il 18 dicembre 2023 le previsioni erano miti, ma nella stessa seduta gli attacchi nel Mar Rosso spingevano in senso opposto: la data è già in libreria come shock di offerta. Il gelo di fine febbraio 2018 fece esplodere i prezzi per consegna immediata, ma non quello del mese dopo, che è ciò che misura `TTF=F`. Il 16 febbraio 2026 il ribasso da clima mite è documentato, ma nel database manca il prezzo di quel giorno. Il 24 novembre 2026 è la continuazione del giorno prima. Il 15 dicembre 2022, il 7 dicembre 2023, il 24 gennaio 2023 e il 6 gennaio 2026 hanno solo fonti che non è stato possibile aprire.

## §4 Statistiche indicative

Reazione del giorno su `TTF=F`, misurata con `event_study.py` sui prezzi del database fino al 22 dicembre 2026. Il 21 dicembre 2026 è in catalogo ma non in questi conti, perché mancano le sedute successive.

| Gruppo | N | Gruppi indipendenti | Reazione mediana | Quartili | Nel verso atteso |
|---|---|---|---|---|---|
| Freddo o scorte basse (`pos`) | 12 | 9 | +4,65% | da +2,79% a +7,40% | 12 su 12 |
| Mite o scorte alte (`neg`) | 13 | 7 | −6,71% | da −10,08% a −5,69% | 12 su 13 |

**L'ultima colonna non è un tasso di successo.** Quasi tutti gli episodi vengono da articoli che spiegano un prezzo già mosso, del tipo "il gas scende perché fa caldo". Che verso e prezzo coincidano è quindi quasi scontato. È come contare quante volte ha piovuto guardando solo le foto di persone con l'ombrello.

I gruppi indipendenti contano una volta sola gli eventi distanti meno di dieci sedute. I casi miti si riducono a sette, e uno solo, l'inverno 2022–2023, vale cinque righe.

Il seguito mediano è negativo in entrambi i gruppi: a T+5 è −5,14% dopo il freddo e −2,87% dopo il mite. Vale il limite già detto in §1: è una descrizione di pochi inverni, non una previsione.

Per rifare i conti: `analogues.py find --theme commodity_energy --subtheme weather_demand --direction neg --direction-reference TTF=F`, poi `event_study.py` sulle date ottenute.

## §5 Fasi di regime

**2017–2021, prima della crisi.** Prezzi bassi e gas russo abbondante. Il meteo muove soprattutto le consegne immediate. Un solo episodio in tabella prima della fine del 2021.

**Fine 2021–marzo 2023, crisi russa.** Prezzi altissimi: ogni previsione mite vale decine di euro. L'inverno mite 2022–2023 è il caso più importante, perché ha chiuso l'emergenza.

**Aprile 2023–febbraio 2026, scorte alte poi in calo.** I primi due inverni partono con stoccaggi quasi pieni. Dal 2025, senza transito ucraino, le scorte sono più basse e tornano al centro delle notizie.

**Marzo 2026–presente, crisi di Hormuz.** Meno gas liquefatto dal Golfo e scorte ai minimi stagionali da oltre dieci anni. Meteo e offerta si sommano nello stesso prezzo ed è più difficile separarli.

## §6 Caveat metodologici

**Come distinguere domanda e offerta.** Queste righe portano `weather_demand` e `storage_level`, e di proposito non portano `gas_europe`. Quel token oggi raccoglie episodi di offerta e distensione: aggiungervi il meteo li mescolerebbe. `gas_europe` compare solo nei metadati finali, perché la ricerca nel catalogo trovi questo studio. Per una notizia di meteo o scorte si usa `weather_demand` da solo; per un fermo di impianti si usa `gas_europe`.

**Circolarità.** È il limite principale, descritto in §4. Per una stima onesta servirebbe partire dalle previsioni meteo giornaliere, comprese quelle che non hanno mosso nulla. Quella serie non è nel database.

**Verso assegnato a prezzi già visti.** La regola di §3 è meccanica proprio per questo: il verso dipende da "più freddo" o "più mite" scritto nella fonte, non dal movimento. I prezzi erano però noti a chi ha compilato.

**Concause.** Quando la fonte cita anche l'offerta, la riga resta e la nota lo dice, sia nei casi riusciti sia negli altri. Sono fuori solo le date con uno shock di offerta documentato in senso opposto.

**Numerosità.** Con 9 e 7 gruppi indipendenti, entrambi sotto 10, ogni statistica è da considerare INDICATIVE ONLY, anche se il conteggio semplice supera la soglia.

**Fonti.** Per il 12 gennaio 2021 la pagina originale non era consultabile e ci si basa sugli estratti dei risultati di ricerca di due fonti concordi, coerenti con il prezzo in database.

```yaml
---
title: "Gas europeo dal lato della domanda: ondate di freddo, inverni miti e livello delle scorte — regime ed episodi storici (2017–presente)"
date_compiled: 2026-12-23
primary_theme: commodity_energy
sub_themes: [gas_europe, weather_demand, storage_level]
relevant_assets: [TTF=F]
external_assets_mentioned:
  - "AGSI+ (GIE) — livello giornaliero degli stoccaggi europei"
  - "Previsioni di gradi-giorno (LSEG, ECMWF) — misura diretta della sorpresa meteo"
  - "TTF per consegna il giorno dopo — reagisce al freddo più del contratto mensile"
time_window:
  start: 2017-10-23
  end: present
regime_phases:
  - pipeline_dominated_pre_crisis: 2017-10-23 to 2021-09-30
  - russian_supply_crisis: 2021-10-01 to 2023-03-31
  - storage_cushion_then_erosion: 2023-04-01 to 2026-02-27
  - hormuz_lng_scarcity: 2026-02-28 to present
keywords: [gas europeo, TTF, mild, cold, Christmas, gas naturale, European gas, natural gas, meteo, weather, clima mite, mild weather, milder, previsioni meteo, weather forecast, freddo, ondata di freddo, cold snap, colder, temperature, riscaldamento, heating demand, domanda di gas, scorte, stoccaggi, storage, gas storage, prelievi, withdrawals, GIE, AGSI, inverno, winter, Natale]
```

## Sources

1. [TTF gas prices tumble as high inventories offset European cold snap](https://www.qcintel.com/ammonia/article/ttf-gas-prices-tumble-as-high-inventories-offset-european-cold-snap-20177.html)
2. [European natural gas prices drop as mild weather eases storage drawdown worries](https://uk.finance.yahoo.com/news/european-natural-gas-prices-drop-123819388.html)
3. [TTF Prices Pull Back from 7-Month High](https://tradingeconomics.com/commodity/eu-natural-gas/news/522082)
4. [European Gas Rebounds as Storage Drops Below Threshold](https://www.tradingpedia.com/2026/12/10/european-gas-rebounds-as-storage-drops-below-threshold/)
5. [TTF gas slumps to four-week low on mild weather, record stocks](https://www.qcintel.com/biofuels/article/ttf-gas-slumps-to-four-week-low-on-mild-weather-record-stocks-18369.html)
6. [European Gas prices surge on cold weather fears – ING](https://www.fxstreet.com/news/european-gas-prices-surge-on-cold-weather-fears-ing-202601190927)
7. [High prices and volatility hit European gas markets](https://www.icis.com/explore/resources/news/2021/01/14/10595726/high-prices-and-volatility-hit-european-gas-markets/)
8. [Supply-Side Factors in European Gas Prices (OIES)](https://www.oxfordenergy.org/wpcms/wp-content/uploads/2021/12/Insight-108-Supply-Side-Factors-in-European-Gas-Prices.pdf)
9. [Sharp price drop on milder weather and higher LNG supply](https://energyscan.engie.com/daily-news/gas/sharp-price-drop-on-milder-weather-and-higher-lng-supply/)
10. [European gas slumps to €100 on mild weather and ample supplies](https://thepeninsulaqatar.com/article/24/10/2022/european-gas-slumps-to-100-on-mild-weather-and-ample-supplies)
11. [European gas prices fall below 100 euros/MWh for first time since June](https://oenergetice.cz/en/natural-gas/european-gas-prices-fall-below-100-euros-mwh-for-first-time-since-june)
12. [Gas in Europe is Rising in Price with the Onset of Cold Weather](https://www.novinite.com/articles/217891/Gas+in+Europe+is+Rising+in+Price+with+the+Onset+of+Cold+Weather)
13. [TTF Extends Decline on Warm Second Half of December](https://www.mnimarkets.com/ttf-extends-decline-on-warm-second-half-of-december)
14. [European TTF gas prices slump 10% as temperatures soar](https://qcintel.com/article/european-ttf-gas-prices-slump-10-as-temperatures-soar-10773.html)
15. [Record winter heat across Europe drives down gas prices](https://www.cityam.com/?p=1956350)
16. [European TTF gas trades below €65/MWh amid record January temperatures](https://qcintel.com/article/european-ttf-gas-trades-below-65-mwh-amid-record-january-temperatures-10818.html)
17. [European natural gas prices fall due to mild winter](https://www.irishtimes.com/business/economy/2023/01/10/european-natural-gas-prices-fall-due-to-mild-winter/)
18. [TTF gas slumps 8% as milder weather returns, demand falls](https://www.qcintel.com/ammonia/article/ttf-gas-slumps-8-as-milder-weather-returns-demand-falls-19269.html)
19. [Frosty Forecast Sends European Natural Gas Prices Soaring](https://oilprice.com/Latest-Energy-News/World-News/Frosty-Forecast-Sends-European-Natural-Gas-Prices-Soaring.html)
20. [European gas prices hit a two-year high amid cold weather](https://oenergetice.cz/en/natural-gas/european-gas-prices-hit-a-two-year-high-amid-cold-weather)
21. [Drop in temperatures pushes gas prices higher – Commerzbank](https://www.fxstreet.com/news/drop-in-temperatures-pushes-gas-prices-higher-commerzbank-202510071151)
22. [TTF Prices Rebound as Winter Approaches](https://tradingeconomics.com/commodity/eu-natural-gas/news/502586)
23. [Europe Gas: Prices rise as cool temperatures boost demand](https://www.zawya.com/en/world/uk-and-europe/europe-gas-prices-rise-as-cool-temperatures-boost-demand-fvna7zvb)
24. [European Gas prices rise on colder weather – ING](https://www.fxstreet.com/news/european-gas-prices-rise-on-colder-weather-ing-202601080912)
25. [TTF Prices Surge 10%](https://tradingeconomics.com/commodity/eu-natural-gas/news/517676)
26. [TTF Prices Rebound to 7-Month High](https://tradingeconomics.com/commodity/eu-natural-gas/news/519682)
27. [Natural Gas Update February 2, 2026](https://newsletter.liquidityenergy.com/p/natural-gas-update-february-2-2026)
28. [Europe Gas: Prices fall as milder temperatures forecast](https://www.zawya.com/en/business/europe-gas-prices-fall-as-milder-temperatures-forecast-364272)
29. [Europe gas prices slip as mild and windy weather curb demand](https://www.bairdmaritime.com/shipping/tankers/gas/europe-gas-prices-slip-as-mild-and-windy-weather-curb-demand)
30. [European Natural Gas Prices Surge 8.6% as Cold Snap Looms](https://oilprice.com/Latest-Energy-News/World-News/European-Natural-Gas-Prices-Surge-86-as-Cold-Snap-Looms.html)
31. [European gas slides over 2% on LNG flood and milder weather](https://finance.yahoo.com/energy/articles/european-gas-slides-over-2-104300307.html)
