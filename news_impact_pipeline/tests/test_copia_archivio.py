#!/usr/bin/env python3
"""copia_archivio.py: cosa entra nello zip settimanale, cosa resta fuori, quando si ferma."""
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import copia_archivio as c


class Copia(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.radice = self.base / "mercati_finanza"
        self.zip = self.radice / "news_impact_pipeline" / "logs" / "copia" / c.NOME
        self.env = self.base / ".env"
        self.env.write_text("FRED_API_KEY=chiavesegreta123\nCLAUDE_CODE_OAUTH_TOKEN=sk-finta-456\n")
        for f in ("daily_analysis/2026-12-22/news_01.md", "daily_analysis/2026-12-22/report.html",
                  "morning brief/2026-12-22-morning-briefing.html", "knowledge_base/_prompts/x.md",
                  "news_impact_pipeline/event_study.py",
                  # fuori: si rifanno da soli o stanno gia' su GitHub
                  "news_impact_pipeline/venv/lib/x.py", "market_data/exports/a.xlsx", "news_impact_pipeline/logs/a.log",
                  "news_impact_pipeline/__pycache__/a.pyc", ".git/config", "daily_analysis/.DS_Store"):
            self.scrivi(f)
        for db in ("market_data/market_data.db", "market_data/_mattino/2026-12-22.db",
                   "market_data/market_data.pre-audit-20261220.db"):
            (self.radice / db).parent.mkdir(parents=True, exist_ok=True)
            with sqlite3.connect(self.radice / db) as k:
                k.execute("CREATE TABLE prices (x)")
                k.execute("INSERT INTO prices VALUES (7318.07)")

    def scrivi(self, f, testo="ciao"):
        p = self.radice / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(testo)

    def prepara(self):
        return c.prepara(self.radice, self.zip, self.env)

    def test_dentro_l_archivio_fuori_cio_che_si_rifa(self):
        n = self.prepara()
        with zipfile.ZipFile(self.zip) as z:
            nomi = set(z.namelist())
        self.assertEqual(nomi, {f"mercati_finanza/{x}" for x in (
            "daily_analysis/2026-12-22/news_01.md", "daily_analysis/2026-12-22/report.html",
            "morning brief/2026-12-22-morning-briefing.html", "knowledge_base/_prompts/x.md",
            "news_impact_pipeline/event_study.py", "market_data/market_data.db")})
        self.assertEqual(n, len(nomi))

    def test_il_database_si_riapre_dopo_il_ripristino(self):
        self.prepara()
        with zipfile.ZipFile(self.zip) as z:
            z.extractall(self.base / "ripristino")
        with sqlite3.connect(self.base / "ripristino/mercati_finanza/market_data/market_data.db") as k:
            self.assertEqual(k.execute("SELECT x FROM prices").fetchone(), (7318.07,))

    def test_una_chiave_in_un_file_ferma_tutto_e_lascia_la_copia_di_prima(self):
        self.prepara()
        prima = self.zip.read_bytes()
        self.scrivi("daily_analysis/2026-12-22/news_02.md", "ops chiavesegreta123")
        with self.assertRaisesRegex(ValueError, "news_02.md"):
            self.prepara()
        self.assertEqual(self.zip.read_bytes(), prima)

    def test_database_rovinato_ferma_la_copia(self):
        (self.radice / "market_data/market_data.db").write_bytes(b"non sono un database" * 500)
        with self.assertRaises((ValueError, sqlite3.DatabaseError)):
            self.prepara()
        self.assertFalse(self.zip.exists())

    def test_i_pezzi_stanno_sotto_il_limite_e_riuniti_ridanno_lo_zip(self):
        self.prepara()
        intero = self.zip.read_bytes()
        pezzi = c.dividi(self.zip, massimo=500, oggi="2026-12-27")
        self.assertEqual(pezzi[0].name, "Copia mercati finanza 2026-12-27.zip.01")
        self.assertGreater(len(pezzi), 2)
        self.assertTrue(all(p.stat().st_size <= 500 for p in pezzi))
        self.assertEqual(b"".join(p.read_bytes() for p in sorted(pezzi)), intero)
        # al giro dopo i pezzi vecchi non restano in mezzo
        nuovi = c.dividi(self.zip, massimo=10_000_000, oggi="2027-01-03")
        self.assertEqual(sorted(self.zip.parent.glob("*.zip.*")), nuovi)

    def test_segnata_solo_se_tutti_i_pezzi_pesano_uguale(self):
        self.prepara()
        giusti = [str(p.stat().st_size) for p in c.dividi(self.zip, massimo=500)]
        for sbagliati in (giusti[:-1], giusti[:-1] + ["1"], [], ["x"]):
            self.assertFalse(c.fatta(sbagliati, self.zip))
        self.assertIn("mai", c.avviso(self.zip))
        self.assertTrue(c.fatta(giusti, self.zip))
        self.assertEqual(c.avviso(self.zip), "")

    def test_avviso_dopo_dieci_giorni(self):
        self.prepara()
        c.fatta([str(p.stat().st_size) for p in c.dividi(self.zip)], self.zip)
        self.assertEqual(c.avviso(self.zip, datetime.now() + timedelta(days=9)), "")
        self.assertIn("ferma", c.avviso(self.zip, datetime.now() + timedelta(days=11)))


if __name__ == "__main__":
    unittest.main()
