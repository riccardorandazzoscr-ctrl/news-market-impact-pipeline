"""weekly_report.py su dati finti: finestra, mosse della settimana, reazioni, validatore, render.
Nessuna rete, nessun modello, nessuna scrittura fuori dalle cartelle temporanee."""
import json
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import weekly_report as wr

LUN = date(2026, 12, 21)
DB_VERO = Path(__file__).resolve().parents[2] / "market_data" / "market_data.db"


def db(righe):
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE prices (ticker TEXT, date TEXT, close REAL, adj_close REAL)")
    c.executemany("INSERT INTO prices VALUES (?,?,?,?)", [(t, d, v, v) for t, d, v in righe])
    return c


def scheda(root, giorno, n, asset, seduta, mediana="-3.19%", N=6, oggi=""):
    d = root / giorno
    d.mkdir(parents=True, exist_ok=True)
    (d / f"news_{n:02d}.md").write_text(
        f"# Titolo {n}\n\n## In breve (in parole semplici)\n\nBreve {n}.\n\n---\n\n"
        f"| `direction_reference` | {asset} |\n| `seduta_reazione` | {seduta} |\n\n"
        f"### Reazione degli analoghi — `{asset}` (N={N}, |z| mediano 1.26 contro 0.67 di un giorno qualsiasi)\n\n"
        f"| R0 mediana | p25 | p75 | verso coerente |\n|---|---|---|---|\n| {mediana} | -5.47% | -1.18% | 5 su 6 |\n\n"
        f"{oggi}\n\n## Considerazioni qualitative\n\nPerché {n}.\n\n---\n")


class Finestra(unittest.TestCase):
    def quando(self, g, h, m=0):
        return wr.settimana_da_fare(datetime(2026, 12, g, h, m, tzinfo=wr.ROME))

    def test_lunedi_dalle_1030_poi_due_giorni_di_ripresa(self):
        self.assertIsNone(self.quando(28, 10, 29))
        self.assertEqual(self.quando(28, 10, 30), LUN)
        self.assertEqual(self.quando(30, 23), LUN)
        self.assertIsNone(self.quando(31, 9))
        self.assertIsNone(self.quando(27, 12))

    def test_nome_della_settimana(self):
        self.assertEqual(wr.nome(LUN), "2026-W52")


class Mosse(unittest.TestCase):
    def test_dall_ultima_chiusura_prima_di_lunedi_all_ultima_della_settimana(self):
        c = db([("^GSPC", "2026-12-18", 100), ("^GSPC", "2026-12-21", 90), ("^GSPC", "2026-12-24", 110),
                ("^GSPC", "2026-12-28", 500)])
        m = wr.mosse(c, LUN)[0]
        self.assertEqual((m["ticker"], round(m["var"], 6), m["al"]), ("^GSPC", 10.0, "2026-12-24"))

    def test_a_cavallo_d_anno_tutti_gli_asset_partono_dallo_stesso_gennaio(self):
        righe = [(t, d, v) for t, ultimo in (("^GSPC", "2026-12-31"), ("BTC-USD", "2027-01-03"))
                 for d, v in (("2025-12-31", 100), ("2026-12-27", 140), ("2026-12-31", 145), (ultimo, 150))]
        m = wr.mosse(db(righe), date(2026, 12, 28))
        self.assertEqual([round(x["da_inizio_anno"], 6) for x in m], [50.0, 50.0])

    def test_senza_sedute_nella_settimana_l_asset_sparisce(self):
        self.assertEqual(wr.mosse(db([("^GSPC", "2026-12-18", 100)]), LUN), [])

    def test_i_rendimenti_si_misurano_in_punti_base(self):
        m = wr.mosse(db([("^TNX", "2026-12-18", 4.98), ("^TNX", "2026-12-24", 5.03)]), LUN)[0]
        self.assertEqual((m["unita"], round(m["var"], 2)), ("pb", 5.0))

    def test_gli_asset_del_report_esistono_nel_database(self):
        c = sqlite3.connect(f"file:{DB_VERO}?mode=ro", uri=True)
        veri = {r[0] for r in c.execute("SELECT ticker FROM assets")}
        self.assertLessEqual({a[0] for a in wr.ASSET} | {t for t, _, _ in wr.SPREAD}, veri)

    def test_quadro_del_mese_un_grafico_per_gruppo(self):
        m = [{"ticker": t, "gruppo": g, "z": z} for t, g, z in
             [("A", "borse", 3), ("B", "borse", -5), ("C", "energia", 1), ("D", "oro", 2), ("E", "cripto", .5), ("F", "cambi", .1)]]
        self.assertEqual(wr.scelti(m), ["B", "D", "C", "E"])


