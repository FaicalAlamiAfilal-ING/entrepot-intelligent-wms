"""
Value Object: Weight
"""

from src.shared.constants import MAX_WEIGHT_KG


class Weight:
    """
    Value Object: Weight in kilograms
    
    Encapsulates weight value with validation
    """
    
    def __init__(self, value_kg: float):
        """Initialize weight"""
        if value_kg <= 0:
            raise ValueError(f"Weight must be positive: {value_kg}")
        if value_kg > MAX_WEIGHT_KG:
            raise ValueError(f"Weight unreasonable (>{MAX_WEIGHT_KG}kg): {value_kg}")
        self._value = float(value_kg)
    
    @property
    def value(self) -> float:
        """Get weight value in kg"""
        return self._value
    
    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Weight):
            return False
        return abs(self._value - other._value) < 0.001  # Allow small float tolerance
    
    def __repr__(self) -> str:
        return f"Weight({self._value}kg)"
