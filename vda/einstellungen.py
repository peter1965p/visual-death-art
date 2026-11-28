"""Einstellungen, Rechner-Prüfung, lokales Rechnen und Einrichtung des eigenen Cloudflare-Dienstes (ohne Fenster)."""

import base64
import glob
import json
import re
import secrets
import shutil
import subprocess
from pathlib import Path

import httpx
import keyring

from . import dienst

DATEI = Path.home() / ".config" / "visual-death-art" / "einstellungen.json"
WORKER = Path(__file__).resolve().parent.parent / "worker"
LOKAL_AB_GB = 8.0
WRANGLER = ["npx", "--yes", "wrangler@4"]


def laden() -> dict:
    werte = {"modus": "cloudflare", "lokal_adresse": "http://127.0.0.1:7860"}
    try:
        werte.update(json.loads(DATEI.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return werte


def speichern(**werte) -> None:
    alle = {**laden(), **werte}
    DATEI.parent.mkdir(parents=True, exist_ok=True)
    DATEI.write_text(json.dumps(alle, ensure_ascii=False, indent=2), encoding="utf-8")


def eingerichtet() -> bool:
    if laden()["modus"] == "lokal":
        return True
    try:
        dienst.adresse()
        return bool(keyring.get_password("visualdeathart", "bild-token"))
    except Exception:
        return False


# ---- Rechner prüfen
def grafikspeicher_gb() -> float:
    """Größter Grafikspeicher in GB (NVIDIA über nvidia-smi, AMD über sysfs). Onboard-Grafik zählt als 0."""
    werte = [0.0]
    if shutil.which("nvidia-smi"):
        try:
            r = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                               capture_output=True, text=True, timeout=10)
            werte += [float(z) / 1024 for z in r.stdout.split() if z.replace(".", "").isdigit()]
        except (OSError, subprocess.TimeoutExpired):
            pass
    for pfad in glob.glob("/sys/class/drm/card*/device/mem_info_vram_total"):
        try:
            werte.append(int(Path(pfad).read_text()) / 1024**3)
        except (OSError, ValueError):
            pass
    return max(werte)


def empfehlung(vram: float) -> tuple[str, str]:
    if vram >= LOKAL_AB_GB - 0.5:
        return "lokal", (f"Starke Grafikkarte erkannt ({vram:.0f} GB). Du kannst auf diesem Rechner rechnen lassen "
                         "– ohne Konto und ohne Tageskontingent. (Experimentell)")
    teil = f"nur {vram:.1f} GB Grafikspeicher" if vram >= 0.5 else "keine eigene Grafikkarte mit genügend Speicher"
    return "cloudflare", (f"Dieser Rechner hat {teil}. Empfohlen ist dein eigener Dienst bei Cloudflare "
                          "(kostenloses Tageskontingent).")


# ---- lokal rechnen (Schnittstelle von AUTOMATIC1111 / Forge)
def lokal_erzeugen(prompt: str, breite: int, hoehe: int, seed: int, vorlagen: list[str], senden=httpx.post) -> bytes:
    basis = laden()["lokal_adresse"].rstrip("/")
    daten = {"prompt": prompt, "width": breite, "height": hoehe, "seed": seed, "steps": 20}
    weg = "/sdapi/v1/txt2img"
    if vorlagen:
        daten.update(init_images=vorlagen[:1], denoising_strength=0.65)
        weg = "/sdapi/v1/img2img"
    try:
        r = senden(basis + weg, json=daten, timeout=600)
        r.raise_for_status()
        return base64.b64decode(r.json()["images"][0].split(",")[-1])
    except (httpx.HTTPError, ValueError, KeyError, IndexError) as e:
        raise dienst.Fehler(f"Der lokale Bildgenerator unter {basis} antwortet nicht richtig ({type(e).__name__}). "
                            "Läuft AUTOMATIC1111 oder Forge mit „--api“?") from e


def lokal_pruefen(adresse: str, holen=httpx.get) -> str:
    try:
        r = holen(adresse.rstrip("/") + "/sdapi/v1/sd-models", timeout=10)
        r.raise_for_status()
        return f"Verbunden. Modelle gefunden: {len(r.json())}"
    except (httpx.HTTPError, ValueError) as e:
        raise dienst.Fehler(f"Keine Verbindung zu {adresse} ({type(e).__name__}).") from e


# ---- Cloudflare einrichten
def _wrangler(args: list[str], eingabe: str | None = None, zeit: int = 240, run=subprocess.run) -> str:
    try:
        r = run([*WRANGLER, *args], cwd=WORKER, input=eingabe, capture_output=True, text=True, timeout=zeit)
    except FileNotFoundError as e:
        raise dienst.Fehler("Node.js fehlt (npx). Installieren: sudo pacman -S nodejs npm") from e
    except subprocess.TimeoutExpired as e:
        raise dienst.Fehler("Cloudflare hat nicht rechtzeitig geantwortet.") from e
    ausgabe = (r.stdout or "") + (r.stderr or "")
    if eingabe:
        ausgabe = ausgabe.replace(eingabe, "…")
    if r.returncode != 0:
        letzte = " ".join(z.strip() for z in ausgabe.strip().splitlines()[-6:])
        raise dienst.Fehler(f"Wrangler meldet: {letzte[:400]}")
    return ausgabe


def anmelden(run=subprocess.run) -> str:
    _wrangler(["login"], zeit=300, run=run)
    return "Bei Cloudflare angemeldet."


def dienst_einrichten(run=subprocess.run) -> str:
    """Lädt den Worker ins eigene Konto, erzeugt das Token und legt es in beide Tresore."""
    ausgabe = _wrangler(["deploy"], run=run)
    treffer = re.search(r"https://[A-Za-z0-9.-]+\.workers\.dev", ausgabe)
    if not treffer:
        raise dienst.Fehler("Hochgeladen, aber keine workers.dev-Adresse erhalten. Lege im Cloudflare-Dashboard einmal "
                            "eine workers.dev-Subdomain an und versuche es erneut.")
    token = secrets.token_urlsafe(32)
    _wrangler(["secret", "put", "BILD_TOKEN"], eingabe=token, run=run)
    zugang_speichern(treffer.group(0) + "/v1/bild", token)
    return f"Dienst eingerichtet: {treffer.group(0)}"


def zugang_speichern(adresse: str, token: str = "") -> None:
    adresse = adresse.strip()
    if adresse:
        if not adresse.startswith("https://"):
            raise dienst.Fehler("Die Adresse muss mit https:// beginnen.")
        dienst.EINSTELLUNG.parent.mkdir(parents=True, exist_ok=True)
        dienst.EINSTELLUNG.write_text(adresse + "\n", encoding="utf-8")
    if token.strip():
        keyring.set_password("visualdeathart", "bild-token", token.strip())


def verbindung_pruefen() -> str:
    """Testbild in kleiner Größe über den eingestellten Weg."""
    bild = dienst.erzeugen("a small friendly cartoon penguin, plain background", 512, 512, "schnell", 1, [])
    return f"Funktioniert: Testbild erhalten ({len(bild) // 1024} KB)."
