"""
Avancement d'une commande

L'état d'une commande est toujours recalculé à partir de l'état de ses bidons.
Il n'y a donc qu'un seul endroit où l'état d'une commande change, et il ne peut
pas être en désaccord avec les bidons.
"""

from datetime import datetime

from src.shared.constants import BidonStatus, CommandeStatus, PLACEABLE_STATUSES

WAITING_RETURN = (BidonStatus.NON_CONFORMING, BidonStatus.NON_CONFORMING_PENDING_RETURN)


def compute_status(bidons: list) -> CommandeStatus:
    """Deduce the order status from its bidons"""
    weighed = [b for b in bidons if b.is_weighed]
    if not weighed:
        return CommandeStatus.PENDING_WEIGHING
    if len(weighed) < len(bidons):
        return CommandeStatus.WEIGHING_IN_PROGRESS
    
    def any_in(*statuses):
        return any(b.statut in statuses for b in bidons)
    
    placed_once = any(b.date_placement for b in bidons)
    if any_in(*PLACEABLE_STATUSES):
        return CommandeStatus.PLACEMENT_IN_PROGRESS if placed_once else CommandeStatus.PENDING_PLACEMENT
    if any_in(BidonStatus.IN_STOCK):
        return CommandeStatus.IN_STOCK
    if any_in(*WAITING_RETURN):
        # Il reste des bidons non conformes à renvoyer au fournisseur
        return CommandeStatus.IN_STOCK if placed_once else CommandeStatus.PENDING_PLACEMENT
    if any_in(BidonStatus.EXITED):
        return CommandeStatus.EXITED
    return CommandeStatus.COMPLETE  # tout a été renvoyé ou déclaré endommagé


def refresh_commande(commande_repo, bidon_repo, commande_id: str):
    """Recompute and save status, quantities and dates of an order"""
    commande = commande_repo.get_by_id(commande_id) if commande_id else None
    if not commande or commande.statut == CommandeStatus.CANCELLED:
        return commande
    bidons = bidon_repo.find_by_commande(commande_id)
    if not bidons:
        return commande
    
    def kg(items):
        return round(sum(b.poids_reel_kg or b.poids_declare_kg for b in items), 2)
    
    exited = [b for b in bidons if b.statut == BidonStatus.EXITED or b.date_sortie]
    weighings = [b.date_pesee for b in bidons if b.date_pesee]
    placements = [b.date_placement for b in bidons if b.date_placement]
    status = compute_status(bidons)
    
    commande._statut = status
    commande._bl_reference = bidons[0].bl_id
    commande._qty_received_bidons, commande._qty_received_kg = len(bidons), kg(bidons)
    commande._qty_exited_bidons, commande._qty_exited_kg = len(exited), kg(exited)
    commande._date_pesee_start = min(weighings, default=None)
    commande._date_pesee_end = max(weighings, default=None) if len(weighings) == len(bidons) else None
    commande._date_placement_start = min(placements, default=None)
    placement_done = placements and status not in (
        CommandeStatus.PENDING_PLACEMENT, CommandeStatus.PLACEMENT_IN_PROGRESS,
        CommandeStatus.WEIGHING_IN_PROGRESS
    )
    commande._date_placement_end = max(placements) if placement_done else None
    if status in (CommandeStatus.EXITED, CommandeStatus.COMPLETE):
        commande._date_completion = commande._date_completion or datetime.now()
    else:
        commande._date_completion = None
    return commande_repo.save(commande)