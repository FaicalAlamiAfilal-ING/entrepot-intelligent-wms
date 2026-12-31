"""
Vérifie que les pages et le serveur parlent bien de la même chose :
adresses appelées, éléments de page et boutons.
"""

import re
from pathlib import Path

from src.presentation.api.main import app

FRONTEND = Path(__file__).resolve().parents[1] / "src" / "presentation" / "frontend"
HTML = (FRONTEND / "index.html").read_text(encoding="utf-8")
SCRIPTS = "\n".join(p.read_text(encoding="utf-8") for p in FRONTEND.rglob("*.js"))


def test_chaque_adresse_appelee_existe_sur_le_serveur():
    client = (FRONTEND / "api-client.js").read_text(encoding="utf-8")
    called = {
        (method, re.sub(r"\$\{[^}]*\}", "{}", path.split("?")[0]))
        for method, path in re.findall(r"this\.(get|post)\([`']([^`']+)[`']", client)
    }
    served = {
        (method, re.sub(r"\{[^}]*\}", "{}", path).removeprefix("/api/v1"))
        for path, methods in app.openapi()["paths"].items() for method in methods
    }
    assert len(called) > 30
    assert called - served == set()


def test_chaque_element_utilise_existe_dans_la_page():
    used = set(re.findall(r"(?:\$|setText|this\.list)\('([\w-]+)'", SCRIPTS))
    present = set(re.findall(r'id="([\w-]+)"', HTML))
    assert used - present == set()


def test_chaque_bouton_a_une_action():
    buttons = set(re.findall(r'data-(?:act|submit)="(\w+)"', HTML + SCRIPTS)) - {"nom"}  # "nom" : commentaire
    actions = set(re.findall(r"ACTIONS\.(\w+) =", SCRIPTS))
    assert buttons - actions == set()