"""
Move Non-Conformes to Z07 Use Case

After weighing, move all NON_CONFORMING bidons to Z07 (red zone)
with status NON_CONFORMING_PENDING_RETURN, and keep a tracking line for each.
"""

from datetime import datetime

from src.application.services.commande_progress import refresh_commande
from src.shared.constants import BidonStatus, RED_ZONE_ID
from src.shared.exceptions import ZoneNotFoundError


class MoveNonConformesToZ07UseCase:
    """Move all non-conformes to Z07 red zone"""
    
    def __init__(self, bidon_repo, zone_repo, commande_repo, tracking_repo, operator_id: str = "SYSTEM"):
        self.bidon_repo = bidon_repo
        self.zone_repo = zone_repo
        self.commande_repo = commande_repo
        self.tracking_repo = tracking_repo
        self.operator_id = operator_id
    
    def execute(self) -> dict:
        """
        Returns:
            dict with non_conformes_count, moved_bidons, z07_new_occupancy, z07_total_weight
        """
        if not self.zone_repo.get_by_id(RED_ZONE_ID):
            raise ZoneNotFoundError("La zone rouge Z07 n'existe pas")
        
        bidons = self.bidon_repo.find_by_status(BidonStatus.NON_CONFORMING)
        now = datetime.now()
        for bidon in bidons:
            bidon._zone_id = RED_ZONE_ID
            bidon._statut = BidonStatus.NON_CONFORMING_PENDING_RETURN
            bidon._placement_operator_id = self.operator_id
            bidon._placement_timestamp = now
            self.bidon_repo.stage(bidon)
        self.tracking_repo.track(bidons, self.operator_id)  # commit de l'ensemble
        
        self.zone_repo.recount(RED_ZONE_ID)
        for commande_id in {b.cmd_id for b in bidons}:
            refresh_commande(self.commande_repo, self.bidon_repo, commande_id)
        z07 = self.zone_repo.get_by_id(RED_ZONE_ID)
        
        return {
            "success": True,
            "message": (
                f"{len(bidons)} bidon(s) non conforme(s) déplacé(s) en zone rouge Z07"
                if bidons else "Aucun bidon non conforme à déplacer"
            ),
            "non_conformes_count": len(bidons),
            "moved_bidons": [
                {
                    "bidon_id": b.bidon_id,
                    "bl_id": b.bl_id,
                    "bc_id": b.bc_id,
                    "poids_reel": b.poids_reel_kg,
                    "status": b.statut.value
                }
                for b in bidons
            ],
            "z07_new_occupancy": z07.occupancy,
            "z07_total_weight": round(z07.total_weight_kg, 2)
        }