"""Règles métier : poids, zones, FIFO, capteurs, zone temporaire"""

from datetime import datetime, timedelta

import pytest

from src.domain.entities.zone import Zone
from src.domain.services.anomaly_detector import AnomalyDetector
from src.domain.services.conformity_checker import ConformityChecker
from src.domain.services.fifo_selector import FIFOSelector
from src.domain.services.zone_allocator import ZoneAllocator
from src.infrastructure.bl_validator import BLValidator
from src.infrastructure.persistence.sqlalchemy.database import SessionLocal
from src.infrastructure.persistence.sqlalchemy.models import BidonModel, TempZoneStateModel
from src.shared.exceptions import NoAvailableZoneError


# ------------------------------------------------------------------ poids

@pytest.mark.parametrize("poids, conforme", [
    (29.24, False), (29.25, True), (30.0, True), (30.75, True), (30.76, False),
])
def test_tolerance_de_pesee(poids, conforme):
    assert ConformityChecker.check(poids, 30.0)["is_conforme"] is conforme


@pytest.mark.parametrize("poids, statut", [
    (29.24, "non_conforming"), (29.25, "conforming"), (30.75, "conforming"), (30.76, "non_conforming"),
])
def test_tolerance_appliquee_par_la_pesee(api, poids, statut):
    _, _, bidons = api.deliver(30)
    api.weigh(bidons, {bidons[0]: poids})
    assert api.get("/weighing/history")[0]["statut"] == statut


@pytest.mark.parametrize("kg, bidons", [(1, 1), (30, 1), (31, 2), (200, 7), (300, 10)])
def test_nombre_de_bidons_arrondi_vers_le_haut(kg, bidons):
    assert FIFOSelector.bidons_needed(kg) == bidons


@pytest.mark.parametrize("ecart, statut", [
    (-4, "very_early"), (-3, "on_time"), (0, "on_time"), (1, "on_time"), (2, "late"),
])
def test_date_de_livraison(ecart, statut):
    prevue = datetime(2026, 6, 15, 18, 0)
    livree = datetime(2026, 6, 15, 8, 0) + timedelta(days=ecart)
    assert BLValidator.validate_delivery_date(prevue, livree)["status"] == statut


# ------------------------------------------------------------------ zones

def zones(**occupancy):
    names = [f"Z0{n}" for n in range(8)]
    return [Zone(zone_id=z, occupancy=occupancy.get(z, 0)) for z in names]


def test_priorite_des_zones():
    order = [z.zone_id for z in ZoneAllocator.sort_zones(zones())]
    assert set(order[:2]) == {"Z03", "Z06"}
    assert set(order[2:4]) == {"Z02", "Z05"}
    assert set(order[4:]) == {"Z01", "Z04"}  # Z00 et Z07 jamais proposées


def test_repartition_sur_plusieurs_zones():
    plan = ZoneAllocator.plan_allocation(30, zones(Z01=95, Z02=95, Z03=90, Z04=95, Z05=95, Z06=95))
    assert sum(n for _, n in plan) == 30 and len(plan) > 1
    assert all(z not in ("Z00", "Z07") for z, _ in plan)


def test_entrepot_plein():
    with pytest.raises(NoAvailableZoneError):
        ZoneAllocator.plan_allocation(1, zones(**{f"Z0{n}": 100 for n in range(1, 7)}))


def test_livraison_plus_grande_qu_une_zone(api):
    _, bl_id, bidons = api.deliver(3300)  # 110 bidons
    api.weigh(bidons)
    proposal = api.post("/placement/propose-zone-by-bl", {"bl_id": bl_id})
    assert proposal["split"] and sum(a["bidon_count"] for a in proposal["allocation"]) == 110
    refused = api.post("/placement/confirm-placement-by-bl", {"bl_id": bl_id, "zone_id": "Z01"}, code=400)
    assert "place" in refused["detail"]
    done = api.post("/placement/confirm-placement-by-bl", {"bl_id": bl_id, "zone_id": "Z01", "allow_split": True})
    assert done["allocation"][0] == {"zone_id": "Z01", "bidon_count": 100}
    assert done["placed_bidons_count"] == 110
    assert api.zone("Z01")["bidon_count"] == 100


@pytest.mark.parametrize("zone", ["Z00", "Z07"])
def test_pas_de_placement_normal_en_zone_speciale(api, zone):
    _, bl_id, bidons = api.deliver(30)
    api.weigh(bidons)
    api.post("/placement/confirm-placement-by-bl", {"bl_id": bl_id, "zone_id": zone}, code=400)


# ------------------------------------------------------------------ FIFO

