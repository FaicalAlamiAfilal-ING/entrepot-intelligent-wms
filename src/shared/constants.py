"""
Shared Constants - Business and System Constants

All enum names and values are in English to avoid accent/naming issues.
"""

from enum import Enum

# ============================================================================
# BIDON CONSTANTS
# ============================================================================
PRODUCT_NAME = "Huile d'olive"
SUPPLIER_NAME = "Fournisseur simulé"  # Aucun envoi réel : la livraison est simulée
DEFAULT_BIDON_WEIGHT_KG = 30.0  # Standard olive oil bidon weight
DEFAULT_TOLERANCE_PERCENT = 2.5  # +/-2.5% tolerance for weight
MIN_ACCEPTABLE_WEIGHT_KG = DEFAULT_BIDON_WEIGHT_KG * (1 - DEFAULT_TOLERANCE_PERCENT / 100)
MAX_ACCEPTABLE_WEIGHT_KG = DEFAULT_BIDON_WEIGHT_KG * (1 + DEFAULT_TOLERANCE_PERCENT / 100)

# ============================================================================
# ZONE CONSTANTS
# ============================================================================
ZONE_CAPACITY = 100  # Each zone has 100 places
TOTAL_ZONES = 6  # Z01-Z06

ZONE_LAYOUT = {
    "Z01": {"row": 1, "col": 1, "proximity": "LEFT"},    # Left
    "Z02": {"row": 1, "col": 2, "proximity": "MIDDLE"},  # Middle
    "Z03": {"row": 1, "col": 3, "proximity": "RIGHT"},   # Right (closest to atelier)
    "Z04": {"row": 2, "col": 1, "proximity": "LEFT"},    # Left
    "Z05": {"row": 2, "col": 2, "proximity": "MIDDLE"},  # Middle
    "Z06": {"row": 2, "col": 3, "proximity": "RIGHT"},   # Right (closest to atelier)
}

# Zones spéciales : jamais proposées pour un placement normal
TEMP_ZONE_ID = "Z00"      # Zone temporaire (mise à l'abri pendant une alerte)
RED_ZONE_ID = "Z07"       # Zone rouge (bidons non conformes en attente de retour)
RED_ZONE_CAPACITY = 9999  # Zone rouge : pas de limite pratique

SPECIAL_ZONES = {
    TEMP_ZONE_ID: {"row": 0, "col": 0, "proximity": "TEMP", "capacity": ZONE_CAPACITY},
    RED_ZONE_ID: {"row": 0, "col": 0, "proximity": "RED_ZONE", "capacity": RED_ZONE_CAPACITY},
}

# Zone temporaire : 3 minutes, prolongeable 2 fois d'une minute (5 minutes au plus)
TEMP_ZONE_BASE_MINUTES = 3
TEMP_ZONE_EXTENSION_MINUTES = 1
TEMP_ZONE_MAX_EXTENSIONS = 2

# Zone priority for allocation (closer to atelier first)
ZONE_PRIORITY = ["Z03", "Z06", "Z02", "Z05", "Z01", "Z04"]

# ============================================================================
# DATE TOLERANCE CONSTANTS
# ============================================================================
DAYS_EARLY_TOLERANCE = 3   # Bad if >3 days before desired date
DAYS_LATE_TOLERANCE = 1    # Bad if >1 day after desired date

# ============================================================================
# SENSOR THRESHOLDS
# ============================================================================
SENSOR_THRESHOLDS = {
    "temperature": {
        "min": 18.0,
        "max": 23.0,
        "unit": "°C",
        "optimal_range": (18.0, 23.0),
    },
    "humidity": {
        "min": 45.0,
        "max": 55.0,
        "unit": "%",
        "optimal_range": (45.0, 55.0),
    },
    "luminosity": {
        "min": 300.0,
        "max": 700.0,
        "unit": "lux",
        "optimal_range": (300.0, 700.0),
    },
}

# ============================================================================
# OPERATOR ROLES & PERMISSIONS
# ============================================================================


class OperatorRole(str, Enum):
    """Operator roles in the system"""
    PURCHASING = "purchasing"    # Creates BC only
    WAREHOUSE = "warehouse"      # Receives, weighs, places
    ADMIN = "admin"              # Full permissions


class OperatorPermission(str, Enum):
    """Fine-grained permissions"""
    CREATE_BC = "create_bc"
    UPLOAD_BL = "upload_bl"
    VALIDATE_WEIGHING = "validate_weighing"
    OVERRIDE_CONFORMITY = "override_conformity"
    CONFIRM_PLACEMENT = "confirm_placement"
    MANAGE_ALERTS = "manage_alerts"
    CONFIRM_RELOCATION = "confirm_relocation"
    PROCESS_SORTIE = "process_sortie"
    HANDLE_DAMAGE = "handle_damage"
    ADMIN_OPERATIONS = "admin_operations"


