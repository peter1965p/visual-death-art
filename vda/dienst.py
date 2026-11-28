"""Alles ohne Fenster: Bild erzeugen, Bildbefehl verbessern, Galerie."""

import base64
import json
import os
import random
import shutil
import subprocess
import time
from pathlib import Path

import httpx
import keyring

EINSTELLUNG = Path.home() / ".config" / "visual-death-art" / "adresse"
GALERIE = Path.home() / "Bilder" / "VisualDeathArt"

STILE = {
    "Ohne Stil": "",
    "Tux-Abenteuer": "cinematic 3D animation movie still, warm torch light, rich details, adventurous mood",
    "Neon Orange/Blau": "dark futuristic scene, neon orange and electric blue rim light, glossy, high contrast",
    "Comic": "bold comic book illustration, thick ink outlines, flat vivid colors, halftone shading",
    "Fotorealistisch": "photorealistic, 35mm photography, natural light, shallow depth of field",
    "Ölgemälde": "classical oil painting, visible brush strokes, dramatic chiaroscuro",
    "Pixel-Art": "detailed 16-bit pixel art, crisp pixels, limited palette",
}
FORMATE = {"16:9 Breitbild": (1280, 720), "1:1 Quadrat": (1024, 1024), "9:16 Handy": (720, 1280), "4:3 Klassisch": (1152, 864)}
MODELLE = {"Schnell (viele Bilder am Tag)": "schnell", "Fein (nur wenige am Tag)": "fein"}

ANWEISUNG = (
    "Du formulierst Bildbefehle für den Bildgenerator FLUX. Mache aus der Idee EINEN englischen Bildbefehl "
    "mit höchstens 90 Wörtern: Motiv, Umgebung, Bildaufbau, Licht, Stil. Keine Schrift im Bild verlangen, "
    "außer die Idee nennt ausdrücklich Text. Antworte nur mit dem Bildbefehl."
)


class Fehler(Exception):
    pass


class Gefiltert(Fehler):
    pass


def adresse() -> str:
    """Adresse des eigenen Workers: Umgebungsvariable VDA_ADRESSE, sonst die Einstellungsdatei."""
    wert = os.environ.get("VDA_ADRESSE", "")
    if not wert and EINSTELLUNG.is_file():
        wert = EINSTELLUNG.read_text(encoding="utf-8")
    wert = wert.strip()
    if not wert.startswith("https://"):
        raise Fehler(f"Es fehlt die https-Adresse deines Workers ({EINSTELLUNG}).")
    return wert


TUX_BILD = Path(__file__).parent / "vorlagen" / "tux.png"
TUX_TEXT = (
    "The main character is exactly the cartoon mascot shown in image 0: Tux, the Linux penguin. Keep its shape and face "
    "from image 0: chubby egg-shaped black body, huge white belly, two big oval white eyes close together with black "
    "pupils, wide flat rounded orange-yellow bill, big flat yellow webbed feet, smooth cartoon surfaces, "
    "no realistic feathers, no pointed beak"
)
VORLAGE_TEXT = "Keep the main character from image {} exactly as shown: same shape, face, colors and proportions"


def befehl(idee: str, stil: str, tux: bool = False, vorlage: bool = False) -> str:
    """Der Generator sieht von Vorlagen nur die Pixel – hier steht, was er damit tun soll. Tux ist immer Bild 0."""
    anweisung = []
    if tux:
        anweisung.append(TUX_TEXT)
        if vorlage:
            anweisung.append("Use image 1 as additional reference for the scene and outfit")
    elif vorlage:
        anweisung.append(VORLAGE_TEXT.format(0))
    teile = [*anweisung, idee.strip().rstrip("."), STILE.get(stil, "")]
    return ". ".join(t for t in teile if t)


def verbessern(idee: str) -> tuple[str, str]:
    """Erst Claude Code (Abo), sonst das lokale Ollama. Gibt (Befehl, Quelle) zurück."""
    if shutil.which("claude"):
        try:
            r = subprocess.run(["claude", "-p", "--model", "haiku", "--tools", "", "--system-prompt", ANWEISUNG],
                               input=idee, capture_output=True, text=True, timeout=90, cwd=Path.home())
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip().strip('"'), "Claude Code"
        except subprocess.TimeoutExpired:
            pass
    try:
        r = httpx.post("http://127.0.0.1:11434/api/generate", timeout=180,
                       json={"model": "gemma3:4b", "system": ANWEISUNG, "prompt": idee, "stream": False})
        r.raise_for_status()
        return r.json()["response"].strip().strip('"'), "Ollama"
    except (httpx.HTTPError, KeyError) as e:
        raise Fehler(f"Weder Claude Code noch Ollama haben geantwortet ({type(e).__name__}).") from e


