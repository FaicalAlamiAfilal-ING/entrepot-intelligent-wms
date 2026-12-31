"""
Generate Placement QR Code Use Case

Regenerates (or creates) the QR code image of one bidon, for display in the UI.
"""

import base64

from src.application.services.qr_codes import build_qr_content, qr_png
from src.shared.exceptions import BidonNotFoundError, InvalidStatusError


class GeneratePlacementQRCodeUseCase:
    """QR code of one bidon, ready to be shown in the page"""
    
    def __init__(self, bidon_repo):
        self.bidon_repo = bidon_repo
    
    def execute(self, bidon_id: str) -> dict:
        bidon = self.bidon_repo.get_by_id(bidon_id)
        if not bidon:
            raise BidonNotFoundError(f"Bidon {bidon_id} introuvable")
        if not bidon.date_placement:
            raise InvalidStatusError(f"Le bidon {bidon_id} n'est pas encore rangé : pas de QR code")
        content = build_qr_content(bidon)
        image = base64.b64encode(qr_png(content)).decode("ascii")
        return {
            "bidon_id": bidon.bidon_id,
            "bl_id": bidon.bl_id,
            "zone_id": bidon.zone_id,
            "qr_filename": f"{bidon.bidon_id}.png",
            "qr_content": content,
            "qr_code_data": f"data:image/png;base64,{image}"
        }