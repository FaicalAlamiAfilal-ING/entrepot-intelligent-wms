"""
TriggerLuxAnomalyUseCase
- On-demand creation of a luminosity anomaly alert when luminosity exceeds threshold.
- Does nothing if the source zone has zero stock.
- Moves the bidons to the temporary zone Z00 for 3 minutes.
"""

from src.application.use_cases.monitoring.confirm_relocation_use_case import move_bidons
from src.application.use_cases.monitoring.detect_anomalies_use_case import DetectAnomaliesUseCase
from src.shared.constants import AlertType, BidonStatus, SENSOR_THRESHOLDS, TEMP_ZONE_ID
from src.shared.exceptions import InsufficientCapacityError, InvalidStatusError, ZoneNotFoundError


class TriggerLuxAnomalyUseCase:
    def __init__(self, zone_repo, alert_repo, temp_state_repo, sensor_repo, bidon_repo, event_bus):
        self.zone_repo = zone_repo
        self.alert_repo = alert_repo
        self.temp_state_repo = temp_state_repo
        self.bidon_repo = bidon_repo
        self.detector = DetectAnomaliesUseCase(zone_repo, alert_repo, sensor_repo, event_bus)
    
    def execute(self, zone_id: str, luminosity_lux: float = 750.0) -> dict:
        threshold = SENSOR_THRESHOLDS["luminosity"]["max"]
        zone = self.zone_repo.get_by_id(zone_id)
        if not zone:
            raise ZoneNotFoundError(f"Zone {zone_id} introuvable")
        if not zone.is_storage_zone:
            raise InvalidStatusError(f"La zone {zone_id} n'a pas de capteurs")
        
        state = self.temp_state_repo.get(TEMP_ZONE_ID)
        if state and state.temp_status == "ACTIVE":
            raise InvalidStatusError(
                f"La zone temporaire Z00 est déjà utilisée par les bidons de {state.original_zone_id}. "
                "Ramenez-les avant de déclencher une autre anomalie."
            )
        
        base = {"created": False, "zone_id": zone_id, "sensor_value": luminosity_lux, "threshold": threshold}
        bidons = self.bidon_repo.find_by_zone_and_status(zone_id, BidonStatus.IN_STOCK)
        if not bidons:
            return {**base, "reason": "no_stock_in_zone",
                    "message": f"La zone {zone_id} est vide : aucun bidon à protéger"}
        if luminosity_lux <= threshold:
            return {**base, "reason": "below_threshold",
                    "message": f"{luminosity_lux:g} lux ne dépasse pas le seuil de {threshold:g} lux"}
        
        temp_zone = self.zone_repo.get_by_id(TEMP_ZONE_ID)
        if not temp_zone or not temp_zone.has_capacity_for(len(bidons)):
            raise InsufficientCapacityError(f"La zone temporaire ne peut pas recevoir {len(bidons)} bidon(s)")
        
        self.detector.execute(zone_id, 20.5, 50.0, luminosity_lux)
        alert = self.alert_repo.find_open_for(zone_id, AlertType.LUMINOSITY_TOO_HIGH)
        state = self.temp_state_repo.create_or_reset(
            zone_id=TEMP_ZONE_ID, original_zone_id=zone_id, created_for_alert_id=alert.alert_id
        )
        move_bidons(self.bidon_repo, self.zone_repo, bidons, [(TEMP_ZONE_ID, len(bidons))])
        
        return {
            **base,
            "created": True,
            "alert_id": alert.alert_id,
            "temp_zone_id": TEMP_ZONE_ID,
            "expires_at": state.expires_at.isoformat(),
            "extensions_used": state.extensions_used,
            "extensions_limit": state.extensions_limit,
            "bidon_count": len(bidons),
            "moved_bidon_ids": [b.bidon_id for b in bidons],
            "message": f"{len(bidons)} bidon(s) de {zone_id} mis à l'abri en zone temporaire Z00"
        }