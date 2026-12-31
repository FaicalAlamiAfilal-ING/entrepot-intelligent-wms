"""
Use Case: Confirm Sortie

Sortie Workflow - Phase 3

Flow:
1. Operator confirms bidon selection
2. Mark bidons as EXITED
3. Update zone occupancy and orders
4. Publish event
"""

from src.application.services.commande_progress import refresh_commande
from src.application.use_cases.sortie.update_kanban_use_case import load_stock_bidons
from src.domain.events.all_events import SortieConfirmedEvent
from src.shared.exceptions import ProposalNotFoundError


class ConfirmSortieUseCase:
    """Operator confirms bidon exit"""
    
    def __init__(self, bidon_repo, zone_repo, commande_repo, proposal_repo, event_bus):
        self.bidon_repo = bidon_repo
        self.zone_repo = zone_repo
        self.commande_repo = commande_repo
        self.proposal_repo = proposal_repo
        self.event_bus = event_bus
    
    def execute_proposal(self, proposal_id: str, operator_id: str = "SYSTEM") -> dict:
        """Confirm the exit of the bidons listed in a FIFO proposal"""
        proposal = self.proposal_repo.get_by_id(proposal_id)
        if not proposal or not proposal.context.get("bidon_ids"):
            raise ProposalNotFoundError(f"Proposition {proposal_id} introuvable")
        proposal.confirm(operator_id)
        result = self.execute(proposal.context["bidon_ids"], operator_id, proposal.context.get("kanban_id"))
        self.proposal_repo.save(proposal)
        return {"proposal_id": proposal_id, **result}
    
    def execute(self, bidon_ids: list, operator_id: str = "SYSTEM", kanban_id: str = None) -> dict:
        """
        All bidons must be in stock: either all of them leave, or none.
        """
        bidons = load_stock_bidons(self.bidon_repo, bidon_ids)
        for bidon in bidons:
            bidon.mark_exited()
            bidon.sortie_operator_id = operator_id
            self.bidon_repo.stage(bidon)
        zones = sorted({b.last_zone_id for b in bidons})
        self.zone_repo.recount(*zones)  # flush + commit
        for commande_id in {b.cmd_id for b in bidons}:
            refresh_commande(self.commande_repo, self.bidon_repo, commande_id)
        
        total_kg = round(sum(b.poids_reel_kg or b.poids_declare_kg for b in bidons), 2)
        self.event_bus.publish(SortieConfirmedEvent(
            kanban_id=kanban_id, bidons_exited=len(bidons), total_kg=total_kg, operator_id=operator_id
        ))
        return {
            "success": True,
            "exited_count": len(bidons),
            "exited_kg": total_kg,
            "bidon_ids": [b.bidon_id for b in bidons],
            "zones_updated": zones,
            "operator_id": operator_id,
            "message": f"Sortie confirmée : {len(bidons)} bidon(s), {f'{total_kg:g}'.replace('.', ',')} kg"
        }