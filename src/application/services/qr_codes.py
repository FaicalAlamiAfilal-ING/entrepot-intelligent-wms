"""QR codes des bidons (une seule façon de les fabriquer dans toute l'application)"""

import io
import os
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import qrcode

from src.shared.env import output_root

QR_FOLDER = "Generated_QRs"
# Page ouverte par un téléphone qui scanne le QR code
DEFAULT_QR_PAGE = "https://faicalalami.pages.dev/bidon"


def build_qr_content(bidon, zone_id: str = None, timestamp: datetime = None) -> str:
    """BIDON|BL|BC|ZONE|DATE|POIDS|STATUT|ORIGINE"""
    timestamp = timestamp or bidon.placement_timestamp or datetime.now()
    return "|".join(str(part) for part in (
        bidon.bidon_id,
        bidon.bl_id,
        bidon.bc_id,
        zone_id or bidon.zone_id or bidon.last_zone_id or "-",
        timestamp.isoformat(timespec="seconds"),
        f"{bidon.poids_reel_kg}kg",
        getattr(bidon.statut, "value", bidon.statut),
        bidon.conformity_source or "auto",
    ))


def qr_link(content: str) -> str:
    """
    Adresse écrite dans le QR code : <page>#<informations du bidon>.

    Ce qui suit le # reste dans le téléphone, il n'est pas envoyé au site.
    WMS_QR_PAGE vide = le QR code contient seulement le texte.
    """
    page = os.getenv("WMS_QR_PAGE", DEFAULT_QR_PAGE).strip()
    return f"{page}#{quote(content.replace('|', '~'), safe='~:')}" if page else content


def qr_png(content: str) -> bytes:
    """PNG image of a QR code"""
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=8, border=4)
    qr.add_data(qr_link(content))
    qr.make(fit=True)
    buffer = io.BytesIO()
    qr.make_image(fill_color="black", back_color="white").save(buffer, format="PNG")
    return buffer.getvalue()


def save_qr(bidon, zone_id: str, timestamp: datetime) -> str:
    """Write the PNG in Generated_QRs/<BL>/<bidon>.png and return its path relative to the output folder"""
    relative = Path(QR_FOLDER) / bidon.bl_id / f"{bidon.bidon_id}.png"
    target = output_root() / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(qr_png(build_qr_content(bidon, zone_id, timestamp)))
    return relative.as_posix()