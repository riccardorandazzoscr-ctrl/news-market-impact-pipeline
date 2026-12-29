"""Cambio di contratto del Brent: variazioni sullo stesso contratto, prezzi grezzi intatti.

Database temporaneo e contratti finti: nessun download.

    venv/bin/python tests/test_cambi_contratto.py
"""
from datetime import date
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cambi_contratto as cc
import weekly_report as wr
from bootstrap_market_data import create_database
from event_study import compute_returns, load_price_series

GIORNI = ["2026-11-27", "2026-11-30", "2026-12-01", "2026-12-02"]
SERIE = [95.44, 95.66, 94.79, 95.33]          # febbraio subentra il 1° dicembre
FEBBRAIO = dict(zip(GIORNI, [90.84, 90.44, 94.79, 95.33]))
MARZO = dict(zip(GIORNI, [88.0, 87.9, 92.0, 92.4]))


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "cambi.csv"
        p = patch.object(cc, "FILE", self.file)
        p.start()
        self.addCleanup(p.stop)
        self.conn = sqlite3.connect(":memory:")
        self.addCleanup(self.conn.close)
        create_database(self.conn)
        for t in ("BZ=F", "GC=F"):
            for g, v in zip(GIORNI, SERIE):
                self.barra(g, v, ticker=t)

    def barra(self, giorno, prezzo, stato="final", ticker="BZ=F"):
        self.conn.execute("INSERT OR REPLACE INTO prices (ticker, date, close, adj_close, status) "
                          "VALUES (?,?,?,?,?)", (ticker, giorno, prezzo, prezzo, stato))

    def aggiorna(self, oggi=date(2026, 12, 3)):
        return cc.aggiorna(self.conn, oggi, lambda sigle, dal: {"BZG27.NYM": FEBBRAIO, "BZH27.NYM": MARZO})


class Rilevazione(Base):
    def test_il_cambio_usa_il_contratto_entrante(self):
        self.aggiorna()
        s = load_price_series(self.conn, "BZ=F")
        self.assertAlmostEqual(s.iloc[2] / s.iloc[1], 94.79 / 90.44, places=5)   # +4,81%, non -0,91%
        self.assertAlmostEqual(s.iloc[1] / s.iloc[0], 95.66 / 95.44, places=5)   # gli altri giorni no
        self.assertEqual(s.iloc[-1], 95.33)                                      # l'ultimo livello e' quello vero

    def test_la_barra_provvisoria_non_e_un_cambio(self):
        self.barra("2026-12-02", MARZO["2026-12-02"], "provisional")
        self.aggiorna(date(2026, 12, 2))
        self.assertEqual(list(cc.cambi("BZ=F")), ["2026-12-01"])

    def test_un_cambio_smentito_dalla_fonte_sparisce(self):
        self.barra("2026-12-02", MARZO["2026-12-02"])
        self.aggiorna()
        self.assertIn("2026-12-02", cc.cambi("BZ=F"))
        self.barra("2026-12-02", 95.33)
        self.aggiorna()
        self.assertEqual(list(cc.cambi("BZ=F")), ["2026-12-01"])

    def test_contratto_non_riconosciuto_lascia_il_file_com_era(self):
        self.aggiorna()
        prima = self.file.read_text()
        cc.aggiorna(self.conn, date(2026, 12, 3), lambda sigle, dal: {})
        self.assertEqual(self.file.read_text(), prima)

    def test_rilanciare_non_duplica_e_tiene_i_cambi_vecchi(self):
        cc.salva({("BZ=F", "2026-10-01"): (0.93, "stima BNO")})
        self.aggiorna()
        self.aggiorna()
        self.assertEqual(list(cc.cambi("BZ=F")), ["2026-10-01", "2026-12-01"])

    def test_sigle_dei_contratti_a_cavallo_d_anno(self):
        self.assertEqual(cc.sigle(date(2026, 12, 29)), ["BZF27.NYM", "BZG27.NYM", "BZH27.NYM", "BZJ27.NYM"])


class Lettura(Base):
    def test_gli_altri_ticker_restano_identici(self):
        self.aggiorna()
        self.assertEqual(list(load_price_series(self.conn, "GC=F")), SERIE)

    def test_i_prezzi_in_archivio_non_cambiano(self):
        self.aggiorna()
        self.assertEqual([v for v, in self.conn.execute(
            "SELECT close FROM prices WHERE ticker='BZ=F' ORDER BY date")], SERIE)

    def test_event_study_attraversa_il_cambio(self):
        self.aggiorna()
        r = compute_returns(self.conn, "BZ=F", [date(2026, 11, 30)], [1])
        self.assertAlmostEqual(r["per_event"][0]["returns"][1], 100 * (94.79 / 90.44 - 1), places=3)

    def test_report_settimanale_a_cavallo_del_cambio(self):
        self.aggiorna()
        with patch.object(wr, "ASSET", [("BZ=F", "Brent", "energia")]):
            m = wr.mosse(self.conn, date(2026, 11, 30))[0]
        self.assertAlmostEqual(m["var"], 100 * (95.33 / (95.44 * 90.44 / 95.66) - 1), places=3)
        self.assertEqual(m["dopo"], 95.33)
        self.assertEqual(m["prima"], 95.44)      # il livello mostrato e' quello che si e' visto davvero


if __name__ == "__main__":
    unittest.main()
