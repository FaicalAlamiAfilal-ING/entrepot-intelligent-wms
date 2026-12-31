"""
Use Case: Select Bidons FIFO

Sortie Workflow - Phase 2

Flow:
1. Get the requested quantity
2. Call FIFOSelector service to pick the oldest bidons
3. Create Proposal with selected bidons
4. Operator must confirm selection
"""

from uuid import uuid4

from src.domain.entities.proposal import Proposal
from src.domain.events.all_events import BidonSelectionProposedEvent
from src.domain.services.fifo_selector import FIFOSelector
from src.shared.constants import DEFAULT_BIDON_WEIGHT_KG, ProposalType
from src.shared.exceptions import InsufficientQuantityError


class SelectBidonsFIFOUseCase:
    """Select bidons using FIFO algorithm"""
    
    def __init__(self, bidon_repo, proposal_repo, event_bus):
        self.bidon_repo = bidon_repo
        self.proposal_repo = proposal_repo
        self.event_bus = event_bus
    
    def execute(self, kanban_id: str, bidon_count_needed: int) -> dict:
        """
        Args:
            kanban_id: Kanban request
            bidon_count_needed: Number of bidons to select
        """
        # Bidons already on the exit board are reserved
        available = [b for b in self.bidon_repo.find_conforme_in_stock() if not b.kanban_status]
        if len(available) < bidon_count_needed:
            raise InsufficientQuantityError(
                f"Stock insuffisant : {len(available)} bidon(s) disponible(s), "
                f"{bidon_count_needed} nécessaire(s)"
            )
        
        selected = FIFOSelector.select_bidons(
            bidon_count_needed * DEFAULT_BIDON_WEIGHT_KG, available
        )["selected_bidons"]
        ids = [b.bidon_id for b in selected]
        total_kg = round(sum(b.poids_reel_kg or b.poids_declare_kg for b in selected), 2)
        
        proposal = Proposal(
            proposal_id=f"PROP-{uuid4().hex[:8].upper()}",
            proposal_type=ProposalType.SORTIE_KANBAN,
            context={"kanban_id": kanban_id, "bidon_ids": ids, "total_kg": total_kg},
            description=f"Sortir {len(ids)} bidon(s), les plus anciens d'abord"
        )
        self.proposal_repo.save(proposal)
        self.event_bus.publish(BidonSelectionProposedEvent(
            kanban_id=kanban_id, bidons_selected=len(ids), total_kg=total_kg
        ))
        
        return {
            "proposal_id": proposal.proposal_id,
            "kanban_id": kanban_id,
            "bidon_count_selected": len(ids),
            "selected_bidon_ids": ids,
            "selected_bidons": selected,
            "total_kg": total_kg,
            "selection_method": "FIFO (le plus ancien d'abord)",
            "zones_represented": sorted({b.zone_id for b in selected}),
            "awaiting_operator": True
        }