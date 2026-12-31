"""
Use Case: Download QR Codes for BL

Generates ZIP file with QR code images for the stored bidons of a BL.
"""

import io
import zipfile
from datetime import datetime

from src.application.services.qr_codes import build_qr_content, qr_png
from src.shared.constants import BidonStatus
from src.shared.exceptions import NotFoundError


class DownloadQRCodesUseCase:
    """Generate ZIP file with QR codes for bidons from a BL"""
    
    def __init__(self, bidon_repo):
        self.bidon_repo = bidon_repo
    
    def execute(self, bl_id: str) -> dict:
        """
        Returns:
            dict with zip_data (bytes), filename, bidon_count
        """
        bidons = [b for b in self.bidon_repo.find_by_bl(bl_id) if b.statut == BidonStatus.IN_STOCK]
        if not bidons:
            raise NotFoundError(f"Aucun bidon rangé pour le BL {bl_id}")
        
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for bidon in bidons:
                archive.writestr(f"{bl_id}/{bidon.bidon_id}.png", qr_png(build_qr_content(bidon)))
        
        return {
            "zip_data": buffer.getvalue(),
            "content_length": buffer.tell(),
            "filename": f"QR_Codes_{bl_id}_{datetime.now():%Y%m%d_%H%M%S}.zip",
            "bidon_count": len(bidons),
            "bl_id": bl_id
        }