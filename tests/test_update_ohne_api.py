"""Versionsabfrage ohne GitHub-API: Weiterleitung, Versionsliste, API nur im Notfall."""
import httpx
import pytest

from vda import update

PAKETE = [{"name": update.PAKET, "browser_download_url": "u1"}, {"name": "SHA256SUMS.txt", "browser_download_url": "u2"}]


def antwort(daten):
    return httpx.Response(200, json=daten, request=httpx.Request("GET", "http://x"))


def test_aktuell_ohne_jeden_abruf():
    def holen(*a, **k):
        raise AssertionError("unerwarteter Abruf")
    assert update.pruefen(holen, tag_holen=lambda: "v0.0.1") is None


def test_neue_version_kommt_aus_der_versionsliste_ohne_api():
    aufrufe = []

    def holen(url, **k):
        aufrufe.append(url)
        return antwort({update.REPO: {"tag_name": "v99.0.0", "body": "n", "assets": PAKETE}})
    assert update.pruefen(holen, tag_holen=lambda: "v99.0.0")["version"] == "v99.0.0"
    assert aufrufe == [update.MANIFEST]


def test_veraltete_versionsliste_faellt_auf_die_api_zurueck():
    def holen(url, **k):
        if url == update.MANIFEST:
            return antwort({update.REPO: {"tag_name": "v98.0.0", "assets": PAKETE}})
        return antwort({"tag_name": "v99.0.0", "assets": PAKETE})
    assert update.pruefen(holen, tag_holen=lambda: "v99.0.0")["version"] == "v99.0.0"


def test_ohne_weiterleitung_und_ohne_liste_hilft_die_api():
    def holen(url, **k):
        if url == update.MANIFEST:
            raise httpx.ConnectError("aus")
        return antwort({"tag_name": "v99.1.0", "assets": PAKETE})
    assert update.pruefen(holen, tag_holen=lambda: "")["version"] == "v99.1.0"


def test_weiterleitung_liefert_den_tag(monkeypatch):
    def kopf(url, **k):
        assert url == f"https://github.com/{update.REPO}/releases/latest" and k["follow_redirects"] is False
        return httpx.Response(302, headers={"location": f"https://github.com/{update.REPO}/releases/tag/v1.2.3"}, request=httpx.Request("HEAD", url))
    monkeypatch.setattr(update.httpx, "head", kopf)
    assert update.tag_per_weiterleitung() == "v1.2.3"
