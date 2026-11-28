"""Das Fenster: links die Eingaben, rechts Bild und Galerie."""

import random
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QIcon, QImage, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QListView, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton,
                               QSpinBox,
                               QVBoxLayout, QWidget)

from . import __version__, banner, dienst, einstellungen, update

STIL_QSS = """
QWidget { background: #1a1c22; color: #e7e8ec; font-size: 13px; }
#seite { background: #1c1e24; border-right: 1px solid #383b47; }
#seite QWidget { background: #1c1e24; }
#titel { font-size: 21px; font-weight: 700; color: #f5a623; }
#abschnitt { color: #9a9eab; font-size: 11px; font-weight: 700; padding-top: 8px; }
#seite QPlainTextEdit, #seite QLineEdit, #seite QComboBox, #seite QSpinBox {
    background: #1d1f26; border: 1px solid #383b47; border-radius: 8px; padding: 5px; }
#seite QPlainTextEdit:focus, #seite QLineEdit:focus { border-color: #f5a623; }
QPushButton { border: 1px solid #383b47; border-radius: 8px; padding: 7px 13px; }
QPushButton:hover { background: #2c303b; }
QPushButton:disabled { color: #6b7080; border-color: #383b47; }
#primaer { border: 1px solid #f5a623; color: #f5a623; font-weight: 700; font-size: 15px; padding: 10px; }
#zweit { border: 1px solid #5aa0e6; color: #5aa0e6; }
#leinwand { background: #252833; border: 1px solid #383b47; border-radius: 12px; color: #9a9eab; }
QListWidget { background: #252833; border: 1px solid #383b47; border-radius: 12px; }
QListWidget::item:selected { background: #f5a623; border-radius: 6px; }
"""


class _Signale(QObject):
    fertig = Signal(object)
    fehler = Signal(str)


class _Aufgabe(QRunnable):
    def __init__(self, arbeit):
        super().__init__()
        self.arbeit, self.signale = arbeit, _Signale()

    def run(self):
        try:
            self.signale.fertig.emit(self.arbeit())
        except Exception as e:  # jede Störung gehört in die Statuszeile statt ins Nichts
            self.signale.fehler.emit(str(e) or type(e).__name__)


class Leinwand(QLabel):
    def __init__(self):
        super().__init__("Idee eintippen und „Bild erzeugen“ drücken 💀🎨")
        self.setObjectName("leinwand")
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(560, 360)
        self.bild = QImage()

    def zeigen(self, bild: QImage):
        self.bild = bild
        self._anpassen()

    def _anpassen(self):
        if not self.bild.isNull():
            self.setPixmap(QPixmap.fromImage(self.bild).scaled(self.size() - QSize(8, 8), Qt.KeepAspectRatio,
                                                               Qt.SmoothTransformation))

    def resizeEvent(self, ereignis):
        super().resizeEvent(ereignis)
        self._anpassen()


