"""Run 11b — reazione degli analoghi, reazione di oggi e seguito accanto al normale in event_study.py."""
import sqlite3
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import event_study as es
import quant_reazione as q

W = [1, 3, 5, 10]


def series(n=500, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, n))),
                     index=pd.bdate_range("2020-01-01", periods=n), name="AAA")


def con_mosse(mosse: dict[int, float], n=500) -> pd.Series:
    """Serie sintetica in cui la seduta `pos` fa esattamente `pct`% sulla precedente."""
    s = series(n)
    p = s.to_numpy().copy()
    for pos, pct in sorted(mosse.items()):
        p[pos:] *= (p[pos - 1] * (1 + pct / 100)) / p[pos]
    return pd.Series(p, index=s.index, name="AAA")


def giorno(s: pd.Series, pos: int) -> date:
    return s.index[pos].date()


class Definizioni(unittest.TestCase):
    def test_una_sola_definizione_condivisa_col_replay(self):
        self.assertIs(q.sigma, es.sigma)
        self.assertIs(q.reaction, es.reaction)
        self.assertIs(q.baseline, es.baseline)


class ReazioneAnaloghi(unittest.TestCase):
    def setUp(self):
        self.s = con_mosse({300: 2.0, 350: -1.0, 400: 4.0})
        self.ancore = [giorno(self.s, i) for i in (300, 350, 400)]

    def test_r0_mediana_e_quartili_delle_sedute_ancora(self):
        b = es.reaction_blocks(self.s, self.ancore, W)
        self.assertEqual(b["n"], 3)
        self.assertAlmostEqual(b["r0_median"], 2.0)
        self.assertAlmostEqual(b["r0_p25"], 0.5)
        self.assertAlmostEqual(b["r0_p75"], 3.0)

    def test_z_mediano_usa_la_sigma_delle_60_sedute_prima_dell_ancora(self):
        b = es.reaction_blocks(self.s, self.ancore, W)
        p = self.s.to_numpy()
        attesi = [abs(es.reaction(p, a, 60)[1]) for a in (300, 350, 400)]
        self.assertAlmostEqual(b["abs_z_median"], float(np.median(attesi)))

    def test_verso_coerente_solo_se_il_verso_e_dichiarato(self):
        self.assertIsNone(es.reaction_blocks(self.s, self.ancore, W)["coherent"])
        self.assertEqual(es.reaction_blocks(self.s, self.ancore, W, direction="pos")["coherent"], (2, 3))
        self.assertEqual(es.reaction_blocks(self.s, self.ancore, W, direction="neg")["coherent"], (1, 3))

    def test_ancora_senza_60_sedute_di_storia_resta_fuori(self):
        b = es.reaction_blocks(self.s, [giorno(self.s, 30)] + self.ancore, W)
        self.assertEqual(b["n"], 3)


class ReazioneDiOggi(unittest.TestCase):
    def setUp(self):
        self.ancore_pos = (300, 350, 400)

    def blocco(self, mossa_oggi, seduta_pos=480):
        s = con_mosse({300: 2.0, 350: -1.0, 400: 4.0, 480: mossa_oggi})
        ancore = [giorno(s, i) for i in self.ancore_pos]
        return s, es.reaction_blocks(s, ancore, W, session=giorno(s, seduta_pos))

    def test_mossa_piu_grande_di_tutti_gli_analoghi(self):
        s, b = self.blocco(9.0)
        t = b["today"]
        self.assertAlmostEqual(t["r0"], 9.0)
        self.assertAlmostEqual(t["z0"], es.reaction(s.to_numpy(), 480, 60)[1])
        self.assertEqual(t["pct_abs"], 100)
        self.assertEqual(t["pct_signed"], 100)
        self.assertEqual(t["label"], "più forte degli analoghi")

    def test_mossa_piu_piccola_di_tutti_gli_analoghi(self):
        _, b = self.blocco(0.01)
        self.assertEqual(b["today"]["pct_abs"], 0)
        self.assertEqual(b["today"]["label"], "più debole degli analoghi")

    def test_mossa_in_mezzo_agli_analoghi(self):
        _, b = self.blocco(-2.0)          # |z| fra quelli di −1% e di +4%... a parità di σ: 2 su 3 sotto
        self.assertEqual(b["today"]["label"], "in linea con gli analoghi")
        self.assertEqual(b["today"]["pct_signed"], 0)   # più negativa di ogni analogo

    def test_seduta_senza_prezzo_non_inventa_una_reazione(self):
        s = con_mosse({300: 2.0})
        b = es.reaction_blocks(s, [giorno(s, 300)], W, session=date(2030, 1, 1))
        self.assertEqual(b["today"], {"session": date(2030, 1, 1), "missing": True})

    def test_senza_seduta_il_blocco_non_c_e(self):
        s = con_mosse({300: 2.0})
        self.assertIsNone(es.reaction_blocks(s, [giorno(s, 300)], W)["today"])


