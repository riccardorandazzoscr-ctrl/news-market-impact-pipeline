"""Finestra sovrapposta, stato della barra e diagnosi delle serie prezzi.

Tutto su un database temporaneo e con DataFrame finti: nessun download, il DB
vero non viene toccato.

    venv/bin/python tests/test_price_updates.py
"""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import sys
import unittest
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bootstrap_market_data as bmd
from bootstrap_market_data import create_database, store_prices
import diagnosi_serie as ds
import update_market_data as umd

OGGI = date(2026, 9, 15)


def barre(righe):
    """righe = [(data, close, adj_close)] -> DataFrame come quello di yfinance."""
    return pd.DataFrame(
        [{"Open": c, "High": c, "Low": c, "Close": c, "Adj Close": a, "Volume": 1}
         for _, c, a in righe],
        index=pd.to_datetime([d for d, _, _ in righe]),
    )


class BarraProvvisoria(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        create_database(self.conn)

    def stato(self, ticker="X"):
        return dict(self.conn.execute(
            "SELECT date, status FROM prices WHERE ticker = ?", (ticker,)))

    def test_la_barra_di_oggi_nasce_provvisoria_quella_di_ieri_e_definitiva(self):
        store_prices(self.conn, "X", barre([("2026-09-14", 10.0, 10.0),
                                            ("2026-09-15", 11.0, 11.0)]),
                     oggi=OGGI.isoformat())
        self.assertEqual(self.stato(),
                         {"2026-09-14": "final", "2026-09-15": "provisional"})

    def test_il_giorno_dopo_la_stessa_barra_diventa_definitiva_col_prezzo_di_chiusura(self):
        store_prices(self.conn, "X", barre([("2026-09-15", 11.0, 11.0)]),
                     oggi=OGGI.isoformat())
        # domani la finestra sovrapposta ripassa sulla stessa data
        store_prices(self.conn, "X", barre([("2026-09-15", 12.5, 12.5)]),
                     oggi=(OGGI + timedelta(days=1)).isoformat())
        riga = self.conn.execute(
            "SELECT close, status, source FROM prices WHERE date = '2026-09-15'"
        ).fetchone()
        self.assertEqual(riga, (12.5, "final", "yfinance"))

    def test_una_barra_senza_prezzo_non_cancella_quella_buona(self):
        store_prices(self.conn, "X", barre([("2026-09-14", 10.0, 10.0)]),
                     oggi=OGGI.isoformat())
        scritte = store_prices(self.conn, "X",
                               barre([("2026-09-14", None, None)]),
                               oggi=OGGI.isoformat())
        self.assertEqual(scritte, 0)
        self.assertEqual(self.conn.execute(
            "SELECT close FROM prices WHERE date = '2026-09-14'").fetchone()[0], 10.0)


class SerieDerivata(unittest.TestCase):
    def test_il_margine_di_oggi_e_provvisorio_se_lo_e_uno_solo_degli_ingredienti(self):
        import tempfile
        import compute_crack_spread as ccs
        ieri, oggi = (OGGI - timedelta(days=1)).isoformat(), OGGI.isoformat()
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "test.db"
            conn = sqlite3.connect(db)
            create_database(conn)
            for ticker, prezzo in (("RB=F", 2.5), ("HO=F", 3.0), ("BZ=F", 90.0)):
                store_prices(conn, ticker, barre([(ieri, prezzo, prezzo), (oggi, prezzo, prezzo)]),
                             oggi=oggi)
            # oggi resta aperto solo il greggio: basta a rendere provvisorio il margine
            conn.execute("UPDATE prices SET status = 'final' WHERE ticker != 'BZ=F'")
            conn.commit()
            conn.close()
            with patch.object(ccs, "DB_PATH", db):
                ccs.refresh_crack_spread()
            conn = sqlite3.connect(db)
            stati = dict(conn.execute(
                "SELECT date, status FROM prices WHERE ticker = 'CRACK_321'"))
            conn.close()
        self.assertEqual(stati, {ieri: "final", oggi: "provisional"})


class Finestra(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        create_database(self.conn)
        self.asset = {"ticker": "X", "asset_class": "equity"}  # lookback 10g

    def test_la_finestra_torna_indietro_invece_di_ripartire_dal_giorno_dopo(self):
        # il bug di partenza: start = ultima data + 1, e la barra intraday
        # gia' salvata non veniva mai piu' interrogata.
        store_prices(self.conn, "X", barre([("2026-09-15", 11.0, 11.0)]),
                     oggi=OGGI.isoformat())
        start, _ = umd.finestra_download(self.conn, self.asset, OGGI)
        self.assertLessEqual(start, "2026-09-15")
        self.assertEqual(start, "2026-09-05")

    def test_la_finestra_si_allarga_fino_a_una_riga_senza_prezzo(self):
        store_prices(self.conn, "X", barre([("2026-08-01", 9.0, 9.0),
                                            ("2026-09-15", 11.0, 11.0)]),
                     oggi=OGGI.isoformat())
        self.conn.execute("UPDATE prices SET close = NULL, adj_close = NULL "
                          "WHERE date = '2026-08-01'")
        start, motivo = umd.finestra_download(self.conn, self.asset, OGGI)
        self.assertEqual(start, "2026-08-01")
        self.assertIn("riparazione", motivo)

    def test_una_riga_rotta_troppo_vecchia_non_fa_riscaricare_lo_storico(self):
        vecchia = (OGGI - timedelta(days=umd.RIPARAZIONE_MAX_GIORNI + 30)).isoformat()
        store_prices(self.conn, "X", barre([(vecchia, 9.0, 9.0),
                                            ("2026-09-15", 11.0, 11.0)]),
                     oggi=OGGI.isoformat())
        self.conn.execute("UPDATE prices SET close = NULL, adj_close = NULL "
                          "WHERE date = ?", (vecchia,))
        start, _ = umd.finestra_download(self.conn, self.asset, OGGI)
        self.assertEqual(start, "2026-09-05")

    def test_passata_profonda_e_ticker_nuovo_prendono_tutto_lo_storico(self):
        store_prices(self.conn, "X", barre([("2026-09-15", 11.0, 11.0)]),
                     oggi=OGGI.isoformat())
        self.assertEqual(umd.finestra_download(self.conn, self.asset, OGGI,
                                               deep=True)[0], umd.START_DATE)
        self.assertEqual(umd.finestra_download(
            self.conn, {"ticker": "MAI_VISTO", "asset_class": "equity"}, OGGI)[0],
            umd.START_DATE)


class Diagnosi(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        create_database(self.conn)

    def serie(self, ticker, giorni, salta=()):
        """Una seduta per giorno feriale, fino a OGGI meno `giorni` fa."""
        righe = []
        d = OGGI - timedelta(days=giorni)
        while d <= OGGI:
            if d.weekday() < 5 and d.isoformat() not in salta:
                righe.append((d.isoformat(), 10.0, 10.0))
            d += timedelta(days=1)
        store_prices(self.conn, ticker, barre(righe), oggi=OGGI.isoformat())

    def test_serie_sana_nessuna_segnalazione(self):
        self.serie("SANO", 1100)
        self.assertEqual(umd.diagnostica(self.conn, OGGI), [])

    def test_trova_serie_ferma_buco_interno_e_riga_senza_prezzo(self):
        self.serie("FERMO", 1100)
        self.conn.execute("DELETE FROM prices WHERE ticker='FERMO' AND date > ?",
                          ((OGGI - timedelta(days=20)).isoformat(),))
        buco = [(OGGI - timedelta(days=g)).isoformat() for g in range(30, 20, -1)]
        self.serie("BUCO", 1100, salta=set(buco))
        self.serie("ROTTO", 1100)
        self.conn.execute("UPDATE prices SET close=NULL, adj_close=NULL "
                          "WHERE ticker='ROTTO' AND date=?",
                          ((OGGI - timedelta(days=50)).isoformat(),))
        testo = "\n".join(pr.testo for pr in umd.diagnostica(self.conn, OGGI))
        self.assertIn("[freschezza] FERMO", testo)
        self.assertIn("[copertura]  BUCO", testo)
        self.assertIn("[no prezzo]  ROTTO", testo)

    def test_ticker_del_registro_senza_nessuna_seduta(self):
        self.serie("SANO", 1100)
        self.conn.execute("INSERT INTO assets VALUES ('VUOTO','x','equity','US','USD','yfinance','x')")
        testo = "\n".join(pr.testo for pr in umd.diagnostica(self.conn, OGGI))
        self.assertIn("[copertura]  VUOTO", testo)
        self.assertNotIn("SANO", testo)

    def test_strumento_giovane_soglia_fissa_invece_che_dedotta(self):
        # meno di 250 sedute prima della finestra: la soglia non puo' venire
        # dalla finestra stessa, o il buco alzerebbe la propria soglia.
        corto = [(OGGI - timedelta(days=g)).isoformat() for g in range(60, 45, -1)]
        self.serie("GIOVANE", 200, salta=set(corto))
        self.assertIn("[copertura]  GIOVANE",
                      "\n".join(pr.testo for pr in umd.diagnostica(self.conn, OGGI)))

    def test_trova_la_barra_provvisoria_mai_promossa(self):
        self.serie("APPESO", 1100)
        self.conn.execute("UPDATE prices SET status='provisional' WHERE date=?",
                          ((OGGI - timedelta(days=60)).isoformat(),))
        self.assertIn("[provvisoria] APPESO",
                      "\n".join(pr.testo for pr in umd.diagnostica(self.conn, OGGI)))


class BarreDelWeekend(unittest.TestCase):
    """Yahoo da' una barra "di oggi" anche a cambi chiusi: nel weekend non si scrive."""

    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        create_database(self.conn)

    def date(self, ticker):
        return [r[0] for r in self.conn.execute(
            "SELECT date FROM prices WHERE ticker = ? ORDER BY date", (ticker,))]

    def test_sabato_e_domenica_saltati_se_richiesto(self):
        df = barre([("2026-11-27", 1.42, 1.42), ("2026-11-28", 1.43, 1.43),
                    ("2026-11-29", 1.43, 1.43), ("2026-11-30", 1.44, 1.44)])
        scritte = store_prices(self.conn, "CAD=X", df, oggi="2026-12-01",
                               salta_weekend=True)
        self.assertEqual(scritte, 2)
        self.assertEqual(self.date("CAD=X"), ["2026-11-27", "2026-11-30"])

    def test_cripto_tiene_il_weekend(self):
        df = barre([("2026-11-28", 90.0, 90.0), ("2026-11-29", 91.0, 91.0)])
        store_prices(self.conn, "BTC-USD", df, oggi="2026-12-01")
        self.assertEqual(self.date("BTC-USD"), ["2026-11-28", "2026-11-29"])


class GuardiaSpread(unittest.TestCase):
    """Una sostituzione completa non cancella lo storico piu' vecchio di Stooq."""

    def test_storico_stooq_piu_corto_non_sovrascrive(self):
        import tempfile
        from unittest.mock import patch
        import fetch_daily_spread as fds
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "test.db"
            conn = sqlite3.connect(db)
            create_database(conn)
            conn.execute("INSERT INTO prices(ticker, date, close, adj_close) "
                         "VALUES('BTP_BUND_SPREAD', '1991-11-01', 300, 300)")
            conn.commit()
            conn.close()
            idx = pd.bdate_range("2015-01-01", periods=300)
            df = pd.DataFrame({"it": 2.0, "de": 1.0, "spread": 100.0}, index=idx)
            with patch.object(fds, "DB_PATH", db), \
                 patch.object(fds, "load_api_key", return_value="x"), \
                 patch.object(fds, "build_spread", return_value=df):
                with self.assertRaises(SystemExit):
                    fds.refresh_daily_spread()
                conta = lambda: sqlite3.connect(db).execute(
                    "SELECT COUNT(*) FROM prices").fetchone()[0]
                self.assertEqual(conta(), 1)
                fds.refresh_daily_spread(keep_monthly_before="2015-01-01")
                self.assertEqual(conta(), 301)


class ChiusuraDallaQuotazione(unittest.TestCase):
    """Yahoo a volte pubblica la seduta di ieri senza prezzo (23/09, 16/12, 23/12/2026):
    la chiusura e' pero' gia' nella sua quotazione."""

    # martedi' 15/09/2026, le 16:00 di New York; la mattina dopo gira l'aggiornamento
    CHIUSURA = {"regularMarketPrice": 140.61, "exchangeTimezoneName": "America/New_York",
                "regularMarketTime": int(datetime(2026, 9, 15, 20, 0, tzinfo=timezone.utc).timestamp())}

    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        create_database(self.conn)
        store_prices(self.conn, "SOXX", barre([("2026-09-14", 147.5, 147.5)]), oggi="2026-09-15")
        self.richieste = 0

    def prova(self, oggi, meta):
        def quotazione(ticker):
            self.richieste += 1
            return meta
        with patch.object(umd, "quotazione", quotazione):
            return umd.chiusura_da_quotazione(self.conn, "SOXX", date.fromisoformat(oggi))

    def righe(self):
        return self.conn.execute("SELECT date, close, adj_close, status, source FROM prices "
                                 "WHERE ticker='SOXX' ORDER BY date").fetchall()

    def test_riempie_la_seduta_di_ieri(self):
        self.assertEqual(self.prova("2026-09-16", self.CHIUSURA), "2026-09-15")
        self.assertEqual(self.righe()[-1],
                         ("2026-09-15", 140.61, 140.61, "final", "yfinance-quote"))

    def test_la_barra_ufficiale_la_sostituisce_appena_arriva(self):
        self.prova("2026-09-16", self.CHIUSURA)
        store_prices(self.conn, "SOXX", barre([("2026-09-15", 140.60, 140.60)]), oggi="2026-09-17")
        self.assertEqual(self.righe()[-1], ("2026-09-15", 140.60, 140.60, "final", "yfinance"))

    def test_mercato_gia_riaperto_la_quotazione_e_di_oggi_e_non_si_usa(self):
        aperto = dict(self.CHIUSURA, regularMarketTime=self.CHIUSURA["regularMarketTime"] + 86400)
        self.assertIsNone(self.prova("2026-09-16", aperto))
        self.assertEqual(len(self.righe()), 1)

    def test_festivo_la_quotazione_e_di_una_seduta_gia_in_archivio(self):
        vecchia = dict(self.CHIUSURA, regularMarketTime=self.CHIUSURA["regularMarketTime"] - 86400)
        self.assertIsNone(self.prova("2026-09-16", vecchia))
        self.assertEqual(self.righe()[-1][:2], ("2026-09-14", 147.5))

    def test_quotazione_incompleta_non_scrive_niente(self):
        for meta in ({}, dict(self.CHIUSURA, regularMarketPrice=None)):
            self.assertIsNone(self.prova("2026-09-16", meta))
        self.assertEqual(len(self.righe()), 1)

    def test_serie_gia_a_ieri_non_interroga_la_fonte(self):
        self.assertIsNone(self.prova("2026-09-15", self.CHIUSURA))   # ieri = lunedi' 14, c'e'
        self.assertEqual(self.richieste, 0)

    def test_manca_ieri_anche_se_c_e_gia_la_barra_di_oggi(self):
        # gli ETF europei a mercato aperto: barra di oggi si', chiusura di ieri no
        store_prices(self.conn, "SOXX", barre([("2026-09-16", 141.0, 141.0)]), oggi="2026-09-16")
        self.assertEqual(self.prova("2026-09-16", self.CHIUSURA), "2026-09-15")

    def test_nel_weekend_la_seduta_attesa_e_venerdi_e_la_domenica_non_e_una_seduta(self):
        venerdi = dict(self.CHIUSURA, regularMarketTime=self.CHIUSURA["regularMarketTime"] + 3 * 86400)
        domenica = dict(self.CHIUSURA, regularMarketTime=self.CHIUSURA["regularMarketTime"] + 5 * 86400)
        self.assertIsNone(self.prova("2026-09-21", domenica))
        self.assertEqual(self.prova("2026-09-19", venerdi), "2026-09-18")
        self.assertIsNone(self.prova("2026-09-20", venerdi))
        self.assertEqual(self.richieste, 2)

    def test_di_lunedi_la_seduta_attesa_e_venerdi(self):
        store_prices(self.conn, "SOXX", barre([("2026-09-18", 150.0, 150.0)]), oggi="2026-09-19")
        self.assertIsNone(self.prova("2026-09-21", self.CHIUSURA))
        self.assertEqual(self.richieste, 0)


class SeduteMancanti(unittest.TestCase):
    """Una singola seduta che manca a una serie e non alla sua borsa."""

    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        create_database(self.conn)

    def serie(self, ticker, salta=(), giorni=1100):
        righe, d = [], OGGI - timedelta(days=giorni)
        while d < OGGI:
            if d.weekday() < 5 and d.isoformat() not in salta:
                righe.append((d.isoformat(), 10.0, 10.0))
            d += timedelta(days=1)
        store_prices(self.conn, ticker, barre(righe), oggi=OGGI.isoformat())

    def testo(self):
        return "\n".join(p.testo for p in umd.diagnostica(self.conn, OGGI))

    def test_etf_tedesco_senza_una_seduta_che_il_dax_ha(self):
        self.serie("^GDAXI"); self.serie("EXX6.DE", salta={"2026-09-10"})
        self.assertIn("[seduta]     EXX6.DE        manca 2026-09-10", self.testo())

    def test_anche_l_indice_americano_si_confronta_coi_tassi(self):
        # il 23/12/2026 mancavano insieme ^GSPC e tutti gli ETF: a tradirli era ^TNX
        for t in ("^GSPC", "SOXX"):
            self.serie(t, salta={"2026-09-14"})
        self.serie("^TNX")
        self.assertIn("[seduta]     ^GSPC", self.testo())
        self.assertIn("[seduta]     SOXX", self.testo())

    def test_festivo_della_borsa_non_e_un_buco(self):
        for t in ("^GSPC", "^TNX", "SOXX"):
            self.serie(t, salta={"2026-09-07"})     # Labor Day
        self.serie("^GDAXI")
        self.assertEqual(self.testo(), "")

    def test_borse_senza_riferimento_non_si_giudicano(self):
        self.serie("^GSPC"); self.serie("^TNX")
        for t in ("BZ=F", "EURUSD=X", "BTC-USD", "SHLD.L", "^MOVE", "BTP_BUND_SPREAD", "^N225"):
            self.serie(t, salta={"2026-09-10"})
        self.assertEqual(self.testo(), "")

    def test_un_buco_vecchio_non_suona_ogni_giorno(self):
        self.serie("^GDAXI"); self.serie("EXX6.DE", salta={"2026-08-03"})
        self.assertEqual(self.testo(), "")

    def test_date_mancanti_in_un_intervallo(self):
        self.serie("^GDAXI"); self.serie("EXX6.DE", salta={"2026-08-03", "2026-09-10"})
        self.assertEqual(ds.sedute_mancanti(self.conn, "EXX6.DE", "2026-01-01", "2026-09-10"),
                         ["2026-08-03"])            # estremo destro escluso
        self.assertEqual(ds.sedute_mancanti(self.conn, "^GDAXI", "2026-01-01", "2026-09-15"), [])

    def test_prima_della_nascita_della_serie_non_manca_niente(self):
        self.serie("^GDAXI"); self.serie("EXX6.DE", giorni=60)
        self.assertEqual(ds.sedute_mancanti(self.conn, "EXX6.DE", "2025-01-01", "2026-09-15"), [])


class ChiusureDeiCambi(unittest.TestCase):
    """Yahoo ripete come chiusura dei cambi il prezzo di INIZIO giornata (audit 2026-12-27):
    la reazione finiva nella seduta dopo. Prezzi inventati, forma vera della fonte."""

    def yahoo(self, *righe):
        """righe = (data, open, high, low, close)"""
        return pd.DataFrame([{"Open": o, "High": h, "Low": l, "Close": c, "Adj Close": c, "Volume": 0}
                             for _, o, h, l, c in righe], index=pd.to_datetime([r[0] for r in righe]))

    def chiusure(self, df, orari=None, ticker="EURUSD=X", oggi=date(2026, 12, 15)):
        out = bmd.chiusure_fx(ticker, df, orari or {}, oggi)
        self.assertTrue((out["Close"].fillna(-1) == out["Adj Close"].fillna(-1)).all())
        return [None if pd.isna(c) else round(c, 4) for c in out["Close"]]

    # giovedi' 10, venerdi' 11, lunedi' 14, martedi' 15 dicembre 2026
    SETTIMANA = (("2026-12-10", 1.10, 1.11, 1.04, 1.10), ("2026-12-11", 1.05, 1.07, 1.03, 1.05),
                 ("2026-12-14", 1.20, 1.21, 1.18, 1.20), ("2026-12-15", 1.19, 1.20, 1.18, 1.195))

    def test_la_chiusura_e_l_apertura_del_giorno_dopo(self):
        c = self.chiusure(self.yahoo(*self.SETTIMANA))
        self.assertEqual((c[0], c[2]), (1.05, 1.19))

    def test_la_barra_di_oggi_resta_il_prezzo_corrente(self):
        self.assertEqual(self.chiusure(self.yahoo(*self.SETTIMANA))[3], 1.195)

    def test_il_venerdi_non_contiene_le_notizie_del_fine_settimana(self):
        # il lunedi' apre a 1.20 per una notizia di domenica: venerdi' non c'era
        self.assertEqual(self.chiusure(self.yahoo(*self.SETTIMANA), {date(2026, 12, 11): 1.06})[1], 1.06)

    def test_venerdi_senza_prezzo_orario_resta_dentro_l_escursione_del_giorno(self):
        self.assertEqual(self.chiusure(self.yahoo(*self.SETTIMANA))[1], 1.07)

    def test_prezzo_orario_fuori_dall_escursione_viene_riportato_dentro(self):
        self.assertEqual(self.chiusure(self.yahoo(*self.SETTIMANA), {date(2026, 12, 11): 9.0})[1], 1.07)

    def test_ultimo_giorno_chiuso_senza_barra_successiva(self):
        # sabato: il venerdi' si prende dai prezzi orari; se mancano, meglio niente che sbagliato
        df = self.yahoo(*self.SETTIMANA[:2]); sabato = date(2026, 12, 12)
        self.assertEqual(self.chiusure(df, {date(2026, 12, 11): 1.06}, oggi=sabato), [1.05, 1.06])
        self.assertEqual(self.chiusure(df, oggi=sabato), [1.05, None])

    def test_chiusura_vuota_della_fonte_viene_riempita(self):
        df = self.yahoo(("2026-12-10", 1.10, 1.11, 1.04, None), *self.SETTIMANA[1:])
        self.assertEqual(self.chiusure(df)[0], 1.05)

    def test_il_peso_messicano_era_giusto_fino_a_marzo_2018(self):
        df = self.yahoo(("2018-03-27", 18.3, 18.5, 18.2, 18.4), ("2018-03-28", 18.6, 18.7, 18.5, 18.65),
                        ("2018-04-10", 18.2, 18.4, 18.1, 18.2), ("2018-04-11", 18.3, 18.4, 18.1, 18.3))
        self.assertEqual(self.chiusure(df, ticker="MXN=X")[::2], [18.4, 18.3])
        for altro in ("EURUSD=X", "MYR=X"):
            self.assertEqual(self.chiusure(df, ticker=altro)[0], 18.6)

    # mercoledi' 13, giovedi' 14, venerdi' 15 novembre 2024: apertura di giovedi' a -18%
    def test_un_apertura_sballata_che_rientra_subito_non_diventa_una_chiusura(self):
        df = self.yahoo(("2024-11-13", 18.2, 18.4, 18.1, 18.2), ("2024-11-14", 14.8, 18.3, 14.8, 14.8),
                        ("2024-11-15", 18.2, 18.3, 18.0, 18.2))
        self.assertEqual(self.chiusure(df, ticker="ZAR=X")[0], 18.1)
        self.assertEqual(self.chiusure(df, {date(2024, 11, 13): 18.25}, ticker="ZAR=X")[0], 18.25)

    def test_un_crollo_vero_che_resta_non_viene_tagliato(self):
        # lira turca, 20 dicembre 2021: la mossa e' fuori dall'escursione ma il giorno dopo resta
        df = self.yahoo(("2021-12-20", 16.4, 18.3, 16.3, 16.4), ("2021-12-21", 13.3, 14.0, 12.0, 13.3),
                        ("2021-12-22", 12.2, 12.9, 11.9, 12.2))
        self.assertEqual(self.chiusure(df, ticker="TRY=X")[0], 13.3)

    def test_apertura_sballata_vista_la_mattina_dopo(self):
        # alle 08:00 c'e' solo l'apertura di oggi: decide il prezzo orario di ieri sera
        zar = self.yahoo(("2024-11-13", 18.2, 18.4, 18.1, 18.2), ("2024-11-14", 14.8, 18.3, 14.8, 14.8))
        self.assertEqual(self.chiusure(zar, {date(2024, 11, 13): 18.25}, "ZAR=X", date(2024, 11, 14))[0], 18.25)
        lira = self.yahoo(("2021-12-20", 16.4, 18.3, 16.3, 16.4), ("2021-12-21", 13.3, 14.0, 12.0, 13.3))
        self.assertEqual(self.chiusure(lira, {date(2021, 12, 20): 13.4}, "TRY=X", date(2021, 12, 21))[0], 13.3)
        self.assertEqual(self.chiusure(lira, {}, "TRY=X", date(2021, 12, 21))[0], 13.3)

    def test_gli_altri_strumenti_non_si_toccano(self):
        df = self.yahoo(*self.SETTIMANA)
        for t in ("^GSPC", "DX-Y.NYB", "BZ=F", "BTC-USD"):
            self.assertIs(bmd.chiusure_fx(t, df, {}, date(2026, 12, 15)), df)

    def test_il_download_di_un_cambio_esce_gia_corretto(self):
        ore = pd.DataFrame({"Close": [1.04, 1.06]}, index=pd.to_datetime(
            ["2026-12-11 15:00", "2026-12-11 21:00"], utc=True))
        def fonte(ticker, interval="1d", **k):
            return ore if interval == "1h" else self.yahoo(*self.SETTIMANA)
        with patch.object(bmd.yf, "download", side_effect=fonte):
            df = bmd.download_one("EURUSD=X", start="2026-12-10", end="2026-12-16", oggi=date(2026, 12, 15))
        self.assertEqual(list(df["Close"]), [1.05, 1.06, 1.19, 1.195])

    def test_se_i_prezzi_orari_cadono_il_download_regge(self):
        def fonte(ticker, interval="1d", **k):
            if interval == "1h":
                raise RuntimeError("429 Too Many Requests")
            return self.yahoo(*self.SETTIMANA)
        with patch.object(bmd.yf, "download", side_effect=fonte):
            df = bmd.download_one("EURUSD=X", start="2026-12-10", end="2026-12-16", oggi=date(2026, 12, 15))
        self.assertEqual(list(df["Close"]), [1.05, 1.07, 1.19, 1.195])


class CicloCompleto(unittest.TestCase):
    """Il giro vero (finestra -> download -> scrittura), con yfinance finto."""

    # l'ultimo giorno feriale prima di oggi: una barra di sabato o domenica su
    # un'azione non viene scritta (audit 2026-12-20)
    IERI = date.today() - timedelta(days={0: 3, 6: 2}.get(date.today().weekday(), 1))
    PRIMA = IERI - timedelta(days=3 if IERI.weekday() == 0 else 1)

    def giro(self, in_archivio, dalla_fonte, quotazione):
        """Lancia main() su un DB temporaneo; restituisce {data: (close, status)}."""
        import tempfile
        import cambi_contratto, compute_crack_spread, fetch_daily_spread
        asset = [{"ticker": "FINTO", "asset_class": "equity", "download": True,
                  "name": "", "region": "US", "currency": "USD",
                  "source": "yfinance", "description": ""}]
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "test.db"
            conn = sqlite3.connect(db)
            create_database(conn)
            store_prices(conn, "FINTO", barre([in_archivio]), oggi=in_archivio[0])
            conn.close()
            # Le serie derivate in coda a main() scrivono sul DB VERO: qui si
            # neutralizzano, non sono l'oggetto del test.
            with patch.object(umd, "DB_PATH", db), \
                 patch.object(umd, "ASSETS", asset), \
                 patch.object(umd.yf, "download", return_value=barre([dalla_fonte])), \
                 patch.object(umd, "quotazione", quotazione), \
                 patch.object(compute_crack_spread, "refresh_crack_spread"), \
                    patch.object(cambi_contratto, "aggiorna", return_value=[]), \
                 patch.object(fetch_daily_spread, "refresh_daily_spread"), \
                 patch.object(sys, "argv", ["update_market_data.py"]):
                umd.main()
            conn = sqlite3.connect(db)
            righe = {d: (c, s) for d, c, s in conn.execute(
                "SELECT date, close, status FROM prices WHERE ticker='FINTO'")}
            conn.close()
        return righe

    def test_la_barra_provvisoria_di_ieri_viene_riscritta_oggi(self):
        ieri = self.IERI.isoformat()     # presa a mercato aperto, poi la fonte da' la chiusura
        righe = self.giro((ieri, 100.0, 100.0), (ieri, 123.0, 123.0), lambda t: self.fail("non serve"))
        self.assertEqual(righe[ieri], (123.0, "final"))

    def test_seduta_di_ieri_assente_nella_fonte_presa_dalla_quotazione(self):
        prima, ieri = self.PRIMA.isoformat(), self.IERI.isoformat()
        chiusura = datetime(self.IERI.year, self.IERI.month, self.IERI.day, 20, tzinfo=timezone.utc)
        righe = self.giro((prima, 100.0, 100.0), (prima, 101.0, 101.0), lambda t: {
            "regularMarketPrice": 99.5, "regularMarketTime": int(chiusura.timestamp()),
            "exchangeTimezoneName": "America/New_York"})
        self.assertEqual(righe, {prima: (101.0, "final"), ieri: (99.5, "final")})

    def test_la_quotazione_e_un_extra_se_cade_l_aggiornamento_resta_riuscito(self):
        # con un solo ticker un errore contato farebbe uscire main() con 1
        prima = self.PRIMA.isoformat()
        def cade(t):
            raise RuntimeError("429 Too Many Requests")
        for guasto in (cade, lambda t: None):
            righe = self.giro((prima, 100.0, 100.0), (prima, 101.0, 101.0), guasto)
            self.assertEqual(righe, {prima: (101.0, "final")})


if __name__ == "__main__":
    unittest.main(verbosity=2)
