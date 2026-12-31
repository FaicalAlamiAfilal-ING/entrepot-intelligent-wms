"""
Use Case: Upload BL (Bordereau Livraison)

Reception Workflow - Phase 2

Flow:
1. Operator uploads/provides delivery note (BL)
2. System parses: date delivered, list of bidons with weights
3. Create bidon records linked to BC
4. Publish BLUploadedEvent
"""

from datetime import datetime
from uuid import uuid4
from typing import List, Dict

from src.domain.entities.bidon import Bidon
from src.application.services.commande_progress import refresh_commande
from src.domain.repositories.bidon_repository import BidonRepository
from src.domain.repositories.commande_repository import CommandeRepository
from src.infrastructure.event_handlers.event_bus import EventBus
from src.shared.exceptions import CommandeAlreadyProcessedError, NotFoundError, ValidationError


class UploadBLUseCase:
    """Upload delivery note and create bidon records"""
    
    def __init__(
        self,
        bidon_repo: BidonRepository,
        commande_repo: CommandeRepository,
        event_bus: EventBus,
        save_delivery_note=None  # function(bl_reference, commande_id, date, bidons)
    ):
        """Initialize use case with dependencies"""
        self.bidon_repo = bidon_repo
        self.commande_repo = commande_repo
        self.event_bus = event_bus
        self.save_delivery_note = save_delivery_note
    
    def execute(
        self,
        commande_id: str,
        bl_reference: str,
        delivery_date: datetime,
        bidon_data: List[Dict]
    ) -> dict:
        """
        Upload BL and create bidon records
        
        Args:
            commande_id: Commande ID to link to
            bl_reference: BL unique ID
            delivery_date: Date delivered
            bidon_data: List of dicts with bidon info
                [{
                    "sequence": 1,
                    "poids_declare_kg": 30.0,
                    "qr_code": "QR123"
                }, ...]
            
        Returns:
            dict with created_count and bidon_ids
        """
        # Verify commande exists
        commande = self.commande_repo.get_by_id(commande_id)
        if not commande:
            raise NotFoundError(f"Commande {commande_id} introuvable")
        
        if self.bidon_repo.find_by_commande(commande_id):
            raise CommandeAlreadyProcessedError(
                f"La livraison de la commande {commande.bc_reference} est déjà enregistrée"
            )
        if not bidon_data:
            raise ValidationError("Le bon de livraison ne contient aucun bidon")
        
        # Create bidons
        created_bidons = []
        for idx, data in enumerate(bidon_data):
            bidon_id = data.get("bidon_id") or f"B-{uuid4().hex[:8].upper()}"
            
            bidon = Bidon(
                bidon_id=bidon_id,
                bl_id=bl_reference,
                cmd_id=commande_id,
                poids_declare_kg=data.get("poids_declare_kg") or 30.0,
                sequence=data.get("sequence", idx + 1)
            )
            
            saved = self.bidon_repo.save(bidon)
            created_bidons.append(saved)
        
        if self.save_delivery_note:
            self.save_delivery_note(bl_reference, commande_id, delivery_date, created_bidons)
        refresh_commande(self.commande_repo, self.bidon_repo, commande_id)
        
        # Publish event
        from src.domain.events.all_events import BLUploadedEvent
        event = BLUploadedEvent(
            commande_id=commande_id,
            bl_reference=bl_reference,
            bidons_created=len(created_bidons),
            timestamp=datetime.now()
        )
        self.event_bus.publish(event)
        
        return {
            "bl_reference": bl_reference,
            "created_count": len(created_bidons),
            "bidon_ids": [b.bidon_id for b in created_bidons],
            "commande_id": commande_id
        }
