"""Fenster „Einstellungen & Einrichtung“: Rechner-Prüfung, Cloudflare-Assistent, lokaler Weg."""

from PySide6.QtCore import QThreadPool, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QButtonGroup, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
                               QRadioButton, QStackedWidget, QVBoxLayout, QWidget)

from . import dienst, einstellungen

KONTO = "https://dash.cloudflare.com/sign-up"


class Einrichtung(QDialog):
    def __init__(self, parent=None, vram: float | None = None):
        super().__init__(parent)
        from .fenster import _Aufgabe

        self._aufgabe, self._laeuft = _Aufgabe, []
        self.setWindowTitle("Einstellungen & Einrichtung")
        self.resize(640, 600)
        lay = QVBoxLayout(self)
        werte = einstellungen.laden()
        vram = einstellungen.grafikspeicher_gb() if vram is None else vram
        empfohlen, text = einstellungen.empfehlung(vram)

        lay.addWidget(self._text("<b>Wo sollen die Bilder gerechnet werden?</b>"))
        lay.addWidget(self._text("🔎 " + text))
        self.cloud = QRadioButton("Eigener Dienst bei Cloudflare")
        self.lokal = QRadioButton("Auf diesem Rechner (experimentell)")
        gruppe = QButtonGroup(self)
        gruppe.addButton(self.cloud)
        gruppe.addButton(self.lokal)
        lay.addWidget(self.cloud)
        lay.addWidget(self.lokal)
        self.seiten = QStackedWidget()
        lay.addWidget(self.seiten, 1)

        # ---- Cloudflare
        w = QWidget()
        c = QVBoxLayout(w)
        c.addWidget(self._text("<b>1.</b> Kostenloses Cloudflare-Konto anlegen (falls noch keines da ist)."))
        self._knopf(c, "Konto anlegen (Browser)", lambda: QDesktopServices.openUrl(QUrl(KONTO)))
        c.addWidget(self._text("<b>2.</b> Anmelden – der Browser öffnet sich, dort „Allow“ bestätigen. Braucht Node.js."))
        self.k_anmelden = self._knopf(c, "Bei Cloudflare anmelden",
                                      lambda: self._starten(einstellungen.anmelden, self.k_anmelden, "Warte auf den Browser …"))
        c.addWidget(self._text("<b>3.</b> Dienst einrichten: Die App lädt ihn in <i>dein</i> Konto, erzeugt das Token und "
                               "speichert es verschlüsselt."))
        self.k_dienst = self._knopf(c, "Dienst einrichten", self.einrichten)
        c.addWidget(self._text("<b>Oder von Hand eintragen</b>"))
        self.adresse = QLineEdit(placeholderText="https://visualdeathart.DEIN-KONTO.workers.dev/v1/bild")
        try:
            self.adresse.setText(dienst.adresse())
        except dienst.Fehler:
            pass
        self.token = QLineEdit(placeholderText="Token (leer lassen = unverändert)", echoMode=QLineEdit.Password)
        c.addWidget(self.adresse)
        c.addWidget(self.token)
        c.addStretch()
        self.seiten.addWidget(w)

        # ---- lokal
        w = QWidget()
        o = QVBoxLayout(w)
        o.addWidget(self._text(
            "Nutzt einen Bildgenerator, der auf diesem Rechner läuft (AUTOMATIC1111 oder Forge, gestartet mit "
            "<code>--api</code>). Ein Konto ist nicht nötig. Den Generator und sein Modell installierst du derzeit "
            "noch selbst; die Automatik dafür folgt. Mit Vorlagenbild wird nur die erste Vorlage genutzt."))
        self.lokal_adresse = QLineEdit(werte["lokal_adresse"])
        o.addWidget(self.lokal_adresse)
        o.addStretch()
        self.seiten.addWidget(w)

        self.status = self._text("")
        lay.addWidget(self.status)
        zeile = QHBoxLayout()
        self.k_test = QPushButton("Speichern und testen", objectName="zweit")
        self.k_test.clicked.connect(self.testen)
        fertig = QPushButton("Speichern und schließen", objectName="primaer")
        fertig.clicked.connect(self.fertig)
        zeile.addWidget(self.k_test)
        zeile.addStretch()
        zeile.addWidget(fertig)
        lay.addLayout(zeile)

        self.lokal.toggled.connect(lambda an: self.seiten.setCurrentIndex(1 if an else 0))
        start = werte["modus"] if einstellungen.DATEI.exists() or einstellungen.eingerichtet() else empfohlen
        (self.lokal if start == "lokal" else self.cloud).setChecked(True)

    def _text(self, text):
        label = QLabel(text)
        label.setWordWrap(True)
        label.setOpenExternalLinks(True)
        return label

    def _knopf(self, ziel, text, aktion):
        k = QPushButton(text)
        k.clicked.connect(lambda *_: aktion())
        ziel.addWidget(k)
        return k

    def _starten(self, arbeit, knopf, meldung):
        knopf.setEnabled(False)
        self.status.setText(meldung)
        a = self._aufgabe(arbeit)
        self._laeuft.append(a.signale)

        def ende(text):
            knopf.setEnabled(True)
            self._laeuft.remove(a.signale)
            self.status.setText(text)
            try:
                self.adresse.setText(dienst.adresse())
            except dienst.Fehler:
                pass

        a.signale.fertig.connect(lambda t: ende("✅ " + str(t)))
        a.signale.fehler.connect(lambda t: ende("⚠ " + t))
        QThreadPool.globalInstance().start(a)

    def einrichten(self):
        if einstellungen.eingerichtet() and einstellungen.laden()["modus"] == "cloudflare" and QMessageBox.question(
                self, "Neu einrichten?", "Es ist schon ein Dienst eingetragen. Neu einrichten erzeugt ein neues Token; "
                "andere Rechner mit dem alten Token funktionieren dann nicht mehr.") != QMessageBox.StandardButton.Yes:
            return
        self._starten(einstellungen.dienst_einrichten, self.k_dienst, "Dienst wird hochgeladen … (bis zu einer Minute)")

    def speichern(self) -> bool:
        try:
            if self.lokal.isChecked():
                einstellungen.speichern(modus="lokal", lokal_adresse=self.lokal_adresse.text().strip())
            else:
                einstellungen.zugang_speichern(self.adresse.text(), self.token.text())
                self.token.clear()
                einstellungen.speichern(modus="cloudflare")
            return True
        except Exception as e:
            self.status.setText(f"⚠ {e}")
            return False

    def testen(self):
        if self.speichern():
            lokal, adresse = self.lokal.isChecked(), self.lokal_adresse.text().strip()
            arbeit = (lambda: einstellungen.lokal_pruefen(adresse)) if lokal else einstellungen.verbindung_pruefen
            self._starten(arbeit, self.k_test, "Test läuft …")

    def fertig(self):
        if self.speichern():
            self.accept()
