"""Parcours complet par l'API : du bon de commande jusqu'à la sortie et au dommage"""

import io
import zipfile

from openpyxl import load_workbook

REASON = "Bidon percé par la fourche du chariot"


def test_parcours_complet(login):
    achats, depot = login("purchasing"), login("warehouse")

    # 1. Bon de commande : 290 kg -> 10 bidons entiers
    order = achats.post("/reception/create-bc", {"quantity_kg": 290, "date_souhaitee": "2026-06-15"})
    assert order["quantity_expected_kg"] == 300
    commande_id = order["commande_id"]
    assert [c["commande_id"] for c in achats.get("/reception/bc-list")] == [commande_id]

    # 2. Livraison simulée du fournisseur + bon de livraison Excel
    delivery = achats.post("/reception/send-bc-to-supplier", {"commande_id": commande_id})
    bl_id, bidons = delivery["bl_reference"], sorted(delivery["bidon_ids"])
    assert len(bidons) == 10
    excel = achats.get(delivery["download_url"].removeprefix("/api/v1"))
    text = [str(c.value) for row in load_workbook(io.BytesIO(excel.content)).active for c in row]
    assert bl_id in text and bidons[0] in text
    assert achats.get("/reception/bc-list") == []
    achats.post("/reception/send-bc-to-supplier", {"commande_id": commande_id}, code=400)

    # 3. Pesée : 2 bidons hors tolérance
    assert len(depot.get("/weighing/pending")) == 10
    depot.weigh(bidons, {bidons[0]: 28.0, bidons[1]: 32.0})
    assert depot.get("/weighing/pending") == []
    depot.post("/weighing/simulate-weight", {"bidon_id": bidons[2], "weight_kg": 30}, code=400)
    result = depot.post(f"/weighing/operator-confirm-results?commande_id={commande_id}", {})
    assert (result["conformes_count"], result["non_conformes_count"]) == (8, 2)

    # 4. Non conformes vers la zone rouge, puis retour au fournisseur
    moved = depot.post("/placement/initiate-return-procedure")
    assert moved["non_conformes_count"] == 2 and moved["z07_new_occupancy"] == 2
    assert depot.get("/placement/z07-non-conformes")["total_non_conformes"] == 2
    returned = depot.post("/placement/return-to-supplier", {"bl_id": bl_id})
    assert returned["returned_count"] == 2 and returned["z07_total_count"] == 0
    assert depot.get("/placement/returns")["items"][0]["procedure_id"] == returned["procedure_id"]
    depot.post("/placement/return-to-supplier", {}, code=400)

    # 5. Placement dans la meilleure zone, avec QR codes
    proposal = depot.post("/placement/propose-zone-by-bl", {"bl_id": bl_id})
    assert proposal["proposed_zone"] == "Z03" and proposal["split"] is False
    placed = depot.post("/placement/confirm-placement-by-bl", {
        "bl_id": bl_id, "zone_id": "Z03", "proposal_id": proposal["proposal_id"]
    })
    assert placed["placed_bidons_count"] == placed["qr_codes_generated"] == 8
    assert depot.zone("Z03")["bidon_count"] == 8
    archive = zipfile.ZipFile(io.BytesIO(depot.get("/placement/download-qr-codes", bl_id=bl_id).content))
    assert len(archive.namelist()) == 8
    qr = depot.get("/placement/qr-preview", bidon_id=bidons[2])
    assert qr["qr_code_data"].startswith("data:image/png") and bidons[2] in qr["qr_content"]

    # 6. Capteur trop chaud -> alerte -> relocalisation
    found = depot.post("/monitoring/detect-anomalies", {
        "zone_id": "Z03", "temperature_c": 26, "humidity_percent": 50, "luminosity_lux": 500
    })
    alert_id = found["alerts_created"][0]
    target = depot.get(f"/monitoring/alerts/{alert_id}/propose-target")
    assert target["proposed_zone"] == "Z06" and target["bidon_count"] == 8
    move = depot.post("/monitoring/confirm-relocation", {
        "alert_id": alert_id, "source_zone_id": "Z03", "target_zone_id": "Z06"
    })
    assert move["bidons_relocated"] == 8
    assert (depot.zone("Z03")["bidon_count"], depot.zone("Z06")["bidon_count"]) == (0, 8)
    assert depot.get("/monitoring/alerts")["count"] == 0

    # 7. Trop de lumière -> zone temporaire -> retour
    shelter = depot.post("/monitoring/trigger-lux-anomaly", {"zone_id": "Z06", "luminosity_lux": 800})
    assert shelter["created"] and shelter["bidon_count"] == 8
    assert depot.zone("Z06")["bidon_count"] == 0
    back = depot.post("/monitoring/temp-zone/resolve")
    assert back["returned_count"] == 8 and back["alert_resolved"]
    assert depot.zone("Z06")["bidon_count"] == 8

    # 8. FIFO -> tableau -> sortie (60 kg = 2 bidons)
    choice = depot.post("/sortie/kanban/select-bidons-fifo-by-kg", {"target_kg": 60})
    ids = choice["selected_bidon_ids"]
    assert len(ids) == 2
    for status in ("pending_exit", "in_preparation"):
        depot.post("/sortie/kanban/update-status", {"bidon_ids": ids, "new_status": status})
        board = depot.get("/sortie/kanban/board")
        assert [b["bidon_id"] for b in board["columns"][status]] == ids
        assert len(board["available"]) == 6
    out = depot.post("/sortie/kanban/confirm-sortie", {"bidon_ids": ids})
    assert out["exited_count"] == 2 and out["operator_id"] == "OP-002"
    assert depot.zone("Z06")["bidon_count"] == 6
    assert depot.get("/sortie/kanban/report")["total"] == 2
    depot.post("/sortie/kanban/confirm-sortie", {"bidon_ids": ids}, code=400)

    # 9. Dommages : un bidon en stock, un bidon déjà sorti
    in_stock = next(b["bidon_id"] for b in depot.get("/sortie/kanban/board")["available"])
    damage = depot.post("/sortie/damage/report", {"bidon_id": in_stock, "damage_reason": REASON})
    assert damage["zone_id"] == "Z06" and depot.zone("Z06")["bidon_count"] == 5
    depot.post("/sortie/damage/report", {"bidon_id": ids[0], "damage_reason": REASON})
    assert depot.get("/sortie/damage/list")["total"] == 2
    steps = [s["step"] for s in depot.get("/sortie/damage/history", bidon_id=ids[0])["steps"]]
    assert steps == ["Livré", "Pesé", "Rangé", "Sorti", "Endommagé"]

    # 10. Tableau de bord : les mêmes chiffres
    summary = depot.get("/dashboard/summary")
    assert summary["kpi"]["stock_count"] == 5
    assert summary["kpi"]["exits_today"] == 2
    assert summary["kpi"]["damaged_count"] == 2
    assert (summary["damages"]["in_warehouse"], summary["damages"]["after_exit"]) == (1, 1)
    assert sum(d["count"] for d in summary["damages"]["trend"]) == 2
    assert {"weighing", "reception", "placement", "sortie", "damage", "alert"} == {
        line["type"] for line in summary["activity"]
    }


