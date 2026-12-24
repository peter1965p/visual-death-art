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


MANIFEST = "https://vd-downloads.paeffgen.workers.dev/versionen.json"      # Versionsliste, die jedes Release mitschreibt


def tag_per_weiterleitung(repo: str = REPO, frist: int = 15) -> str:
    """Neueste Version über github.com/<repo>/releases/latest (Weiterleitung auf …/tag/vX). Anders als die API
    (60 Anfragen pro Stunde und Netzadresse) ist das praktisch nicht begrenzt. „“ = unbekannt."""
    try:
        r = httpx.head(f"https://github.com/{repo}/releases/latest", headers=KENNUNG, timeout=frist, follow_redirects=False)
    except httpx.HTTPError:
        return ""
    ziel = r.headers.get("location", "") if r.status_code in (301, 302, 303, 307, 308) else ""
    return ziel.rsplit("/tag/", 1)[1] if "/tag/" in ziel else ""


def release_angaben(holen, tag: str = "") -> dict:
    """API-förmige Angaben (tag_name, body, assets) zum neuesten Release. Erst die Versionsliste, die API nur im Notfall."""
    try:
        r = holen(MANIFEST, headers=KENNUNG, timeout=15, follow_redirects=True)
        r.raise_for_status()
        eintrag = r.json().get(REPO)
        if isinstance(eintrag, dict) and (not tag or eintrag.get("tag_name", "").lstrip("v") == tag.lstrip("v")):
            return eintrag
    except (httpx.HTTPError, ValueError, AttributeError):
        pass
    r = holen(NEUESTES, headers=KENNUNG, timeout=15, follow_redirects=True)
    r.raise_for_status()
    return r.json()


def entwicklerstand(ort: Path = ORT) -> bool:
    return (ort / ".git").exists()


def pruefen(holen=httpx.get, tag_holen=None) -> dict | None:
    """Angaben zur neueren Version oder None. Wirft bei Netzfehlern. Normalfall ohne GitHub-API: Weiterleitung, dann Versionsliste."""
    if tag_holen is None:      # mit eigenem `holen` (Tests) gibt es keine Weiterleitungsabfrage
        tag_holen = tag_per_weiterleitung if holen is httpx.get else (lambda: "")
    tag = tag_holen()
    if tag and nummer(tag) <= nummer(__version__):
        return None            # aktuell – ohne einen Aufruf der API
    d = release_angaben(holen, tag)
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