class Reazioni(unittest.TestCase):
    PREZZI = [("SOXX", "2026-12-18", 100), ("SOXX", "2026-12-21", 99), ("SOXX", "2026-12-22", 94.05), ("SOXX", "2026-12-28", 90)]

    def leggi(self, fai):
        with tempfile.TemporaryDirectory() as tmp:
            fai(Path(tmp))
            return wr.reazioni(db(self.PREZZI), LUN, Path(tmp))

    def test_seduta_vuota_vale_la_prima_seduta_dal_giorno_della_scheda(self):
        r = self.leggi(lambda p: scheda(p, "2026-12-21", 1, "SOXX", ""))[0]
        self.assertEqual((r["chiave"], r["seduta"], round(r["r0"], 2), r["n"]),
                         ("2026-12-21/news_01", "2026-12-21", -1.0, 6))
        self.assertEqual(r["giudizio"], "più debole")

    def test_la_stessa_seduta_in_due_schede_conta_una_volta(self):
        def fai(p):
            scheda(p, "2026-12-22", 1, "SOXX", "")
            scheda(p, "2026-12-23", 1, "SOXX", "2026-12-22")
        r = self.leggi(fai)
        self.assertEqual([x["chiave"] for x in r], ["2026-12-23/news_01"])
        self.assertEqual((round(r[0]["r0"], 2), r[0]["giudizio"]), (-5.0, "nella fascia"))

    def test_fuori_settimana_non_entra(self):
        self.assertEqual(self.leggi(lambda p: scheda(p, "2026-12-26", 1, "SOXX", "")), [])

    def test_vale_la_misura_congelata_nella_scheda(self):
        oggi = "### Reazione di oggi — `SOXX`, seduta 2026-12-22: -4.68% (z -0.9), 50° percentile in valore assoluto → in linea con gli analoghi"
        r = self.leggi(lambda p: scheda(p, "2026-12-23", 1, "SOXX", "2026-12-22", oggi=oggi))
        self.assertEqual(r[0]["r0"], -4.68)

    def test_giudizio(self):
        g = wr.giudizio
        self.assertEqual([g(-3, -5, -1, -3), g(-.5, -5, -1, -3), g(2, -5, -1, -3), g(-6, -5, -1, -3), g(3, 1, 2, 1.5),
                          g(.5, 1, 2, 1.5), g(9, -1, 2, .5), g(-4, -1, 2, .5)],
                         ["nella fascia", "più debole", "opposta", "più forte", "più forte", "più debole", "più forte", "opposta"])


