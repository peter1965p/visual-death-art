"""Selbst-Update über die GitHub-Releases: laden, Prüfsumme vergleichen, entpacken, Dateien ersetzen."""

import hashlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

import httpx

from . import __version__

REPO = "peter1965p/visual-death-art"
NEUESTES = f"https://api.github.com/repos/{REPO}/releases/latest"
PAKET = "VisualDeathArt-Linux.tar.gz"
ORT = Path(__file__).resolve().parent.parent
KENNUNG = {"User-Agent": "VisualDeathArt", "Accept": "application/vnd.github+json"}


def nummer(text: str) -> tuple:
    return tuple(int(t) for t in "".join(c if c.isdigit() else " " for c in text).split())


def entwicklerstand(ort: Path = ORT) -> bool:
    return (ort / ".git").exists()


def pruefen(holen=httpx.get) -> dict | None:
    """Angaben zur neueren Version oder None. Wirft bei Netzfehlern."""
    r = holen(NEUESTES, headers=KENNUNG, timeout=15, follow_redirects=True)
    r.raise_for_status()
    d = r.json()
    if nummer(d.get("tag_name", "")) <= nummer(__version__):
        return None
    dateien = {a["name"]: a["browser_download_url"] for a in d.get("assets", [])}
    if PAKET not in dateien or "SHA256SUMS.txt" not in dateien:
        return None
    return {"version": d["tag_name"], "notizen": d.get("body", ""), "paket": dateien[PAKET], "summen": dateien["SHA256SUMS.txt"]}


def einspielen(paket: bytes, summen: str, ort: Path = ORT) -> None:
    erwartet = next((z.split()[0] for z in summen.splitlines() if z.strip().endswith(PAKET)), "")
    if hashlib.sha256(paket).hexdigest() != erwartet:
        raise RuntimeError("Die Prüfsumme passt nicht – nichts verändert.")
    if entwicklerstand(ort):
        raise RuntimeError("Das ist ein Git-Arbeitsverzeichnis: bitte mit „git pull“ aktualisieren.")
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(fileobj=io.BytesIO(paket), mode="r:gz") as t:
            t.extractall(tmp, filter="data")
        neu = Path(tmp) / "VisualDeathArt"
        if not (neu / "vda" / "__main__.py").is_file():
            raise RuntimeError("Das Paket ist unvollständig – nichts verändert.")
        alt = ort / "vda.alt"
        shutil.rmtree(alt, ignore_errors=True)
        (ort / "vda").rename(alt)  # alter Stand bleibt, falls das Kopieren scheitert
        try:
            shutil.copytree(neu, ort, dirs_exist_ok=True)
        except OSError:
            shutil.rmtree(ort / "vda", ignore_errors=True)
            alt.rename(ort / "vda")
            raise
        shutil.rmtree(alt, ignore_errors=True)


def aktualisieren(angaben: dict) -> None:
    def laden(url):
        r = httpx.get(url, headers={"User-Agent": "VisualDeathArt"}, timeout=120, follow_redirects=True)
        r.raise_for_status()
        return r

    einspielen(laden(angaben["paket"]).content, laden(angaben["summen"]).text)
    r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", str(ORT / "requirements.txt")],
                       capture_output=True, text=True, timeout=600)
    if r.returncode:
        raise RuntimeError("Dateien aktualisiert, aber Python-Pakete fehlen: bitte ./install.sh ausführen.")


def neu_starten() -> None:
    os.environ["PYTHONPATH"] = str(ORT)
    os.execv(sys.executable, [sys.executable, "-m", "vda"])
