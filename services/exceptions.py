"""Domain-specific exceptions for the service layer."""


class ServiceError(Exception):
    """Base class for all service-layer errors."""


class DeviceConnectionError(ServiceError):
    """Raised when a biometric device cannot be reached or times out."""


class DeviceSyncError(ServiceError):
    """Raised when attendance synchronisation fails."""


class SMSDeliveryError(ServiceError):
    """Raised when the SMS gateway rejects or fails a message."""


class ReportGenerationError(ServiceError):
    """Raised when a PDF/Excel report cannot be produced."""
