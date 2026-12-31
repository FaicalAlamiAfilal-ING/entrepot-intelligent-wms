"""
ResolveTempZoneUseCase - End of the shelter period: the bidons of Z00 go back to
their original zone (or to other zones if it was filled in the meantime), and the
alert is closed.
"""

from src.application.services.placement import build_plan
from src.application.use_cases.monitoring.confirm_relocation_use_case import move_bidons
from src.shared.constants import BidonStatus, TEMP_ZONE_ID
from src.shared.exceptions import InvalidStatusError


class ResolveTempZoneUseCase:
    def __init__(self, temp_state_repo, alert_repo, bidon_repo, zone_repo):
        self.temp_state_repo = temp_state_repo
        self.alert_repo = alert_repo
        self.bidon_repo = bidon_repo
        self.zone_repo = zone_repo
    
    def execute(self, operator_id: str = "SYSTEM") -> dict:
        state = self.temp_state_repo.get(TEMP_ZONE_ID)
        if not state or state.temp_status != "ACTIVE":
            raise InvalidStatusError("La zone temporaire Z00 n'est pas utilisée")
        
        bidons = self.bidon_repo.find_by_zone_and_status(TEMP_ZONE_ID, BidonStatus.IN_STOCK)
        plan = []
        if bidons:
            plan = build_plan(self.zone_repo, len(bidons), state.original_zone_id, allow_split=True)
            move_bidons(self.bidon_repo, self.zone_repo, bidons, plan)
        self.temp_state_repo.resolve(TEMP_ZONE_ID)
        
        label = ", ".join(f"{n} en {z}" for z, n in plan) or "aucun bidon à ramener"
        if state.created_for_alert_id:
            self.alert_repo.resolve(state.created_for_alert_id, operator_id, f"Retour de Z00 : {label}")
        return {
            "success": True,
            "temp_zone_id": TEMP_ZONE_ID,
            "returned_count": len(bidons),
            "allocation": [{"zone_id": z, "bidon_count": n} for z, n in plan],
            "alert_resolved": bool(state.created_for_alert_id),
            "message": f"Zone temporaire libérée : {label}"
        }