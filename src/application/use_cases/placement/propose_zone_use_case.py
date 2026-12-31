"""
Use Case: Propose Zone

Placement Workflow - Phase 1

Flow:
1. Get all CONFORMING bidons from commande
2. Call ZoneAllocator service to find best zone (or a split over several zones)
3. Create Proposal for zone assignment
4. Operator must confirm zone
"""

from uuid import uuid4

from src.application.services.placement import build_plan, waiting_placement
from src.domain.entities.proposal import Proposal
from src.domain.events.all_events import PlacementProposalCreatedEvent
from src.domain.services.zone_allocator import ZoneAllocator
from src.shared.constants import ProposalType
from src.shared.exceptions import CommandeNotFoundError, InvalidStatusError


def describe_zones(zones: list) -> list:
    """Storage zones for the choice list, best first"""
    return [
        {
            "zone_id": z.zone_id,
            "available_capacity": z.available_capacity,
            "occupancy": z.occupancy,
            "current_occupancy": z.occupancy,
            "priority": ZoneAllocator.get_zone_priority(z.zone_id)
        }
        for z in ZoneAllocator.sort_zones(zones)
    ]


class ProposeZoneUseCase:
    """Propose best zone for bidon placement"""
    
    def __init__(self, bidon_repo, zone_repo, proposal_repo, commande_repo, event_bus):
        self.bidon_repo = bidon_repo
        self.zone_repo = zone_repo
        self.proposal_repo = proposal_repo
        self.commande_repo = commande_repo
        self.event_bus = event_bus
    
    def execute(self, commande_id: str) -> dict:
        """
        Propose zone for bidons from this commande
        
        Returns:
            dict with proposal_id, proposed_zone, allocation, zones_available
        """
        if not self.commande_repo.get_by_id(commande_id):
            raise CommandeNotFoundError(f"Commande {commande_id} introuvable")
        
        bidons = waiting_placement(self.bidon_repo.find_by_commande(commande_id))
        if not bidons:
            raise InvalidStatusError(f"Aucun bidon conforme à ranger pour la commande {commande_id}")
        return self.propose_for(bidons, commande_id=commande_id)
    
    def propose_for(self, bidons: list, commande_id: str = None, bl_id: str = None) -> dict:
        """Create the proposal for a group of bidons"""
        zones = self.zone_repo.get_all_zones()
        plan = build_plan(self.zone_repo, len(bidons), None, allow_split=True)
        allocation = [{"zone_id": z, "bidon_count": n} for z, n in plan]
        best = next(z for z in zones if z.zone_id == plan[0][0])
        label = " + ".join(f"{z} ({n})" for z, n in plan)
        
        proposal = Proposal(
            proposal_id=f"PROP-{uuid4().hex[:8].upper()}",
            proposal_type=ProposalType.ZONE_PLACEMENT,
            context={
                "commande_id": commande_id or bidons[0].cmd_id,
                "bl_id": bl_id,
                "proposed_zone": best.zone_id,
                "allocation": allocation,
                "bidon_count": len(bidons)
            },
            description=f"Ranger {len(bidons)} bidon(s) : {label}"
        )
        self.proposal_repo.save(proposal)
        self.event_bus.publish(PlacementProposalCreatedEvent(
            proposal_id=proposal.proposal_id,
            commande_id=commande_id or bidons[0].cmd_id,
            suggested_zone=best.zone_id
        ))
        
        return {
            "proposal_id": proposal.proposal_id,
            "commande_id": commande_id or bidons[0].cmd_id,
            "bl_id": bl_id or bidons[0].bl_id,
            "bidon_count": len(bidons),
            "total_weight_real": round(sum(b.poids_reel_kg or 0 for b in bidons), 2),
            "proposed_zone": best.zone_id,
            "proposed_zone_capacity": best.available_capacity,
            "zone_available_places": best.available_capacity,
            "zone_occupancy_before": best.occupancy,
            "zone_occupancy_after": best.occupancy + plan[0][1],
            "split": len(plan) > 1,
            "allocation": allocation,
            "zones_available": describe_zones(zones),
            "message": proposal.description,
            "awaiting_operator": True
        }