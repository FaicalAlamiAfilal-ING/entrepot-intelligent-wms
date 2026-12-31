"""
Préparation des tests

Les tests utilisent toujours une base et un dossier de fichiers temporaires :
la vraie base (wms_database.db) n'est jamais ouverte.
"""

import os
import tempfile
from pathlib import Path

_folder = tempfile.TemporaryDirectory(prefix="wms_tests_", ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = f"sqlite:///{(Path(_folder.name) / 'test.db').as_posix()}"
os.environ["WMS_OUTPUT_DIR"] = _folder.name
os.environ["SECRET_KEY"] = "cle-utilisee-seulement-par-les-tests"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from scripts.seed_operators_with_passwords import DEMO_OPERATORS, seed_operators  # noqa: E402
from src.infrastructure.persistence.sqlalchemy import database  # noqa: E402
from src.infrastructure.reference_generator import ReferenceGenerator  # noqa: E402
from src.presentation.api.limiter import limiter  # noqa: E402
from src.presentation.api.main import app  # noqa: E402


class Api:
    """HTTP client connected with one account"""

    def __init__(self, client, token=None):
        self.client = client
        self.headers = {"Authorization": f"Bearer {token}"} if token else {}

    def get(self, path, code=200, **params):
        return self._check(self.client.get(f"/api/v1{path}", params=params, headers=self.headers), code)

    def post(self, path, body=None, code=200):
        return self._check(self.client.post(f"/api/v1{path}", json=body or {}, headers=self.headers), code)

    @staticmethod
    def _check(response, code):
        assert response.status_code == code, f"{response.status_code} : {response.text}"
        is_json = response.headers.get("content-type", "").startswith("application/json")
        return response.json() if is_json else response

    # Raccourcis du parcours -------------------------------------------------

    def deliver(self, kg=300, date="2026-06-15"):
        """Order + simulated delivery. Returns (commande_id, bl_reference, bidon_ids)"""
        order = self.post("/reception/create-bc", {"quantity_kg": kg, "date_souhaitee": date})
        delivery = self.post("/reception/send-bc-to-supplier", {"commande_id": order["commande_id"]})
        return order["commande_id"], delivery["bl_reference"], delivery["bidon_ids"]

    def weigh(self, bidon_ids, weights=None):
        for bidon_id in bidon_ids:
            self.post("/weighing/simulate-weight", {
                "bidon_id": bidon_id, "weight_kg": (weights or {}).get(bidon_id, 30.0)
            })

    def store(self, kg=300, zone=None, **options):
        """Full path up to storage. Returns the bidon ids"""
        _, bl_id, bidon_ids = self.deliver(kg)
        self.weigh(bidon_ids)
        self.post("/placement/confirm-placement-by-bl", {"bl_id": bl_id, "zone_id": zone, **options})
        return bidon_ids

    def zone(self, zone_id):
        return self.get("/placement/warehouse-status")["zones"][zone_id]


@pytest.fixture
def client():
    """Application with an empty database, its zones and the demo accounts"""
    database.drop_db()
    ReferenceGenerator.reset_counters()
    limiter.reset()
    limiter.enabled = False
    seed_operators()
    with TestClient(app) as test_client:
        yield test_client
    limiter.enabled = True


@pytest.fixture
def login(client):
    """login('warehouse') -> client connected with this role"""
    def _login(role):
        account = next(o for o in DEMO_OPERATORS if o["role"] == role)
        response = client.post("/api/v1/auth/login", json={
            "username": account["username"], "password": account["password"]
        })
        assert response.status_code == 200, response.text
        return Api(client, response.json()["access_token"])
    return _login


@pytest.fixture
def api(login):
    """Client connected as admin"""
    return login("admin")
