"""
Use Case: Confirm Placement

Placement Workflow - Phase 2

Flow:
1. Operator confirms or overrides zone
2. Update all CONFORMING bidons with zone_id
3. Mark bidons as IN_STOCK
4. Update commande status
5. Publish event
"""

from datetime import datetime

from src.application.services.placement import build_plan, place_bidons, waiting_placement
from src.domain.events.all_events import PlacementConfirmedEvent
from src.shared.constants import ProposalType
from src.shared.exceptions import InvalidStatusError, ProposalNotFoundError


class ConfirmPlacementUseCase:
    """Operator confirms zone assignment for bidons"""
    
    def __init__(self, bidon_repo, zone_repo, proposal_repo, commande_repo, event_bus):
        self.bidon_repo = bidon_repo
        self.zone_repo = zone_repo
        self.proposal_repo = proposal_repo
        self.commande_repo = commande_repo
        self.event_bus = event_bus
    
    def execute(
        self,
        proposal_id: str,
        zone_id: str | None = None,
        operator_override: bool = False,
        operator_id: str = "SYSTEM"
    ) -> dict:
        """
        Operator confirms zone assignment
        
        Args:
            proposal_id: Placement proposal to confirm
            zone_id: Zone to use (if None, use proposed zone)
            operator_override: True if operator overriding proposed zone
        """
        proposal = self.proposal_repo.get_by_id(proposal_id)
        if not proposal or proposal.proposal_type != ProposalType.ZONE_PLACEMENT:
            raise ProposalNotFoundError(f"Proposition {proposal_id} introuvable")
        
        context = proposal.context
        commande_id = context.get("commande_id")
        source = (
            self.bidon_repo.find_by_bl(context["bl_id"]) if context.get("bl_id")
            else self.bidon_repo.find_by_commande(commande_id)
        )
        bidons = waiting_placement(source)
        if not bidons:
            raise InvalidStatusError("Aucun bidon conforme à ranger pour cette proposition")
        
        # Place libre recalculée maintenant : elle a pu changer depuis la proposition
        plan = build_plan(self.zone_repo, len(bidons), zone_id, allow_split=False)
        proposal.confirm(operator_id)
        if operator_override and zone_id:
            proposal.comment = f"Zone choisie par l'opérateur : {zone_id}"
        place_bidons(
            self.bidon_repo, self.zone_repo, self.commande_repo, bidons, plan, operator_id
        )
        self.proposal_repo.save(proposal)
        
        for target, count in plan:
            self.event_bus.publish(PlacementConfirmedEvent(
                commande_id=commande_id, zone_id=target, bidons_assigned=count,
                operator_id=operator_id, timestamp=datetime.now()
            ))
        
        zone = self.zone_repo.get_by_id(plan[0][0])
        commande = self.commande_repo.get_by_id(commande_id)
        return {
            "proposal_id": proposal_id,
            "commande_id": commande_id,
            "zone_id": zone.zone_id,
            "allocation": [{"zone_id": z, "bidon_count": n} for z, n in plan],
            "bidon_count_placed": len(bidons),
            "zone_occupancy_after": zone.occupancy,
            "zone_capacity": zone.total_capacity,
            "commande_status": commande.statut.value if commande else None
        }