class SedutaMancante(unittest.TestCase):
    """La seduta prima non c'e' nella fonte: la variazione ne copre due e non e' una reazione.
    Il caso vero: IEAG.AS senza il 18/12/2026, reazione del 21 calcolata sul 17."""

    def setUp(self):
        self.s = con_mosse({300: 2.0, 350: -1.0, 400: 4.0, 480: 3.0})
        self.ancore = [giorno(self.s, i) for i in (300, 350, 400)]

    def senza(self, pos):
        return self.s.drop(self.s.index[pos]), {giorno(self.s, pos)}

    def test_la_reazione_di_oggi_non_si_calcola(self):
        s, buco = self.senza(479)
        b = es.reaction_blocks(s, self.ancore, W, session=giorno(self.s, 480), mancanti=buco)
        self.assertEqual(b["today"], {"session": giorno(self.s, 480), "gap": [giorno(self.s, 479)]})

    def test_un_buco_altrove_non_la_tocca(self):
        s, buco = self.senza(470)
        b = es.reaction_blocks(s, self.ancore, W, session=giorno(self.s, 480), mancanti=buco)
        self.assertAlmostEqual(b["today"]["r0"], 3.0)

    def test_un_analogo_dopo_un_buco_resta_fuori_dal_campione(self):
        s, buco = self.senza(399)
        b = es.reaction_blocks(s, self.ancore, W, mancanti=buco)
        self.assertEqual(b["n"], 2)
        self.assertAlmostEqual(b["r0_median"], 0.5)     # +2% e -1%, senza il +4%


class SeguitoControIlNormale(unittest.TestCase):
    def test_mediana_normale_sulle_250_finestre_che_finiscono_all_ultima_seduta(self):
        s = series()
        b = es.reaction_blocks(s, [giorno(s, 300)], W)
        p = s.to_numpy()
        for h in W:
            self.assertAlmostEqual(b["normal_median"][h], float(np.median(es.baseline(p, len(p), h, 250))))

    def test_storia_troppo_corta_niente_mediana_normale(self):
        s = series(200)
        b = es.reaction_blocks(s, [giorno(s, 100)], W)
        self.assertEqual(b["normal_median"], {h: None for h in W})

    def test_n_effettivo_conta_una_volta_le_finestre_sovrapposte(self):
        s = series()
        b = es.reaction_blocks(s, [giorno(s, i) for i in (300, 302, 310)], W)
        self.assertEqual(b["n_eff"], {1: 3, 3: 2, 5: 2, 10: 1})


def db_con(s: pd.Series) -> str:
    path = tempfile.NamedTemporaryFile(suffix=".db", delete=False).name
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE prices (ticker TEXT, date TEXT, close REAL, adj_close REAL)")
    conn.executemany("INSERT INTO prices VALUES ('AAA', ?, ?, ?)",
                     [(d.date().isoformat(), float(v), float(v)) for d, v in s.items()])
    conn.commit()
    conn.close()
    return path


