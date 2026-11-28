import hashlib
import io
import tarfile
from types import SimpleNamespace

import pytest

from vda import dienst, einstellungen, update


@pytest.fixture
def leer(tmp_path, monkeypatch):
    """Eigene Einstellungsdateien und Schlüsselbund im Speicher – das echte System bleibt unberührt."""
    tresor = {}
    monkeypatch.setattr(einstellungen, "DATEI", tmp_path / "einstellungen.json")
    monkeypatch.setattr(dienst, "EINSTELLUNG", tmp_path / "adresse")
    monkeypatch.delenv("VDA_ADRESSE", raising=False)
    for modul in (einstellungen.keyring, dienst.keyring):
        monkeypatch.setattr(modul, "set_password", lambda s, n, w: tresor.__setitem__((s, n), w))
        monkeypatch.setattr(modul, "get_password", lambda s, n: tresor.get((s, n)))
    return tresor


def test_empfehlung():
    assert einstellungen.empfehlung(0)[0] == "cloudflare"
    assert einstellungen.empfehlung(4)[0] == "cloudflare"
    assert einstellungen.empfehlung(8)[0] == "lokal"


def test_dienst_einrichten_legt_alles_ab(leer):
    rufe = []

    def run(befehl, **mehr):
        rufe.append((befehl[3:], mehr.get("input")))
        aus = "Deployed\n  https://visualdeathart.beispiel.workers.dev\n" if befehl[3] == "deploy" else f"ok {mehr.get('input')}"
        return SimpleNamespace(returncode=0, stdout=aus, stderr="")

    assert not einstellungen.eingerichtet()
    meldung = einstellungen.dienst_einrichten(run=run)
    token = leer[("visualdeathart", "bild-token")]
    assert rufe[1] == (["secret", "put", "BILD_TOKEN"], token) and len(token) > 30
    assert token not in meldung and token not in " ".join(rufe[1][0])
    assert dienst.adresse() == "https://visualdeathart.beispiel.workers.dev/v1/bild"
    assert einstellungen.eingerichtet()


def test_fehler_ohne_adresse_oder_node(leer):
    with pytest.raises(dienst.Fehler, match="workers.dev"):
        einstellungen.dienst_einrichten(run=lambda *a, **k: SimpleNamespace(returncode=0, stdout="nichts", stderr=""))

    def fehlt(*a, **k):
        raise FileNotFoundError

    with pytest.raises(dienst.Fehler, match="Node.js"):
        einstellungen.anmelden(run=fehlt)
    with pytest.raises(dienst.Fehler, match="https"):
        einstellungen.zugang_speichern("http://unsicher")


def test_lokal_erzeugen(leer):
    einstellungen.speichern(modus="lokal")
    gesehen = {}

    def senden(url, json, timeout):
        gesehen.update(url=url, daten=json)
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"images": ["aGFsbG8="]})

    assert einstellungen.lokal_erzeugen("x", 512, 512, 3, [], senden=senden) == b"hallo"
    assert gesehen["url"].endswith("/sdapi/v1/txt2img")
    einstellungen.lokal_erzeugen("x", 512, 512, 3, ["abc"], senden=senden)
    assert gesehen["url"].endswith("img2img") and gesehen["daten"]["init_images"] == ["abc"]


def paket(dateien):
    puffer = io.BytesIO()
    with tarfile.open(fileobj=puffer, mode="w:gz") as t:
        for name, inhalt in dateien.items():
            info = tarfile.TarInfo(name)
            info.size = len(inhalt)
            t.addfile(info, io.BytesIO(inhalt))
    daten = puffer.getvalue()
    return daten, f"{hashlib.sha256(daten).hexdigest()}  {update.PAKET}\n"


def test_update_ersetzt_dateien_und_behaelt_umgebung(tmp_path):
    (tmp_path / "vda").mkdir()
    (tmp_path / "vda" / "alt.py").write_text("alt")
    (tmp_path / "venv").mkdir()
    daten, summen = paket({"VisualDeathArt/vda/__main__.py": b"neu", "VisualDeathArt/README.md": b"r"})
    update.einspielen(daten, summen, tmp_path)
    assert (tmp_path / "vda" / "__main__.py").read_text() == "neu"
    assert not (tmp_path / "vda" / "alt.py").exists() and not (tmp_path / "vda.alt").exists()
    assert (tmp_path / "venv").is_dir()


def test_update_lehnt_falsches_ab(tmp_path):
    (tmp_path / "vda").mkdir()
    daten, summen = paket({"VisualDeathArt/vda/__main__.py": b"neu"})
    with pytest.raises(RuntimeError, match="Prüfsumme"):
        update.einspielen(daten + b"x", summen, tmp_path)
    kaputt, s2 = paket({"VisualDeathArt/README.md": b"r"})
    with pytest.raises(RuntimeError, match="unvollständig"):
        update.einspielen(kaputt, s2, tmp_path)
    boese, s3 = paket({"../raus.txt": b"x"})
    with pytest.raises(Exception):
        update.einspielen(boese, s3, tmp_path)
    (tmp_path / ".git").mkdir()
    with pytest.raises(RuntimeError, match="git pull"):
        update.einspielen(daten, summen, tmp_path)
    assert (tmp_path / "vda").is_dir() and not (tmp_path.parent / "raus.txt").exists()


def test_neuere_version_erkennen():
    def antwort(tag):
        d = {"tag_name": tag, "assets": [{"name": n, "browser_download_url": n} for n in (update.PAKET, "SHA256SUMS.txt")]}
        return lambda *a, **k: SimpleNamespace(raise_for_status=lambda: None, json=lambda: d)

    assert update.pruefen(antwort("v99.0.0"))["version"] == "v99.0.0"
    assert update.pruefen(antwort("v0.2.0")) is None


def test_fenster_einrichtung(qapp, leer):
    from vda.einrichten import Einrichtung

    schwach, stark = Einrichtung(vram=0), Einrichtung(vram=12)
    assert schwach.cloud.isChecked() and stark.lokal.isChecked()
    stark.fertig()
    assert einstellungen.laden()["modus"] == "lokal"
