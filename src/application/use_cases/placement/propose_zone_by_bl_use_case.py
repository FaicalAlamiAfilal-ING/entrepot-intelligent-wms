"""
Propose Zone By BL Use Case

Placement Workflow - Phase 1 (Group-based)

Takes all unplaced CONFORMING bidons from a specific BL and suggests the best
zone for the entire group. If no single zone is big enough, the group is split.
"""

from src.application.services.placement import waiting_placement
from src.application.use_cases.placement.propose_zone_use_case import ProposeZoneUseCase
from src.shared.exceptions import InvalidStatusError, NotFoundError


class ProposeZoneByBLUseCase:
    """Propose best zone for all bidons from a specific BL"""
    
    def __init__(self, bidon_repo, zone_repo, proposal_repo, event_bus):
        self.bidon_repo = bidon_repo
        self.proposer = ProposeZoneUseCase(bidon_repo, zone_repo, proposal_repo, None, event_bus)
    
    def execute(self, bl_id: str) -> dict:
        """
        Returns:
            dict with proposal_id, bidon_count, proposed_zone, allocation, zones_available
        
        Raises:
            NotFoundError: unknown BL
            InvalidStatusError: nothing to place
            NoAvailableZoneError: warehouse full
        """
        all_bidons = self.bidon_repo.find_by_bl(bl_id)
        if not all_bidons:
            raise NotFoundError(f"Aucun bidon trouvé pour le BL {bl_id}")
        bidons = waiting_placement(all_bidons)
        if not bidons:
            raise InvalidStatusError(f"Aucun bidon conforme à ranger pour le BL {bl_id}")
        return {"success": True, **self.proposer.propose_for(bidons, bl_id=bl_id)}