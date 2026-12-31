"""
Use Case: Operator Confirm Weighing Results

Weighing Workflow - Phase 2B (NEW: Operator Confirmation)

After system simulates all weights, operator reviews results and can:
1. Accept all results as-is
2. Override individual bidon statuses with reasons

Flow:
1. Get all weighed bidons from commande
2. Apply operator overrides if any
3. Separate CONFORMING from NON_CONFORMING bidons
4. Persist confirmations
5. Publish event
6. Return stats: conformes_count, non_conformes_count
"""

from datetime import datetime
from typing import List, Optional
from uuid import uuid4

from src.application.services.commande_progress import refresh_commande
from src.shared.constants import BidonStatus
from src.domain.entities.commande import Commande
from src.domain.repositories.bidon_repository import BidonRepository
from src.domain.repositories.commande_repository import CommandeRepository
from src.infrastructure.event_handlers.event_bus import EventBus
from src.shared.exceptions import NotFoundError, InvalidStatusError, ValidationError


class OperatorConfirmResultsUseCase:
    """Operator confirms weighing results with optional overrides"""
    
    def __init__(
        self,
        bidon_repo: BidonRepository,
        commande_repo: CommandeRepository,
        event_bus: EventBus
    ):
        """Initialize use case with dependencies"""
        self.bidon_repo = bidon_repo
        self.commande_repo = commande_repo
        self.event_bus = event_bus
    
    def execute(
        self,
        commande_id: str,
        operator_id: str,
        overrides: Optional[List[dict]] = None  # [{bidon_id, status, reason}, ...]
    ) -> dict:
        """
        Operator confirms weighing results for commande
        
        Args:
            commande_id: Commande that was weighed
            operator_id: ID of confirming operator
            overrides: Optional list of bidon overrides:
                {
                    bidon_id: "BID-123",
                    status: "conforming" or "non_conforming",
                    reason: "string ≥20 chars (only if override)"
                }
        
        Returns:
            {
                conformes_count: int,
                non_conformes_count: int,
                total_pesed: int,
                conforme_bidons: List[{id, status, source}],
                non_conforme_bidons: List[{id, reason}],
                ready_for_placement: bool
            }
        
        Raises:
            NotFoundError: Commande not found
            InvalidStatusError: Commande not weighed yet
            ValidationError: Override reason too short
        """
        # Get commande
        commande = self.commande_repo.get_by_id(commande_id)
        if not commande:
            raise NotFoundError(f"Commande {commande_id} introuvable")
        
        # Get all weighed bidons for this commande
        bidons = self.bidon_repo.find_by_commande(commande_id)
        
        if not bidons:
            raise InvalidStatusError(f"Aucun bidon pour la commande {commande_id}")
        
        # Check that all bidons are weighed
        unweighed = [b for b in bidons if not b.is_weighed]
        if unweighed:
            raise InvalidStatusError(
                f"Validation impossible : {len(unweighed)} bidon(s) pas encore pesé(s)"
            )
        
        # Build override map for quick lookup
        override_map = {}
        if overrides:
            for override in overrides:
                bidon_id = override.get('bidon_id')
                status = override.get('status')
                reason = override.get('reason', '')
                
                # Validate reason if status is being overridden
                if status and len(reason.strip()) < 20:
                    raise ValidationError(
                        f"La décision sur {bidon_id} demande une raison d'au moins 20 caractères"
                    )
                
                override_map[bidon_id] = {
                    'status': status,
                    'reason': reason.strip() if reason else None
                }
        
        unknown = set(override_map) - {b.bidon_id for b in bidons}
        if unknown:
            raise NotFoundError(f"Bidon(s) absent(s) de cette commande : {', '.join(sorted(unknown))}")
        
        # Process each bidon
        conforme_bidons = []
        non_conforme_bidons = []
        
        for bidon in bidons:
            # Check if there's an override for this bidon
            override = override_map.get(bidon.bidon_id)
            
            if override:
                # Operator is overriding
                new_status = override['status']
                reason = override['reason']
                
                bidon.confirm_weighing_result(
                    operator_id=operator_id,
                    override_status=new_status,
                    reason=reason
                )
            else:
                # Operator accepts automatic result
                bidon.confirm_weighing_result(
                    operator_id=operator_id,
                    override_status=None,
                    reason=None
                )
            
            # Save bidon with confirmation
            self.bidon_repo.save(bidon)
            
            # Categorize for return
            # Common payload fields for UI
            bidon_payload = {
                'bidon_id': bidon.bidon_id,
                'bl_id': getattr(bidon, 'bl_id', None),
                'poids_declare_kg': getattr(bidon, 'poids_declare_kg', None),
                'poids_reel_kg': getattr(bidon, 'poids_reel_kg', None),
                'conformity_source': bidon.conformity_source,
                'conformity_reason': bidon.conformity_reason,
                'operator_id': operator_id,
                'pesee_timestamp': bidon.pesee_timestamp.isoformat() if bidon.pesee_timestamp else None
            }

            if bidon.is_conforme:
                conforme_bidons.append({
                    **bidon_payload,
                    'status': 'Conforme'
                })
            else:
                non_conforme_bidons.append({
                    **bidon_payload,
                    'status': 'Non-Conforme',
                    'reason': bidon.conformity_reason or 'Poids hors tolérance'
                })
        
        refresh_commande(self.commande_repo, self.bidon_repo, commande_id)
        
        # Publish event
        from src.domain.events.all_events import WeighingConfirmedEvent
        event = WeighingConfirmedEvent(
            commande_id=commande_id,
            operator_id=operator_id,
            total_bidons=len(bidons),
            conformes_count=len(conforme_bidons),
            non_conformes_count=len(non_conforme_bidons),
            timestamp=datetime.now()
        )
        self.event_bus.publish(event)
        
        return {
            'conformes_count': len(conforme_bidons),
            'non_conformes_count': len(non_conforme_bidons),
            'total_pesed': len(bidons),
            'conforme_bidons': conforme_bidons,
            'non_conforme_bidons': non_conforme_bidons,
            'ready_for_placement': len(conforme_bidons) > 0,
            'has_non_conformes': len(non_conforme_bidons) > 0,
            'next_page': 'non-conformes' if len(non_conforme_bidons) > 0 else 'placement',
            'operator_id': operator_id,
            'timestamp': datetime.now().isoformat()
        }
