"""Database package for MobileHeroTool."""

from mobileherotool.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from mobileherotool.db.backup_models import BackupRecord, RestorePlanRecord
from mobileherotool.db.catalog_models import (
    AndroidVersion,
    Chipset,
    CompatibilityEvidence,
    ConnectionMode,
    DeviceCompatibility,
    DeviceModel,
    DeviceVariant,
    FirmwareBuild,
    HardwareRevision,
    Manufacturer,
    SupportedOperation,
)
from mobileherotool.db.enterprise_models import (
    EnterpriseAdminRecord,
    EnterpriseDeviceRecord,
    EnterpriseEnrollmentEventRecord,
    EnterpriseOrganizationRecord,
    EnterpriseReassignmentRecord,
    EnterpriseSupportCaseRecord,
)
from mobileherotool.db.migrations import upgrade_database
from mobileherotool.db.models import AppSettingRecord, AuditLogRecord
from mobileherotool.db.recovery_models import (
    RecoveryCaseEventRecord,
    RecoveryCaseRecord,
    RecoveryDocumentRecord,
)
from mobileherotool.db.seller_comm_models import (
    SellerCommunicationLogRecord,
    SellerContactRecord,
    SellerPaymentEvidenceRecord,
)
from mobileherotool.db.session import DatabaseManager

__all__ = [
    "AndroidVersion",
    "AppSettingRecord",
    "AuditLogRecord",
    "Base",
    "Chipset",
    "CompatibilityEvidence",
    "ConnectionMode",
    "DatabaseManager",
    "DeviceCompatibility",
    "DeviceModel",
    "DeviceVariant",
    "FirmwareBuild",
    "HardwareRevision",
    "Manufacturer",
    "SupportedOperation",
    "TimestampMixin",
    "UUIDPrimaryKeyMixin",
    "upgrade_database",
]
