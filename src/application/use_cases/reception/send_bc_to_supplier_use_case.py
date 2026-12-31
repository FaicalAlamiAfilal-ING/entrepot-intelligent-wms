from datetime import datetime
from src.application.services.commande_progress import refresh_commande
from src.domain.events.all_events import BLUploadedEvent
from src.shared.constants import SUPPLIER_NAME
from src.shared.exceptions import CommandeAlreadyProcessedError, CommandeNotFoundError, DomainException
from src.infrastructure.reference_generator import ReferenceGenerator
from src.infrastructure.bl_file_generator import BLFileGenerator
from src.infrastructure.bl_validator import BLValidator
from src.domain.entities.bidon import Bidon
from src.infrastructure.persistence.sqlalchemy.models import BordereauLivraisonModel

class SendBCToSupplierUseCase:
    def __init__(self, commande_repository, bidon_repository, db, event_bus):
        self.commande_repository = commande_repository
        self.bidon_repository = bidon_repository
        self.db = db
        self.event_bus = event_bus

    def execute(self, commande_id: str):
        # 1. Get commande details
        commande = self.commande_repository.get_by_id(commande_id)
        if not commande:
            raise CommandeNotFoundError(f"Commande {commande_id} introuvable")
        if self.bidon_repository.find_by_commande(commande_id):
            raise CommandeAlreadyProcessedError(
                f"La livraison du bon de commande {commande.bc_reference} a déjà été reçue"
            )
        
        bidons_count = commande.quantity_expected_bidons
        total_weight_kg = commande.quantity_expected_kg
        desired_date = commande.date_souhaitee or datetime.now()
        
        # 2. Simulate delivery date
        delivery_date = BLFileGenerator.simulate_delivery_date(desired_date)
        delivery_date_str = delivery_date.strftime("%Y-%m-%d")
        
        # 3. Generate Bidon IDs
        bidon_ids = ReferenceGenerator.generate_bidon_ids(self.db, bidons_count, delivery_date)
        
        # 4. Generate BL ID
        bl_reference = ReferenceGenerator.generate_bl_reference(self.db, delivery_date)
        
        # 5. Create Excel file
        file_info = BLFileGenerator.create_bl_excel(
            bc_reference=commande.bc_reference,
            bl_reference=bl_reference,
            commande_id=commande_id,
            bc_date=commande.date_commande,
            expected_date=desired_date,
            bidon_ids=bidon_ids,
            total_weight_kg=total_weight_kg,
            project_root=None,
            delivery_date=delivery_date,
        )
        
        # 6. Create BordereauLivraison in DB
        bl_model = BordereauLivraisonModel(
            bl_id=bl_reference,
            commande_id=commande_id,
            nb_bidons=bidons_count,
            total_kg=total_weight_kg,
            date_livraison=delivery_date,
            date_reception=datetime.now()
        )
        self.db.add(bl_model)

        # 7. Stage all bidons — no commit yet so if any fails, nothing is saved
        for bidon_id in bidon_ids:
            bidon = Bidon(
                bidon_id=bidon_id,
                bl_id=bl_reference,
                cmd_id=commande_id,
                poids_declare_kg=30.0
            )
            self.bidon_repository.stage(bidon)

        # 8. Single atomic commit — all bidons + BL go in together or not at all
        try:
            self.db.commit()
        except Exception as e:
            self.db.rollback()
            raise DomainException(f"Enregistrement de la livraison impossible : {e}") from e
        
        refresh_commande(self.commande_repository, self.bidon_repository, commande_id)
        self.event_bus.publish(BLUploadedEvent(
            commande_id=commande_id, bl_reference=bl_reference, bidons_created=len(bidon_ids)
        ))
        
        # 9. Validation results (for frontend display)
        date_validation = BLValidator.validate_delivery_date(
            desired_date,
            delivery_date
        )
        
        return {
            "status": "bl_received",
            "message": "Livraison reçue du fournisseur (simulée)",
            "bl_reference": bl_reference,
            "filename": file_info["filename"],
            "download_url": f"/api/v1/reception/download-bl/{file_info['filename']}",
            "bc_reference": commande.bc_reference,
            "supplier_name": SUPPLIER_NAME,
            "date_comparison": {
                "bc_expected": desired_date.strftime("%Y-%m-%d"),
                "bl_actual": delivery_date_str,
                "status": date_validation["status"],
                "display": date_validation["display"],
                "color": date_validation["color"],
                "days_diff": date_validation["days_diff"]
            },
            "bidon_comparison": {
                "bc_expected_count": bidons_count,
                "bl_received_count": file_info["bidon_count"],
                "status": "match" if bidons_count == file_info["bidon_count"] else "mismatch",
                "display": f"Bidons : {file_info['bidon_count']}/{bidons_count}"
            },
            "bidon_ids": bidon_ids,
            "ready_to_weigh": True
        }
