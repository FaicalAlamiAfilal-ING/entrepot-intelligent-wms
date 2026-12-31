"""Connexion, rôles, journal des actions et messages d'erreur"""

import pytest

from src.infrastructure.persistence.sqlalchemy.database import SessionLocal
from src.infrastructure.persistence.sqlalchemy.models import AuditLogModel, OperatorModel
from src.presentation.api.limiter import limiter
from tests.conftest import Api

PURCHASING_ACTIONS = [
    "/reception/create-bc", "/reception/send-bc-to-supplier", "/reception/upload-bl",
    "/reception/validate-bl", "/reception/generate-bidons", "/reception/generate-bl-excel",
]
WAREHOUSE_ACTIONS = [
    "/weighing/simulate-weight", "/weighing/propose-conformity", "/weighing/confirm-weighing",
    "/weighing/operator-confirm-results", "/weighing/override",
    "/placement/propose-zone", "/placement/confirm-placement", "/placement/update-occupancy",
    "/placement/propose-zone-by-bl", "/placement/confirm-placement-by-bl",
    "/placement/initiate-return-procedure", "/placement/return-to-supplier",
    "/monitoring/simulate-sensor", "/monitoring/detect-anomalies", "/monitoring/confirm-relocation",
    "/monitoring/trigger-lux-anomaly", "/monitoring/temp-zone/extend", "/monitoring/temp-zone/resolve",
    "/monitoring/start-simulator", "/monitoring/stop-simulator", "/monitoring/alerts/X/resolve",
    "/sortie/kanban/select-bidons-fifo-by-kg", "/sortie/kanban/update-status",
    "/sortie/kanban/confirm-sortie", "/sortie/damage/report",
]
READS = [
    "/reception/bc-list", "/weighing/pending", "/weighing/history", "/placement/unplaced-by-bl",
    "/placement/placed-by-bl", "/placement/z07-non-conformes", "/placement/warehouse-status",
    "/placement/returns", "/monitoring/latest", "/monitoring/alerts", "/monitoring/temp-zone/status",
    "/monitoring/simulator-status", "/sortie/kanban/board", "/sortie/kanban/report",
    "/sortie/damage/list", "/dashboard/summary",
]


def test_toute_l_api_demande_une_connexion(client):
    """Every /api/v1 address except login answers 401 without a token"""
    checked = 0
    for path, operations in client.app.openapi()["paths"].items():
        if not path.startswith("/api/v1") or path.endswith("/auth/login"):
            continue
        for method in operations:
            response = client.request(method.upper(), path.replace("{", "").replace("}", ""), json={})
            assert response.status_code == 401, f"{method} {path} -> {response.status_code}"
            checked += 1
    assert checked > 40


@pytest.mark.parametrize("path", PURCHASING_ACTIONS)
def test_reception_reservee_aux_achats(login, path):
    assert "achats" in login("warehouse").post(path, code=403)["detail"]


@pytest.mark.parametrize("path", WAREHOUSE_ACTIONS)
def test_entrepot_reserve_au_magasin(login, path):
    assert "entrepôt" in login("purchasing").post(path, code=403)["detail"]


@pytest.mark.parametrize("role", ["warehouse", "purchasing", "admin"])
def test_consultation_ouverte_a_tous(login, role):
    user = login(role)
    for path in READS:
        user.get(path)


def test_connexion(client, api):
    assert api.get("/auth/me")["role"] == "admin"
    assert api.post("/auth/refresh")["expires_in"] == 8 * 3600
    bad = client.post("/api/v1/auth/login", json={"username": "admin", "password": "faux"})
    assert bad.status_code == 401 and "incorrect" in bad.json()["detail"]
    Api(client, "jeton-invente").get("/auth/me", code=401)
    api.post("/auth/logout")


def test_essais_de_connexion_limites(client):
    limiter.enabled = True
    codes = [
        client.post("/api/v1/auth/login", json={"username": "admin", "password": "faux"}).status_code
        for _ in range(12)
    ]
    assert codes[:10] == [401] * 10 and codes[10:] == [429] * 2


def test_mots_de_passe_chiffres(client):
    db = SessionLocal()
    hashes = [o.password_hash for o in db.query(OperatorModel)]
    db.close()
    assert len(hashes) == 3 and all(h.startswith("$2") for h in hashes)


def test_journal_des_actions(client, login):
    client.post("/api/v1/auth/login", json={"username": "admin", "password": "faux"})
    user = login("purchasing")
    user.post("/reception/create-bc", {"quantity_kg": 60, "date_souhaitee": "2026-06-15"})
    user.post("/reception/create-bc", {"quantity_kg": 60, "date_souhaitee": "pas une date"}, code=400)
    user.post("/auth/logout")
    db = SessionLocal()
    rows = db.query(AuditLogModel).order_by(AuditLogModel.timestamp).all()
    logs = [(a.action, a.username, a.status) for a in rows]
    details = " ".join(a.details or "" for a in rows)
    db.close()
    assert logs == [
        ("LOGIN_FAILED", "admin", "failure"), ("LOGIN", "purchasing", "success"),
        ("ACTION", "purchasing", "success"), ("ACTION", "purchasing", "failure"),
        ("LOGOUT", "purchasing", "success"),
    ]
    assert "faux" not in details  # jamais de mot de passe dans le journal


def test_erreurs_lisibles(client, api):
    assert "Quantité" in api.post(
        "/reception/create-bc", {"quantity_kg": -5, "date_souhaitee": "2026-06-15"}, code=422
    )["detail"]
    api.post("/reception/send-bc-to-supplier", {"commande_id": "CMD-X"}, code=404)
    api.post("/placement/propose-zone-by-bl", {"bl_id": "BL-X"}, code=404)
    api.get("/placement/qr-preview", code=404, bidon_id="BID-X")
    api.get("/adresse-inconnue", code=404)


def test_pages_du_site(client):
    for path in ("/", "/login", "/app.js", "/styles.css", "/health"):
        assert client.get(path).status_code == 200
    assert client.get("/absent.js").status_code == 404
    assert "sqlalchemy" not in client.get("/%2e%2e/%2e%2e/%2e%2e/requirements.txt").text
