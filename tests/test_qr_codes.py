"""Le QR code d'un bidon doit ouvrir une page sur un téléphone"""

from src.application.services.qr_codes import qr_link, qr_png

CONTENT = "BID-1|BL-1|BC-1|Z03|2026-03-12T10:24:00|29.87kg|in_stock|auto"


def test_qr_ouvre_la_fiche_du_bidon():
    link = qr_link(CONTENT)
    assert link.startswith("https://") and "#BID-1~BL-1~BC-1~Z03~" in link
    assert " " not in link and "|" not in link
    assert qr_png(CONTENT).startswith(b"\x89PNG")


def test_qr_texte_seul_si_aucune_page(monkeypatch):
    monkeypatch.setenv("WMS_QR_PAGE", "")
    assert qr_link(CONTENT) == CONTENT
