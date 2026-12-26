"""Confronto degli analoghi con date pescate a caso (Monte Carlo): la riga nelle schede
(event_study.py --reaction) e la revisione nello scorecard (revisione_caso.py)."""
import sqlite3
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import event_study as es
import forecast_tracking as ft
import revisione_caso as rc
from test_event_study_reazione import W, con_mosse, db_con, giorno, series

FORTI = {300: 5.0, 320: -6.0, 340: 5.5, 360: -5.0, 380: 6.0}


class ZDiOgniSeduta(unittest.TestCase):
    def test_coincide_con_la_reazione_seduta_per_seduta(self):
        s = series(200)
        z = es.z_valide(s)
        p = s.to_numpy()
        self.assertTrue(np.isnan(z[:61]).all())
        for a in (61, 100, 199):
            self.assertAlmostEqual(z[a], es.reaction(p, a, 60)[1], places=8)

    def test_la_seduta_dopo_un_buco_non_e_una_reazione(self):
        s = series(200)
        buco = giorno(s, 149)
        z = es.z_valide(s.drop(s.index[149]), {buco})
        self.assertTrue(np.isnan(z[149]))
        self.assertTrue(np.isfinite(z[148]) and np.isfinite(z[150]))


class PoolACaso(unittest.TestCase):
    def test_pesca_solo_vicino_all_ancora_e_mai_le_sedute_escluse(self):
        z = np.arange(1000, dtype=float)      # il valore dice da quale seduta viene
        z[410] = np.nan
        m = es.pool_a_caso(z, [400, 900], 5000, escluse={905})
        self.assertEqual(m.shape, (5000, 2))
        self.assertTrue(np.isfinite(m).all())
        self.assertEqual((m[:, 0].min(), m[:, 0].max()), (275, 525))
        self.assertEqual((m[:, 1].min(), m[:, 1].max()), (775, 999))
        self.assertNotIn(905.0, m[:, 1])


class QuanteVolteIlCaso(unittest.TestCase):
    def test_episodi_forti_sono_insoliti(self):
        s = con_mosse(FORTI)
        b = es.reaction_blocks(s, [giorno(s, i) for i in FORTI], W)
        self.assertLess(b["p_caso"], 0.01)

    def test_giorni_qualsiasi_non_lo_sono(self):
        s = series()
        z = np.abs(es.z_valide(s))
        fiacchi = [i for i in range(200, 460) if z[i] < 0.3][:6]
        b = es.reaction_blocks(s, [giorno(s, i) for i in fiacchi], W)
        self.assertGreater(b["p_caso"], 0.5)

    def test_due_lanci_danno_lo_stesso_numero(self):
        s = series()
        ancore = [giorno(s, i) for i in (200, 230, 260, 290, 320)]
        self.assertEqual(es.reaction_blocks(s, ancore, W)["p_caso"], es.reaction_blocks(s, ancore, W)["p_caso"])

    def test_sotto_cinque_episodi_non_si_pronuncia(self):
        s = con_mosse(FORTI)
        b = es.reaction_blocks(s, [giorno(s, i) for i in (300, 320, 340, 360)], W)
        self.assertIsNone(b["p_caso"])

    def test_con_episodi_finti_i_falsi_allarmi_sono_circa_cinque_su_cento(self):
        rng = np.random.default_rng(11)
        z = rng.standard_t(4, 3000)           # code grosse, come i mercati
        p = [es.prob_caso(z, sorted(rng.choice(np.arange(200, 2800), 8, replace=False))) for _ in range(400)]
        self.assertLess(abs(np.mean(np.array(p) < 0.05) - 0.05), 0.035)
        self.assertLess(abs(np.mean(p) - 0.5), 0.06)


