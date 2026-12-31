"""
Value Object: ZoneCoordinates
"""


class ZoneCoordinates:
    """
    Value Object: Zone position in warehouse grid
    
    2 rows × 3 columns layout:
    Z01 (R1,C1) | Z02 (R1,C2) | Z03 (R1,C3) ← Closest to atelier
    Z04 (R2,C1) | Z05 (R2,C2) | Z06 (R2,C3) ← Closest to atelier
    """
    
    def __init__(self, row: int, col: int):
        """Initialize coordinates"""
        if row not in (1, 2):
            raise ValueError(f"Row must be 1 or 2: {row}")
        if col not in (1, 2, 3):
            raise ValueError(f"Column must be 1, 2, or 3: {col}")
        
        self._row = row
        self._col = col
    
    @property
    def row(self) -> int:
        return self._row
    
    @property
    def col(self) -> int:
        return self._col
    
    @property
    def proximity(self) -> str:
        """Get proximity to atelier (RIGHT=close, MIDDLE=medium, LEFT=far)"""
        if self._col == 3:
            return "RIGHT"  # Closest to atelier
        elif self._col == 2:
            return "MIDDLE"
        else:
            return "LEFT"  # Farthest from atelier
    
    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ZoneCoordinates):
            return False
        return self._row == other._row and self._col == other._col
    
    def __repr__(self) -> str:
        return f"ZoneCoordinates(R{self._row},C{self._col},{self.proximity})"