def test_saisie_manuelle_d_une_livraison(api):
    order = api.post("/reception/create-bc", {"quantity_kg": 60, "date_souhaitee": "2026-06-15"})
    body = {
        "commande_id": order["commande_id"], "bl_date": "2026-06-20",
        "bidons_data": [{"poids_declare_kg": 30}, {"poids_declare_kg": 30}]
    }
    check = api.post("/reception/validate-bl", body)
    assert check["date_validation"]["status"] == "late" and check["bidon_validation"]["match"]
    assert api.get("/weighing/pending") == []  # vérifier n'enregistre rien
    api.post("/reception/upload-bl", body)
    api.post("/reception/upload-bl", body, code=400)
    api.post("/reception/generate-bidons", {"commande_id": order["commande_id"]})
    assert len(api.get("/weighing/pending")) == 2


def test_modele_excel_de_bon_de_livraison(api):
    order = api.post("/reception/create-bc", {"quantity_kg": 60, "date_souhaitee": "2026-06-15"})
    template = api.post("/reception/generate-bl-excel", {"commande_id": order["commande_id"]})
    assert api.get(template["download_url"].removeprefix("/api/v1")).content[:2] == b"PK"
    api.get("/reception/download-bl/absent.xlsx", code=404)


def test_placement_par_proposition(api):
    commande_id, _, bidons = api.deliver(60)
    api.weigh(bidons)
    proposal = api.post("/placement/propose-zone", {"commande_id": commande_id})
    done = api.post("/placement/confirm-placement", {"proposal_id": proposal["proposal_id"]})
    assert done["bidon_count_placed"] == 2 and done["zone_id"] == "Z03"
    api.post("/placement/confirm-placement", {"proposal_id": proposal["proposal_id"]}, code=400)
    assert api.post("/placement/update-occupancy", {"zone_id": "Z03"})["occupancy_after"] == 2


def test_proposition_de_conformite_et_decision_manuelle(api):
    _, _, bidons = api.deliver(90)
    api.weigh(bidons, {b: 28.5 for b in bidons})

    proposal = api.post("/weighing/propose-conformity", {"bidon_id": bidons[0]})
    body = {"proposal_id": proposal["proposal_id"], "operator_choice": "C"}
    api.post("/weighing/confirm-weighing", {**body, "override_comment": "trop court"}, code=400)
    accepted = api.post("/weighing/confirm-weighing", {
        **body, "override_comment": "Repesé deux fois sur une autre balance"
    })
    assert accepted["final_status"] == "conforming"

    api.post("/weighing/override", {"bidon_id": bidons[1], "status": "conforming", "reason": "court"}, code=422)
    api.post("/weighing/override", {
        "bidon_id": bidons[1], "status": "conforming", "reason": "Balance mal réglée ce matin, poids vérifié"
    })
    sources = {b["bidon_id"]: b["conformity_source"] for b in api.get("/weighing/history")}
    assert sources[bidons[1]] == "validation_manuelle"
    assert api.post("/placement/initiate-return-procedure")["non_conformes_count"] == 1
