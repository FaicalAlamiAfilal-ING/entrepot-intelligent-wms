"""
Get Warehouse Status Use Case

Get status of all zones: capacity left, total weight, bidon count.
Used for warehouse map display.
"""

from typing import Dict
from src.domain.repositories.bidon_repository import BidonRepository
from src.domain.repositories.zone_repository import ZoneRepository
from src.shared.constants import SPECIAL_ZONES, ZONE_LAYOUT, ZONE_CAPACITY


class GetWarehouseStatusUseCase:
    """Get warehouse status for all zones."""
    
    def __init__(
        self,
        bidon_repo: BidonRepository,
        zone_repo: ZoneRepository
    ):
        self.bidon_repo = bidon_repo
        self.zone_repo = zone_repo
    
    def execute(self) -> dict:
        """
        Get status of all zones (Z01-Z06 + Z07 red zone).
        
        Returns:
            {
                'zones': {
                    'Z01': {
                        'zone_id': 'Z01',
                        'zone_name': 'Zone 01 (LEFT)',
                        'capacity_total': 100,
                        'capacity_used': 35,
                        'capacity_left': 65,
                        'bidon_count': 35,
                        'total_weight_real': 1050.5,
                        'total_weight_declared': 1050.0,
                        'average_weight_real': 30.015,
                        'proximity': 'LEFT',
                        'row': 1,
                        'col': 1
                    },
                    ...
                    'Z07': {
                        'zone_id': 'Z07',
                        'zone_name': 'Red Zone (Non-Conformes)',
                        'capacity_total': None,  # Unlimited
                        'capacity_used': 5,
                        'capacity_left': None,
                        'bidon_count': 5,
                        'total_weight_real': 142.8,
                        'total_weight_declared': 150.0,
                        'average_weight_real': 28.56,
                        'proximity': 'RED_ZONE',
                        'row': None,
                        'col': None
                    }
                },
                'summary': {
                    'total_zones': 7,
                    'total_bidons_placed': 170,
                    'total_weight_real': 5100.5,
                    'total_weight_declared': 5100.0,
                    'average_weight_real': 30.003,
                    'zones_at_capacity': 0,
                    'zones_over_capacity': 0
                }
            }
        """
        result = {
            'zones': {},
            'summary': {
                'total_zones': 7,
                'total_bidons_placed': 0,
                'total_weight_real': 0.0,
                'total_weight_declared': 0.0,
                'average_weight_real': 0.0,
                'zones_at_capacity': 0,
                'zones_over_capacity': 0
            }
        }
        
        # Process regular zones Z01-Z06
        for zone_id in ['Z01', 'Z02', 'Z03', 'Z04', 'Z05', 'Z06']:
            zone_info = self._get_zone_status(zone_id, is_red_zone=False)
            result['zones'][zone_id] = zone_info
            
            # Update summary
            result['summary']['total_bidons_placed'] += zone_info['bidon_count']
            result['summary']['total_weight_real'] += zone_info['total_weight_real']
            result['summary']['total_weight_declared'] += zone_info['total_weight_declared']
            
            if zone_info['capacity_used'] >= ZONE_CAPACITY:
                result['summary']['zones_at_capacity'] += 1
            if zone_info['capacity_used'] > ZONE_CAPACITY:
                result['summary']['zones_over_capacity'] += 1
        
        # Z00 only appears while it holds bidons
        z00_info = self._get_zone_status('Z00')
        if z00_info['bidon_count']:
            result['zones']['Z00'] = z00_info
            result['summary']['total_bidons_placed'] += z00_info['bidon_count']
            result['summary']['total_weight_real'] += z00_info['total_weight_real']
            result['summary']['total_weight_declared'] += z00_info['total_weight_declared']
        
        # Process red zone Z07
        z07_info = self._get_zone_status('Z07', is_red_zone=True)
        result['zones']['Z07'] = z07_info
        result['summary']['total_bidons_placed'] += z07_info['bidon_count']
        result['summary']['total_weight_real'] += z07_info['total_weight_real']
        result['summary']['total_weight_declared'] += z07_info['total_weight_declared']
        
        # Calculate average weight
        if result['summary']['total_bidons_placed'] > 0:
            result['summary']['average_weight_real'] = round(
                result['summary']['total_weight_real'] / result['summary']['total_bidons_placed'],
                2
            )
        
        # Round weights
        result['summary']['total_weight_real'] = round(result['summary']['total_weight_real'], 2)
        result['summary']['total_weight_declared'] = round(result['summary']['total_weight_declared'], 2)
        
        return result
    
    def _get_zone_status(self, zone_id: str, is_red_zone: bool = False) -> dict:
        """Get status of a single zone."""
        bidons = self.bidon_repo.find_by_zone(zone_id)
        
        if is_red_zone:
            # Z07 (red zone) - unlimited capacity
            zone_info = {
                'zone_id': zone_id,
                'zone_name': 'Zone rouge Z07 (non conformes)',
                'capacity_total': None,
                'capacity_used': len(bidons),
                'capacity_left': None,
                'bidon_count': len(bidons),
                'total_weight_real': sum(b.poids_reel_kg or 0 for b in bidons),
                'total_weight_declared': sum(b.poids_declare_kg or 0 for b in bidons),
                'average_weight_real': 0.0,
                'proximity': 'RED_ZONE',
                'row': None,
                'col': None
            }
        else:
            # Regular zones Z01-Z06
            layout = ZONE_LAYOUT.get(zone_id) or SPECIAL_ZONES.get(zone_id, {})
            zone_info = {
                'zone_id': zone_id,
                'zone_name': f"Zone {zone_id} ({layout.get('proximity', 'UNKNOWN')})",
                'capacity_total': ZONE_CAPACITY,
                'capacity_used': len(bidons),
                'capacity_left': ZONE_CAPACITY - len(bidons),
                'bidon_count': len(bidons),
                'total_weight_real': sum(b.poids_reel_kg or 0 for b in bidons),
                'total_weight_declared': sum(b.poids_declare_kg or 0 for b in bidons),
                'average_weight_real': 0.0,
                'proximity': layout.get('proximity', 'UNKNOWN'),
                'row': layout.get('row'),
                'col': layout.get('col')
            }
        
        # Calculate average weight
        if len(bidons) > 0:
            zone_info['average_weight_real'] = round(
                zone_info['total_weight_real'] / len(bidons),
                2
            )
        
        # Round weights
        zone_info['total_weight_real'] = round(zone_info['total_weight_real'], 2)
        zone_info['total_weight_declared'] = round(zone_info['total_weight_declared'], 2)
        
        return zone_info
