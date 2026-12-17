"""Application bootstrap sequence for MobileHeroTool."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass

from mobileherotool import __version__
from mobileherotool.core.config import AppSettings, ConfigManager
from mobileherotool.core.container import ServiceContainer
from mobileherotool.core.environment import EnvironmentReport, validate_environment
from mobileherotool.core.exceptions import install_global_exception_handlers
from mobileherotool.core.logging_setup import setup_logging, shutdown_logging
from mobileherotool.core.shutdown import ShutdownManager
from mobileherotool.core.state import AppStateManager
from mobileherotool.adapters import (
    AdbAdapter,
    FastbootAdapter,
    MtpDiscoveryAdapter,
    SerialPortAdapter,
    WindowsUsbDiscoveryAdapter,
)
from mobileherotool.backup.service import DefaultBackupManager
from mobileherotool.db.catalog_seed import seed_catalog_reference_data
from mobileherotool.db.migrations import upgrade_database
from mobileherotool.db.models import AuditLogRecord
from mobileherotool.db.session import DatabaseManager
from mobileherotool.domain.statuses import AppLifecycleState, DiagnosticOutcome
from mobileherotool.diagnostics.android_diagnostics import (
    AndroidDiagnosticsService,
    AndroidUtilitiesService,
)
from mobileherotool.diagnostics.lock_classification import LockClassificationEngine
from mobileherotool.diagnostics.network_diagnostics import DefaultNetworkDiagnosticsService
from mobileherotool.enterprise.service import EnterpriseRecoveryService
from mobileherotool.firmware.inspector import DefaultFirmwareInspector
from mobileherotool.licensing.service import DefaultLicenseManager
from mobileherotool.plugins.registry import DefaultPluginRegistry
from mobileherotool.recovery.knowledge_base import ManufacturerKnowledgeBase
from mobileherotool.recovery.previous_owner_service import PreviousOwnerRecoveryService
from mobileherotool.recovery.seller_communication import SellerCommunicationService
from mobileherotool.recovery.verification_inspector import (
    PrePurchaseInspectorService,
    RecoveryVerificationService,
)
from mobileherotool.recovery.workflow_service import DefaultRecoveryWorkflowService
from mobileherotool.reporting.inspection_report import InspectionReportExporter
from mobileherotool.reporting.lock_report import LockReportExporter
from mobileherotool.reporting.report_center import UnifiedReportService
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository
from mobileherotool.repositories.catalog_repository import SqlAlchemyDeviceCatalogRepository
from mobileherotool.repositories.recovery_repository import SqlAlchemyRecoveryCaseRepository
from mobileherotool.security.document_vault import DocumentVault
from mobileherotool.services.catalog_service import DeviceCatalogService
from mobileherotool.services.compatibility_engine import CompatibilityEngine
from mobileherotool.services.device_service import DefaultDeviceService
from mobileherotool.services.driver_manager import DriverManagerService
from mobileherotool.services.help_center import HelpCenterService
from mobileherotool.services.operation_engine import OperationEngine
from mobileherotool.services.operation_orchestrator import DefaultOperationOrchestrator
from mobileherotool.updates.service import DefaultUpdateManager


@dataclass
class ApplicationContext:
    """Holds initialized core services for the running application."""

    container: ServiceContainer
    config_manager: ConfigManager
    database_manager: DatabaseManager
    state_manager: AppStateManager
    shutdown_manager: ShutdownManager
    logger: logging.Logger
    environment_report: EnvironmentReport

    def shutdown(self) -> list[tuple[str, Exception]]:
        """Execute reliable shutdown of all application resources."""
        return self.shutdown_manager.shutdown()


def bootstrap_application(
    *,
    settings: AppSettings | None = None,
    validate_env: bool = True,
    run_migrations: bool = True,
    console_logging: bool = True,
) -> ApplicationContext:
    """Initialize environment, configuration, logging, database, DI, and state."""
    state_manager = AppStateManager()
    container = ServiceContainer()
    container.register_instance(AppStateManager, state_manager)

    try:
        state_manager.transition_to(AppLifecycleState.VALIDATING_ENVIRONMENT)
        env_report = validate_environment(raise_on_error=validate_env)
        container.register_instance(EnvironmentReport, env_report)

        state_manager.transition_to(AppLifecycleState.INITIALIZING_CONFIG)
        config_manager = ConfigManager(settings=settings)
        config_manager.ensure_directories()
        container.register_instance(ConfigManager, config_manager)
        container.register_instance(AppSettings, config_manager.settings)

        state_manager.transition_to(AppLifecycleState.INITIALIZING_LOGGING)
        logger = setup_logging(
            config_manager.settings.log_dir,
            log_level=config_manager.settings.log_level,
            console=console_logging,
        )
        install_global_exception_handlers(logger)
        container.register_instance(logging.Logger, logger)

        shutdown_manager = ShutdownManager(logger=logger)
        container.register_instance(ShutdownManager, shutdown_manager)

        logger.info(
            "Starting MobileHeroTool v%s (env=%s, python=%s, os=%s %s)",
            __version__,
            config_manager.settings.env,
            env_report.python_version,
            env_report.platform_system,
            env_report.platform_machine,
        )

        state_manager.transition_to(AppLifecycleState.INITIALIZING_DATABASE)
        if run_migrations:
            upgrade_database(config_manager.settings.database_url)

        db_manager = DatabaseManager(
            config_manager.settings.database_url,
            echo=config_manager.settings.db_echo,
        )
        db_manager.health_check()
        container.register_instance(DatabaseManager, db_manager)

        audit_repo = SqlAlchemyAuditLogRepository(db_manager)
        container.register_instance(SqlAlchemyAuditLogRepository, audit_repo)

        if run_migrations:
            seed_catalog_reference_data(db_manager)

        catalog_repo = SqlAlchemyDeviceCatalogRepository(db_manager)
        container.register_instance(SqlAlchemyDeviceCatalogRepository, catalog_repo)

        catalog_service = DeviceCatalogService(
            repository=catalog_repo,
            db_path=config_manager.settings.resolved_db_path,
        )
        container.register_instance(DeviceCatalogService, catalog_service)

        compatibility_engine = CompatibilityEngine(catalog_repository=catalog_repo)
        container.register_instance(CompatibilityEngine, compatibility_engine)

        orchestrator = DefaultOperationOrchestrator(
            compatibility_engine=compatibility_engine,
            audit_repository=audit_repo,
        )
        container.register_instance(DefaultOperationOrchestrator, orchestrator)

        operation_engine = OperationEngine(
            compatibility_engine=compatibility_engine,
            audit_repository=audit_repo,
            logger=logger,
        )
        container.register_instance(OperationEngine, operation_engine)
        shutdown_manager.register("operation_engine", operation_engine.shutdown)

        recovery_repo = SqlAlchemyRecoveryCaseRepository(db_manager)
        container.register_instance(SqlAlchemyRecoveryCaseRepository, recovery_repo)

        vault_dir = config_manager.settings.data_dir / "recovery_vault"
        document_vault = DocumentVault(vault_dir=vault_dir)
        container.register_instance(DocumentVault, document_vault)

        knowledge_base = ManufacturerKnowledgeBase()
        container.register_instance(ManufacturerKnowledgeBase, knowledge_base)

        recovery_service = DefaultRecoveryWorkflowService(
            repository=recovery_repo,
            vault=document_vault,
            audit_repository=audit_repo,
            knowledge_base=knowledge_base,
        )
        container.register_instance(DefaultRecoveryWorkflowService, recovery_service)

        previous_owner_service = PreviousOwnerRecoveryService(
            audit_repository=audit_repo,
            recovery_repository=recovery_repo,
        )
        container.register_instance(PreviousOwnerRecoveryService, previous_owner_service)

        seller_comm_service = SellerCommunicationService(
            db_manager=db_manager,
            vault=document_vault,
            audit_repository=audit_repo,
        )
        container.register_instance(SellerCommunicationService, seller_comm_service)

        pre_purchase_inspector = PrePurchaseInspectorService(
            catalog_repository=catalog_repo,
            knowledge_base=knowledge_base,
            audit_repository=audit_repo,
        )
        container.register_instance(PrePurchaseInspectorService, pre_purchase_inspector)

        recovery_verifier = RecoveryVerificationService(audit_repository=audit_repo)
        container.register_instance(RecoveryVerificationService, recovery_verifier)

        inspection_exporter = InspectionReportExporter()
        container.register_instance(InspectionReportExporter, inspection_exporter)

        unified_reports = UnifiedReportService()
        container.register_instance(UnifiedReportService, unified_reports)

        help_center = HelpCenterService(knowledge_base=knowledge_base)
        container.register_instance(HelpCenterService, help_center)

        backup_manager = DefaultBackupManager(
            db_manager=db_manager,
            vault=document_vault,
            compatibility_engine=compatibility_engine,
            audit_repository=audit_repo,
        )
        container.register_instance(DefaultBackupManager, backup_manager)

        firmware_inspector = DefaultFirmwareInspector(
            inventory_path=config_manager.settings.data_dir / "firmware_inventory.json",
            catalog_repository=catalog_repo,
            compatibility_engine=compatibility_engine,
            audit_repository=audit_repo,
        )
        container.register_instance(DefaultFirmwareInspector, firmware_inspector)

        lock_engine = LockClassificationEngine(audit_repository=audit_repo)
        container.register_instance(LockClassificationEngine, lock_engine)

        lock_exporter = LockReportExporter()
        container.register_instance(LockReportExporter, lock_exporter)

        enterprise_service = EnterpriseRecoveryService(
            db_manager=db_manager,
            audit_repository=audit_repo,
        )
        container.register_instance(EnterpriseRecoveryService, enterprise_service)

        adb_adapter = AdbAdapter()
        fastboot_adapter = FastbootAdapter()
        usb_adapter = WindowsUsbDiscoveryAdapter()
        serial_adapter = SerialPortAdapter()
        mtp_adapter = MtpDiscoveryAdapter()

        container.register_instance(AdbAdapter, adb_adapter)
        container.register_instance(FastbootAdapter, fastboot_adapter)
        container.register_instance(WindowsUsbDiscoveryAdapter, usb_adapter)
        container.register_instance(SerialPortAdapter, serial_adapter)
        container.register_instance(MtpDiscoveryAdapter, mtp_adapter)

        android_diag = AndroidDiagnosticsService(
            transport_adapter=adb_adapter,
            audit_repository=audit_repo,
        )
        container.register_instance(AndroidDiagnosticsService, android_diag)

        android_utils = AndroidUtilitiesService(
            transport_adapter=adb_adapter,
            audit_repository=audit_repo,
        )
        container.register_instance(AndroidUtilitiesService, android_utils)

        driver_manager = DriverManagerService(usb_adapter=usb_adapter)
        container.register_instance(DriverManagerService, driver_manager)

        license_manager = DefaultLicenseManager()
        container.register_instance(DefaultLicenseManager, license_manager)

        update_manager = DefaultUpdateManager()
        container.register_instance(DefaultUpdateManager, update_manager)

        network_diag = DefaultNetworkDiagnosticsService(
            transport_adapter=adb_adapter,
            compatibility_engine=compatibility_engine,
            audit_repository=audit_repo,
        )
        container.register_instance(DefaultNetworkDiagnosticsService, network_diag)

        plugin_registry = DefaultPluginRegistry(logger=logger)
        plugin_registry.load_plugins()
        container.register_instance(DefaultPluginRegistry, plugin_registry)

        device_service = DefaultDeviceService(
            state_manager=state_manager,
            discovery_adapters=[
                adb_adapter,
                fastboot_adapter,
                usb_adapter,
                serial_adapter,
                mtp_adapter,
            ],
            transport_adapters=[adb_adapter, fastboot_adapter],
            plugin_registry=plugin_registry,
        )
        container.register_instance(DefaultDeviceService, device_service)

        if run_migrations:
            with db_manager.session_scope() as session:
                session.add(
                    AuditLogRecord(
                        event_type="APP_STARTUP",
                        actor="system",
                        target="application",
                        outcome=DiagnosticOutcome.VERIFIED.value,
                        details_json=json.dumps({"version": __version__}),
                    )
                )

        # Register shutdown hooks in order; ShutdownManager runs them in LIFO order.
        # Registered first -> runs last (logging shutdown).
        shutdown_manager.register("logging", shutdown_logging)
        shutdown_manager.register("database", db_manager.dispose)
        shutdown_manager.register(
            "state_stopped",
            lambda: state_manager.transition_to(AppLifecycleState.STOPPED),
        )
        shutdown_manager.register(
            "state_shutting_down",
            lambda: state_manager.transition_to(AppLifecycleState.SHUTTING_DOWN),
        )

        state_manager.transition_to(AppLifecycleState.READY)
        logger.info("MobileHeroTool bootstrap completed successfully (READY).")

        return ApplicationContext(
            container=container,
            config_manager=config_manager,
            database_manager=db_manager,
            state_manager=state_manager,
            shutdown_manager=shutdown_manager,
            logger=logger,
            environment_report=env_report,
        )
    except Exception as exc:
        state_manager.transition_to(AppLifecycleState.ERROR, error=str(exc))
        raise
