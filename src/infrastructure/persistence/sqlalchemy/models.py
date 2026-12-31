"""
SQLAlchemy ORM Models - Database schema
Represents all tables in the database
"""

from datetime import datetime
from sqlalchemy import Column, String, Float, Integer, DateTime, Boolean, ForeignKey, Text
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class BidonModel(Base):
    """Bidon (oil barrel) - represents one 30kg container"""
    __tablename__ = "bidons"
    
    bidon_id = Column(String, primary_key=True, index=True)
    bl_id = Column(String, ForeignKey("bordereau_livraisons.bl_id"))
    commande_id = Column(String, ForeignKey("commandes.commande_id"))
    poids_declare_kg = Column(Float, nullable=False)
    poids_reel_kg = Column(Float, nullable=True)
    est_conforme = Column(Boolean, nullable=True)
    offset_kg = Column(Float, nullable=True)
    zone_id = Column(String, ForeignKey("zones.zone_id"), nullable=True)
    statut = Column(String, default="declared")
    date_creation = Column(DateTime, default=datetime.now)
    date_pesee = Column(DateTime, nullable=True)
    pesee_timestamp_initial = Column(DateTime, nullable=True)  # Initial weighing time - NEVER changes
    date_placement = Column(DateTime, nullable=True)
    last_updated = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    
    # Weighing confirmation fields
    conformity_source = Column(String, nullable=True)  # 'auto', 'validation_manuelle', 'rejet_manuel'
    conformity_reason = Column(Text, nullable=True)  # Operator override reason
    status_at_weighing = Column(String, nullable=True)  # Status when first weighed (conforme/non_conforme)
    conformity_origin = Column(String, nullable=True)  # 'auto' or 'manual' - how status was determined
    confirmation_operator_id = Column(String, ForeignKey("operators.operator_id"), nullable=True)
    confirmation_timestamp = Column(DateTime, nullable=True)
    
    # Placement fields
    placement_operator_id = Column(String, ForeignKey("operators.operator_id"), nullable=True)  # Operator who placed bidon in zone
    placement_timestamp = Column(DateTime, nullable=True)  # When bidon was placed in zone
    qr_code_path = Column(String, nullable=True)  # Path to generated QR code image

    # Kanban / sortie / dommage (colonnes ajoutées en version 3, toutes facultatives)
    kanban_status = Column(String, nullable=True)  # None (en stock), pending_exit, in_preparation, exited
    kanban_updated_at = Column(DateTime, nullable=True)
    last_zone_id = Column(String, nullable=True)  # Dernière zone occupée avant sortie / dommage / retour
    date_sortie = Column(DateTime, nullable=True)
    sortie_operator_id = Column(String, nullable=True)
    damage_reason = Column(Text, nullable=True)
    date_dommage = Column(DateTime, nullable=True)
    damage_operator_id = Column(String, nullable=True)

    # Relationships
    commande = relationship("CommandeModel", back_populates="bidons")
    zone = relationship("ZoneModel", back_populates="bidons")


class CommandeModel(Base):
    """Commande (purchase order) - links BC and BL"""
    __tablename__ = "commandes"
    
    commande_id = Column(String, primary_key=True, index=True)
    bc_reference = Column(String, unique=True)
    bl_reference = Column(String, nullable=True)
    quantity_expected_kg = Column(Float)
    quantity_expected_bidons = Column(Integer)
    quantity_received_kg = Column(Float, default=0)
    quantity_received_bidons = Column(Integer, default=0)
    quantity_exited_kg = Column(Float, default=0)
    quantity_exited_bidons = Column(Integer, default=0)
    statut = Column(String, default="created")
    date_creation = Column(DateTime, default=datetime.now)
    date_pesee_start = Column(DateTime, nullable=True)
    date_pesee_end = Column(DateTime, nullable=True)
    date_placement_start = Column(DateTime, nullable=True)
    date_placement_end = Column(DateTime, nullable=True)
    date_completion = Column(DateTime, nullable=True)
    date_souhaitee = Column(DateTime, nullable=True)
    
    # Relationships
    bidons = relationship("BidonModel", back_populates="commande", cascade="all, delete-orphan")


class ZoneModel(Base):
    """Zone - warehouse storage area (6 zones total + 1 red zone)"""
    __tablename__ = "zones"
    
    zone_id = Column(String, primary_key=True, index=True)
    zone_name = Column(String)
    places_total = Column(Integer, default=100)
    places_occupied = Column(Integer, default=0)
    proximity = Column(String)  # RIGHT, MIDDLE, LEFT, or RED_ZONE
    date_created = Column(DateTime, default=datetime.now)
    is_red_zone = Column(Boolean, default=False)  # True for non-conformes zone
    
    # Relationships
    bidons = relationship("BidonModel", back_populates="zone")


class ProposalModel(Base):
    """Proposal - multi-phase decision (propose -> confirm/reject)"""
    __tablename__ = "proposals"
    
    proposal_id = Column(String, primary_key=True, index=True)
    proposal_type = Column(String)  # WEIGHING_CONFORMITY, ZONE_PLACEMENT, RELOCATION, SORTIE_KANBAN
    bidon_id = Column(String, ForeignKey("bidons.bidon_id"), nullable=True)
    commande_id = Column(String, ForeignKey("commandes.commande_id"), nullable=True)
    proposed_value = Column(String)  # What system proposes (CONFORMING, NON_CONFORMING, Zone Z03, etc)
    operator_choice = Column(String, nullable=True)  # What operator chose (A=Confirm, B=Reject, C=Override)
    comment = Column(Text, nullable=True)  # Reason for B or C choice
    operator_id = Column(String, nullable=True)
    admin_id = Column(String, nullable=True)
    statut = Column(String, default="pending")  # pending, confirmed, rejected
    date_created = Column(DateTime, default=datetime.now)
    date_confirmed = Column(DateTime, nullable=True)


