"""
Business Rule: Weight Conformity Check

Delegates to Tolerance value object for the actual math.
This service wraps the result with extra context (min/max/offset).
"""

from src.domain.value_objects.tolerance import Tolerance
from src.shared.constants import ConformityStatus


class ConformityChecker:
    """Check if bidon weight is conforme"""

    DECLARED_WEIGHT = 30.0
    TOLERANCE_PERCENT = 2.5  # +/-2.5%

    @staticmethod
    def check(
        poids_reel: float,
        poids_declare: float = 30.0,
        tolerance_percent: float = 2.5
    ) -> dict:
        """
        Check if measured weight is within tolerance.

        Args:
            poids_reel: Actual measured weight (from scale)
            poids_declare: Expected weight (usually 30kg)
            tolerance_percent: Acceptable variation (usually 2.5%)

        Returns:
            dict with is_conforme, min/max bounds, offset, status
        """
        # Single source of truth: Tolerance value object
        tolerance = Tolerance(tolerance_percent, poids_declare)
        result = tolerance.check_conformity(poids_declare, poids_reel)

        tolerance_kg = poids_declare * (tolerance_percent / 100.0)
        offset_kg = poids_reel - poids_declare
        is_conforme = result == ConformityStatus.CONFORMING

        return {
            "is_conforme": is_conforme,
            "min_acceptable": round(poids_declare - tolerance_kg, 2),
            "max_acceptable": round(poids_declare + tolerance_kg, 2),
            "actual": poids_reel,
            "declared": poids_declare,
            "offset_kg": round(offset_kg, 2),
            "tolerance_percent": tolerance_percent,
            "status": "CONFORMING" if is_conforme else "NON_CONFORMING"
        }
