"""Evidence-based MobileHeroTool Lock Classification Engine."""

from __future__ import annotations

from datetime import datetime, timezone

from mobileherotool.domain.models import LockClassificationInput, LockClassificationResult
from mobileherotool.domain.statuses import DiagnosticOutcome, LockCategory
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository

_OFFICIAL_ROUTES: dict[LockCategory, str] = {
    LockCategory.GOOGLE_FRP: (
        "Contact the previous owner to remove the device at myaccount.google.com/device-activity, "
        "use official Google Account Recovery (accounts.google.com/signin/recovery), or present "
        "proof of purchase to an authorized OEM service center."
    ),
    LockCategory.OEM_ACCOUNT_LOCK: (
        "Request the previous owner to sign out from the OEM cloud portal (Samsung Find, Mi Cloud, "
        "Huawei Cloud) or submit proof of purchase through official OEM customer support."
    ),
    LockCategory.ENTERPRISE_MDM: (
        "Contact the managing organization's IT administrator shown on screen to release the "
        "device from MDM / Zero-Touch / Knox Mobile Enrollment, or return to the seller."
    ),
    LockCategory.FINANCE_OR_DEVICE_MANAGEMENT_LOCK: (
        "Contact the financing provider or carrier listed on the lock screen to settle account "
        "obligations or obtain official device release; do not attempt to bypass finance locks."
    ),
    LockCategory.CARRIER_OR_SIM_LOCK: (
        "Request an official SIM network unlock code or eligibility check from the original carrier."
    ),
    LockCategory.SCREEN_LOCK: (
        "Verify ownership documentation. Coordinate with the previous owner before any reset "
        "because an active Google account will trigger FRP after a factory reset."
    ),
    LockCategory.UNKNOWN: (
        "Insufficient evidence to classify lock type. Record exact lock-screen wording, "
        "purchase documentation, or authorized diagnostic output before proceeding."
    ),
}


