#!/usr/bin/env python3
"""
copia_archivio.py — copia di sicurezza settimanale su Google Drive (dal 2026-12-23).

GitHub contiene il codice e gli studi, ma non le giornate di analisi, i briefing e il
database dei prezzi: stavano solo sul Mac. Qui nasce lo zip; a caricarlo e' il compito
"Copia mercati finanza" dell'app Claude, col connettore del Drive (references/copia_drive.md).

    copia_archivio.py prepara          crea lo zip, lo divide e stampa i pezzi da caricare
    copia_archivio.py fatta BYTE ...   segna la copia riuscita, se i pezzi sul Drive pesano
                                       uguale (una dimensione per pezzo, in ordine)
    copia_archivio.py avviso           una riga se l'ultima copia ha piu' di 10 giorni

Il connettore accetta file fino a circa 7 MB: lo zip parte a pezzi, che `cat` riunisce.
"""
import hashlib
import os
import re
import sqlite3
import sys
import tempfile
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]
NOME = "Copia mercati finanza.zip"
ZIP = RADICE / "news_impact_pipeline" / "logs" / "copia" / NOME
ENV = RADICE.parent / ".env"
MAX_GIORNI = 10          # la copia e' settimanale: oltre, qualcosa si e' fermato

MAX_PEZZO = 6_500_000

# Si rifanno da soli (ambiente, copie del mattino, cache, esportazioni) o stanno gia' su GitHub (.git).
CARTELLE_FUORI = {"venv", "__pycache__", ".git", "logs", "_mattino", "exports"}


def da_copiare(radice: Path):
    for cartella, sotto, nomi in os.walk(radice):
        sotto[:] = sorted(d for d in sotto if d not in CARTELLE_FUORI)
        for n in sorted(nomi):
            p = Path(cartella) / n
            if not (p.is_symlink() or n == ".DS_Store" or n.startswith(".env") or ".pre-audit-" in n
                    or n.endswith((".tmp", ".lock", ".db-wal", ".db-shm", ".db-journal"))):
                yield p


def chiavi(env: Path) -> list[bytes]:
    """I valori segreti di .env: servono solo a controllare che non siano in altri file."""
    if not env.exists():
        return []
    coppie = re.findall(r"^\s*(\w*(?:TOKEN|KEY|SECRET|PASS)\w*)\s*=\s*(.+?)\s*$", env.read_text(), re.M)
    return [v.strip("\"'").encode() for _, v in coppie if len(v) >= 8]


def prepara(radice: Path = RADICE, zip_: Path = ZIP, env: Path = ENV) -> int:
    """Crea lo zip e dice quanti file contiene. Se qualcosa non va, resta quello di prima."""
    segreti = chiavi(env)
    zip_.parent.mkdir(parents=True, exist_ok=True)
    nuovo = zip_.with_name(NOME + ".tmp")
    try:
        with tempfile.TemporaryDirectory() as d, \
             zipfile.ZipFile(nuovo, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            os.chmod(nuovo, 0o600)
            for p in da_copiare(radice):
                vero = p
                if p.suffix == ".db":     # copia di SQLite: intera anche se un job sta scrivendo
                    vero = Path(d) / p.name
                    a, b = sqlite3.connect(f"file:{p}?mode=ro", uri=True), sqlite3.connect(vero)
                    try:
                        a.backup(b)
                        if b.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                            raise ValueError(f"{p.name} è rovinato: copia fermata")
                    finally:
                        a.close(), b.close()
                else:
                    contenuto = p.read_bytes()
                    if any(s in contenuto for s in segreti):
                        raise ValueError(f"una chiave di .env compare in {p.name}: copia fermata")
                z.write(vero, p.relative_to(radice.parent))
        with zipfile.ZipFile(nuovo) as z:
            if z.testzip():
                raise ValueError("lo zip non si rilegge: copia fermata")
            n = len(z.namelist())
        nuovo.replace(zip_)
    finally:
        nuovo.unlink(missing_ok=True)
    return n


def _pezzi(zip_: Path) -> list[Path]:
    return sorted(zip_.parent.glob("*.zip.[0-9][0-9]"))


def dividi(zip_: Path = ZIP, massimo: int = MAX_PEZZO, oggi: str | None = None) -> list[Path]:
    """Taglia lo zip in file numerati. La data nel nome tiene distinte due copie sul Drive."""
    for p in _pezzi(zip_):
        p.unlink()
    dati, nome = zip_.read_bytes(), f"{zip_.stem} {oggi or datetime.now().date()}.zip"
    fuori = []
    for i, inizio in enumerate(range(0, len(dati), massimo), 1):
        p = zip_.with_name(f"{nome}.{i:02d}")
        p.write_bytes(dati[inizio:inizio + massimo])
        os.chmod(p, 0o600)
        fuori.append(p)
    return fuori


def _ricevuta(zip_: Path) -> Path:
    return zip_.with_name("ultima_copia.txt")


def fatta(byte: list[str], zip_: Path = ZIP) -> bool:
    if not byte or byte != [str(p.stat().st_size) for p in _pezzi(zip_)]:
        return False
    _ricevuta(zip_).write_text(datetime.now().isoformat(timespec="seconds"))
    return True


def avviso(zip_: Path = ZIP, ora: datetime | None = None) -> str:
    r = _ricevuta(zip_)
    if not r.exists():
        return "copia su Google Drive mai fatta"
    quando = datetime.fromisoformat(r.read_text().strip())
    if (ora or datetime.now()) - quando <= timedelta(days=MAX_GIORNI):
        return ""
    return (f"copia su Google Drive ferma al {quando:%d/%m/%Y}: apri l'app Claude e guarda "
            "il compito «Copia mercati finanza»")


def main(argv: list[str]) -> int:
    if argv == ["prepara"]:
        n = prepara()
        pezzi = dividi()
        print(f"file dentro: {n}\ndimensione totale: {ZIP.stat().st_size}\npezzi: {len(pezzi)}")
        for p in pezzi:
            print(f"\nnome: {p.name}\nriferimento: sha256:{hashlib.sha256(p.read_bytes()).hexdigest()}:{p}")
    elif argv[:1] == ["fatta"]:
        if not fatta(argv[1:]):
            print("NON segnata: i pezzi sul Drive non pesano come quelli sul Mac")
            return 1
        print("copia segnata")
    elif argv == ["avviso"]:
        print(avviso(), end="")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
