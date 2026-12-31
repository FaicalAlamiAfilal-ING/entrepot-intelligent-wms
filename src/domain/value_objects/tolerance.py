"""
Value Object: Tolerance
"""

from src.shared.exceptions import InvalidToleranceError
from src.shared.constants import ConformityStatus


class Tolerance:
    """
    Value Object: Tolerance specification
    
    Represents acceptable variance for weight conformity checks.
    For 30kg bidon with 2.5% tolerance: ±0.75kg acceptable
    """
    
    def __init__(self, percent: float, reference_weight: float = 30.0):
        """
        Initialize tolerance
        
        Args:
            percent: Tolerance percentage (e.g., 2.5 for ±2.5%)
            reference_weight: Base weight to calculate tolerance from (default 30kg)
        """
        if percent <= 0 or percent > 10:
            raise InvalidToleranceError(f"Tolerance percent must be 0-10: {percent}")
        
        self._percent = float(percent)
        self._reference_weight = float(reference_weight)
        self._tolerance_kg = (percent / 100) * reference_weight
    
    @property
    def percent(self) -> float:
        """Get tolerance as percentage"""
        return self._percent
    
    @property
    def tolerance_kg(self) -> float:
        """Get tolerance in kg"""
        return self._tolerance_kg
    
    @property
    def min_weight(self) -> float:
        """Minimum acceptable weight"""
        return self._reference_weight - self._tolerance_kg
    
    @property
    def max_weight(self) -> float:
        """Maximum acceptable weight"""
        return self._reference_weight + self._tolerance_kg
    
    def check_conformity(self, declared: float, actual: float) -> ConformityStatus:
        """
        Check if actual weight is within tolerance
        
        Args:
            declared: Expected weight (from BL)
            actual: Real weight (from sensor)
        
        Returns:
            ConformityStatus: CONFORMING or NON_CONFORMING
        """
        tolerance_kg = (self._percent / 100) * declared
        offset = abs(actual - declared)

        if offset <= tolerance_kg:
            return ConformityStatus.CONFORMING
        else:
            return ConformityStatus.NON_CONFORMING
    
    def __repr__(self) -> str:
        return f"Tolerance(±{self._percent}% = ±{self._tolerance_kg:.2f}kg)"