def backdate(bidon_ids, days):
    db = SessionLocal()
    when = datetime.now() - timedelta(days=days)
    db.query(BidonModel).filter(BidonModel.bidon_id.in_(bidon_ids)).update(
        {"date_placement": when, "placement_timestamp": when}, synchronize_session=False
    )
    db.commit()
    db.close()


def test_le_plus_ancien_sort_en_premier_meme_s_il_est_plus_loin(api):
    recent = api.store(60, zone="Z03")  # tout près de la sortie
    ancien = api.store(60, zone="Z01")  # loin, mais arrivé 5 jours avant
    backdate(ancien, 5)
    choice = api.post("/sortie/kanban/select-bidons-fifo-by-kg", {"target_kg": 90})
    assert set(choice["selected_bidon_ids"][:2]) == set(ancien)
    assert choice["selected_bidon_ids"][2] in recent


def test_a_date_egale_la_zone_la_plus_proche_d_abord(api):
    loin, proche = api.store(30, zone="Z01"), api.store(30, zone="Z03")
    db = SessionLocal()
    db.query(BidonModel).update({"date_placement": datetime(2026, 5, 1, 8, 0)})
    db.commit()
    db.close()
    choice = api.post("/sortie/kanban/select-bidons-fifo-by-kg", {"target_kg": 60})
    assert choice["selected_bidon_ids"] == proche + loin


def test_une_relocalisation_ne_change_pas_le_fifo(api):
    ancien, _ = api.store(30, zone="Z03"), api.store(30, zone="Z06")
    backdate(ancien, 3)
    alert = api.post("/monitoring/detect-anomalies", {
        "zone_id": "Z03", "temperature_c": 26, "humidity_percent": 50, "luminosity_lux": 500
    })["alerts_created"][0]
    api.post("/monitoring/confirm-relocation", {
        "alert_id": alert, "source_zone_id": "Z03", "target_zone_id": "Z01"
    })
    choice = api.post("/sortie/kanban/select-bidons-fifo-by-kg", {"target_kg": 30})
    assert choice["selected_bidon_ids"] == ancien


def test_bidons_du_tableau_reserves_et_stock_insuffisant(api):
    stock = api.store(60, zone="Z03")
    api.post("/sortie/kanban/update-status", {"bidon_ids": stock[:1], "new_status": "in_preparation"}, code=400)
    api.post("/sortie/kanban/update-status", {"bidon_ids": stock[:1], "new_status": "pending_exit"})
    refused = api.post("/sortie/kanban/select-bidons-fifo-by-kg", {"target_kg": 60}, code=400)
    assert "Stock insuffisant" in refused["detail"]
    api.post("/sortie/kanban/update-status", {"bidon_ids": stock[:1], "new_status": "available"})
    api.post("/sortie/kanban/select-bidons-fifo-by-kg", {"target_kg": 60})


# ------------------------------------------------------------------ capteurs

@pytest.mark.parametrize("t, h, lux, nombre", [
    (18, 45, 300, 0), (23, 55, 700, 0),
    (17.9, 50, 500, 1), (23.1, 50, 500, 1),
    (20, 44.9, 500, 1), (20, 55.1, 500, 1),
    (20, 50, 299, 1), (20, 50, 701, 1),
    (30, 60, 800, 3),
])
def test_seuils_des_capteurs(t, h, lux, nombre):
    assert len(AnomalyDetector.detect_anomalies("Z01", t, h, lux)) == nombre


def test_un_probleme_qui_dure_ne_cree_qu_une_alerte(api):
    body = {"zone_id": "Z02", "temperature_c": 25, "humidity_percent": 50, "luminosity_lux": 500}
    first = api.post("/monitoring/detect-anomalies", body)
    second = api.post("/monitoring/detect-anomalies", {**body, "temperature_c": 27})
    assert second["alerts_created"] == [] and second["alerts_updated"] == first["alerts_created"]
    alerts = api.get("/monitoring/alerts")["alerts"]
    assert len(alerts) == 1 and alerts[0]["sensor_value"] == 27
    alert_id = alerts[0]["alert_id"]
    api.get(f"/monitoring/alerts/{alert_id}/propose-target", code=400)  # zone vide
    api.post(f"/monitoring/alerts/{alert_id}/resolve", {"note": "Climatisation réparée"})
    api.post(f"/monitoring/alerts/{alert_id}/resolve", {}, code=400)
    assert api.get("/monitoring/alerts", active_only=False)["alerts"][0]["status"] == "resolved"