class DaRigaDiComando(unittest.TestCase):
    def setUp(self):
        self.s = con_mosse({300: 2.0, 350: -1.0, 400: 4.0, 449: 3.0})
        self.eventi = [giorno(self.s, i) for i in (300, 350, 400)]
        self.as_of = giorno(self.s, 450)

    def studio(self, s, **kw):
        with patch.object(es, "DB_PATH", db_con(s)):
            return es.run_event_study(["AAA"], self.eventi, W, as_of=self.as_of, **kw)

    def test_senza_flag_il_comportamento_non_cambia(self):
        studio = self.studio(self.s)
        self.assertNotIn("reaction", studio["AAA"])
        md = es.format_markdown(studio, W, detail=False)
        self.assertIn("### Event study — `AAA`", md)
        self.assertNotIn("Reazione", md)

    def test_i_tre_blocchi_con_le_righe_di_conclusione(self):
        studio = self.studio(self.s, reaction=True, session=giorno(self.s, 449),
                             direction="pos", direction_reference="AAA")
        md = es.format_markdown(studio, W, detail=False)
        self.assertIn("### Reazione degli analoghi — `AAA` (N=3, |z| mediano ", md)
        self.assertIn("contro 0.67 di un giorno qualsiasi)", md)
        self.assertIn("| +2.00% | +0.50% | +3.00% | 2 su 3 |", md)
        self.assertIn(f"### Reazione di oggi — `AAA`, seduta {giorno(self.s, 449)}: +3.00% (z ", md)
        self.assertIn("### Seguito — `AAA` [descrittiva] — nessuna previsione sul seguito (N=3)", md)
        self.assertIn("| mediana normale |", md)
        self.assertIn("| N eff |", md)
        self.assertNotIn("### Event study", md)

    def test_verso_coerente_solo_sull_asset_di_riferimento(self):
        studio = self.studio(self.s, reaction=True, direction="pos", direction_reference="BBB")
        self.assertIsNone(studio["AAA"]["reaction"]["coherent"])

    def test_nessun_prezzo_dalla_data_di_analisi_in_poi_entra_nei_blocchi(self):
        futuro = self.s.copy()
        futuro.iloc[450:] *= 1.5
        kw = dict(reaction=True, session=giorno(self.s, 449))
        self.assertEqual(self.studio(self.s, **kw)["AAA"]["reaction"],
                         self.studio(futuro, **kw)["AAA"]["reaction"])

    def test_buco_letto_dal_database_e_detto_nel_blocco(self):
        # la serie si chiama AAA: borsa americana, calendario di ^GSPC
        s = self.s.drop(self.s.index[448])
        db = db_con(s)
        with sqlite3.connect(db) as conn:
            conn.executemany("INSERT INTO prices VALUES ('^GSPC', ?, 1, 1)",
                             [(d.date().isoformat(),) for d in self.s.index])
        with patch.object(es, "DB_PATH", db):
            studio = es.run_event_study(["AAA"], self.eventi, W, as_of=self.as_of,
                                        reaction=True, session=giorno(self.s, 449))
        md = es.format_markdown(studio, W, detail=False)
        self.assertIn(f"### Reazione di oggi — `AAA`, seduta {giorno(self.s, 449)}: non calcolabile "
                      f"(manca il prezzo del {giorno(self.s, 448)}", md)
        self.assertNotIn("+3.00% (z", md)

    def test_seduta_di_reazione_non_ancora_chiusa(self):
        studio = self.studio(self.s, reaction=True, session=self.as_of)
        self.assertTrue(studio["AAA"]["reaction"]["today"]["missing"])
        self.assertIn("non ancora disponibile", es.format_markdown(studio, W, detail=False))


class PuntiBase(unittest.TestCase):
    """Sui rendimenti la variazione percentuale si gonfia quando i tassi partono bassi
    (scheda del 21/12/2026: circa +14 punti base invece di 9). Si misura la differenza."""

    def setUp(self):
        # Stessa mossa, +0,10 punti = 10 punti base, da livelli diversi: 1% e 5%.
        v = np.full(500, 1.0) + np.tile([0.0, 0.001], 250)
        v[320:] += 4.0
        for pos in (300, 350, 400):
            v[pos:] += 0.10 - (v[pos] - v[pos - 1])
        v[449:] += 0.20 - (v[449] - v[448])
        self.s = pd.Series(v, index=pd.bdate_range("2020-01-01", periods=500))
        self.eventi = [giorno(self.s, i) for i in (300, 350, 400)]

    def md(self, ticker, scala=1.0):
        path = tempfile.NamedTemporaryFile(suffix=".db", delete=False).name
        with sqlite3.connect(path) as conn:
            conn.execute("CREATE TABLE prices (ticker TEXT, date TEXT, close REAL, adj_close REAL)")
            conn.executemany("INSERT INTO prices VALUES (?, ?, ?, ?)",
                             [(ticker, d.date().isoformat(), v * scala, v * scala) for d, v in self.s.items()])
        with patch.object(es, "DB_PATH", path):
            studio = es.run_event_study([ticker], self.eventi, W, as_of=giorno(self.s, 450),
                                        reaction=True, session=giorno(self.s, 449),
                                        direction="pos", direction_reference=ticker)
        return es.format_markdown(studio, W, detail=False)

    def test_la_reazione_di_un_rendimento_e_in_punti_base(self):
        md = self.md("^TNX")
        self.assertIn("| +10.0 bp | +10.0 bp | +10.0 bp | 3 su 3 |", md)
        self.assertIn(f"### Reazione di oggi — `^TNX`, seduta {giorno(self.s, 449)}: +20.0 bp (z ", md)

    def test_uno_spread_e_gia_in_punti_base(self):
        self.assertIn("| +10.0 bp | +10.0 bp | +10.0 bp | 3 su 3 |", self.md("BTP_BUND_SPREAD", scala=100))

    def test_il_seguito_resta_in_percentuale_con_i_punti_base_sotto(self):
        # Il ledger e il test pre-registrato delle bande leggono la tabella in percentuale.
        md = self.md("^TNX")
        seguito = md.split("### Seguito")[1]
        self.assertRegex(seguito, r"\| mediana \| [+-][\d.]+% \|")
        self.assertRegex(seguito, r"Mediana in punti base \(bp\): T\+1 [+-][\d.]+ · T\+3 ")

    def test_gli_altri_asset_non_cambiano(self):
        md = self.md("AAA")
        self.assertNotIn(" bp", md)
        self.assertNotIn("punti base", md)


if __name__ == "__main__":
    unittest.main()