class LockClassificationEngine:
    """Classifies Android device lock states strictly from verified evidence."""

    def __init__(self, audit_repository: SqlAlchemyAuditLogRepository | None = None) -> None:
        self._audit = audit_repository

    def classify(self, data: LockClassificationInput) -> LockClassificationResult:
        """Evaluate multi-source evidence and return a LockClassificationResult."""
        now = datetime.now(timezone.utc)
        device_info = self._extract_device_info(data)
        text = data.user_lock_screen_text.strip().lower()
        props = {k.strip().lower(): v.strip() for k, v in data.android_properties.items()}

        evidence: list[str] = []
        sources: list[str] = []

        if data.device_identity is not None:
            sources.append("device_model_info")
        if data.usb_info:
            sources.append("usb_info")
            evidence.append(
                f"USB context: VID={data.usb_info.get('vid', 'N/A')} "
                f"PID={data.usb_info.get('pid', 'N/A')}"
            )
        if data.adb_accessible and props:
            sources.append("authorized_android_diagnostics")
        if text:
            sources.append("user_lock_screen_observation")
        if data.oem_doc_reference.strip():
            sources.append("oem_documentation")
            evidence.append(f"OEM documentation: {data.oem_doc_reference.strip()}")

        category = LockCategory.UNKNOWN
        confidence = 0.0
        explanation = ""

        # 1. Finance / Device Management Lock (checked before generic MDM/FRP)
        finance_keywords = (
            "payjoy",
            "knox guard",
            "kg state",
            "device finance",
            "finance lock",
            "payment overdue",
            "trustonic",
            "device lock controller",
        )
        if any(k in text for k in finance_keywords) or props.get("ro.boot.kg.state", "").lower() in {
            "locked",
            "prenormal",
        }:
            category = LockCategory.FINANCE_OR_DEVICE_MANAGEMENT_LOCK
            confidence = 0.90 if text else 0.85
            if text:
                evidence.append(f"Lock-screen finance/KG indicator: '{data.user_lock_screen_text.strip()}'")
            if props.get("ro.boot.kg.state"):
                evidence.append(f"Authorized property ro.boot.kg.state={props['ro.boot.kg.state']}")
            explanation = (
                "Observed financing or device-management lock indicators (e.g., Knox Guard / "
                "device financing controller)."
            )

        # 2. Enterprise MDM
        elif any(
            k in text
            for k in (
                "managed by your organization",
                "it admin",
                "work profile",
                "mdm",
                "zero-touch",
                "knox mobile enrollment",
            )
        ) or props.get("persist.sys.mdm_enrolled", "").lower() in {"1", "true"}:
            category = LockCategory.ENTERPRISE_MDM
            confidence = 0.92 if text else 0.85
            if text:
                evidence.append(f"Enterprise/MDM wording: '{data.user_lock_screen_text.strip()}'")
            if props.get("persist.sys.mdm_enrolled"):
                evidence.append(
                    f"Authorized property persist.sys.mdm_enrolled={props['persist.sys.mdm_enrolled']}"
                )
            explanation = "Device displays enterprise management or MDM enrollment indicators."

        # 3. OEM Account Lock
        elif any(
            k in text
            for k in (
                "mi account",
                "samsung account",
                "huawei id",
                "heytap",
                "flyme account",
                "this device is locked",
                "activate this device",
            )
        ) or props.get("persist.sys.oem_account_locked", "").lower() in {"1", "true"}:
            category = LockCategory.OEM_ACCOUNT_LOCK
            confidence = 0.88
            if text:
                evidence.append(f"OEM account lock wording: '{data.user_lock_screen_text.strip()}'")
            if props.get("persist.sys.oem_account_locked"):
                evidence.append(
                    "Authorized property persist.sys.oem_account_locked="
                    f"{props['persist.sys.oem_account_locked']}"
                )
            explanation = "Observed manufacturer-specific cloud/account lock indicators."

        # 4. Google FRP (NEVER inferred from setup_wizard_visible alone)
        elif any(
            k in text
            for k in (
                "this device was reset",
                "sign in with a google account",
                "verify your account",
                "previously synced on this device",
                "google frp",
            )
        ) or (
            data.adb_accessible
            and props.get("persist.sys.frp_active", "").lower() in {"1", "true"}
        ):
            category = LockCategory.GOOGLE_FRP
            confidence = 0.93 if text else 0.85
            if text:
                evidence.append(f"Google FRP prompt observed: '{data.user_lock_screen_text.strip()}'")
            if props.get("persist.sys.frp_active"):
                evidence.append(
                    f"Authorized property persist.sys.frp_active={props['persist.sys.frp_active']}"
                )
            explanation = (
                "Explicit Google Factory Reset Protection (FRP) verification prompt or "
                "authorized FRP state indicator observed."
            )

        # 5. Carrier / SIM Lock
        elif any(
            k in text
            for k in (
                "sim network unlock",
                "carrier lock",
                "network unlock pin",
                "sim me lock",
                "invalid sim",
            )
        ) or props.get("ro.boot.carrier_lock", "").lower() in {"1", "true", "locked"}:
            category = LockCategory.CARRIER_OR_SIM_LOCK
            confidence = 0.87
            if text:
                evidence.append(f"Carrier/SIM lock wording: '{data.user_lock_screen_text.strip()}'")
            if props.get("ro.boot.carrier_lock"):
                evidence.append(
                    f"Authorized property ro.boot.carrier_lock={props['ro.boot.carrier_lock']}"
                )
            explanation = "Device reports carrier or SIM network lock restrictions."

        # 6. Screen Lock
        elif any(
            k in text
            for k in ("enter pin", "draw pattern", "enter password", "screen lock", "wrong pin")
        ):
            category = LockCategory.SCREEN_LOCK
            confidence = 0.85
            evidence.append(f"Screen lock prompt observed: '{data.user_lock_screen_text.strip()}'")
            explanation = "Device is locked at the user PIN, pattern, or password screen."

        # 7. Insufficient evidence -> UNKNOWN
        else:
            category = LockCategory.UNKNOWN
            confidence = 0.0
            if data.setup_wizard_visible:
                evidence.append(
                    "Android setup screen is visible without explicit FRP/OEM/MDM wording."
                )
                explanation = (
                    "Android setup screen alone does not confirm Google FRP is active, "
                    "and ADB is not assumed accessible at setup. Reporting UNKNOWN."
                )
            else:
                evidence.append("No decisive lock-screen wording or authorized diagnostic proof.")
                explanation = (
                    "Insufficient verified evidence to determine lock category. Reporting UNKNOWN."
                )

        source_str = ", ".join(dict.fromkeys(sources)) if sources else "insufficient_evidence"
        result = LockClassificationResult(
            category=category,
            evidence=evidence,
            evidence_source=source_str,
            confidence=confidence,
            device_information=device_info,
            observation_timestamp=now,
            explanation=explanation,
            recommended_official_route=_OFFICIAL_ROUTES[category],
        )

        if self._audit is not None:
            self._audit.record(
                event_type="LOCK_CLASSIFICATION",
                actor="lock_classification_engine",
                target=device_info.get("model") or "unknown_device",
                outcome=(
                    DiagnosticOutcome.UNKNOWN
                    if category == LockCategory.UNKNOWN
                    else DiagnosticOutcome.VERIFIED
                ),
                details={
                    "category": category.value,
                    "confidence": confidence,
                    "evidence_source": source_str,
                },
            )
        return result

    @staticmethod
    def _extract_device_info(data: LockClassificationInput) -> dict[str, str]:
        info: dict[str, str] = {}
        if data.device_identity is not None:
            di = data.device_identity
            info["device_id"] = di.device_id
            info["manufacturer"] = di.manufacturer
            info["model"] = di.model
            if di.android_version:
                info["android_version"] = di.android_version
            info["transport"] = di.transport.value
            info["mode"] = di.mode.value
        for key in ("vid", "pid", "description"):
            if key in data.usb_info:
                info[f"usb_{key}"] = data.usb_info[key]
        info["adb_accessible"] = str(data.adb_accessible)
        return info
