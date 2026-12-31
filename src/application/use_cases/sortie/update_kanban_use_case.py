"""
Use Case: Update Kanban

Moves bidons on the exit board: disponible -> à sortir -> en préparation.
The last step (sorti) is done by ConfirmSortieUseCase.
"""

from datetime import datetime

from src.shared.constants import BidonStatus, KanbanStep
from src.shared.exceptions import BidonNotFoundError, InvalidStatusError, ValidationError

AVAILABLE = "available"


def load_stock_bidons(bidon_repo, bidon_ids: list) -> list:
    """Bidons that can move on the board, or a clear error"""
    ids = list(dict.fromkeys(i.strip() for i in bidon_ids if i.strip()))
    if not ids:
        raise ValidationError("Aucun bidon sélectionné")
    bidons = {b.bidon_id: b for b in bidon_repo.find_by_ids(ids)}
    missing = [i for i in ids if i not in bidons]
    if missing:
        raise BidonNotFoundError(f"Bidon(s) introuvable(s) : {', '.join(missing)}")
    blocked = [i for i in ids if bidons[i].statut != BidonStatus.IN_STOCK]
    if blocked:
        raise InvalidStatusError(f"Bidon(s) qui ne sont plus en stock : {', '.join(blocked)}")
    return [bidons[i] for i in ids]


class UpdateKanbanUseCase:
    def __init__(self, bidon_repo):
        self.bidon_repo = bidon_repo
    
    def execute(self, bidon_ids: list, new_status: str) -> dict:
        if new_status not in (AVAILABLE, KanbanStep.PENDING_EXIT.value, KanbanStep.IN_PREPARATION.value):
            raise ValidationError(f"Étape inconnue : {new_status}")
        
        bidons = load_stock_bidons(self.bidon_repo, bidon_ids)
        if new_status == KanbanStep.IN_PREPARATION.value:
            skipped = [b.bidon_id for b in bidons if not b.kanban_status]
            if skipped:
                raise InvalidStatusError(
                    f"À mettre d'abord dans « À sortir » : {', '.join(skipped)}"
                )
        
        for bidon in bidons:
            bidon.kanban_status = None if new_status == AVAILABLE else new_status
            bidon.kanban_updated_at = datetime.now()
            self.bidon_repo.stage(bidon)
        self.bidon_repo.session.commit()
        
        label = {AVAILABLE: "retiré(s) du tableau", "pending_exit": "à sortir"}.get(new_status, "en préparation")
        return {
            "success": True,
            "updated_count": len(bidons),
            "new_status": new_status,
            "bidon_ids": [b.bidon_id for b in bidons],
            "message": f"{len(bidons)} bidon(s) {label}"
        }