"""
BL Validation Service
Compares BC (Purchase Order) with BL (Delivery Note) for date tolerance and bidon count.

Règle : une livraison est acceptée jusqu'à 3 jours d'avance et 1 jour de retard.
"""

from datetime import datetime

from src.shared.constants import DAYS_EARLY_TOLERANCE, DAYS_LATE_TOLERANCE


class BLValidator:
    """Validates BL against BC"""
    
    DAYS_EARLY_TOLERANCE = DAYS_EARLY_TOLERANCE  # more than 3 days early = too early
    DAYS_LATE_TOLERANCE = DAYS_LATE_TOLERANCE    # more than 1 day late = late
    
    @staticmethod
    def validate_delivery_date(bc_desired_date: datetime, bl_actual_date: datetime) -> dict:
        """
        Compare delivery dates (whole days) and return status with visual indicator.
        
        Returns:
            dict: status "on_time" | "very_early" | "late", display, color,
            days_diff (negative = early, positive = late)
        """
        days = (bl_actual_date.date() - bc_desired_date.date()).days
        
        if days < -BLValidator.DAYS_EARLY_TOLERANCE:
            status, display, color = "very_early", f"Trop en avance ({-days} jours)", "yellow"
        elif days > BLValidator.DAYS_LATE_TOLERANCE:
            status, display, color = "late", f"En retard ({days} jours)", "red"
        elif days == 0:
            status, display, color = "on_time", "À la date prévue", "green"
        else:
            sens = "d'avance" if days < 0 else "de retard"
            status, color = "on_time", "green"
            display = f"Dans la tolérance ({abs(days)} jour{'s' if abs(days) > 1 else ''} {sens})"
        return {"status": status, "display": display, "color": color, "days_diff": days}
    
    @staticmethod
    def validate_bidon_count(bc_expected_count: int, bl_actual_count: int) -> dict:
        """Compare expected and delivered bidon counts"""
        match = bc_expected_count == bl_actual_count
        return {
            "match": match,
            "status": "ok" if match else "mismatch",
            "difference": bl_actual_count - bc_expected_count,
            "display": f"Bidons : {bl_actual_count}/{bc_expected_count}"
        }
    
    @staticmethod
    def full_validation(bc_desired_date: datetime, bc_expected_count: int,
                        bl_actual_date: datetime, bl_actual_count: int) -> dict:
        """Full BL validation against BC"""
        date_val = BLValidator.validate_delivery_date(bc_desired_date, bl_actual_date)
        bidon_val = BLValidator.validate_bidon_count(bc_expected_count, bl_actual_count)
        
        # Valid if: not late AND bidon count matches (too early is only a warning)
        return {
            "date_validation": date_val,
            "bidon_validation": bidon_val,
            "is_valid": date_val["status"] != "late" and bidon_val["match"],
            "warnings": _build_warnings(date_val, bidon_val)
        }


def _build_warnings(date_val: dict, bidon_val: dict) -> list:
    """Build human-readable warning messages"""
    warnings = []
    if date_val["status"] != "on_time":
        warnings.append(f"Livraison : {date_val['display']}")
    if bidon_val["difference"] > 0:
        warnings.append(f"{bidon_val['difference']} bidon(s) en trop")
    elif bidon_val["difference"] < 0:
        warnings.append(f"{-bidon_val['difference']} bidon(s) manquant(s)")
    return warnings