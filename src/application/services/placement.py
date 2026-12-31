"""Rangement d'un groupe de bidons dans une ou plusieurs zones"""

from datetime import datetime
from typing import List, Optional

from src.application.services.commande_progress import refresh_commande
from src.application.services.qr_codes import save_qr
from src.domain.services.zone_allocator import ZoneAllocator
from src.shared.constants import PLACEABLE_STATUSES
from src.shared.exceptions import InsufficientCapacityError, InvalidStatusError, ZoneNotFoundError


def waiting_placement(bidons: list) -> list:
    """Accepted bidons that are not stored yet"""
    return [b for b in bidons if b.statut in PLACEABLE_STATUSES and b.zone_id is None]


def build_plan(zone_repo, count: int, zone_id: Optional[str], allow_split: bool) -> list:
    """
    Décide où ranger `count` bidons.
    
    - sans zone_id : meilleure zone, ou plusieurs zones si aucune ne suffit ;
    - avec zone_id : cette zone, complétée par d'autres si allow_split.
    """
    zones = zone_repo.get_all_zones()
    if not zone_id:
        return ZoneAllocator.plan_allocation(count, zones)
    
    zone = next((z for z in zones if z.zone_id == zone_id), None)
    if not zone:
        raise ZoneNotFoundError(f"Zone {zone_id} introuvable")
    if not zone.is_storage_zone:
        raise InvalidStatusError(f"La zone {zone_id} n'est pas une zone de stockage")
    if not zone.has_capacity_for(count) and not allow_split:
        raise InsufficientCapacityError(
            f"La zone {zone_id} n'a que {max(0, zone.places_libres)} place(s) libre(s) "
            f"pour {count} bidon(s)"
        )
    return ZoneAllocator.plan_allocation(count, zones, first_zone_id=zone_id)


def place_bidons(
    bidon_repo, zone_repo, commande_repo, bidons: List, plan: list, operator_id: str,
    timestamp: datetime = None
) -> datetime:
    """Store the bidons following the plan, with their QR codes, in a single transaction"""
    timestamp = timestamp or datetime.now()
    queue = sorted(bidons, key=lambda b: b.bidon_id)
    try:
        for zone_id, count in plan:
            batch, queue = queue[:count], queue[count:]
            for bidon in batch:
                bidon.date_placement = bidon.date_placement or timestamp
                bidon.assign_zone(zone_id)
                bidon._placement_operator_id = operator_id
                bidon._placement_timestamp = timestamp
                bidon.set_qr_code_path(save_qr(bidon, zone_id, timestamp))
                bidon_repo.stage(bidon)
        bidon_repo.session.commit()
    except Exception:
        bidon_repo.session.rollback()
        raise
    
    zone_repo.recount(*(zone_id for zone_id, _ in plan))
    for commande_id in {b.cmd_id for b in bidons}:
        refresh_commande(commande_repo, bidon_repo, commande_id)
    return timestamp