class RigaNellaScheda(unittest.TestCase):
    def riga(self, p, n=9):
        return es.riga_caso(p, n)

    def test_le_tre_letture(self):
        self.assertIn("meno di 1 volta su 100", self.riga(0.001))
        self.assertIn("3 volte su 100 → episodi insoliti", self.riga(0.03))
        self.assertIn("12 volte su 100 → indizio debole", self.riga(0.12))
        self.assertIn("41 volte su 100 → non distinguibile dal caso", self.riga(0.41))
        self.assertIn("troppo pochi episodi", self.riga(None, 3))

    def test_l_etichetta_non_contraddice_il_numero_arrotondato(self):
        self.assertIn("5 volte su 100 → indizio debole", self.riga(0.0496))
        self.assertIn("1 volta su 100", self.riga(0.01))

    def test_e_testo_semplice_e_i_blocchi_restano_leggibili_dallo_scorecard(self):
        s = con_mosse({**FORTI, 449: 3.0})
        with patch.object(es, "DB_PATH", db_con(s)):
            studio = es.run_event_study(["AAA"], [giorno(s, i) for i in FORTI], W, reaction=True,
                                        session=giorno(s, 449), as_of=giorno(s, 450))
        md = es.format_markdown(studio, W, detail=False)
        riga = [r for r in md.splitlines() if "date a caso" in r]
        self.assertEqual(len(riga), 1)
        self.assertNotIn("|", riga[0])
        self.assertFalse(riga[0].startswith("#"))
        self.assertLess(md.index("| R0 mediana"), md.index(riga[0]))
        self.assertLess(md.index(riga[0]), md.index("### Reazione di oggi"))
        for r in (ft._REAZIONE_RE, ft._FASCIA_RE, ft._OGGI_RE):
            self.assertEqual(len(r.findall(md)), 1)


def scheda(cartella: Path, s, eventi, seduta, as_of, nome="news_01.md", ticker="AAA", rif="AAA"):
    d = cartella / as_of.isoformat()
    d.mkdir(exist_ok=True)
    f = d / nome
    f.write_text("### Comando eseguito\n\n```bash\nvenv/bin/python event_study.py \\\n"
                 f"  --ticker '{ticker}' \\\n  --events {','.join(giorno(s, i).isoformat() for i in eventi)} \\\n"
                 f"  --windows 1,3,5,10 --as-of {as_of} \\\n  --reaction --direction pos --direction-reference {rif} \\\n"
                 f"  --reaction-session {seduta}\n```\n", encoding="utf-8")
    return f


class Revisione(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.s = con_mosse({**FORTI, 449: 5.0})
        self.args = (self.s, list(FORTI), giorno(self.s, 449), giorno(self.s, 450))
        p = patch.object(rc, "DB_PATH", db_con(self.s))
        p.start()
        self.addCleanup(p.stop)

    def test_misura_il_pool_della_scheda(self):
        r = rc.misura([scheda(self.dir, *self.args)])
        self.assertEqual((len(r["righe"]), r["senza_comando"]), (1, 0))
        riga = r["righe"][0]
        self.assertEqual((riga["asset"], riga["n"], riga["riferimento"]), ("AAA", 5, True))
        self.assertLess(riga["p"], 0.01)
        self.assertLess(riga["errore"], riga["errore_caso"])   # +5% forte: la fascia larga lo prende

    def test_lo_stesso_pool_in_due_schede_conta_una_volta(self):
        r = rc.misura([scheda(self.dir, *self.args), scheda(self.dir, *self.args, nome="news_02.md")])
        self.assertEqual(len(r["righe"]), 1)

    def test_scheda_senza_comando_dichiarata(self):
        f = self.dir / "news_03.md"
        f.write_text("# niente event study\n", encoding="utf-8")
        self.assertEqual(rc.misura([f])["senza_comando"], 1)

    def test_senza_seduta_resta_il_confronto_ma_non_l_errore(self):
        f = scheda(self.dir, *self.args)
        f.write_text(f.read_text().replace(" \\\n  --reaction-session " + str(self.args[2]), ""), encoding="utf-8")
        riga = rc.misura([f])["righe"][0]
        self.assertIsNone(riga["errore"])
        self.assertLess(riga["p"], 0.01)

    def test_vantaggio_e_verdetto_seguono_l_intervallo(self):
        def righe(e, c):
            return [{"giorno": str(i), "errore": e + (i % 3) * 0.1, "errore_caso": c} for i in range(20)]
        v, lo, hi = rc.vantaggio(righe(1.0, 4.0))
        self.assertTrue(lo <= v <= hi and lo > 0)
        self.assertIn("meglio del caso", rc.verdetto(lo, hi))
        _, lo, hi = rc.vantaggio(righe(4.0, 1.0))
        self.assertIn("peggio del caso", rc.verdetto(lo, hi))
        self.assertIn("non dimostrato", rc.verdetto(-0.1, 0.2))

    def test_la_sezione_si_scrive_anche_senza_dati(self):
        self.assertIn("Nessun", "\n".join(rc.sezione([])))
        testo = "\n".join(rc.sezione([scheda(self.dir, *self.args)]))
        self.assertIn("## Analoghi contro date a caso", testo)
        self.assertIn("| Tutti | 1 |", testo)


if __name__ == "__main__":
    unittest.main()
