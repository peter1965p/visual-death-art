#!/bin/sh
# Release bauen: scripts/release.sh "Notizen"  (Version aus vda/__init__.py, Stand muss gepusht sein)
set -e
cd "$(dirname "$0")/.."
V=v$(sed -n 's/^__version__ = "\(.*\)"/\1/p' vda/__init__.py)
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT
git archive --format=tar.gz --prefix=VisualDeathArt/ -o "$D/VisualDeathArt-Linux.tar.gz" HEAD
(cd "$D" && sha256sum VisualDeathArt-Linux.tar.gz > SHA256SUMS.txt)
gh release create "$V" "$D/VisualDeathArt-Linux.tar.gz" "$D/SHA256SUMS.txt" --title "Visual Death Art ${V#v}" --notes "$1"

# Versionsliste auf vd-downloads aktualisieren (die Programme lesen sie statt der GitHub-API)
sh "$HOME/Dev/visual-death/tools/versionen-veroeffentlichen.sh" || echo "Hinweis: Versionsliste nicht aktualisiert (sh ~/Dev/visual-death/tools/versionen-veroeffentlichen.sh nachholen)" >&2