def testo(corpo="Il settore ha perso il 4,7%, circa 151.700 miliardi.", parole=1800):
    pieno = " ".join(["parola"] * (parole // 7))
    return "\n\n".join(f"## {t}\n\n{corpo}\n\n{pieno}" for t in
                       ["In breve", "I mercati", "I chip", "Il Golfo", *wr.SEZIONI[2:]])


class Validatore(unittest.TestCase):
    FONTI = "SOXX -4.68% ... a budget of ¥151.7 trillion"
    REAZ = [{"chiave": "2026-12-22/news_01"}]
    ETI = {"2026-12-22/news_01": "Chip, voto della Camera"}

    def v(self, t, e=None):
        return wr.valida(t, self.ETI if e is None else e, self.REAZ, self.FONTI)

    def test_testo_buono(self):
        self.assertEqual(self.v(testo()), ([], []))

    def test_cifra_inventata(self):
        gravi, lievi = self.v(testo("Il settore ha perso il 7,3%."))
        self.assertEqual(gravi, [])
        self.assertTrue(any("7,3" in x for x in lievi), lievi)

    def test_date_anni_e_nomi_di_indici_non_sono_cifre_da_cercare(self):
        self.assertEqual(self.v(testo("Il 23 dicembre 2026 lo S&P 500 e lo Stoxx 50.")), ([], []))

    def test_una_percentuale_piccola_si_cerca_lo_stesso(self):
        self.assertTrue(self.v(testo("Il gas ha perso il 16%."))[1])

    def test_una_percentuale_si_cerca_solo_fra_le_percentuali(self):
        self.assertTrue(self.v(testo("Il settore ha perso il 15,2%."))[1])

    def test_grafico_del_mese_scelto_dal_modello(self):
        self.assertEqual(self.v(testo(), {**self.ETI, "_mese": ["SOXX", "BZ=F", "TTF=F", "^GSPC"]}), ([], []))
        self.assertTrue(self.v(testo(), {**self.ETI, "_mese": ["SOXX", "INVENTATO", "TTF=F", "^GSPC"]})[1])

    def test_zero_senza_segno(self):
        self.assertEqual([wr.it(-.04), wr.it(.04), wr.it(-1.25), wr.it(1234.5, 1, False)], ["0,0", "0,0", "−1,2", "1.234,5"])

    def test_sezione_mancante_e_testo_vuoto_sono_gravi(self):
        self.assertTrue(self.v(testo().replace("## In breve", "## Altro"))[0])
        self.assertTrue(self.v("")[0])

    def test_lunghezza(self):
        self.assertTrue(any("parole" in x for x in self.v(testo(parole=600))[1]))

    def test_etichette_mancanti_troppo_lunghe_o_escluse(self):
        self.assertTrue(self.v(testo(), {})[1])
        self.assertTrue(self.v(testo(), {"2026-12-22/news_01": "x" * 60})[1])
        self.assertEqual(self.v(testo(), {"2026-12-22/news_01": None}), ([], []))


class Render(unittest.TestCase):
    def cartella(self, tmp, corpo="Testo."):
        d = Path(tmp)
        (d / "fonti").mkdir()
        (d / "fonti" / "a.md").write_text("-4.68% 151.7")
        c = db([(t, g, v) for t, k in [("SOXX", 1), ("BZ=F", 2), ("BTC-USD", 3), ("GC=F", 4)]
                for g, v in [("2026-12-01", k), ("2026-12-18", k * 1.1), ("2026-12-22", k * 1.2)]])
        dati = {"lunedi": LUN.isoformat(), "mosse": wr.mosse(c, LUN), "spread": [], "mancano": [],
                "reazioni": [{"chiave": "2026-12-22/news_01", "asset": "SOXX", "nome": "Chip", "seduta": "2026-12-22", "unita": "%",
                              "mediana": -3.2, "p25": -5.5, "p75": -1.2, "n": 6, "r0": -4.7, "giudizio": "nella fascia"}]}
        dati["quadro"] = wr.quadro(c, LUN, [m["ticker"] for m in dati["mosse"]])
        (d / "numeri.json").write_text(json.dumps(dati))
        (d / "numeri.md").write_text("")
        (d / "testo.md").write_text(testo(corpo))
        (d / "etichette.json").write_text(json.dumps({"2026-12-22/news_01": "Chip, voto della Camera"}))
        return d

    def test_grafici_incorporati_e_nessun_avviso(self):
        with tempfile.TemporaryDirectory() as tmp:
            h = wr.rendi(self.cartella(tmp)).read_text()
        self.assertEqual(h.count("data:image/png;base64,"), 3)      # spread fermi: niente grafico
        self.assertNotIn("<blockquote", h)
        self.assertIn("Dal 21 al 27 dicembre 2026", h)

    def test_cifre_non_ritrovate_avviso_in_cima(self):
        with tempfile.TemporaryDirectory() as tmp:
            h = wr.rendi(self.cartella(tmp, "Il gas ha perso il 77,3%.")).read_text()
        self.assertIn("77,3", h.split("<h2>")[0])

    def test_senza_testo_il_report_non_esce(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.cartella(tmp)
            (d / "testo.md").unlink()
            with self.assertRaises(SystemExit):
                wr.rendi(d)
            self.assertFalse((d / "report.html").exists())

    def test_html_nel_testo_non_diventa_codice(self):
        with tempfile.TemporaryDirectory() as tmp:
            h = wr.rendi(self.cartella(tmp, "Ciao <script>alert()</script>")).read_text()
        self.assertNotIn("<script>", h)


class Fonti(unittest.TestCase):
    def test_otto_briefing_dal_lunedi_al_lunedi_e_giorni_mancanti_dichiarati(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(wr, "testo_briefing", side_effect=lambda g: None if g == date(2026, 12, 25) else f"brief {g}"):
            mancano = wr.scrivi_fonti(LUN, Path(tmp), Path(tmp) / "schede")
            nomi = sorted(p.name for p in Path(tmp).glob("briefing-*.md"))
        self.assertEqual(mancano, ["2026-12-25"])
        self.assertEqual((len(nomi), nomi[0], nomi[-1]), (7, "briefing-2026-12-21.md", "briefing-2026-12-28.md"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
