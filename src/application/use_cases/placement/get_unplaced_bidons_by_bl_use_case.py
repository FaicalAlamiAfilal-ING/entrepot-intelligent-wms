"""
Get Unplaced Bidons By BL Use Case

Retrieve all unplaced conformes grouped by BL, oldest first.
Used to populate placement page's unplaced bidons list.
"""

from typing import List, Dict
from datetime import datetime

from src.domain.repositories.bidon_repository import BidonRepository
from src.domain.repositories.commande_repository import CommandeRepository
from src.domain.entities.bidon import Bidon
from src.shared.constants import PLACEABLE_STATUSES


class GetUnplacedBidonsByBLUseCase:
    """Get unplaced conformes grouped by BL for placement page."""
    
    def __init__(
        self,
        bidon_repo: BidonRepository,
        commande_repo: CommandeRepository
    ):
        self.bidon_repo = bidon_repo
        self.commande_repo = commande_repo
    
    def execute(self) -> dict:
        """
        Get all unplaced conformes grouped by BL, oldest BL first.
        
        Returns:
            {
                'grouped_by_bl': {
                    'BL-2025-0001': {
                        'bl_id': 'BL-2025-0001',
                        'bc_id': 'BC-2025-00001',
                        'bl_date': '2025-01-10',
                        'bidons': [
                            {
                                'bidon_id': 'BID-2025-12-0001',
                                'bl_id': 'BL-2025-0001',
                                'cmd_id': 'CMD-ABC123',
                                'poids_declare': 30.0,
                                'poids_reel': 30.1,
                                'status': 'conforme',
                                'origine': 'auto',
                                'created_at': '2025-01-10T10:30:00'
                            },
                            ...
                        ],
                        'total_bidons': 3,
                        'total_weight_real': 90.3,
                        'total_weight_declared': 90.0
                    },
                    ...
                },
                'total_unplaced': number,
                'total_weight_real': sum of all poids_reel,
                'total_weight_declared': sum of all poids_declare,
                'bl_count': number of distinct BLs
            }
        """
        # Get all unplaced conformes
        unplaced = [b for status in PLACEABLE_STATUSES for b in self.bidon_repo.find_by_status(status)]
        
        # Filter to only those NOT in a zone yet
        unplaced = [b for b in unplaced if b.zone_id is None]
        
        # Group by BL
        grouped = {}
        for bidon in unplaced:
            bl_id = bidon.bl_id
            if bl_id not in grouped:
                grouped[bl_id] = {
                    'bl_id': bl_id,
                    'bc_id': bidon.bc_id,
                    'bl_date': None,
                    'bidons': [],
                    'total_bidons': 0,
                    'total_weight_real': 0.0,
                    'total_weight_declared': 0.0
                }
            
            # Add bidon to group
            grouped[bl_id]['bidons'].append({
                'bidon_id': bidon.bidon_id,
                'bl_id': bidon.bl_id,
                'cmd_id': bidon.cmd_id,
                'poids_declare': bidon.poids_declare_kg,
                'poids_reel': bidon.poids_reel_kg,
                'status': bidon.statut.value if hasattr(bidon.statut, 'value') else str(bidon.statut),
                'origine': getattr(bidon, 'conformity_source', 'auto'),
                'created_at': bidon._created_at.isoformat() if hasattr(bidon, '_created_at') and bidon._created_at else None,
                'operator_id': getattr(bidon, 'operator_id', None)
            })
            
            grouped[bl_id]['total_bidons'] += 1
            grouped[bl_id]['total_weight_real'] += bidon.poids_reel_kg or 0
            grouped[bl_id]['total_weight_declared'] += bidon.poids_declare_kg or 0
        
        # Sort BLs by oldest first (by creation date of first bidon)
        sorted_bls = sorted(
            grouped.items(),
            key=lambda x: min(
                [b.get('created_at', datetime.now().isoformat()) for b in x[1]['bidons']],
                default=datetime.now().isoformat()
            )
        )
        
        # Calculate totals
        total_unplaced = len(unplaced)
        total_weight_real = sum(b.poids_reel_kg or 0 for b in unplaced)
        total_weight_declared = sum(b.poids_declare_kg or 0 for b in unplaced)
        
        return {
            'grouped_by_bl': dict(sorted_bls),
            'bidons_by_bl': dict(sorted_bls),  # Frontend expects bidons_by_bl key
            'total_unplaced': total_unplaced,
            'total_weight_real': total_weight_real,
            'total_weight_declared': total_weight_declared,
            'bl_count': len(grouped)
        }
