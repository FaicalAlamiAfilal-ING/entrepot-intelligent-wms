"""
Get Z07 Non-Conformes Use Case

Get all non-conformes in Z07 red zone grouped by BL
Used to display NC tab on placement page
"""

from typing import Dict, List

from src.domain.repositories.bidon_repository import BidonRepository
from src.shared.constants import BidonStatus


class GetZ07NonConformesUseCase:
    """Get non-conformes in Z07 grouped by BL"""
    
    def __init__(self, bidon_repo: BidonRepository):
        """Initialize use case with dependencies"""
        self.bidon_repo = bidon_repo
    
    def execute(self) -> dict:
        """
        Get all non-conformes in Z07 grouped by BL, oldest BL first
        
        Returns:
            {
                'grouped_by_bl': {
                    'BL-2025-0001': {
                        'bl_id': 'BL-2025-0001',
                        'bc_id': 'BC-2025-00001',
                        'bidons': [
                            {
                                'bidon_id': 'BID-...',
                                'bl_id': 'BL-2025-0001',
                                'bc_id': 'BC-...',
                                'poids_declare': 30.0,
                                'poids_reel': 30.5,
                                'offset': 0.5,
                                'status': 'non_conforme_en_attente_retour',
                                'origine': 'auto',
                                'conformity_reason': 'too heavy',
                                'pesee_timestamp': '2025-01-10T14:30:00',
                                'placement_timestamp': '2025-01-10T14:32:00'
                            },
                            ...
                        ],
                        'total_bidons': 2,
                        'total_weight_real': 61.0,
                        'total_weight_declared': 60.0
                    },
                    ...
                },
                'total_non_conformes': number,
                'total_weight_real': sum,
                'total_weight_declared': sum,
                'bl_count': number of distinct BLs,
                'message': 'X bidon(s) en Z07 en attente de retour'
            }
        """
        # Get all non-conformes (status = NON_CONFORMING_PENDING_RETURN)
        non_conformes = self.bidon_repo.find_by_status(
            BidonStatus.NON_CONFORMING_PENDING_RETURN
        )
        
        if not non_conformes:
            return {
                'grouped_by_bl': {},
                'total_non_conformes': 0,
                'total_weight_real': 0,
                'total_weight_declared': 0,
                'bl_count': 0,
                'message': 'Aucun bidon en zone rouge Z07'
            }
        
        # Group by BL
        grouped = {}
        total_real = 0
        total_declared = 0
        
        for bidon in non_conformes:
            bl_id = bidon.bl_id
            
            if bl_id not in grouped:
                grouped[bl_id] = {
                    'bl_id': bl_id,
                    'bc_id': bidon.bc_id,
                    'bidons': [],
                    'total_bidons': 0,
                    'total_weight_real': 0,
                    'total_weight_declared': 0
                }
            
            # Calculate offset in kg
            offset_kg = (bidon.poids_reel_kg or 0) - (bidon.poids_declare_kg or 0)

            # Calculate offset percentage
            offset_pct = ((offset_kg / (bidon.poids_declare_kg or 30.0)) * 100) if bidon.poids_declare_kg else 0

            bidon_record = {
                'bidon_id': bidon.bidon_id,
                'bl_id': bidon.bl_id,
                'bc_id': bidon.bc_id,
                'poids_declare': bidon.poids_declare_kg,
                'poids_reel': bidon.poids_reel_kg,
                'offset_kg': round(offset_kg, 2),
                'offset_pct': round(offset_pct, 1),
                'status': bidon.statut.value if hasattr(bidon.statut, 'value') else str(bidon.statut),
                'origine': bidon.conformity_source or 'unknown',
                'conformity_reason': bidon.conformity_reason,
                'pesee_timestamp': bidon.date_pesee.isoformat() if bidon.date_pesee else None,
                'placement_timestamp': bidon.placement_timestamp.isoformat() if bidon.placement_timestamp else None
            }
            
            grouped[bl_id]['bidons'].append(bidon_record)
            grouped[bl_id]['total_bidons'] += 1
            grouped[bl_id]['total_weight_real'] += bidon.poids_reel_kg or 0
            grouped[bl_id]['total_weight_declared'] += bidon.poids_declare_kg or 0
            
            total_real += bidon.poids_reel_kg or 0
            total_declared += bidon.poids_declare_kg or 0
        
        # Sort BLs by oldest first (by bl_id, assuming format BL-YYYY-NNNN)
        sorted_grouped = dict(sorted(grouped.items()))
        
        return {
            'grouped_by_bl': sorted_grouped,
            'total_non_conformes': len(non_conformes),
            'total_weight_real': round(total_real, 2),
            'total_weight_declared': round(total_declared, 2),
            'bl_count': len(grouped),
            'message': f'{len(non_conformes)} bidon(s) en Z07 en attente de retour'
        }
