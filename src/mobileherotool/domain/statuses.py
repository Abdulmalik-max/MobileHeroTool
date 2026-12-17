"""Domain status enumerations for MobileHeroTool."""

from enum import StrEnum


class FeatureStatus(StrEnum):
    """Feature readiness status per project specification."""

    IMPLEMENTED = "IMPLEMENTED"
    EXPERIMENTAL = "EXPERIMENTAL"
    NOT_AVAILABLE = "NOT_AVAILABLE"
    UNSUPPORTED = "UNSUPPORTED"


class AppLifecycleState(StrEnum):
    """Application lifecycle states."""

    UNINITIALIZED = "UNINITIALIZED"
    VALIDATING_ENVIRONMENT = "VALIDATING_ENVIRONMENT"
    INITIALIZING_CONFIG = "INITIALIZING_CONFIG"
    INITIALIZING_LOGGING = "INITIALIZING_LOGGING"
    INITIALIZING_DATABASE = "INITIALIZING_DATABASE"
    READY = "READY"
    SHUTTING_DOWN = "SHUTTING_DOWN"
    STOPPED = "STOPPED"
    ERROR = "ERROR"


class DiagnosticOutcome(StrEnum):
    """Evidence-based diagnostic outcome."""

    UNKNOWN = "UNKNOWN"
    VERIFIED = "VERIFIED"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    ERROR = "ERROR"


class ConnectionTransport(StrEnum):
    """Physical or logical device transport."""

    ADB = "ADB"
    FASTBOOT = "FASTBOOT"
    USB = "USB"
    SERIAL = "SERIAL"
    MTP = "MTP"
    UNKNOWN = "UNKNOWN"


class DeviceMode(StrEnum):
    """Observed Android device operating mode."""

    ANDROID_OS = "ANDROID_OS"
    RECOVERY = "RECOVERY"
    FASTBOOT_BOOTLOADER = "FASTBOOT_BOOTLOADER"
    DOWNLOAD_ODIN = "DOWNLOAD_ODIN"
    EDL_9008 = "EDL_9008"
    UNAUTHORIZED = "UNAUTHORIZED"
    OFFLINE = "OFFLINE"
    UNKNOWN = "UNKNOWN"


class LockType(StrEnum):
    """Classification of device lock / protection state."""

    NONE = "NONE"
    FRP_GOOGLE = "FRP_GOOGLE"
    OEM_ACCOUNT = "OEM_ACCOUNT"
    MDM_ENTERPRISE = "MDM_ENTERPRISE"
    SCREEN_LOCK = "SCREEN_LOCK"
    CARRIER_SIM = "CARRIER_SIM"
    UNKNOWN = "UNKNOWN"


class LockCategory(StrEnum):
    """Detailed lock classification categories for the Lock Classification Engine."""

    GOOGLE_FRP = "GOOGLE_FRP"
    OEM_ACCOUNT_LOCK = "OEM_ACCOUNT_LOCK"
    ENTERPRISE_MDM = "ENTERPRISE_MDM"
    FINANCE_OR_DEVICE_MANAGEMENT_LOCK = "FINANCE_OR_DEVICE_MANAGEMENT_LOCK"
    CARRIER_OR_SIM_LOCK = "CARRIER_OR_SIM_LOCK"
    SCREEN_LOCK = "SCREEN_LOCK"
    UNKNOWN = "UNKNOWN"


class SellerRecoveryScenario(StrEnum):
    """Previous-owner recovery scenarios for second-hand Android devices."""

    SELLER_HAS_ACCESS = "SELLER_HAS_ACCESS"
    SELLER_FORGOT_EMAIL = "SELLER_FORGOT_EMAIL"
    SELLER_FORGOT_PASSWORD = "SELLER_FORGOT_PASSWORD"
    SELLER_NO_RECOVERY_PHONE = "SELLER_NO_RECOVERY_PHONE"
    SELLER_RECENT_PASSWORD_CHANGE = "SELLER_RECENT_PASSWORD_CHANGE"
    SELLER_CANNOT_RECOVER = "SELLER_CANNOT_RECOVER"
    SELLER_UNAVAILABLE = "SELLER_UNAVAILABLE"
    UNKNOWN_RESTRICTION = "UNKNOWN_RESTRICTION"


class VerifiedCaseStatus(StrEnum):
    """Extended lifecycle statuses for verified recovery & pre-purchase cases."""

    OPEN = "OPEN"
    UNDER_DIAGNOSIS = "UNDER_DIAGNOSIS"
    WAITING_FOR_SELLER = "WAITING_FOR_SELLER"
    WAITING_FOR_ACCOUNT_RECOVERY = "WAITING_FOR_ACCOUNT_RECOVERY"
    WAITING_FOR_OEM = "WAITING_FOR_OEM"
    WAITING_FOR_REFUND = "WAITING_FOR_REFUND"
    VERIFICATION_PENDING = "VERIFICATION_PENDING"
    RECOVERED = "RECOVERED"
    RETURNED = "RETURNED"
    CLOSED = "CLOSED"
    UNRESOLVED = "UNRESOLVED"


class RecoveryCaseStatus(StrEnum):
    """Lifecycle status for a Used Device Recovery Center FRP case."""

    OPEN = "OPEN"
    OWNERSHIP_PENDING = "OWNERSHIP_PENDING"
    OWNERSHIP_VERIFIED = "OWNERSHIP_VERIFIED"
    GUIDANCE_IN_PROGRESS = "GUIDANCE_IN_PROGRESS"
    OEM_ESCALATED = "OEM_ESCALATED"
    RESOLVED_VERIFIED = "RESOLVED_VERIFIED"
    CLOSED_UNRESOLVED = "CLOSED_UNRESOLVED"


class OperationRiskLevel(StrEnum):
    """Risk classification for security confirmation gates."""

    READ_ONLY = "READ_ONLY"
    LOW_RISK = "LOW_RISK"
    STANDARD = "STANDARD"
    MODIFYING = "MODIFYING"
    DESTRUCTIVE = "DESTRUCTIVE"
    PROTECTED = "PROTECTED"


class OperationExecutionState(StrEnum):
    """Execution states for the central Operation Engine."""

    QUEUED = "QUEUED"
    VALIDATING = "VALIDATING"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    TIMED_OUT = "TIMED_OUT"
    BLOCKED = "BLOCKED"


class CompatibilityStatus(StrEnum):
    """Result of device-to-operation compatibility check."""

    COMPATIBLE = "COMPATIBLE"
    INCOMPATIBLE = "INCOMPATIBLE"
    REQUIRES_CONFIRMATION = "REQUIRES_CONFIRMATION"
    UNKNOWN = "UNKNOWN"


class CompatibilityDecision(StrEnum):
    """Central Compatibility Engine evaluation decision."""

    SUPPORTED = "SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"
    EXPERIMENTAL = "EXPERIMENTAL"
    UNKNOWN = "UNKNOWN"
    MISSING_REQUIREMENT = "MISSING_REQUIREMENT"
