"""
Confirm Placement By BL Use Case

Placement Workflow - Phase 2 (Confirmation & QR Generation)

Operator confirms zone choice (or overrides with different zone)
All bidons from BL are placed in the confirmed zone; if it is too small and the
operator accepted it, the rest goes to the next best zones.
A QR code is generated for each bidon with placement metadata.
"""

from src.application.services.placement import build_plan, place_bidons, waiting_placement
from src.domain.events.all_events import PlacementConfirmedEvent
from src.shared.exceptions import InvalidStatusError


class ConfirmPlacementByBLUseCase:
    """Confirm zone for BL bidons, place them, generate QR codes"""
    
    def __init__(
        self, bidon_repo, zone_repo, commande_repo, proposal_repo,
        operator_id: str = "SYSTEM", event_bus=None
    ):
        self.bidon_repo = bidon_repo
        self.zone_repo = zone_repo
        self.commande_repo = commande_repo
        self.proposal_repo = proposal_repo
        self.operator_id = operator_id
        self.event_bus = event_bus
    
    def execute(
        self,
        bl_id: str,
        confirmed_zone_id: str = None,
        proposal_id: str = None,
        allow_split: bool = False
    ) -> dict:
        """
        Args:
            bl_id: BL reference (e.g., 'BL-2026-0001')
            confirmed_zone_id: Zone chosen by operator (None = best zone(s))
            proposal_id: Optional proposal ID from suggestion phase
            allow_split: True to use other zones when the chosen one is too small
        """
        bidons = waiting_placement(self.bidon_repo.find_by_bl(bl_id))
        if not bidons:
            raise InvalidStatusError(f"Aucun bidon conforme à ranger pour le BL {bl_id}")
        
        plan = build_plan(self.zone_repo, len(bidons), confirmed_zone_id, allow_split)
        timestamp = place_bidons(
            self.bidon_repo, self.zone_repo, self.commande_repo, bidons, plan, self.operator_id
        )
        
        proposal = self.proposal_repo.get_by_id(proposal_id) if proposal_id else None
        if proposal and proposal.is_pending() and proposal.context.get("bl_id") == bl_id:
            proposal.confirm(self.operator_id)
            self.proposal_repo.save(proposal)
        if self.event_bus:
            for zone_id, count in plan:
                self.event_bus.publish(PlacementConfirmedEvent(
                    commande_id=bidons[0].cmd_id, zone_id=zone_id, bidons_assigned=count,
                    operator_id=self.operator_id
                ))
        
        placed = self.bidon_repo.find_by_ids([b.bidon_id for b in bidons])
        zone = self.zone_repo.get_by_id(plan[0][0])
        label = ", ".join(f"{count} en {zone_id}" for zone_id, count in plan)
        return {
            "success": True,
            "message": f"{len(placed)} bidon(s) rangé(s) : {label}",
            "bl_id": bl_id,
            "zone_id": zone.zone_id,
            "allocation": [{"zone_id": z, "bidon_count": n} for z, n in plan],
            "placed_bidons_count": len(placed),
            "qr_codes_generated": sum(1 for b in placed if b.qr_code_path),
            "placement_timestamp": timestamp.isoformat(),
            "placed_bidons": [
                {
                    "bidon_id": b.bidon_id,
                    "zone_id": b.zone_id,
                    "qr_code_path": b.qr_code_path,
                    "status": b.statut.value
                }
                for b in sorted(placed, key=lambda b: b.bidon_id)
            ],
            "zone_new_occupancy": zone.occupancy,
            "zone_total_weight": round(zone.total_weight_kg, 2)
        }