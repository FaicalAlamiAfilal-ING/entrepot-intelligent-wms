"""
ExtendTempZoneUseCase - Adds +1 minute to Z00 timebox up to the limit (2 times).
"""

from src.application.use_cases.monitoring.get_temp_zone_status_use_case import GetTempZoneStatusUseCase
from src.shared.constants import TEMP_ZONE_ID
from src.shared.exceptions import InvalidStatusError


class ExtendTempZoneUseCase:
    def __init__(self, temp_state_repo, bidon_repo):
        self.temp_state_repo = temp_state_repo
        self.status = GetTempZoneStatusUseCase(temp_state_repo, bidon_repo)
    
    def execute(self) -> dict:
        state = self.temp_state_repo.get(TEMP_ZONE_ID)
        if not state or state.temp_status != "ACTIVE":
            raise InvalidStatusError("La zone temporaire Z00 n'est pas utilisée")
        if state.extensions_used >= state.extensions_limit:
            raise InvalidStatusError(
                f"Limite de {state.extensions_limit} prolongations atteinte : "
                f"ramenez les bidons en {state.original_zone_id}"
            )
        self.temp_state_repo.extend(TEMP_ZONE_ID)
        return {"success": True, **self.status.execute(), "message": "Une minute ajoutée"}