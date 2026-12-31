"""
Use Case: Generate BL Excel Template

Reception Workflow - Phase 2.5

Flow:
1. Operator creates BC (order)
2. System generates Excel with one empty row per expected bidon
3. Operator sends to supplier
4. Supplier fills in actual bidons received
5. System receives Excel back (simulated as JSON)
"""

import os
from datetime import datetime

from openpyxl import Workbook

from src.domain.repositories.commande_repository import CommandeRepository
from src.infrastructure.event_handlers.event_bus import EventBus
from src.infrastructure.bl_file_generator import BLFileGenerator
from src.shared.constants import PRODUCT_NAME
from src.shared.exceptions import NotFoundError


class GenerateBLExcelUseCase:
    """Generate BL Excel template for supplier"""
    
    def __init__(
        self,
        commande_repo: CommandeRepository,
        event_bus: EventBus
    ):
        """Initialize use case with dependencies"""
        self.commande_repo = commande_repo
        self.event_bus = event_bus
    
    def execute(self, commande_id: str) -> dict:
        """
        Generate Excel template for supplier
        
        Args:
            commande_id: Order ID (BC)
            
        Returns:
            dict with Excel filename, filepath, template info
        """
        # Get commande
        commande = self.commande_repo.get_by_id(commande_id)
        if not commande:
            raise NotFoundError(f"Commande {commande_id} introuvable")
        
        filename = f"BL_{commande.bc_reference}_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
        filepath = os.path.join(BLFileGenerator.ensure_folder_exists(), filename)
        
        # One line per expected bidon, to be completed by the supplier
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Bon de livraison"
        sheet.append(["BON DE LIVRAISON À COMPLÉTER"])
        sheet.append(["Référence BC :", commande.bc_reference])
        sheet.append(["Produit :", PRODUCT_NAME])
        sheet.append(["Bidons prévus :", commande.quantity_expected_bidons])
        sheet.append([])
        sheet.append(["N°", "Numéro du bidon", "Poids déclaré (kg)"])
        for number in range(1, commande.quantity_expected_bidons + 1):
            sheet.append([number])
        for column, width in (("A", 20), ("B", 26), ("C", 20)):
            sheet.column_dimensions[column].width = width
        workbook.save(filepath)
                # Publish event
        from src.domain.events.all_events import BLExcelGeneratedEvent
        event = BLExcelGeneratedEvent(
            template_path=filepath,
            timestamp=datetime.now()
        )
        self.event_bus.publish(event)
        
        return {
            "commande_id": commande_id,
            "bc_reference": commande.bc_reference,
            "filename": filename,
            "bidon_count_expected": commande.quantity_expected_bidons,
            "template_rows_available": commande.quantity_expected_bidons,
            "status": "READY_FOR_SUPPLIER",
            "message": "Modèle de bon de livraison créé",
            "created_at": datetime.now().isoformat()
        }