VERSUCHE = 5


def erzeugen_hartnaeckig(prompt, breite, hoehe, modell, seed, vorlagen, neue_nummer: bool) -> tuple[bytes, int]:
    """Der Inhaltsfilter schlägt je nach Nummer auch bei harmlosen Bildern an: dann mit anderer Nummer wiederholen,
    sofern die Nummer nicht festliegt."""
    for versuch in range(VERSUCHE if neue_nummer else 1):
        try:
            return erzeugen(prompt, breite, hoehe, modell, seed, vorlagen), seed
        except Gefiltert:
            if not neue_nummer:
                raise Gefiltert("Der Inhaltsfilter hat bei dieser Nummer angeschlagen. Haken bei „Nummer behalten“ "
                                "entfernen und nochmal erzeugen.") from None
            if versuch == VERSUCHE - 1:
                raise
            seed = random.randint(1, 999999)


def vorlage_laden(pfad: Path) -> str:
    """Referenzbild auf höchstens 512 px verkleinern (Vorgabe von FLUX.2), als base64-PNG."""
    from PySide6.QtCore import QBuffer, QIODevice, Qt
    from PySide6.QtGui import QImage

    bild = QImage(str(pfad))
    if bild.isNull():
        raise Fehler(f"Vorlage lässt sich nicht lesen: {pfad.name}")
    if max(bild.width(), bild.height()) > 511:
        bild = bild.scaled(511, 511, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    puffer = QBuffer()
    puffer.open(QIODevice.WriteOnly)
    bild.save(puffer, "PNG")
    return base64.b64encode(bytes(puffer.data())).decode()


def erzeugen(prompt: str, breite: int, hoehe: int, modell: str, seed: int, vorlagen: list[str]) -> bytes:
    from . import einstellungen

    if einstellungen.laden()["modus"] == "lokal":
        return einstellungen.lokal_erzeugen(prompt, breite, hoehe, seed, vorlagen)
    token = keyring.get_password("visualdeathart", "bild-token")
    if not token:
        raise Fehler("Im Schlüsselbund fehlt das Token (visualdeathart / bild-token).")
    ziel = adresse()
    try:
        r = httpx.post(ziel, headers={"Authorization": f"Bearer {token}", "User-Agent": "VisualDeathArt"}, timeout=240,
                       json={"prompt": prompt, "breite": breite, "hoehe": hoehe, "modell": modell,
                             "seed": seed, "vorlagen": vorlagen})
        daten = r.json()
    except (httpx.HTTPError, ValueError) as e:
        raise Fehler(f"Der Bild-Dienst ist nicht erreichbar ({type(e).__name__}).") from e
    if "bild" not in daten:
        grund = str(daten.get("fehler", r.status_code))
        if "flagged" in grund:
            raise Gefiltert("Der Inhaltsfilter hat mehrfach angeschlagen. Nochmal drücken oder die Idee anders formulieren.")
        raise Fehler(f"Kein Bild erhalten: {grund}")
    return base64.b64decode(daten["bild"])


def speichern(bild: bytes, angaben: dict, ordner: Path = GALERIE) -> Path:
    ordner.mkdir(parents=True, exist_ok=True)
    stamm = time.strftime("%Y-%m-%d_%H%M%S")
    pfad, n = ordner / f"{stamm}.jpg", 1
    while pfad.exists():
        n += 1
        pfad = ordner / f"{stamm}_{n}.jpg"
    pfad.write_bytes(bild)
    angaben_schreiben(pfad, angaben)
    return pfad


def angaben_schreiben(pfad: Path, angaben: dict) -> None:
    pfad.with_suffix(".json").write_text(json.dumps(angaben, ensure_ascii=False, indent=2), encoding="utf-8")


def angaben(pfad: Path) -> dict:
    try:
        return json.loads(pfad.with_suffix(".json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def galerie(ordner: Path = GALERIE) -> list[Path]:
    return sorted(ordner.glob("*.jpg"), reverse=True) if ordner.is_dir() else []
