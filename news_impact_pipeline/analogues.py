#!/usr/bin/env python3
"""
analogues.py — Opzione B: libreria di episodi storici per l'event study.

Problema (scorecard W25): ogni previsione usa N≈5 analoghi scelti a mano → bande
inaffidabili. Qui costruiamo una RISERVA riutilizzabile di episodi datati, raccolti
dal lavoro già fatto (schede giornaliere + ricerche KB), così l'event study può
pescare 20-40 analoghi per tema invece di 5.

⚠ Principio: più episodi aiutano SOLO se restano analoghi. `find` filtra per tema
(e opzionalmente direzione e no-look-ahead), non mescola tutto.

Sottocomandi:
  build                          (ri)costruisce knowledge_base/_episodes.yaml
  find --theme X [--direction d --direction-reference TICKER] [--before YYYY-MM-DD]
                                 stampa le date-episodio (CSV pronto per --events)
  stats                          conteggio episodi per tema
"""

import argparse
import json
import sys
import os
import re
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

import yaml

import kb_metadata

DAILY_DIR = Path.home() / "Claude" / "mercati_finanza" / "daily_analysis"
KB_DIR = Path.home() / "Claude" / "mercati_finanza" / "knowledge_base"
LIB_PATH = KB_DIR / "_episodes.yaml"   # prefisso "_" → build_catalog lo ignora
REVIEW_PATH = KB_DIR / "_direction_reviews.yaml"
CARD_EXCLUSIONS_PATH = KB_DIR / "_card_exclusions.yaml"
# Fondi con l'etichetta sbagliata fino al 27/12/2026: studi e schede scrivono SHLD.L intendendo
# "difesa" (e' sicurezza informatica) e 1482.T intendendo "JGB" (sono Treasury USA). Il verso
# vale per il significato, quindi passa al fondo giusto; gli studi non si riscrivono.
FONDO_GIUSTO = {"SHLD.L": "DFNS.L", "1482.T": "2561.T"}
TAXONOMY_PATH = Path(__file__).with_name("subtheme_taxonomy.yaml")

DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
DAY_DIR_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Il blocco di metadata in coda alle ricerche KB (```yaml ... ```, template Design
# Doc §5.2) si rimuove con `kb_metadata.strip`: contiene date che NON sono episodi
# — `date_compiled`, `time_window` e soprattutto i confini di `regime_phases` — e
# che finivano in libreria come eventi fasulli (67 al 2026-08-15: 2023-01-01,
# 2024-06-30, 2025-01-26, perfino 2026-12-31, una data futura). Erano entrate anche
# nei pool reali: il `--events` di 2026-08-15/news_04 ne conteneva cinque.

# Intervallo di date: «2014-03-01 to 2022-01-31», «2025-03-01 → presente».
# Gli estremi di un intervallo sono CONFINI DI REGIME, non eventi. Le §5 delle
# ricerche KB ripetono in prosa le `regime_phases` del blocco YAML, quindi
# ripulire solo il blocco non basta.
RANGE_RE = re.compile(
    r"(\d{4}-\d{2}-\d{2})\s*(?:to|a|al|fino a|→|->|-{1,2}|–|—|\.{2,})\s*"
    r"(\d{4}-\d{2}-\d{2}|presente|present|oggi|now)", re.I)


def _range_only_dates(text: str) -> set[str]:
    """Date che nel documento compaiono SOLO come estremo di un intervallo.
    Una data che appare anche altrove (riga del catalogo episodi, prosa) resta:
    l'esclusione vale per i confini, non per gli eventi che capitano di ricadervi."""
    in_range: dict[str, int] = {}
    for m in RANGE_RE.finditer(text):
        for g in m.groups():
            if g and DATE_RE.fullmatch(g):
                in_range[g] = in_range.get(g, 0) + 1
    return {d for d, n in in_range.items() if n >= len(re.findall(re.escape(d), text))}


def normalize_direction(sentiment: str) -> str:
    """Sentiment libero della scheda → segno grezzo per il matching."""
    s = (sentiment or "").lower()
    if any(k in s for k in ("hawkish", "bear", "risk-off", "risk_off", "disinflat", "negativ")):
        return "neg"
    if any(k in s for k in ("dovish", "bull", "risk-on", "risk_on", "positiv")):
        return "pos"
    return "neutral"


# Direzione DATE-LOCALE (2026-08-19). Stesso principio di `subthemes_local`: la
# direzione di un episodio va letta dal testo attorno a QUELLA data, non ereditata
# dalla scheda che l'ha citata.
# Il bug che risolve: `harvest_card` estrae UN solo `sentiment` per scheda e
# `cmd_build` lo applicava a TUTTE le date della scheda — comprese le 20-30 date
# storiche citate come analoghi, che non hanno nulla a che vedere col segno della
# notizia di oggi. Misurato il 2026-08-19: 367 episodi su 844 (43%) portavano 2 o
# 3 direzioni insieme, e il filtro `--direction` diventava nominale
# (macro_data/activity_growth: 43 episodi, 35 pos, 42 neg, 35 con ENTRAMBE;
# regulatory/tariff_escalation: 36 episodi e ZERO pos, perché nessuna scheda
# distensiva li aveva mai citati).
# Frequenze misurate su 2.880 contesti date-locali prima di scrivere i pattern:
#   neg: shock 284 · hawkish 195 · escalation 189 · attacc 136 · miss 91 · sanzion 57
#        selloff 36 · invasione 31 · sell-off 28 · crolla 25 · risk-off 24 · crollo 23
#   pos: dovish 67 · rally 51 · rimbalz 36 · accordo 32 · beat 32 · allenta 22
#        tregua 21 · riapertura 16 · risk-on 16 · distension 12
# ESCLUSI di proposito: 'tagli' (103) e 'dazi' (54) sono marcatori di TEMA, non di
# verso ('taglio dei tassi' è dovish ma 'tagli alla produzione' no); '\bmiss\b' è
# ancorato perché senza confini catturava 'missile', frequentissimo nelle schede
# geopolitiche.
DIRECTION_PATTERNS = {
    "neg": [re.compile(p, re.I) for p in (
        r"\bshock\b", r"hawkish", r"escalation|escalat", r"attacc\w+", r"\bmiss\b",
        r"sanzion\w+", r"sell-?off", r"invasion\w+", r"crolla|crollo|tonfo",
        r"risk-?off", r"stretta", r"contrazione", r"recession\w+",
        r"sotto le attese", r"delusion\w+", r"default|fallimento", r"panico",
    )],
    "pos": [re.compile(p, re.I) for p in (
        r"dovish", r"\brally\b", r"rimbalz\w+", r"accordo|intesa", r"\bbeat\b",
        r"allenta\w*", r"tregua", r"riapertura", r"risk-?on", r"distension\w+",
        r"sollievo", r"sopra le attese", r"sorpresa positiva", r"revoca|esenzione",
    )],
}


# ---------------------------------------------------------------------------
# Blocco episodi DICHIARATO (2026-08-19)
#
# Correzione a monte della classe di bug che ha prodotto una lacuna quasi ogni
# giorno dal 5 al 19 agosto 2026: la libreria *indovinava* gli attributi di un
# episodio applicando regex alla prosa, e ogni attributo nuovo nasceva a livello
# di documento per poi essere corretto settimane dopo (sotto-temi il 15/08,
# intestazione il 18/08, direzione il 19/08 — quest'ultima già diagnosticata
# correttamente il 05/08). Misurato il 19/08: il 38% degli episodi non aveva
# alcun sotto-tema date-locale e il 53% nessuna direzione date-locale.
#
# Qui la scheda DICHIARA i suoi episodi in una tabella a colonne fisse, e la
# libreria legge campi invece di interpretare frasi. Formato (v. news_card_template.md):
#
#   | Data | Verso | Meccanismo | Descrizione |
#   |---|---|---|---|
#   | `2018-03-22` | neg | tariff_escalation | Section 301 sulla Cina |
#
# Il verso ammette pos/neg/neutral (o entrambi separati da virgola, se la giornata
# lo era davvero). Il meccanismo è una lista di token canonici della tassonomia.
# Le schede scritte prima di questa data non hanno il blocco: per loro resta il
# percorso euristico, quindi la migrazione è incrementale e non rompe nulla.
DECLARED_ROW_RE = re.compile(
    r"^\s*\|\s*`?(\d{4}-\d{2}-\d{2})`?\s*\|"      # data
    r"\s*([a-zA-Z, /]*)\s*\|"                     # verso
    r"\s*([^|]*)\s*\|",                           # meccanismo (token canonici)
    re.M)
_VERSO_MAP = {"pos": "pos", "positivo": "pos", "positive": "pos", "bull": "pos",
              "neg": "neg", "negativo": "neg", "negative": "neg", "bear": "neg",
              "neutral": "neutral", "neutro": "neutral"}


def declared_episodes(text: str) -> dict[str, tuple[set[str], set[str]]]:
    """Episodi dichiarati nella scheda: {data: (versi, token di meccanismo)}.

    Ignora le righe di intestazione/separatore della tabella e le righe il cui
    verso non è riconoscibile: restano fuori dai filtri direzionali per asset."""
    out: dict[str, tuple[set[str], set[str]]] = {}
    for d, verso_raw, mecc_raw in DECLARED_ROW_RE.findall(text):
        versi = {_VERSO_MAP[v] for v in
                 (x.strip().lower() for x in re.split(r"[,/]", verso_raw))
                 if v in _VERSO_MAP}
        if not versi:
            continue                      # riga di tabella non-episodio, o verso illeggibile
        tokens = {lbl for t in re.split(r"[,/]", mecc_raw or "") if (lbl := _norm_label(t))}
        prev_v, prev_t = out.get(d, (set(), set()))
        out[d] = (prev_v | versi, prev_t | tokens)
    return out


def direction_from_context(ctx: str) -> set[str]:
    """Direzioni desumibili dal contesto di una data.

    Può restituire l'insieme vuoto (nessun marcatore: l'episodio resta senza
    direzione locale e il filtro ricade sul livello di scheda) oppure entrambe le
    direzioni (riga genuinamente ambivalente: la teniamo, non la forziamo)."""
    if not ctx.strip():
        return set()
    return {sign for sign, pats in DIRECTION_PATTERNS.items()
            if any(p.search(ctx) for p in pats)}


def _field(text: str, name: str) -> str:
    m = re.search(rf"\|\s*`{name}`\s*\|\s*([^\|<\n]+)", text)
    return m.group(1).strip() if m else ""


def _norm_label(t: str) -> str:
    """Etichetta di sotto-tema in forma canonica: minuscolo, separatori → '_'.

    Senza questo `ai capex`, `ai-capex` e `ai_capex` erano tre etichette distinte
    (tutte e tre presenti in libreria al 2026-08-15), e lo stesso per
    `valuation-derisking`/`valuation_derisking` e `semiconductor cycle`/
    `semiconductor_cycle`: il filtro `--subtheme` ne prendeva una sola."""
    t = t.strip().strip("`").lower()
    # Le parentesi spaiate delle annotazioni di tema ('geopolitical (middle east')
    # producevano token spazzatura come `iran)` e `geopolitical_(middle_east`.
    t = re.sub(r"[()\[\]]", "", t)
    return re.sub(r"_+", "_", re.sub(r"[\s\-]+", "_", t)).strip("_")


def _split_subthemes(raw: str) -> set[str]:
    """'ecb_supply_shock_pivot, stagflation_dilemma' → {token normalizzati}."""
    return {lbl for t in re.split(r"[,/]", raw or "") if (lbl := _norm_label(t))}


# ---------------------------------------------------------------------------
# Etichette di sotto-tema DATE-LOCALI
#
# Lacuna dichiarata nell'analisi del 2026-08-15: i `sub_themes` di un documento
# venivano applicati a ogni data che il documento cita, quindi un'unica scheda
# con 27 analoghi spalmava le sue 3-4 etichette su 27 episodi. Su
# `structural_themes` questo portava 53 episodi su 58 ad avere `semis` e 52
# `ai_capex` → `find --subtheme` non discriminava e schede con domande diverse
# (finanziamento del capex vs ciclo della memoria) pescavano lo stesso pool.
#
# Qui le etichette vengono ricavate dal CONTESTO in cui la data compare (riga di
# tabella, bullet, paragrafo), non dall'intestazione del documento. Due fonti:
#   1. la tassonomia canonica in subtheme_taxonomy.yaml (pattern per tema);
#   2. i `sub_themes` dichiarati dal documento, ma solo quelli che compaiono
#      DAVVERO nel contesto locale.
# ---------------------------------------------------------------------------

def load_taxonomy() -> dict[str, dict[str, list[re.Pattern]]]:
    if not TAXONOMY_PATH.exists():
        return {}
    raw = yaml.safe_load(TAXONOMY_PATH.read_text(encoding="utf-8")) or {}
    return {theme: {lbl: [re.compile(p, re.I) for p in pats]
                    for lbl, pats in (labels or {}).items()}
            for theme, labels in raw.items()}


ARGS_RE = re.compile(r"^\s*--|--events\b|--ticker\b")
# Intestazione della scheda: `**Data analisi**: 2026-08-18`, `**Fonte**: ...`,
# `**Slug**: synchronised-long-end-selloff`. Va esclusa come le righe-argomento:
# lo slug è una collana di parole chiave che non descrive un episodio ma l'intera
# scheda, e finiva per etichettare la data di analisi con mezzo vocabolario
# (386 contesti su 2.944 — il 13,1% — contaminati, misurato il 2026-08-18).
HEADER_RE = re.compile(r"\*\*(data analisi|fonte|slug)\*\*", re.I)


def _narrow(line: str, d: str) -> str:
    """Nella prosa lunga tiene solo la FRASE che contiene la data (2026-08-26).

    Secondo meccanismo di contaminazione, distinto da quello di `_has_own_text`:
    una riga di prosa può nominare un episodio e, più avanti nella stessa riga,
    tutt'altro. Il caso reale che l'ha rivelato è il §6 di una research:
    «L'episodio 2008-12-05 (payroll −533k) ha reazione intraday non verificata
    puntualmente. Il ZEW "34,2" è di agosto 2026...» — un payroll USA marcato
    `eu_release` per via di uno ZEW citato due frasi dopo. Il filtro sulle righe
    con più date ISO non lo intercetta: "agosto 2026" non è in formato ISO.

    Esenti le righe di TABELLA (ogni colonna descrive la stessa riga: troncare
    perderebbe la colonna Descrizione, la più informativa) e i BULLET: in un
    elenco puntato tutte le frasi descrivono lo stesso episodio, e la prima
    stesura di questa funzione le tagliava, togliendo per esempio a
    «- `2015-07-14` — JCPOA firmato a Vienna. Sblocco a 60+ giorni della
    rimozione sanzioni → ...» tutto ciò che veniva dopo il primo punto.
    Resta quindi solo la prosa continua, che è il caso in cui la riga cambia
    davvero argomento a metà.
    """
    # Il marcatore di lista vuole lo SPAZIO dopo: senza, `**Grassetto**` a inizio
    # paragrafo passava per un bullet e la riga restava intera (è esattamente il
    # caso «**Incertezze residue dichiarate.** L'episodio 2008-12-05 ...»).
    if re.match(r"\s*(\||[-*•>]\s)", line) or len(line) <= 200:
        return line
    parts = re.split(r"(?<=[.;])\s+", line)
    hit = [p for p in parts if d in p]
    return " ".join(hit) if hit else line


def _has_own_text(line: str, d: str) -> bool:
    """La riga si descrive già da sé? (aggiunto 2026-08-26)

    `_contexts` estende le righe corte alle vicine per ricucire i bullet spezzati
    su due righe. Ma il criterio `len(line) < 60` non distingue una riga TRONCATA
    («- `2025-01-10`», la descrizione sta sotto) da una riga CORTA MA COMPLETA
    («- `2025-01-10` — US NFP dic 2024 sotto consenso.»): la seconda assorbiva
    comunque i vicini e ne ereditava le etichette. È così che un payroll USA
    finiva marcato `eu_release`/`uk_release` quando il bullet accanto parlava di
    area euro o di gilt — misurato il 2026-08-26 sui token geografici, ma il
    difetto valeva per OGNI etichetta, solo che sulle altre era meno visibile
    perché in un elenco omogeneo il vicino diceva spesso la stessa cosa.

    Criterio: tolta la data e i marcatori di lista/tabella, restano almeno tre
    parole? Allora la riga ha una descrizione propria e non va estesa.
    """
    residuo = DATE_RE.sub(" ", line)
    residuo = re.sub(r"[`\-*|•—–:>#_~\[\]()]+", " ", residuo)
    return len(residuo.split()) >= 3


def _contexts(text: str, d: str) -> str:
    """Testo attorno a ogni occorrenza della data `d`, tenendo solo le occorrenze
    che parlano di QUELLA data e di nessun'altra.

    Quattro esclusioni, tutte necessarie perché l'etichetta resti attribuibile:
    - righe di argomenti (`--events 2019-05-15,2022-10-07,...`, `--ticker ...`):
      elenchi di date senza testo, non descrivono nulla;
    - righe di intestazione (`**Data analisi**`, `**Fonte**`, `**Slug**`):
      descrivono la scheda intera, non un episodio;
    - righe con più di una data: la descrizione è ambigua fra le due;
    - estensione alle righe vicine solo se la riga è quasi vuota (bullet spezzato)
      e solo verso righe che non contengono a loro volta una data — senza questo
      vincolo le righe di una tabella di risultati si contaminano a vicenda e una
      riga «2025-04-04 (tariff shock)» etichettava anche l'episodio della riga
      sopra (148 attribuzioni spurie misurate al 2026-08-15)."""
    lines = text.splitlines()
    out = []
    for i, line in enumerate(lines):
        if d not in line or ARGS_RE.search(line) or HEADER_RE.search(line):
            continue
        if len(set(DATE_RE.findall(line))) > 1:
            continue
        chunk = _narrow(line, d)
        if len(line) < 60 and not _has_own_text(line, d):
            neigh = [lines[j] for j in (i - 1, i + 1) if 0 <= j < len(lines)]
            chunk = " ".join([line] + [ln for ln in neigh
                                       if ln.strip() and not DATE_RE.search(ln)
                                       and not ARGS_RE.search(ln)
                                       and not HEADER_RE.search(ln)])
        out.append(chunk)
    return "\n".join(out)


def labels_from_context(ctx: str, theme: str, declared: set[str],
                        taxonomy: dict) -> set[str]:
    """Etichette da un contesto già delimitato. Serve quando il contesto è la RIGA
    di una tabella di episodi, non le occorrenze della data nel testo: una data
    italiana («24 mag 2023») non compare in forma ISO nella propria riga, e una
    data ISO può ricomparire in un paragrafo che parla d'altro."""
    if not ctx.strip():
        return set()
    found = set()
    for scope in ("_any", theme):
        for lbl, pats in (taxonomy.get(scope) or {}).items():
            if any(p.search(ctx) for p in pats):
                found.add(lbl)
    # Un'etichetta dichiarata dal documento vale localmente solo se le sue parole
    # sono presenti nel contesto della data (`hbm_memory` → "hbm memory"/"hbm").
    low = ctx.lower()
    for lbl in declared:
        words = [w for w in lbl.split("_") if len(w) > 2]
        if words and all(w in low for w in words):
            found.add(lbl)
    return found


# Ontologia canonica (Design Doc §6.1): il tema DEVE essere uno di questi.
THEMES = {"monetary_policy", "fiscal_policy", "geopolitical", "macro_data",
          "corporate_idiosyncratic", "regulatory", "commodity_energy",
          "financial_stability", "structural_themes"}


def _norm_theme(raw: str) -> str:
    """Normalizza il primary_theme di una scheda al valore canonico.

    Alcune schede annotano il tema tra parentesi ('monetary_policy (sub: china /
    pboc)', 'regulatory (tariff = misura commerciale)'): senza normalizzazione
    diventano TEMI-FANTASMA distinti e i loro episodi spariscono dal pool del tema
    vero (83 episodi silosati al 2026-07-29). Qui tagliamo l'annotazione e teniamo
    solo il token canonico; se non è in ontologia restituiamo '' (scartato)."""
    t = re.split(r"[(\[]", raw or "", 1)[0].strip().strip("`").lower()
    t = t.replace(" ", "_").replace("-", "_")
    return t if t in THEMES else ""


def harvest_card(path: Path) -> tuple[str, str, set[str], set[str], str]:
    """Da una scheda: (theme, sentiment, sub_themes, {date-episodio}). Le date-analogo
    vivono nei comandi `--events ...` e nei bullet `\\`YYYY-MM-DD\\`` della sezione
    episodi; la data della scheda ('**Data analisi**: ...') NON è in backtick → esclusa."""
    text = path.read_text(encoding="utf-8")
    raw_theme = _field(text, "primary_theme")
    theme = _norm_theme(raw_theme)
    sentiment = _field(text, "sentiment")
    subthemes = _split_subthemes(_field(text, "sub_themes"))
    # L'annotazione fra parentesi del tema ('(sub: china / pboc)') non va persa:
    # è informazione di sotto-tema, la recuperiamo invece di scartarla col taglio.
    extra = re.search(r"[(\[]([^)\]]*)[)\]]", raw_theme or "")
    if extra:
        subthemes |= {t for t in _split_subthemes(
            re.sub(r"^\s*sub\s*:", "", extra.group(1), flags=re.I)) if t}
    dates: set[str] = set()
    for ev in re.findall(r"--events\s+([0-9,\-]+)", text):
        dates.update(d for d in ev.split(",") if DATE_RE.fullmatch(d))
    dates.update(re.findall(r"`(\d{4}-\d{2}-\d{2})`", text))
    return theme, sentiment, subthemes, dates, text


def harvest_kb(path: Path) -> tuple[str, set[str], set[str], str]:
    """Da uno studio KB: (primary_theme, sub_themes, {ISO date citate nel testo},
    testo-senza-metadata). Le date in prosa sono analoghi curati dalla
    deep-research; quelle nel blocco YAML di coda NO (vedi kb_metadata.strip).

    I metadati si leggono con l'UNICO parser (`kb_metadata`), non più con regex
    locali. Le regex leggevano il testo grezzo e divergevano dal catalogo su YAML
    perfettamente valido: `primary_theme: "macro_data"` dava tema VUOTO qui e
    'macro_data' nel catalogo, e un tema vuoto fa scartare ogni riga in `add()`.
    Una research col tema fra virgolette era quindi indicizzata e contribuiva
    zero episodi — senza un warning da nessuna parte."""
    text = path.read_text(encoding="utf-8")
    meta = kb_metadata.extract(text) or {}
    theme = _norm_theme(str(meta.get("primary_theme") or ""))
    raw_subs = meta.get("sub_themes") or []
    if isinstance(raw_subs, str):
        raw_subs = [raw_subs]
    subthemes = {lbl for s in raw_subs if (lbl := _norm_label(str(s)))}
    body = kb_metadata.strip(text)
    rows, declared = kb_metadata.kb_tables(body)
    if declared:
        # Tabella canonica: l'autore dichiara l'elenco COMPLETO degli episodi,
        # quindi la pesca delle date in prosa si spegne per questo file — è lì
        # che nascevano gli episodi fasulli da note tecniche (R03). Stessa regola
        # delle schede: se il documento dichiara, i campi vincono sull'euristica.
        dates = {r["date"] for r in declared if kb_metadata.cell_date(r["date"]) == r["date"]}
    else:
        # Research in formato libero: la prosa resta, perché molte scrivono in
        # prosa anche episodi veri (misurato il 2026-09-23: Bolsonaro, Boric, i
        # controlli all'export sui chip). In più, le date della colonna Data delle
        # tabelle, anche quando non sono ISO.
        dates = (set(DATE_RE.findall(body)) - _range_only_dates(body)) | set(rows)
    return theme, subthemes, dates, body


def geo_patterns(taxonomy: dict) -> dict[str, list[re.Pattern]]:
    """Le etichette geografiche della tassonomia: per convenzione quelle che
    finiscono in `_release` (`japan_release`, `eurozone_release`...). Non esiste
    `us_release` di proposito (vedi la tassonomia): gli USA sono la geografia
    «non detta», ed è anche la più frequente."""
    return {lbl: pats for lbl, pats in (taxonomy.get("macro_data") or {}).items()
            if lbl.endswith("_release")}


def geo_of(ctx: str, labels: set[str], geo: dict) -> str:
    """Geografia di UNA fonte su una data: token `_release` separati da virgola,
    '' se non ne nomina nessuna. Due strade, entrambe necessarie: il contesto, su
    ogni tema (la research BoJ sta sotto `monetary_policy` e non porta
    `japan_release` fra le etichette, ma il suo contesto dice «BoJ»); e i token
    che la fonte DICHIARA (una scheda scrive `japan_release` nel meccanismo di un
    PMI giapponese, e la riga non nomina né BoJ né Tankan)."""
    return ",".join(sorted({lbl for lbl, pats in geo.items()
                            if any(p.search(ctx) for p in pats)}
                           | {lbl for lbl in labels if lbl.endswith("_release")}))


def cmd_build():
    # Chiave del record = (date, theme): la DATA DI MERCATO, su cui si calcolano i
    # rendimenti e si giudicano conflitti e veti. Dentro, gli EVENTI (Run 6, R02),
    # con identità `event_id` = data:tema:geografia. Prima le etichette di tutte le
    # fonti si fondevano nel record, e `japan_release AND ism` prendeva il
    # 2024-04-01 unendo il Tankan di una research all'ISM di una scheda, senza
    # alcun evento che fosse entrambe le cose.
    #
    # Perché la geografia e non la fonte (misurato il 2026-09-23 sulle coppie dei
    # 10 token più frequenti per tema). Un evento per fonte faceva perdere 1067
    # date in 240 coppie su 336, e quasi tutte in `monetary_policy` e
    # `commodity_energy` erano LO STESSO evento etichettato a metà da due fonti
    # (giorni BoJ: una scheda scrive `japan_release`, la research `yen`; embargo
    # Iran 2012: una scheda `shipping_chokepoint`, un'altra `oil_supply_shock`).
    # Le fusioni sbagliate vere erano invece fra paesi diversi: Tankan e ISM, NFP
    # USA e dato europeo, attività cinese e lavoro britannico. Quindi fonti con la
    # stessa geografia = stesso evento; geografie diverse = eventi diversi.
    # ⚠ Limite noto: gli USA e i paesi senza token (Cina) sono la stessa geografia
    # «non detta», e due eventi dello stesso paese nello stesso giorno restano fusi.
    lib: dict = {}
    taxonomy = load_taxonomy()
    geo = geo_patterns(taxonomy)

    today = date.today().isoformat()

    def add(d, theme, direction, subthemes, local, source, dir_local=(),
            declared=False, dir_declared=(), direction_reference="", where=""):
        if not theme or not DATE_RE.fullmatch(d):
            return
        direction_reference = FONDO_GIUSTO.get(direction_reference, direction_reference)
        if d > today:
            return   # una data futura non è un episodio: è un orizzonte citato nel testo
        key = (d, theme)
        e = lib.setdefault(key, {"date": d, "theme": theme, "directions": set(),
                                 "directions_local": set(),
                                 "directions_declared": set(),
                                 "directions_by_reference": {},
                                 "direction_sources": {},
                                 "subthemes": set(), "subthemes_local": set(),
                                 "sources": set(), "declared": False,
                                 "events": {}})
        ev = e["events"].setdefault(where, {"subthemes_local": set(),
                                            "directions_by_reference": {},
                                            "sources": set(), "evidence": []})
        evidence = {"source": source, "subthemes_local": set(local),
                    "directions_by_reference": {direction_reference: set(dir_declared)}
                    if direction_reference and dir_declared else {}}
        ev["evidence"].append(evidence)
        ev["sources"].add(source)
        ev["subthemes_local"].update(local)
        if direction_reference and dir_declared:
            ev["directions_by_reference"].setdefault(direction_reference, set()).update(dir_declared)
        if direction:
            e["directions"].add(direction)
        # Le due fonti restano SEPARATE (2026-08-29). Vedi il commento in cmd_find:
        # un verso scritto a mano nel blocco dichiarato e uno indovinato da una
        # regex non hanno la stessa affidabilità, e fonderli rendeva il primo
        # inutilizzabile appena una seconda scheda citava lo stesso episodio.
        e["directions_local"].update(dir_local)
        e["directions_declared"].update(dir_declared)
        if direction_reference and dir_declared:
            e["directions_by_reference"].setdefault(direction_reference, set()).update(dir_declared)
            e["direction_sources"].setdefault(direction_reference, set()).add(source)
        if declared:
            e["declared"] = True
        e["subthemes"].update(subthemes)
        e["subthemes_local"].update(local)
        e["sources"].add(source)

    # 1) schede giornaliere (fonte primaria: episodi + direzione + sotto-temi)
    # Date di una scheda che non entrano in libreria perché la scheda le descrive
    # in modo sbagliato. La scheda resta intatta: il ledger ne controlla l'impronta.
    excluded_dates: dict[str, set[str]] = {}
    exclusions = (yaml.safe_load(CARD_EXCLUSIONS_PATH.read_text(encoding="utf-8"))
                  if CARD_EXCLUSIONS_PATH.exists() else {})
    for row in (exclusions or {}).get("exclusions", []):
        for d in row.get("dates") or []:
            if not str(row.get("source", "")).strip() or not str(d.get("reason", "")).strip():
                raise ValueError(f"Esclusione di scheda senza fonte o motivo: {row.get('source')} {d}")
            excluded_dates.setdefault(row["source"].strip(), set()).add(str(d["date"]))
    n_cards = 0
    for day in sorted(DAILY_DIR.iterdir()):
        if not (day.is_dir() and DAY_DIR_RE.match(day.name)):
            continue
        for card in sorted(day.glob("news_*.md")):
            n_cards += 1
            theme, sentiment, subthemes, dates, text = harvest_card(card)
            direction = normalize_direction(sentiment)
            decl = declared_episodes(text)
            skip = excluded_dates.get(f"{day.name}/{card.name}", set())
            for d in dates:
                if d in skip:
                    continue
                # Se la scheda dichiara l'episodio, i suoi campi VINCONO sull'euristica:
                # sono date-locali per costruzione e non per inferenza. L'euristica
                # resta per le schede scritte prima del 2026-08-19.
                dec_v, dec_t = decl.get(d, (set(), set()))
                ctx = _contexts(text, d)
                labels = dec_t or labels_from_context(ctx, theme, subthemes, taxonomy)
                add(d, theme, direction, subthemes, labels,
                    f"card:{day.name}/{card.name}",
                    dec_v or direction_from_context(ctx),
                    declared=bool(dec_v),
                    dir_declared=dec_v,
                    direction_reference=_field(text, "direction_reference").strip("` "),
                    where=geo_of(ctx, labels, geo))

    # 2) ricerche KB (esclude _prompts e file con prefisso _)
    n_kb = 0
    kb_dates: dict[str, set[str]] = {}      # per validare le revisioni con fonte KB
    for md in kb_metadata.iter_studies(KB_DIR):
        n_kb += 1
        theme, subthemes, dates, body = harvest_kb(md)
        rel = str(md.relative_to(KB_DIR))
        kb_dates[rel] = dates
        # Percorso, non cartella: è la stessa forma della fonte nel registro,
        # così una revisione si aggancia all'evento della sua research.
        source = f"kb:{rel}"
        rows, declared = kb_metadata.kb_tables(body)
        if declared:
            # Tabella canonica: una riga = una coppia (data, asset) dichiarata.
            # Una riga con un campo illeggibile non entra: build_catalog la
            # segnala come ERRORE e non pubblica, qui non si indovina.
            for r in declared:
                versi = kb_metadata.declared_versi(r["verso"])
                if r["date"] not in dates or versi is None or not r["asset"]:
                    continue
                labels = _split_subthemes(r["mechanism"])
                add(r["date"], theme, "", subthemes, labels,
                    source, declared=True, dir_declared=versi,
                    direction_reference=r["asset"], where=geo_of(r["line"], labels, geo))
            continue
        for d in dates:
            # Contesto della data: la sua RIGA nella tabella di episodi, se c'è.
            # Solo altrimenti le occorrenze nel testo, che possono parlare d'altro
            # (il Tankan del 2024-04-01 e il confine di regime con la stessa data).
            ctx = "\n".join(rows[d]) if d in rows else _contexts(body, d)
            labels = labels_from_context(ctx, theme, subthemes, taxonomy)
            add(d, theme, "", subthemes, labels,
                source, direction_from_context(ctx), where=geo_of(ctx, labels, geo))

    # Le etichette legacy non hanno un asset. Il registro è una revisione
    # esplicita, con fonte e motivazione, oppure un veto per date con eventi
    # simultanei o attribuzione temporale incerta.
    #
    # La fonte può essere una scheda (`AAAA-MM-GG/news_NN.md`) oppure, dal
    # 2026-09-23, una research (`kb:<percorso relativo alla KB>`): è così che si
    # recuperano le direzioni che le research scrivono in prosa, senza riscrivere
    # i loro file. Il controllo di integrità resta lo stesso nella forma
    # equivalente — la fonte deve CONTENERE quella data come episodio —, così una
    # revisione non può inventare un episodio che nessun documento descrive.
    seen_reviews = set()
    reviews = yaml.safe_load(REVIEW_PATH.read_text(encoding="utf-8")) if REVIEW_PATH.exists() else {}
    for row in (reviews or {}).get("reviews", []):
        d, theme, ref = (str(row.get(k, "")).strip() for k in ("date", "theme", "reference"))
        ref = FONDO_GIUSTO.get(ref, ref)
        source = str(row.get("source", "")).strip()
        reason = str(row.get("reason", "")).strip()
        key = (d, theme, ref)
        if key in seen_reviews or key[:2] not in lib or not ref or not reason or not source:
            raise ValueError(f"Revisione direzionale incompleta o duplicata: {key}")
        seen_reviews.add(key)
        if source.startswith("kb:"):
            if d not in kb_dates.get(source[3:], set()):
                raise ValueError(f"Fonte KB della revisione assente o senza data {d}: {source}")
            tag = source
        else:
            source_parts = Path(source).parts
            source_file = DAILY_DIR / source
            if (len(source_parts) != 2 or not DAY_DIR_RE.fullmatch(source_parts[0])
                    or not re.fullmatch(r"news_\d+\.md", source_parts[1])
                    or not source_file.is_file()
                    or d not in declared_episodes(source_file.read_text(encoding="utf-8"))):
                raise ValueError(f"Fonte della revisione assente o senza data {d}: {source}")
            tag = f"card:{source}"
        # `mechanism` e `description` sono opzionali: le righe compilate a mano
        # prima del 2026-09-23 non li hanno, e non devono diventare invalide.
        mech = row.get("mechanism")
        if mech is not None and not isinstance(mech, (str, list)):
            raise ValueError(f"mechanism della revisione {key}: lista o stringa di token")
        if row.get("description") is not None and not isinstance(row["description"], str):
            raise ValueError(f"description della revisione {key}: deve essere testo")
        e = lib[key[:2]]
        if row.get("status") == "excluded":
            e.setdefault("direction_review_excluded", {})[ref] = reason
            continue
        sign = row.get("direction")
        if sign not in {"pos", "neg", "neutral"} or row.get("status"):
            raise ValueError(f"Verso della revisione non valido: {key}")
        existing = e["directions_by_reference"].get(ref, set())
        if existing and existing != {sign}:
            print(f"[analogues] conflitto {key}: {sorted(existing)} vs {sign}; escluso dai pool direzionali", file=sys.stderr)
        e["directions_by_reference"].setdefault(ref, set()).add(sign)
        e["direction_sources"].setdefault(ref, set()).add(tag)
        # Il verso rivisto va all'evento della sua fonte, non alla data. La fonte
        # contiene la data (controllo sopra), ma può averla sotto un altro tema.
        ev = next((v for v in e["events"].values() if tag in v["sources"]), None)
        if ev is None:
            raise ValueError(f"Fonte della revisione senza la data {d} sotto il tema {theme}: {source}")
        ev["directions_by_reference"].setdefault(ref, set()).add(sign)
        witnesses = [v for v in ev["evidence"] if v["source"] == tag]
        for witness in witnesses:
            witness["directions_by_reference"].setdefault(ref, set()).add(sign)
        if mech:
            labels = (_split_subthemes(mech) if isinstance(mech, str)
                      else {lbl for t in mech if (lbl := _norm_label(str(t)))})
            e["subthemes_local"].update(labels)
            ev["subthemes_local"].update(labels)
            for witness in witnesses:
                witness["subthemes_local"].update(labels)

    episodes = []
    for e in sorted(lib.values(), key=lambda x: (x["theme"], x["date"])):
        dirs = sorted(d for d in e["directions"] if d)
        # Conserviamo TUTTE le direzioni osservate, non un singolo valore collassato.
        # Prima: 2+ direzioni sullo stesso (data,tema) → "mixed", che distruggeva
        # l'informazione — al 2026-08-10 erano 61 episodi su 102 in monetary_policy,
        # e solo 5 restavano taggati "pos": i pool dovish e hawkish finivano identici
        # (schede diverse, previsioni uguali al centesimo). Un giorno in cui sono
        # uscite sia una notizia hawkish sia una dovish è un analogo legittimo per
        # ENTRAMBE le direzioni: ora `find` fa match se la direzione richiesta è fra
        # quelle osservate. `direction` (singolare) resta per compatibilità/lettura.
        episodes.append({"date": e["date"], "theme": e["theme"],
                         "direction": (dirs[0] if len(dirs) == 1
                                       else ("mixed" if dirs else "")),
                         "directions": dirs,
                         "directions_declared": sorted(e["directions_declared"]),
                         **({"directions_by_reference": {k: sorted(v) for k, v in sorted(e["directions_by_reference"].items())},
                             "direction_sources": {k: sorted(v) for k, v in sorted(e["direction_sources"].items())}}
                            if e["directions_by_reference"] else {}),
                         **({"direction_review_excluded": e["direction_review_excluded"]}
                            if e.get("direction_review_excluded") else {}),
                         "directions_local": sorted(e["directions_local"]),
                         "declared": bool(e.get("declared")),
                         "subthemes": sorted(e["subthemes"]),
                         "subthemes_local": sorted(e["subthemes_local"]),
                         "n_sources": len(e["sources"]),
                         "events": [
                             {"event_id": f"{e['date']}:{e['theme']}:{g or '-'}",
                              "geo": g,
                              "subthemes_local": sorted(ev["subthemes_local"]),
                              **({"directions_by_reference": {k: sorted(v) for k, v in sorted(ev["directions_by_reference"].items())}}
                                 if ev["directions_by_reference"] else {}),
                              "sources": sorted(ev["sources"]),
                              "evidence": [{"source": v["source"],
                                            "subthemes_local": sorted(v["subthemes_local"]),
                                            "directions_by_reference": {k: sorted(ds) for k, ds in v["directions_by_reference"].items()}}
                                           for v in ev["evidence"]]}
                             for g, ev in sorted(e["events"].items())]})

    # Pubblicazione atomica: si scrive accanto e si sostituisce in un colpo solo.
    # Senza, un'interruzione a metà scrittura lascia una libreria troncata che
    # `find` legge come se fosse completa — pool silenziosamente dimezzati.
    tmp = LIB_PATH.with_suffix(".yaml.tmp")
    try:
        tmp.write_text(yaml.safe_dump(
            {"generated_at": datetime.now().isoformat(timespec="seconds"),
             "num_episodes": len(episodes), "episodes": episodes},
            sort_keys=False, allow_unicode=True), encoding="utf-8")
        os.replace(tmp, LIB_PATH)
    finally:
        tmp.unlink(missing_ok=True)
    print(f"[analogues] {len(episodes)} episodi unici (date×tema), "
          f"{sum(len(e['events']) for e in episodes)} eventi, da {n_cards} schede "
          f"+ {n_kb} file KB → {LIB_PATH}")


def _load() -> list[dict]:
    if not LIB_PATH.exists():
        raise SystemExit("Libreria assente: lancia prima `analogues.py build`.")
    # Copia JSON accanto allo YAML (audit 2026-12-20): con 6,8 MB anche il loader in
    # C impiega 1,15 s, il JSON dello stesso contenuto 0,03 s, e `find` si lancia
    # decine di volte a run. Lo YAML resta la fonte: la copia vale solo se porta
    # la sua firma (mtime e dimensione), quindi un build o un git pull la scartano
    # e la prima lettura dopo la rifà. Contiene solo testo, numeri e vero/falso:
    # il JSON li rende identici.
    st = LIB_PATH.stat()
    firma = [st.st_mtime_ns, st.st_size]
    cache = LIB_PATH.with_name(LIB_PATH.stem + ".cache.json")
    try:
        dati = json.loads(cache.read_text(encoding="utf-8"))
        eps = dati["episodes"] if dati.get("firma") == firma else None
    except (OSError, ValueError, KeyError, AttributeError):
        eps = None
    if eps is None:
        eps = yaml.load(LIB_PATH.read_text(encoding="utf-8"), Loader=yaml.CSafeLoader)["episodes"]
        try:
            tmp = cache.with_name(cache.name + ".tmp")
            tmp.write_text(json.dumps({"firma": firma, "episodes": eps}), encoding="utf-8")
            os.replace(tmp, cache)
        except OSError:
            pass   # cartella in sola lettura: si rilegge lo YAML la prossima volta
    # Una libreria di prima del Run 6 non ha eventi: il filtro date-locale non
    # troverebbe nulla e degraderebbe in silenzio al pool del tema.
    if eps and "events" not in eps[0]:
        raise SystemExit("Libreria nel formato senza eventi: rilancia `analogues.py build`.")
    return eps


def cmd_find(theme: str, direction: str | None, before: str | None,
             subtheme: list[str] | None, min_n: int, max_pool: int,
             match_all: bool = False, direction_reference: str | None = None,
             strict: bool = False, since: str | None = None):
    require_strict = strict
    eps = [e for e in _load() if e["theme"] == theme]
    if before:
        eps = [e for e in eps if e["date"] < before]   # no look-ahead
    if since:
        eps = [e for e in eps if e["date"] >= since]
    note = ""
    if subtheme:
        wanted = [_norm_label(s) for s in subtheme]

        # `--match-all` (2026-09-02): più `--subtheme` sono in UNIONE per default,
        # ed è quasi sempre quel che serve — i token descrivono la stessa notizia da
        # angoli diversi e l'unione allarga il pool. Ma quando uno dei token è
        # GEOGRAFICO l'unione fa il contrario di quel che l'analista crede di aver
        # chiesto. Caso reale, analisi del 2026-09-02 (news_03): il filtro
        # `eurozone_release + inflation_print` ha restituito 65 episodi, di cui circa
        # metà release AMERICANE entrate per il solo `inflation_print` — cioè proprio
        # la dimensione che il token `eurozone_release` doveva isolare. Lo stesso
        # difetto era già stato misurato il 2026-08-25 su un pool `pmi` in prevalenza
        # americano, che diede il segno sbagliato su EURUSD=X dopo un dato europeo.
        # Con `--match-all` l'episodio deve portare TUTTI i token richiesti.
        # Non è il default: costa N, e su token non geografici l'unione resta la
        # scelta giusta. Vedi `references/etichette_date_locali.md`.
        # Sul livello date-locale il predicato si valuta EVENTO per evento (R02): i
        # token di un AND devono stare nella stessa descrizione. Il record esce con
        # i soli eventi che hanno fatto match, così anche il verso (sotto) deve
        # venire da uno di loro. In unione è indifferente: qualche evento porta il
        # token ⇔ il record lo porta. Il livello documento resta sul record: è già
        # dichiarato come intersezione non garantita.
        def _match(field, test=None):
            test = test or (all if match_all else any)
            out = []
            for e in eps:
                units = (e.get("events") or []) if field == "subthemes_local" else [e]
                if require_strict and field == "subthemes_local":
                    if any("evidence" not in u for u in units):
                        raise SystemExit("Libreria senza provenienza dei filtri: esegui analogues.py build")
                    # ponytail: source-local evidence prevents cross-source ANDs;
                    # explicit release IDs are needed to merge separate descriptions safely.
                    units = [v for u in units for v in u["evidence"]]
                hit = [u for u in units
                       if test(any(w in st for st in (u.get(field) or [])) for w in wanted)]
                if hit:
                    out.append({**e, "events": hit} if field == "subthemes_local" else e)
            return out

        # Degrado a tre livelli. `subthemes_local` sono etichette ricavate dal
        # contesto della singola data: discriminano davvero, ma esistono solo dove
        # la fonte descrive l'episodio (tabelle KB, bullet delle schede). Se sono
        # troppo poche si scende su `subthemes` (unione a livello di documento,
        # larga ma poco selettiva) e infine sul tema. Qualità prima, ma mai a
        # costo di N.
        strict = _match("subthemes_local")
        loose = _match("subthemes")
        lbl = ",".join(subtheme)
        # La modalità va SEMPRE dichiarata quando i token sono più di uno: la nota
        # finisce nei caveat della scheda, e un pool in intersezione va letto
        # diversamente da uno in unione (N più piccolo per costruzione, ma omogeneo
        # su tutti i token richiesti). Con un solo token la distinzione non esiste.
        if len(wanted) > 1:
            lbl += " (INTERSEZIONE)" if match_all else " (unione)"
        # Token ANNIDATI (2026-09-02, corretto 2026-09-03). Il match è per
        # SOTTOSTRINGA — scelta voluta, vedi `_norm_label` — quindi se un token è
        # contenuto nell'altro, l'episodio che porta il più lungo matcha per forza
        # anche il più corto. Ne segue un'identità esatta: su una coppia annidata
        # l'INTERSEZIONE è sempre uguale al token più lungo usato da solo, perché il
        # token corto non aggiunge alcun vincolo.
        # ⚠ La prima versione di questo avviso generalizzava da 7 coppie misurate
        # (`inflation+inflation_print` 58=58, `capex+ai_capex` 18=18) e dichiarava che
        # l'intersezione "NON stringe". È FALSO in generale: quelle 7 coppie erano
        # inerti solo perché lì il token corto non compare mai da solo. Misurate
        # 2026-09-03 su tutta la libreria: 63 coppie annidate, di cui 56 in cui l'AND
        # stringe eccome (`escalation+military_escalation` 76→36, `ai_capex+
        # ai_capex_spending` 18→10). Un analista che avesse creduto all'avviso
        # sarebbe tornato all'unione contaminata. Ora l'esito si MISURA e si dichiara.
        # ⚠ `note` viene RIASSEGNATA (=) in ognuno dei rami di degrado qui sotto,
        # quindi l'avviso si accumula a parte e si appende in coda al blocco.
        nested = sorted({f"'{y}' contiene '{x}'"
                         for x in wanted for y in wanted if x != y and x in y})
        nested_warn = ""
        if match_all and nested:
            # Il confronto va fatto sullo stesso livello di etichette su cui il
            # filtro verrà poi applicato: quello date-locale, che è il ramo buono.
            n_and = len(_match("subthemes_local"))
            n_or = len(_match("subthemes_local", test=any))
            # Il più lungo dei token richiesti è quello a cui l'AND si riduce.
            longest = max(wanted, key=len)
            if n_and == n_or:
                esito = (f"su questa coppia l'intersezione NON stringe "
                         f"(AND = unione = {n_and} episodi): il token corto non "
                         f"compare mai da solo")
            else:
                esito = (f"l'intersezione stringe da {n_or} a {n_and} episodi, ma "
                         f"il vincolo lo porta tutto il token più lungo")
            nested_warn = (f" [⚠ token annidati ({'; '.join(nested)}): {esito}. "
                           f"Il match è per sottostringa, quindi questo AND equivale "
                           f"esattamente a `--subtheme {longest}` da solo: usalo, "
                           f"è più leggibile nel caveat]")
        if require_strict or len(strict) >= min_n:
            eps = strict
            note = f" [sotto-tema '{lbl}' su etichette date-locali: {len(strict)} episodi]"
        elif len(loose) >= min_n:
            eps = loose
            note = (f" [etichette date-locali davano solo {len(strict)} episodi "
                    f"(<{min_n}) → uso i sotto-temi a livello di documento]")
            if match_all:
                # L'intersezione a livello DOCUMENTO non è l'intersezione che
                # l'analista ha chiesto: `subthemes` è l'unione dei token dichiarati
                # dall'intero studio, quindi passa ogni episodio di uno studio che
                # tratti entrambi i temi da qualche parte — non l'episodio che li
                # porta entrambi. Senza questa riga il caveat direbbe "intersezione"
                # su un pool che non lo è: stessa classe dell'errore del 2026-08-27,
                # dove un degrado non dichiarato fu letto come una lacuna di KB.
                note += (f" [⚠ '{lbl}' NON è più garantita a questo livello: i token "
                         f"sono del documento, non della data. Il pool è più largo "
                         f"di un'intersezione vera — dichiaralo nel caveat, o usa "
                         f"--min-n {len(strict)} per tenere solo i {len(strict)} "
                         f"episodi date-locali]")
        else:
            # Il messaggio riporta ENTRAMBI i conteggi (correzione 2026-08-27).
            # Prima stampava solo `loose`, e quando le date-locali esistevano ma
            # stavano sotto soglia il degrado sembrava un'assenza di copertura.
            # Caso reale, analisi del 26/08: `macro_data + tariff_escalation` ha
            # 11 episodi date-locali e 0 a livello di documento; il messaggio
            # diceva "dava solo 0 episodi" e l'analisi ha registrato come lacuna
            # una "copertura date-locale nulla" che non esisteva — riclassificando
            # una notizia commerciale sotto `geopolitical` per ottenere un pool.
            note = (f" [sotto-tema '{lbl}': {len(strict)} episodi date-locali e "
                    f"{len(loose)} a livello di documento, entrambi <{min_n} "
                    f"→ uso il pool del tema]")
            if strict:
                note += (f" [⚠ la copertura date-locale ESISTE ({len(strict)}): "
                         f"con --min-n {len(strict)} ottieni il filtro STRETTO, "
                         f"pool piccolo ma pulito. Non è una lacuna di tassonomia]")
            if match_all:
                # Degradare da intersezione a pool-del-tema è il salto peggiore:
                # l'analista ha chiesto il filtro PIÙ stretto e si ritrova quello
                # più largo di tutti. Dichiara quanto dava l'unione, così la scelta
                # fra "pool piccolo in intersezione" e "pool grande da potare a mano"
                # resta esplicita invece di essere presa dal degrado.
                n_or = len({e["date"] for e in eps
                            if any(w in st for w in wanted
                                   for st in (e.get("subthemes_local") or []))})
                note += (f" [⚠ richiesta INTERSEZIONE: in unione gli stessi token "
                         f"danno {n_or} episodi date-locali, ma mescolati sui token "
                         f"non condivisi — se li usi, potali a mano]")
        note += nested_warn
    if direction:
        # A sign has meaning only for an explicit reference asset. Legacy labels
        # mix event sentiment and asset pressure. Never widen this filter to
        # meet min_n, and never accept conflicting signs for the same reference.
        if not direction_reference:
            eps = []
            note += " [⚠ specificare --direction-reference TICKER: Verso senza asset è ambiguo; nessun episodio selezionato]"
        else:
            reference = direction_reference.strip()
            reference = FONDO_GIUSTO.get(reference, reference)
            missing = sum(not e.get("directions_by_reference", {}).get(reference) for e in eps)
            conflicts = sum(len(set(e.get("directions_by_reference", {}).get(reference, []))) > 1 for e in eps)
            vetoed = sum(reference in e.get("direction_review_excluded", {}) for e in eps)
            # Conflitti e veti restano sulla DATA DI MERCATO (tutti gli eventi del
            # giorno): il rendimento di quell'asset li mescola comunque. Ma il verso
            # deve dichiararlo un evento selezionato, non un altro evento della
            # stessa data (R02: il Tankan non prende il segno dall'ISM).
            ok = [e for e in eps
                  if set(e.get("directions_by_reference", {}).get(reference, [])) == {direction}
                  and reference not in e.get("direction_review_excluded", {})]
            eps = [e for e in ok
                   if any(direction in ev.get("directions_by_reference", {}).get(reference, [])
                          for ev in e.get("events") or [])]
            other = len(ok) - len(eps)
            note += (f" [direzione '{direction}' riferita a {reference}: {len(eps)} episodi; "
                     f"esclusi {missing} senza riferimento, {conflicts} con versi in conflitto, "
                     f"{vetoed} dalla revisione e {other} col verso dato da un altro evento "
                     f"della stessa data; nessun fallback direzionale]")
            if len(eps) < min_n:
                note += f" [⚠ N={len(eps)} < {min_n}: campione insufficiente, non ampliato con etichette ambigue]"
    dates = sorted({e["date"] for e in eps})
    # Tetto di recency: su temi a pool largo (geopolitical, commodity_energy) troppi
    # episodi diluiscono il segnale direzionale e mescolano regimi diversi. Scorecard
    # W28→W30: IC eroso proprio su quei temi e sui lunghi orizzonti, mentre macro_data
    # (pool naturalmente stretti) restava fermo. Teniamo i più RECENTI (≈ regime
    # corrente) fino a max_pool: cap che morde solo sui pool grandi, lascia intatti
    # quelli piccoli. Recency = proxy di regime, riduce il mixing a T+5/T+10.
    capped = False
    if max_pool and len(dates) > max_pool:
        dates = dates[-max_pool:]          # dates è ordinato asc → coda = più recenti
        capped = True
    print(",".join(dates))
    print(f"\n[{len(dates)} episodi · theme={theme}"
          f"{', dir='+direction if direction else ''}"
          f"{', sub='+','.join(subtheme) if subtheme else ''}"
          f"{', before '+before if before else ''}]{note}"
          f"{' [cap recency: tenuti i '+str(max_pool)+' più recenti]' if capped else ''}",
          file=__import__("sys").stderr)


def cmd_labels(theme: str | None, min_n: int):
    """Copertura delle etichette: quanti episodi porta ciascun token, per livello.

    Serve a scegliere `--subtheme` sapendo in anticipo se il filtro sarà forte
    (date-locale) o debole. Nato dall'analisi del 2026-08-16: `rate_decision`
    sembrava il token ovvio su `monetary_policy` e ne restituiva 0 date-locali,
    cosa che si scopriva solo dopo aver lanciato `find`."""
    eps = _load()
    themes = [theme] if theme else sorted({e["theme"] for e in eps})
    for th in themes:
        sub = [e for e in eps if e["theme"] == th]
        loc, doc = defaultdict(int), defaultdict(int)
        for e in sub:
            for s in e.get("subthemes_local") or []:
                loc[s] += 1
            for s in e.get("subthemes") or []:
                doc[s] += 1
        n_loc = sum(1 for e in sub if e.get("subthemes_local"))
        print(f"\n=== {th}: {len(sub)} episodi, {n_loc} con etichette date-locali")
        if not loc:
            print("    ⚠ nessuna etichetta date-locale: ogni --subtheme su questo tema "
                  "sarà un filtro DEBOLE")
        for s, n in sorted(loc.items(), key=lambda kv: -kv[1])[:15]:
            mark = "✅" if n >= min_n else "⚠ "
            print(f"  {mark} {n:4d} locali (doc {doc.get(s, 0):4d})  {s}")
        orphan = [s for s in doc if s not in loc and doc[s] >= min_n]
        if orphan:
            print(f"    solo a livello di documento (filtro debole): "
                  f"{', '.join(sorted(orphan)[:8])}")


def cmd_stats():
    eps = _load()
    by_theme = defaultdict(int)
    for e in eps:
        by_theme[e["theme"]] += 1
    for t, n in sorted(by_theme.items(), key=lambda kv: -kv[1]):
        print(f"  {n:4d}  {t}")
    print(f"  ----  totale {sum(by_theme.values())}")

    # Qualità della libreria: quanta parte è DICHIARATA dalle schede e quanta è
    # ancora dedotta con euristiche dalla prosa. È la metrica da guardare per
    # sapere se la correzione a monte del 2026-08-19 sta effettivamente entrando
    # in circolo: sale solo con le schede scritte da quella data in poi.
    n = len(eps) or 1
    decl = sum(1 for e in eps if e.get("declared"))
    nolab = sum(1 for e in eps if not e.get("subthemes_local"))
    nodir = sum(1 for e in eps if not e.get("directions_local"))
    print("\n  Qualità della libreria")
    # Direzione DICHIARATA e NON ambigua: il livello di filtro più forte (2026-08-29).
    # Ambigua = due schede hanno dichiarato versi opposti per lo stesso (data,tema);
    # può essere legittimo (giornata davvero a due facce) ma non filtra per verso.
    dirdecl = sum(1 for e in eps if e.get("directions_declared"))
    netta = sum(1 for e in eps if len(e.get("directions_declared") or []) == 1)
    print(f"    dichiarati dalla scheda      {decl:4d}  ({100*decl/n:4.1f}%)  ← obiettivo: in crescita")
    print(f"    con VERSO dichiarato         {dirdecl:4d}  ({100*dirdecl/n:4.1f}%)  ← filtro forte su --direction")
    print(f"      di cui NETTO (un solo verso){netta:4d}  ({100*netta/n:4.1f}%)  ← l'euristica non lo tocca")
    print(f"    senza sotto-tema date-locale {nolab:4d}  ({100*nolab/n:4.1f}%)")
    print(f"    senza direzione date-locale  {nodir:4d}  ({100*nodir/n:4.1f}%)")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    f = sub.add_parser("find")
    f.add_argument("--theme", required=True)
    f.add_argument("--direction", choices=["pos", "neg", "neutral"], default=None)
    f.add_argument("--direction-reference", help="Ticker del prezzo cui si riferisce il verso; necessario con --direction.")
    f.add_argument("--subtheme", action="append", default=None,
                   help="Token di sotto-tema (ripetibile). Restringe il pool; "
                        "se lascia <--min-n episodi ricade sul tema.")
    f.add_argument("--match-all", action="store_true",
                   help="Più --subtheme in INTERSEZIONE invece che in unione: "
                        "UN evento (data, tema, geografia) deve portarli tutti. Da usare quando uno dei "
                        "token è geografico (eurozone_release, japan_release...), "
                        "altrimenti l'unione lo annulla riempiendo il pool di "
                        "release di altre aree. Costa N: verifica la nota.")
    f.add_argument("--min-n", type=int, default=12,
                   help="Soglia minima episodi sotto cui NON applicare il filtro sotto-tema.")
    f.add_argument("--max-pool", type=int, default=30,
                   help="Tetto di recency: se il pool supera questo numero, tiene solo gli "
                        "episodi più recenti (≈ regime corrente). Riduce diluizione e "
                        "regime-mixing sui temi larghi. 0 = nessun tetto.")
    f.add_argument("--allow-fallback", action="store_true", help="Solo descrizione: consenti allargamento del sotto-tema")
    f.add_argument("--since", help="Inizio incluso della fase di regime scelta, YYYY-MM-DD")
    f.add_argument("--before", default=None, metavar="YYYY-MM-DD")
    lb = sub.add_parser("labels", help="Copertura dei token di sotto-tema per livello.")
    lb.add_argument("--theme", default=None)
    lb.add_argument("--min-n", type=int, default=12,
                    help="Soglia sotto cui il token è marcato come pool magro.")
    sub.add_parser("stats")
    args = p.parse_args()
    if args.cmd == "build":
        cmd_build()
    elif args.cmd == "labels":
        cmd_labels(args.theme, args.min_n)
    elif args.cmd == "find":
        cmd_find(args.theme, args.direction, args.before, args.subtheme,
                 args.min_n, args.max_pool, args.match_all, args.direction_reference,
                 strict=not args.allow_fallback, since=args.since)
    elif args.cmd == "stats":
        cmd_stats()


if __name__ == "__main__":
    main()
