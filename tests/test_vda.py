import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QImage

from vda import banner, dienst
from vda.fenster import Fenster


def bild():
    b = QImage(640, 360, QImage.Format_RGB32)
    b.fill(QColor("#202020"))
    return b


def test_befehl_haengt_stil_an():
    assert dienst.befehl("Tux malt.", "Comic").startswith("Tux malt. bold comic")
    assert dienst.befehl("Tux malt", "Ohne Stil") == "Tux malt"


def test_tux_und_vorlage_bekommen_eine_anweisung(qapp):
    assert "image 0: Tux" in dienst.befehl("tanzt", "Ohne Stil", tux=True)
    assert "image 1" in dienst.befehl("tanzt", "Ohne Stil", tux=True, vorlage=True)
    assert "image 0 exactly" in dienst.befehl("tanzt", "Ohne Stil", vorlage=True)
    assert dienst.vorlage_laden(dienst.TUX_BILD)


def test_banner(qapp):
    for stil in banner.STILE:
        assert banner.zeichnen(bild(), "THE CHOICE", "Choose wisely", stil) != banner.zeichnen(bild(), "", "", stil)


def test_galerie_und_angaben_bleiben(qapp, tmp_path):
    jpg = tmp_path / "x.png"
    bild().save(str(jpg))
    a = dienst.speichern(jpg.read_bytes(), {"idee": "A", "titel": "Eins"}, tmp_path)
    b = dienst.speichern(jpg.read_bytes(), {"idee": "B", "titel": "Zwei"}, tmp_path)
    f = Fenster(tmp_path)
    f.oeffnen(a)
    f.oeffnen(b)
    assert dienst.angaben(a)["titel"] == "Eins" and dienst.angaben(b)["titel"] == "Zwei"
    assert len(dienst.galerie(tmp_path)) == 2


def test_vorlage_wird_verkleinert(qapp, tmp_path):
    import base64

    p = tmp_path / "gross.png"
    bild().save(str(p))
    klein = QImage.fromData(base64.b64decode(dienst.vorlage_laden(p)))
    assert max(klein.width(), klein.height()) <= 511


def test_filter_wird_mit_anderer_nummer_wiederholt(monkeypatch):
    import pytest

    gesehen = []

    def erzeugen(prompt, breite, hoehe, modell, seed, vorlagen):
        gesehen.append(seed)
        if len(gesehen) < 4:
            raise dienst.Gefiltert("zu")
        return b"bild"

    monkeypatch.setattr(dienst, "erzeugen", erzeugen)
    assert dienst.erzeugen_hartnaeckig("x", 1, 1, "schnell", 11, [], True) == (b"bild", gesehen[-1])
    assert len(gesehen) == 4 and len(set(gesehen)) > 1
    gesehen.clear()
    with pytest.raises(dienst.Gefiltert, match="Nummer behalten"):
        dienst.erzeugen_hartnaeckig("x", 1, 1, "schnell", 11, [], False)
    assert gesehen == [11]
