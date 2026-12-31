"""
Get Placed Bidons By BL Use Case

Retrieves all bidons that have been placed in zones (Z07 excluded, Z00 included)
grouped by BL, sorted by BL date (oldest first)
"""

from src.domain.repositories.bidon_repository import BidonRepository
from src.shared.constants import BidonStatus


class GetPlacedBidonsByBLUseCase:
    """Get all placed bidons grouped by BL"""
    
    def __init__(self, bidon_repo: BidonRepository):
        """Initialize with bidon repository"""
        self.bidon_repo = bidon_repo
    
    def execute(self) -> dict:
        """
        Get all placed bidons grouped by BL
        
        Returns:
            {
                'bidons_by_bl': {
                    'BL-2025-0001': {
                        'bidons': [...],
                        'total_count': 4,
                        'total_weight': 119.81,
                        'zone': 'Z03'
                    },
                    ...
                },
                'grouped_by_bl': {...}  # Alias for compatibility
            }
        """
        grouped = {}
        for bidon in self.bidon_repo.find_by_status(BidonStatus.IN_STOCK):
            group = grouped.setdefault(bidon.bl_id, {
                'bl_id': bidon.bl_id,
                'bc_id': bidon.bc_id,
                'bidons': [],
                'total_count': 0,
                'total_weight': 0.0,
                'zones': {}
            })
            group['bidons'].append({
                'bidon_id': bidon.bidon_id,
                'bl_id': bidon.bl_id,
                'bc_id': bidon.bc_id,
                'poids_declare': bidon.poids_declare_kg,
                'poids_reel': bidon.poids_reel_kg,
                'statut': bidon.statut.value,
                'zone_id': bidon.zone_id,
                'placement_timestamp': bidon.fifo_date.isoformat(),
                'placement_operator_id': bidon.placement_operator_id,
                'qr_code': bidon.qr_code_path
            })
            group['total_count'] += 1
            group['total_weight'] = round(group['total_weight'] + (bidon.poids_reel_kg or 0), 2)
            group['zones'][bidon.zone_id] = group['zones'].get(bidon.zone_id, 0) + 1
        
        for group in grouped.values():
            group['zone'] = ', '.join(sorted(group['zones']))
        ordered = {bl_id: grouped[bl_id] for bl_id in sorted(grouped)}
        return {'bidons_by_bl': ordered, 'grouped_by_bl': ordered}