# Visual Death Art

**KI-Bilder für Linux: Idee eintippen, Befehl verbessern lassen, Bild erzeugen, Banner darüberlegen.**

Schwester von [Visual Death Studio](https://github.com/peter1965p/visual-death-studio).

![Visual Death Art](docs/fenster.png)

- Bilder: FLUX.2 klein auf Cloudflare Workers AI (eigener Worker in `worker/`, nur mit Token)
- Befehl verbessern: Claude Code (Abo), sonst Ollama (`gemma3:4b`)
- Banner wird lokal gezeichnet, die Schrift stimmt also immer
- Galerie: `~/Bilder/VisualDeathArt` (Originalbild + Angaben als JSON)

## Starten

```bash
python3 -m venv venv && venv/bin/pip install -r requirements.txt
venv/bin/python -m vda
```

## Einrichten des Workers

Jeder nutzt seinen eigenen Cloudflare-Zugang. Denselben, selbst gewählten Token (lang und zufällig) an beiden Stellen eingeben:

```bash
cd worker && npx wrangler deploy && npx wrangler secret put BILD_TOKEN
mkdir -p ~/.config/visual-death-art
echo https://visualdeathart.DEIN-KONTO.workers.dev/v1/bild > ~/.config/visual-death-art/adresse
secret-tool store --label="Visual Death Art" service visualdeathart username bild-token
```

Tests: `venv/bin/python -m pytest`

## Lizenz

MIT