# Map roles to permissions
ROLE_PERMISSIONS = {
    OperatorRole.PURCHASING: [
        OperatorPermission.CREATE_BC,
    ],
    OperatorRole.WAREHOUSE: [
        OperatorPermission.UPLOAD_BL,
        OperatorPermission.VALIDATE_WEIGHING,
        OperatorPermission.OVERRIDE_CONFORMITY,
        OperatorPermission.CONFIRM_PLACEMENT,
        OperatorPermission.MANAGE_ALERTS,
        OperatorPermission.CONFIRM_RELOCATION,
        OperatorPermission.PROCESS_SORTIE,
        OperatorPermission.HANDLE_DAMAGE,
    ],
    OperatorRole.ADMIN: [
        OperatorPermission.CREATE_BC,
        OperatorPermission.UPLOAD_BL,
        OperatorPermission.VALIDATE_WEIGHING,
        OperatorPermission.OVERRIDE_CONFORMITY,
        OperatorPermission.CONFIRM_PLACEMENT,
        OperatorPermission.MANAGE_ALERTS,
        OperatorPermission.CONFIRM_RELOCATION,
        OperatorPermission.PROCESS_SORTIE,
        OperatorPermission.HANDLE_DAMAGE,
        OperatorPermission.ADMIN_OPERATIONS,
    ],
}

# ============================================================================
# BIDON STATUS ENUMS
# ============================================================================


class BidonStatus(str, Enum):
    """Bidon lifecycle status"""
    PENDING_WEIGHING = "pending_weighing"
    CONFORMING = "conforming"
    NON_CONFORMING = "non_conforming"
    NON_CONFORMING_PENDING_RETURN = "non_conforming_pending_return"
    CONFORMING_OVERRIDE = "conforming_override"   # Manually accepted despite non-conformity
    REJECTED = "rejected"
    IN_STOCK = "in_stock"
    DAMAGED = "damaged"
    EXITED = "exited"


# Bidons acceptés mais pas encore rangés
PLACEABLE_STATUSES = (BidonStatus.CONFORMING, BidonStatus.CONFORMING_OVERRIDE)

# Bidons qui occupent réellement une place dans une zone
PHYSICAL_STATUSES = (BidonStatus.IN_STOCK, BidonStatus.NON_CONFORMING_PENDING_RETURN)


class KanbanStep(str, Enum):
    """Étapes du tableau de sortie"""
    PENDING_EXIT = "pending_exit"        # À sortir
    IN_PREPARATION = "in_preparation"    # En préparation
    EXITED = "exited"                    # Sorti


class ConformityStatus(str, Enum):
    """Conformity check result"""
    CONFORMING = "conforming"
    NON_CONFORMING = "non_conforming"


# ============================================================================
# COMMANDE STATUS ENUMS
# ============================================================================


class CommandeStatus(str, Enum):
    """Order lifecycle status"""
    PENDING_WEIGHING = "pending_weighing"
    WEIGHING_IN_PROGRESS = "weighing_in_progress"
    PENDING_PLACEMENT = "pending_placement"
    PLACEMENT_IN_PROGRESS = "placement_in_progress"
    IN_STOCK = "in_stock"                   # After placement is confirmed
    COMPLETE = "complete"
    EXITED = "exited"                       # All bidons left the warehouse
    CANCELLED = "cancelled"


# ============================================================================
# PROPOSAL STATUS ENUMS
# ============================================================================


class ProposalType(str, Enum):
    """Proposal type"""
    WEIGHING_CONFORMITY = "weighing_conformity"
    ZONE_PLACEMENT = "zone_placement"
    RELOCATION_ALERT = "relocation_alert"
    SORTIE_KANBAN = "sortie_kanban"
    DAMAGE_INCIDENT = "damage_incident"


class ProposalStatus(str, Enum):
    """Proposal lifecycle status"""
    PENDING = "pending"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


# ============================================================================
# ALERT STATUS ENUMS
# ============================================================================

# BUG-01 FIX: Consolidated AlertType and AlertSeverity here as the single
# source of truth. Previously duplicated in alert.py (with LUMINOSITY_*)
# and here (with LIGHT_*). Now uses the correct LUMINOSITY_* values.

class AlertType(str, Enum):
    """Sensor anomaly types"""
    TEMPERATURE_TOO_LOW = "temperature_too_low"
    TEMPERATURE_TOO_HIGH = "temperature_too_high"
    HUMIDITY_TOO_LOW = "humidity_too_low"
    HUMIDITY_TOO_HIGH = "humidity_too_high"
    LUMINOSITY_TOO_LOW = "luminosity_too_low"
    LUMINOSITY_TOO_HIGH = "luminosity_too_high"


class AlertSeverity(str, Enum):
    """Impact severity"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AlertStatus(str, Enum):
    """Alert lifecycle status"""
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    PENDING_ACTION = "pending_action"
    RESOLVED = "resolved"
    CLOSED = "closed"


# ============================================================================
# WEIGHT CONSTANTS
# ============================================================================
MAX_WEIGHT_KG = 100.0  # Upper sanity-check limit for bidon weight


# ============================================================================
# ID GENERATION PREFIXES
# ============================================================================

ID_PREFIXES = {
    "BC": "BC",
    "BL": "BL",
    "CMD": "CMD",
    "BID": "BID",
    "ALERT": "ALERT",
    "PROPOSAL": "PROPOSAL",
    "NC": "NC",
}
