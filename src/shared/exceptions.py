"""
Custom Exceptions - Domain and Application Layer
"""


class PIQWMSException(Exception):
    """Base exception for PIQ WMS"""
    pass


class InvalidInputError(PIQWMSException):
    """Raised when input validation fails"""
    pass


class DomainException(PIQWMSException):
    """Base exception for domain layer violations"""
    pass


class NotFoundError(PIQWMSException):
    """Resource not found"""
    pass


# ============================================================================
# BIDON EXCEPTIONS
# ============================================================================


class BidonException(DomainException):
    """Base bidon exception"""
    pass


class BidonNotFoundError(BidonException):
    """Bidon not found"""
    pass


class BidonAlreadyWeighedError(BidonException):
    """Bidon already weighed"""
    pass


class BidonInvalidWeightError(BidonException):
    """Bidon weight is invalid"""
    pass


class BidonNotConformeError(BidonException):
    """Bidon is not conforme"""
    pass


class NoNonConformesError(BidonException):
    """No non-conformes found to move to Z07"""
    pass


# ============================================================================
# ZONE EXCEPTIONS
# ============================================================================


class ZoneException(DomainException):
    """Base zone exception"""
    pass


class ZoneNotFoundError(ZoneException):
    """Zone not found"""
    pass


class ZoneCapacityExceededError(ZoneException):
    """Zone capacity exceeded (100 places)"""
    pass


class ZoneFullError(ZoneException):
    """No available zones with free capacity"""
    pass


# ============================================================================
# COMMANDE EXCEPTIONS
# ============================================================================


class CommandeException(DomainException):
    """Base commande exception"""
    pass


class CommandeNotFoundError(CommandeException):
    """Commande not found"""
    pass


class CommandeAlreadyProcessedError(CommandeException):
    """Commande already processed"""
    pass


class CommandeInvalidStateError(CommandeException):
    """Commande in invalid state for requested operation"""
    pass


# ============================================================================
# PROPOSAL EXCEPTIONS
# ============================================================================


class ProposalException(DomainException):
    """Base proposal exception"""
    pass


class ProposalNotFoundError(ProposalException):
    """Proposal not found"""
    pass


class ProposalAlreadyConfirmedError(ProposalException):
    """Proposal already confirmed"""
    pass


class ProposalInvalidStateError(ProposalException):
    """Proposal in invalid state"""
    pass


# ============================================================================
# OPERATOR EXCEPTIONS
# ============================================================================


class OperatorException(DomainException):
    """Base operator exception"""
    pass


class OperatorNotFoundError(OperatorException):
    """Operator not found"""
    pass


class OperatorPermissionDeniedError(OperatorException):
    """Operator does not have required permission"""
    pass


# ============================================================================
# VALIDATION EXCEPTIONS
# ============================================================================


class ValidationException(PIQWMSException):
    """Application layer validation error"""
    pass


class InvalidBLFormatError(ValidationException):
    """Invalid BL Excel format"""
    pass


class BCBLMismatchError(ValidationException):
    """BC and BL data mismatch"""
    pass


class InsufficientDataError(ValidationException):
    """Required data is missing"""
    pass


# ============================================================================
# CONFORMITY EXCEPTIONS
# ============================================================================


class ConformityException(DomainException):
    """Base conformity check exception"""
    pass


class InvalidToleranceError(ConformityException):
    """Invalid tolerance specification"""
    pass


# ============================================================================
# REPOSITORY EXCEPTIONS
# ============================================================================


class RepositoryException(PIQWMSException):
    """Base repository exception"""
    pass


class DatabaseException(RepositoryException):
    """Database operation failed"""
    pass


class RecordNotFoundError(RepositoryException):
    """Record not found in database"""
    pass


# ============================================================================
# EVENT EXCEPTIONS
# ============================================================================


class EventException(PIQWMSException):
    """Base event exception"""
    pass


class EventBusException(EventException):
    """Event bus operation failed"""
    pass


# ============================================================================
# GENERIC DOMAIN EXCEPTIONS
# ============================================================================

class InvalidStatusError(DomainException):
    """Invalid status transition or operation"""
    pass


class ValidationError(DomainException):
    """Validation error"""
    pass


class NoAvailableZoneError(DomainException):
    """No zones available for placement"""
    pass


class InsufficientCapacityError(DomainException):
    """Insufficient capacity in zone"""
    pass


class InsufficientQuantityError(DomainException):
    """Insufficient quantity available"""
    pass

