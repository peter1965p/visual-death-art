<div align="center">

<img src="vda/icon.png" width="128" alt="Wappen von Visual Death Art">

# Visual Death Art

**KI-Bilder für Linux: Idee eintippen, Befehl verbessern lassen, Bild erzeugen, Banner darüberlegen.**

Schwester von [Visual Death Studio](https://github.com/peter1965p/visual-death-studio).

[![Release](https://img.shields.io/github/v/release/peter1965p/visual-death-art?color=f5a623&label=Release)](https://github.com/peter1965p/visual-death-art/releases/latest)
![Python](https://img.shields.io/badge/Python-3.12%2B-4c8dff)
[![Lizenz](https://img.shields.io/badge/Lizenz-MIT-lightgrey)](LICENSE)

</div>

![Visual Death Art](docs/fenster.png)

## Installation

<table align="center">
<tr>
<td align="center" width="300">
<img src="docs/img/tux.svg" alt="Tux, der Linux-Pinguin" height="88"><br>
<b>Linux</b><br>
<sub>Arch · CachyOS · Ubuntu · Debian · Fedora …</sub><br><br>
<a href="https://github.com/peter1965p/visual-death-art/releases/latest/download/VisualDeathArt-Linux.tar.gz"><img src="https://img.shields.io/badge/tar.gz-herunterladen-f5a623?style=for-the-badge" alt="tar.gz herunterladen"></a>
</td>
</tr>
</table>

```bash
tar xzf VisualDeathArt-Linux.tar.gz
cd VisualDeathArt && ./install.sh
```

Braucht Python 3.12 oder neuer und einen eigenen Cloudflare-Zugang (kostenloses Tageskontingent), siehe [Einrichten des Workers](#einrichtung).


- Bilder: FLUX.2 klein auf Cloudflare Workers AI (eigener Worker in `worker/`, nur mit Token)
- Befehl verbessern: Claude Code (Abo), sonst Ollama (`gemma3:4b`)
- **Echter Tux:** Schalter an, und das Linux-Maskottchen dient als Vorlage (Tux von Larry Ewing, lewing@isc.tamu.edu, erstellt mit The GIMP)
- Banner wird lokal gezeichnet, die Schrift stimmt also immer
- Galerie: `~/Bilder/VisualDeathArt` (Originalbild + Angaben als JSON)

## Aus dem Quellcode starten

```bash
python3 -m venv venv && venv/bin/pip install -r requirements.txt
venv/bin/python -m vda
```

## Einrichtung

Beim ersten Start prüft die App den Rechner und führt durch die Einrichtung (später: **⚙ Einstellungen**).

- **Cloudflare** (empfohlen ohne starke Grafikkarte): Konto anlegen, in der App „Bei Cloudflare anmelden“ und
  „Dienst einrichten“. Die App lädt den Worker in **dein** Konto, erzeugt das Token und speichert es im Schlüsselbund.
  Braucht Node.js (`sudo pacman -S nodejs npm`).
- **Auf diesem Rechner** (experimentell, ab etwa 8 GB Grafikspeicher): nutzt einen laufenden AUTOMATIC1111- oder
  Forge-Server (`--api`). Den installierst du selbst.

Von Hand geht es auch: `cd worker && npx wrangler deploy && npx wrangler secret put BILD_TOKEN`, Adresse und Token
in den Einstellungen eintragen.

## Updates

Die App prüft beim Start die GitHub-Releases und aktualisiert sich auf Knopfdruck (Prüfsumme wird verglichen).
Von Version 0.2.0 oder älter einmalig neu herunterladen und `./install.sh` ausführen.

Tests: `venv/bin/python -m pytest`

## Lizenz

MIT