def test_mesure_simulee_gardee_dans_l_historique(api):
    reading = api.post("/monitoring/simulate-sensor", {"zone_id": "Z01"})
    api.post("/monitoring/detect-anomalies", {
        "zone_id": "Z01", "temperature_c": reading["temperature_c"],
        "humidity_percent": reading["humidity_percent"], "luminosity_lux": reading["luminosity_lux"],
        "reading_id": reading["reading_id"]
    })
    assert api.get("/monitoring/history", zone_id="Z01")["count"] == 1  # pas de doublon
    api.post("/monitoring/simulate-sensor", {"zone_id": "Z07"}, code=400)
    api.post("/monitoring/simulate-sensor", {"zone_id": "Z99"}, code=404)


def test_simulateur_automatique(api):
    assert api.post("/monitoring/start-simulator", {"interval": 5})["success"]
    assert not api.post("/monitoring/start-simulator", {"interval": 5})["success"]
    assert api.get("/monitoring/simulator-status")["running"]
    assert api.post("/monitoring/stop-simulator")["success"]
    assert not api.get("/monitoring/simulator-status")["running"]
    assert api.get("/monitoring/history", zone_id="Z06")["count"] >= 1


@pytest.mark.parametrize("target, code", [("Z03", 400), ("Z07", 400), ("Z99", 404)])
def test_relocalisations_refusees(api, target, code):
    api.store(30, zone="Z03")
    alert = api.post("/monitoring/detect-anomalies", {
        "zone_id": "Z03", "temperature_c": 26, "humidity_percent": 50, "luminosity_lux": 500
    })["alerts_created"][0]
    api.post("/monitoring/confirm-relocation", {
        "alert_id": alert, "source_zone_id": "Z03", "target_zone_id": target
    }, code=code)
    assert api.zone("Z03")["bidon_count"] == 1


# ------------------------------------------------------------------ zone temporaire

def test_zone_temporaire_deux_prolongations_maximum(api):
    api.store(60, zone="Z03")
    api.post("/monitoring/trigger-lux-anomaly", {"zone_id": "Z03", "luminosity_lux": 800})
    status = api.get("/monitoring/temp-zone/status")
    assert status["is_active"] and 170 <= status["remaining_seconds"] <= 180
    api.post("/monitoring/trigger-lux-anomaly", {"zone_id": "Z03", "luminosity_lux": 800}, code=400)
    api.post("/monitoring/temp-zone/extend")
    assert 280 <= api.post("/monitoring/temp-zone/extend")["remaining_seconds"] <= 300
    api.post("/monitoring/temp-zone/extend", code=400)
    api.post("/monitoring/temp-zone/resolve")
    api.post("/monitoring/temp-zone/resolve", code=400)


def test_zone_temporaire_expiree_puis_retour_quand_la_zone_est_pleine(api):
    api.store(60, zone="Z03")
    api.post("/monitoring/trigger-lux-anomaly", {"zone_id": "Z03", "luminosity_lux": 800})
    db = SessionLocal()
    db.query(TempZoneStateModel).update({"expires_at": datetime.now() - timedelta(minutes=1)})
    db.commit()
    db.close()
    status = api.get("/monitoring/temp-zone/status")
    assert status["expired"] and status["bidon_count"] == 2

    api.store(2970, zone="Z03")  # 99 bidons : il ne reste qu'une place
    back = api.post("/monitoring/temp-zone/resolve")
    assert back["returned_count"] == 2 and len(back["allocation"]) == 2
    assert api.zone("Z03")["bidon_count"] == 100


def test_lumiere_dans_une_zone_vide(api):
    result = api.post("/monitoring/trigger-lux-anomaly", {"zone_id": "Z01", "luminosity_lux": 800})
    assert result["created"] is False and "vide" in result["message"]


# ------------------------------------------------------------------ sorties et dommages

def test_sortie_tout_ou_rien(api):
    stock = api.store(60, zone="Z03")
    api.post("/sortie/kanban/confirm-sortie", {"bidon_ids": [stock[0], "BID-INCONNU"]}, code=404)
    assert api.zone("Z03")["bidon_count"] == 2


def test_dommage_raison_obligatoire(api):
    stock = api.store(30, zone="Z03")
    api.post("/sortie/damage/report", {"bidon_id": stock[0], "damage_reason": "court"}, code=422)
    api.post("/sortie/damage/report", {"bidon_id": "BID-INCONNU", "damage_reason": "x" * 25}, code=404)
    api.post("/sortie/damage/report", {"bidon_id": stock[0], "damage_reason": "x" * 25})
    api.post("/sortie/damage/report", {"bidon_id": stock[0], "damage_reason": "x" * 25}, code=400)


def test_tableau_de_bord_vide(api):
    summary = api.get("/dashboard/summary")
    assert summary["kpi"]["stock_count"] == 0
    assert summary["kpi"]["conformity_percent"] is None
    assert summary["activity"] == []
