"""
GetTempZoneStatusUseCase - Returns current Z00 lifecycle status for the dashboard.
"""

from datetime import datetime

from src.shared.constants import TEMP_ZONE_ID


class GetTempZoneStatusUseCase:
    def __init__(self, temp_state_repo, bidon_repo):
        self.temp_state_repo = temp_state_repo
        self.bidon_repo = bidon_repo
    
    def execute(self) -> dict:
        state = self.temp_state_repo.get(TEMP_ZONE_ID)
        if not state:
            return {"exists": False, "is_active": False, "temp_zone_id": TEMP_ZONE_ID, "bidon_count": 0}
        
        active = state.temp_status == "ACTIVE"
        remaining = max(0, int((state.expires_at - datetime.now()).total_seconds())) if active else 0
        expired = active and remaining == 0
        return {
            "exists": True,
            "is_active": active,
            "expired": expired,
            "temp_zone_id": TEMP_ZONE_ID,
            "temp_status": state.temp_status,
            "original_zone_id": state.original_zone_id,
            "created_for_alert_id": state.created_for_alert_id,
            "bidon_count": self.bidon_repo.count_in_zone(TEMP_ZONE_ID),
            "expires_at": state.expires_at.isoformat(),
            "remaining_seconds": remaining,
            "extensions_used": state.extensions_used,
            "extensions_limit": state.extensions_limit,
            "limit_reached": state.extensions_used >= state.extensions_limit,
            "message": f"Temps écoulé : ramenez les bidons en {state.original_zone_id}" if expired else None
        }