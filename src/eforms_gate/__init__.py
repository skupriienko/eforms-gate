"""EU Public Procurement TED eForms SDK UBL 2.3 Schematron Gate."""

from eforms_gate.engine import (
    ENGINE_VERSION,
    compute_canonical_receipt,
    compute_cpv_check_digit,
    parse_eforms_json,
    parse_eforms_xml,
    validate_cpv_code,
    validate_notice,
    validate_nuts_code,
    verify_receipt,
)
from eforms_gate.license_guard import (
    LicenseError,
    LicenseStatus,
    check_license,
    require_license,
)
from eforms_gate.models import (
    EFormsLot,
    EFormsNotice,
    GateReport,
    NoticeRootType,
    Severity,
    ValidationFinding,
)

__all__ = [
    "ENGINE_VERSION",
    "EFormsLot",
    "EFormsNotice",
    "GateReport",
    "LicenseError",
    "LicenseStatus",
    "NoticeRootType",
    "Severity",
    "ValidationFinding",
    "check_license",
    "compute_canonical_receipt",
    "compute_cpv_check_digit",
    "parse_eforms_json",
    "parse_eforms_xml",
    "require_license",
    "validate_cpv_code",
    "validate_notice",
    "validate_nuts_code",
    "verify_receipt",
]

__version__ = "0.1.1"
