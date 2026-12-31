"""
Return Procedure Use Case

The bidons waiting in the red zone Z07 are sent back to the supplier:
they leave Z07, become REJECTED and the return is written in return_procedures.
"""

from src.application.services.commande_progress import refresh_commande
from src.shared.constants import BidonStatus, RED_ZONE_ID
from src.shared.exceptions import NoNonConformesError


class InitiateReturnProcedureUseCase:
    """Send the bidons of Z07 back to the supplier"""
    
    def __init__(self, bidon_repo, zone_repo, commande_repo, tracking_repo):
        self.bidon_repo = bidon_repo
        self.zone_repo = zone_repo
        self.commande_repo = commande_repo
        self.tracking_repo = tracking_repo
    
    def execute(self, operator_id: str, bl_id: str = None, reason: str = None) -> dict:
        """
        Args:
            operator_id: Operator doing the action
            bl_id: Only this delivery (None = everything in Z07)
            reason: Free comment
        """
        bidons = [
            b for b in self.bidon_repo.find_by_status(BidonStatus.NON_CONFORMING_PENDING_RETURN)
            if bl_id is None or b.bl_id == bl_id
        ]
        if not bidons:
            raise NoNonConformesError("Aucun bidon en zone rouge Z07 à renvoyer")
        
        for bidon in bidons:
            bidon.reject()
            self.bidon_repo.stage(bidon)
        summary = (reason or "").strip() or "Poids hors tolérance (±2,5 %)"
        procedure_id = self.tracking_repo.close_return(bidons, operator_id, summary)
        
        self.zone_repo.recount(RED_ZONE_ID)
        for commande_id in {b.cmd_id for b in bidons}:
            refresh_commande(self.commande_repo, self.bidon_repo, commande_id)
        
        return {
            "success": True,
            "procedure_id": procedure_id,
            "returned_count": len(bidons),
            "bidon_ids": [b.bidon_id for b in bidons],
            "z07_total_count": self.zone_repo.get_occupancy(RED_ZONE_ID),
            "message": f"{len(bidons)} bidon(s) renvoyé(s) au fournisseur (retour {procedure_id})"
        }