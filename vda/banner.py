"""Banner selbst über das Bild legen – damit jeder Buchstabe stimmt."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen

STILE = ("Pergament", "Neon", "Schlicht")


def _schrift(familie: str, text: str, pixel: float, breite: float, kursiv: bool = False) -> QFont:
    f = QFont(familie)
    f.setBold(True)
    f.setItalic(kursiv)
    f.setPixelSize(max(8, int(pixel)))
    w = QFontMetricsF(f).horizontalAdvance(text)
    if w > breite:
        f.setPixelSize(max(8, int(pixel * breite / w)))
    return f


def zeichnen(bild: QImage, titel: str, unter: str = "", stil: str = "Pergament", unten: bool = False) -> QImage:
    ziel = bild.convertToFormat(QImage.Format_ARGB32)
    titel, unter = titel.strip(), unter.strip()
    if not titel and not unter:
        return ziel
    b, h = ziel.width(), ziel.height()
    basis = min(b, h * 16 / 9)
    kb = basis * 0.62
    kh = basis * (0.15 if titel and unter else 0.095)
    kasten = QRectF((b - kb) / 2, h - kh - h * 0.04 if unten else h * 0.035, kb, kh)
    p = QPainter(ziel)
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
    if stil == "Pergament":
        verlauf = QLinearGradient(kasten.topLeft(), kasten.bottomRight())
        for stelle, farbe in ((0, "#d9b77a"), (0.5, "#f6e3b4"), (1, "#cfa766")):
            verlauf.setColorAt(stelle, QColor(farbe))
        p.setPen(QPen(QColor("#5a3a17"), basis * 0.004))
        p.setBrush(verlauf)
        p.drawRoundedRect(kasten, basis * 0.012, basis * 0.012)
        familie, farben = "serif", (QColor("#3a210c"), QColor("#3a210c"))
    elif stil == "Neon":
        p.setPen(QPen(QColor("#f5a623"), basis * 0.004))
        p.setBrush(QColor(16, 18, 26, 215))
        p.drawRoundedRect(kasten, basis * 0.02, basis * 0.02)
        familie, farben = "sans-serif", (QColor("#f5a623"), QColor("#5aa0e6"))
    else:
        familie, farben = "sans-serif", (QColor("white"), QColor("white"))
    zeilen = [z for z in ((titel, 0.066, farben[0]), (unter, 0.044, farben[1])) if z[0]]
    teil = kasten.height() / sum(z[1] for z in zeilen)
    y = kasten.top()
    for text, anteil, farbe in zeilen:
        zh = teil * anteil
        schrift = _schrift(familie, text, zh * 0.74, kasten.width() * 0.92, kursiv=stil == "Pergament" and text == unter)
        masse = QFontMetricsF(schrift)
        start = QPointF(kasten.center().x() - masse.horizontalAdvance(text) / 2,
                        y + zh / 2 + (masse.ascent() - masse.descent()) / 2)
        weg = QPainterPath()
        weg.addText(start, schrift, text)
        if stil == "Schlicht":
            p.strokePath(weg, QPen(QColor(0, 0, 0, 220), basis * 0.007, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.fillPath(weg, farbe)
        y += zh
    p.end()
    return ziel