class AlertModel(Base):
    """Alert - sensor anomaly detection"""
    __tablename__ = "alerts"
    
    alert_id = Column(String, primary_key=True, index=True)
    zone_id = Column(String, ForeignKey("zones.zone_id"))
    alert_type = Column(String)  # TEMPERATURE_TOO_HIGH, HUMIDITY_TOO_LOW, LUMINOSITY_EXCESSIVE, etc
    severity = Column(String)  # LOW, MEDIUM, HIGH, CRITICAL
    message = Column(String)
    # Optional fields used by repository and APIs
    sensor_value = Column(Float, nullable=True)
    threshold_min = Column(Float, nullable=True)
    threshold_max = Column(Float, nullable=True)
    operator_id = Column(String, nullable=True)
    resolution_action = Column(String, nullable=True)
    statut = Column(String, default="open")  # open, resolved, acknowledged
    date_created = Column(DateTime, default=datetime.now)
    date_resolved = Column(DateTime, nullable=True)


class SensorDataModel(Base):
    """Sensor reading - temperature, humidity, light data"""
    __tablename__ = "sensor_data"
    
    sensor_id = Column(String, primary_key=True, index=True)
    zone_id = Column(String, ForeignKey("zones.zone_id"))
    temperature_celsius = Column(Float)
    humidity_percent = Column(Float)
    luminosity_lux = Column(Float)
    timestamp = Column(DateTime, default=datetime.now, index=True)


class TempZoneStateModel(Base):
    """Temporary Zone lifecycle state (e.g., Z00 timebox management)"""
    __tablename__ = "temp_zone_states"

    zone_id = Column(String, primary_key=True, index=True)  # e.g., Z00
    original_zone_id = Column(String, nullable=False)        # e.g., Z03
    created_for_alert_id = Column(String, ForeignKey("alerts.alert_id"))
    expires_at = Column(DateTime, nullable=False)
    extensions_used = Column(Integer, default=0)
    extensions_limit = Column(Integer, default=10)
    temp_status = Column(String, default="ACTIVE")  # ACTIVE, EXPIRED, RESOLVED
    date_created = Column(DateTime, default=datetime.now)
    date_updated = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class OperatorModel(Base):
    """Operator - user account"""
    __tablename__ = "operators"
    
    operator_id = Column(String, primary_key=True, index=True)
    username = Column(String, unique=True)
    password_hash = Column(String, nullable=True)  # Hashed password for authentication
    role = Column(String)  # PURCHASING, WAREHOUSE, ADMIN
    date_created = Column(DateTime, default=datetime.now)


class BordereauLivraisonModel(Base):
    """Bordereau Livraison - delivery slip from supplier"""
    __tablename__ = "bordereau_livraisons"
    
    bl_id = Column(String, primary_key=True, index=True)
    commande_id = Column(String, ForeignKey("commandes.commande_id"))
    nb_bidons = Column(Integer)
    total_kg = Column(Float)
    date_livraison = Column(DateTime)
    date_reception = Column(DateTime, default=datetime.now)


class NonConformesTrackingModel(Base):
    """Track non-conformes bidons for red zone storage"""
    __tablename__ = "non_conformes_tracking"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    bidon_id = Column(String, ForeignKey("bidons.bidon_id"), index=True)
    bl_id = Column(String, ForeignKey("bordereau_livraisons.bl_id"))
    operator_id = Column(String, ForeignKey("operators.operator_id"))
    reason = Column(Text, nullable=False)  # Operator's reason for rejection
    pesee_timestamp = Column(DateTime, nullable=False)
    current_status = Column(String, default="in_red_zone")  # in_red_zone, return_initiated, returned
    date_created = Column(DateTime, default=datetime.now)
    date_updated = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class ReturnProcedureModel(Base):
    """Track return procedures for non-conformes bidons"""
    __tablename__ = "return_procedures"
    
    procedure_id = Column(String, primary_key=True, index=True)
    bidon_ids = Column(Text, nullable=False)  # Comma-separated list of bidon_ids
    operator_id = Column(String, ForeignKey("operators.operator_id"))
    reason_summary = Column(Text)  # Summary of return reasons
    status = Column(String, default="pending")  # pending, in_progress, completed
    date_initiated = Column(DateTime, default=datetime.now)
    date_completed = Column(DateTime, nullable=True)
    date_reception = Column(DateTime, default=datetime.now)


class AuditLogModel(Base):
    """Audit log for tracking user actions"""
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.now, index=True)
    operator_id = Column(String, ForeignKey("operators.operator_id"), nullable=True)
    username = Column(String, nullable=True)
    action = Column(String, nullable=False, index=True)  # LOGIN, LOGOUT, CREATE, UPDATE, DELETE, etc.
    endpoint = Column(String, nullable=True)
    method = Column(String, nullable=True)
    ip_address = Column(String, nullable=True)
    user_agent = Column(String, nullable=True)
    resource_type = Column(String, nullable=True)  # bidon, commande, zone, etc.
    resource_id = Column(String, nullable=True)
    details = Column(Text, nullable=True)  # JSON string with additional details
    status = Column(String, default="success")  # success, failure