class Fenster(QWidget):
    def __init__(self, ordner: Path = dienst.GALERIE, start_pruefungen: bool = False):
        super().__init__()
        self.ordner, self.pfad, self.vorlage, self._laeuft = ordner, None, None, []
        self.setWindowTitle("Visual Death Art")
        self.setStyleSheet(STIL_QSS)
        self.resize(1280, 820)

        seite = QFrame(objectName="seite")
        seite.setFixedWidth(360)
        s = QVBoxLayout(seite)
        s.addWidget(QLabel("Visual Death Art", objectName="titel"))

        def abschnitt(text):
            s.addWidget(QLabel(text, objectName="abschnitt"))

        def knopf(text, aktion, name="", ziel=s):
            k = QPushButton(text, objectName=name)
            k.clicked.connect(aktion)
            ziel.addWidget(k)
            return k

        def auswahl(werte):
            c = QComboBox()
            c.addItems(list(werte))
            s.addWidget(c)
            return c

        abschnitt("IDEE")
        self.idee = QPlainTextEdit(placeholderText="z. B. Tux als Abenteurer wählt im Tempel den richtigen Kelch")
        self.idee.setMinimumHeight(90)
        s.addWidget(self.idee)
        self.k_besser = knopf("✨ Befehl verbessern", self.verbessern, "zweit")
        self.tux = QCheckBox("🐧 Echter Tux (Linux-Maskottchen als Vorlage)")
        s.addWidget(self.tux)
        abschnitt("STIL · FORMAT · QUALITÄT")
        self.stil = auswahl(dienst.STILE)
        self.format = auswahl(dienst.FORMATE)
        self.modell = auswahl(dienst.MODELLE)
        zeile = QHBoxLayout()
        self.seed = QSpinBox(maximum=999999, prefix="Nr. ")
        self.fest = QCheckBox("Nummer behalten")
        zeile.addWidget(self.seed)
        zeile.addWidget(self.fest)
        s.addLayout(zeile)
        zeile = QHBoxLayout()
        self.k_vorlage = knopf("Vorlage wählen …", self.vorlage_waehlen, ziel=zeile)
        knopf("✕", lambda: self.vorlage_setzen(None), ziel=zeile).setFixedWidth(40)
        s.addLayout(zeile)
        abschnitt("BANNER")
        self.titel = QLineEdit(placeholderText="Überschrift")
        self.unter = QLineEdit(placeholderText="Unterzeile")
        s.addWidget(self.titel)
        s.addWidget(self.unter)
        self.banner_stil = auswahl(banner.STILE)
        self.unten = QCheckBox("Banner unten")
        s.addWidget(self.unten)
        for signal in (self.titel.textChanged, self.unter.textChanged, self.banner_stil.currentTextChanged, self.unten.toggled):
            signal.connect(lambda *_: self.neu_zeichnen())
        s.addStretch()
        self.k_los = knopf("Bild erzeugen  (Strg+Enter)", self.erzeugen, "primaer")
        QShortcut(QKeySequence("Ctrl+Return"), self, self.erzeugen)
        self.neue_version = None
        self.k_update = knopf("", self.aktualisieren, "zweit")
        self.k_update.hide()
        zeile = QHBoxLayout()
        knopf("⚙ Einstellungen", self.einrichten, ziel=zeile)
        self.k_pruefen = knopf(f"⟳ Version {__version__}", lambda: self.update_pruefen(laut=True), ziel=zeile)
        s.addLayout(zeile)

        rechts = QVBoxLayout()
        self.leinwand = Leinwand()
        rechts.addWidget(self.leinwand, 1)
        zeile = QHBoxLayout()
        self.status = QLabel("Bereit.")
        self.status.setWordWrap(True)
        zeile.addWidget(self.status, 1)
        knopf("Kopieren", self.kopieren, ziel=zeile)
        knopf("Speichern unter …", self.exportieren, "zweit", ziel=zeile)
        knopf("Als Vorlage", lambda: self.pfad and self.vorlage_setzen(self.pfad), ziel=zeile)
        knopf("In den Papierkorb", self.wegwerfen, ziel=zeile)
        rechts.addLayout(zeile)
        self.liste = QListWidget()
        self.liste.setViewMode(QListView.IconMode)
        self.liste.setFlow(QListView.LeftToRight)
        self.liste.setWrapping(False)
        self.liste.setMovement(QListView.Static)
        self.liste.setIconSize(QSize(160, 100))
        self.liste.setFixedHeight(132)
        self.liste.currentItemChanged.connect(lambda eintrag, _: eintrag and self.oeffnen(Path(eintrag.data(Qt.UserRole))))
        rechts.addWidget(self.liste)

        alles = QHBoxLayout(self)
        alles.setContentsMargins(0, 0, 12, 0)
        alles.addWidget(seite)
        alles.addLayout(rechts, 1)
        self.galerie_laden()
        if start_pruefungen:
            QTimer.singleShot(300, lambda: einstellungen.eingerichtet() or self.einrichten())
            QTimer.singleShot(1500, self.update_pruefen)

    # ---- Einstellungen und Selbst-Update
    def einrichten(self):
        from .einrichten import Einrichtung

        if Einrichtung(self).exec():
            self.status.setText("Einstellungen gespeichert.")

    def update_pruefen(self, laut: bool = False):
        def fertig(angaben):
            self.neue_version = angaben
            if angaben:
                self.k_update.setText(f"⬆ Auf {angaben['version']} aktualisieren")
                self.k_update.show()
                self.status.setText(f"Neue Version {angaben['version']} verfügbar.")
            elif laut:
                self.status.setText(f"Version {__version__} ist aktuell.")

        a = _Aufgabe(update.pruefen)
        self._laeuft.append(a.signale)

        def ende(aktion, wert):
            self._laeuft.remove(a.signale)
            aktion(wert)

        a.signale.fertig.connect(lambda w: ende(fertig, w))
        a.signale.fehler.connect(lambda t: ende(lambda x: laut and self.status.setText(f"⚠ Prüfung nicht möglich: {x}"), t))
        QThreadPool.globalInstance().start(a)

    def aktualisieren(self):
        angaben = self.neue_version
        if not angaben:
            return
        if update.entwicklerstand():
            return self.status.setText("Entwicklerstand (Git): bitte mit „git pull“ aktualisieren.")
        if QMessageBox.question(self, "Aktualisieren", f"Version {angaben['version']} laden und installieren?\n\n"
                                f"{angaben['notizen'][:600]}\n\nDie App startet danach neu.") != QMessageBox.StandardButton.Yes:
            return
        self._starten(lambda: update.aktualisieren(angaben), lambda _: update.neu_starten(), self.k_update,
                      "Update wird geladen und geprüft …")

    # ---- Hintergrundarbeit
    def _starten(self, arbeit, fertig, knopf, meldung):
        knopf.setEnabled(False)
        self.status.setText(meldung)
        a = _Aufgabe(arbeit)
        self._laeuft.append(a.signale)

        def ende(aktion, wert):
            knopf.setEnabled(True)
            self._laeuft.remove(a.signale)
            aktion(wert)

        a.signale.fertig.connect(lambda w: ende(fertig, w))
        a.signale.fehler.connect(lambda t: ende(self.status.setText, f"⚠ {t}"))
        QThreadPool.globalInstance().start(a)

    def verbessern(self):
        idee = self.idee.toPlainText().strip()
        if not idee:
            return self.status.setText("Erst eine Idee eintippen.")

        def setzen(ergebnis):
            zeiger = self.idee.textCursor()  # über den Cursor ersetzen, damit Strg+Z funktioniert
            zeiger.select(zeiger.SelectionType.Document)
            zeiger.insertText(ergebnis[0])
            self.status.setText(f"Befehl von {ergebnis[1]}. Mit Strg+Z kommt deine Idee zurück.")

        self._starten(lambda: dienst.verbessern(idee), setzen, self.k_besser, "Befehl wird verbessert …")

    def erzeugen(self):
        idee = self.idee.toPlainText().strip()
        if not idee or not self.k_los.isEnabled():
            return self.status.setText("Erst eine Idee eintippen." if not idee else "Es läuft schon ein Bild.")
        if not self.fest.isChecked():
            self.seed.setValue(random.randint(1, 999999))
        tux, mit_vorlage = self.tux.isChecked(), self.vorlage is not None
        prompt = dienst.befehl(idee, self.stil.currentText(), tux, mit_vorlage)
        fest = self.fest.isChecked()
        breite, hoehe = dienst.FORMATE[self.format.currentText()]
        modell, seed, vorlage = dienst.MODELLE[self.modell.currentText()], self.seed.value(), self.vorlage
        angaben = {"idee": idee, "stil": self.stil.currentText(), "format": self.format.currentText(),
                   "modell": self.modell.currentText(), "seed": seed, "tux": tux}

        def arbeit():
            quellen = ([dienst.TUX_BILD] if tux else []) + ([vorlage] if vorlage else [])
            vorlagen = [dienst.vorlage_laden(q) for q in quellen]
            bild, nummer = dienst.erzeugen_hartnaeckig(prompt, breite, hoehe, modell, seed, vorlagen, not fest)
            return dienst.speichern(bild, {**angaben, "seed": nummer}, self.ordner)

        def fertig(pfad):
            self.galerie_laden(pfad)
            self.status.setText(f"Fertig: {pfad.name}")

        self._starten(arbeit, fertig, self.k_los, "Bild wird gemalt … (etwa 10 bis 40 Sekunden)")

    # ---- Galerie und Bild
    def galerie_laden(self, waehlen: Path | None = None):
        self.liste.blockSignals(True)
        self.liste.clear()
        for pfad in dienst.galerie(self.ordner)[:200]:
            klein = QPixmap(str(pfad)).scaled(160, 100, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            eintrag = QListWidgetItem(QIcon(klein), "")
            eintrag.setData(Qt.UserRole, str(pfad))
            eintrag.setToolTip(dienst.angaben(pfad).get("idee", pfad.name))
            self.liste.addItem(eintrag)
        self.liste.blockSignals(False)
        for i in range(self.liste.count()):
            if waehlen and self.liste.item(i).data(Qt.UserRole) == str(waehlen):
                self.liste.setCurrentRow(i)

    def oeffnen(self, pfad: Path):
        self.pfad = None  # sonst überschreibt das Füllen der Felder die Angaben des alten Bildes
        a = dienst.angaben(pfad)
        if a:
            self.idee.setPlainText(a.get("idee", ""))
            for feld, schluessel in ((self.stil, "stil"), (self.format, "format"), (self.modell, "modell"),
                                     (self.banner_stil, "banner_stil")):
                feld.setCurrentText(a.get(schluessel, feld.currentText()))
            self.seed.setValue(a.get("seed", 0))
            self.tux.setChecked(a.get("tux", False))
            self.titel.setText(a.get("titel", ""))
            self.unter.setText(a.get("unter", ""))
            self.unten.setChecked(a.get("unten", False))
        self.pfad = pfad
        self.neu_zeichnen()

    def neu_zeichnen(self):
        if not self.pfad:
            return
        self.leinwand.zeigen(banner.zeichnen(QImage(str(self.pfad)), self.titel.text(), self.unter.text(),
                                             self.banner_stil.currentText(), self.unten.isChecked()))
        a = dienst.angaben(self.pfad)
        a.update(titel=self.titel.text(), unter=self.unter.text(), banner_stil=self.banner_stil.currentText(),
                 unten=self.unten.isChecked())
        dienst.angaben_schreiben(self.pfad, a)

    def vorlage_setzen(self, pfad: Path | None):
        self.vorlage = pfad
        self.k_vorlage.setText(f"Vorlage: {pfad.name}" if pfad else "Vorlage wählen …")

    def vorlage_waehlen(self):
        datei, _ = QFileDialog.getOpenFileName(self, "Vorlage wählen", str(Path.home()), "Bilder (*.png *.jpg *.jpeg *.webp)")
        if datei:
            self.vorlage_setzen(Path(datei))

    def kopieren(self):
        if self.pfad:
            QApplication.clipboard().setImage(self.leinwand.bild)
            self.status.setText("Bild liegt in der Zwischenablage.")

    def exportieren(self):
        if not self.pfad:
            return
        datei, _ = QFileDialog.getSaveFileName(self, "Speichern unter", str(Path.home() / "Bilder" / f"{self.pfad.stem}.png"),
                                               "PNG (*.png);;JPEG (*.jpg)")
        if datei:
            ok = self.leinwand.bild.save(datei, quality=92)
            self.status.setText(f"Gespeichert: {datei}" if ok else "⚠ Speichern fehlgeschlagen (Endung .png oder .jpg?).")

    def wegwerfen(self):
        from PySide6.QtCore import QFile

        if not self.pfad:
            return
        pfad, self.pfad = self.pfad, None
        for datei in (pfad, pfad.with_suffix(".json")):
            if datei.exists():
                QFile.moveToTrash(str(datei))
        self.leinwand.bild = QImage()
        self.leinwand.setText("Weg damit. Er liegt im Papierkorb.")
        self.galerie_laden()
