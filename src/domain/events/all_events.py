"""
Domain Events - Something happened in business.

When entity changes → publish event
Event handlers react (pub/sub pattern)

Example:
1. Operator weighs bidon → BidonWeighedEvent published
2. Handler creates Proposal
3. Operator confirms Proposal → WeighingConfirmedEvent
4. Handler triggers placement workflow
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


# RECEPTION EVENTS

@dataclass
class BCCreatedEvent:
    """BC (Bon de Commande) created"""
    commande_id: str
    bc_reference: str
    quantity_kg: float
    bidons_count: int
    date_souhaitee: str
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class BLUploadedEvent:
    """BL (Bordereau Livraison) uploaded/parsed"""
    commande_id: str
    bl_reference: str
    bidons_created: int
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class BLExcelGeneratedEvent:
    """BL Excel template generated"""
    template_path: str
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class DocumentsValidatedEvent:
    """BC and BL matched and validated"""
    commande_id: str
    bc_reference: str
    bl_reference: str
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class QRCodesGeneratedEvent:
    """QR codes generated for bidons"""
    commande_id: str
    bidons_count: int
    qr_codes_path: str
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


# WEIGHING EVENTS

@dataclass
class BidonWeighedEvent:
    """Bidon weighed (weight recorded)"""
    bidon_id: str
    commande_id: str
    poids_reel: float
    offset_kg: float
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class WeighingProposalCreatedEvent:
    """System proposes conformity to operator"""
    proposal_id: str
    bidon_id: str
    proposed_status: str  # CONFORME or NON-CONFORME
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class WeighingConfirmedEvent:
    """Operator confirmed weighing results for a commande"""
    commande_id: str
    operator_id: str
    total_bidons: int
    conformes_count: int
    non_conformes_count: int
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()



# PLACEMENT EVENTS

@dataclass
class PlacementProposalCreatedEvent:
    """System proposes zone to operator"""
    proposal_id: str
    commande_id: str
    suggested_zone: str
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class PlacementConfirmedEvent:
    """Operator confirmed zone assignment"""
    commande_id: str
    zone_id: str
    bidons_assigned: int
    operator_id: str
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class ZoneOccupancyUpdatedEvent:
    """Zone occupancy updated"""
    zone_id: str
    current_occupancy: int
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


# MONITORING EVENTS

@dataclass
class SensorDataSimulatedEvent:
    """Sensor readings simulated"""
    zone_id: str
    temperature: float
    humidity: float
    luminosity: float
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class AnomalyDetectedEvent:
    """Sensor anomaly detected"""
    alert_id: str
    zone_id: str
    anomaly_type: str
    sensor_value: float
    severity: str
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class RelocationConfirmedEvent:
    """Operator confirmed bidon relocation"""
    alert_id: str
    zone_id_from: str
    zone_id_to: str
    bidons_relocated: int
    operator_id: str
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


# SORTIE EVENTS

@dataclass
class KanbanCreatedEvent:
    """Atelier requested oil via kanban"""
    kanban_id: str
    quantity_kg: float
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class BidonSelectionProposedEvent:
    """System selected FIFO bidons"""
    kanban_id: str
    bidons_selected: int
    total_kg: float
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class SortieConfirmedEvent:
    """Operator confirmed bidons exit"""
    kanban_id: str
    bidons_exited: int
    total_kg: float
    operator_id: str
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class BidDamageReportedEvent:
    """Bidon marked as damaged/unusable"""
    bidon_id: str
    commande_id: str
    reason: str
    operator_id: str
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()
