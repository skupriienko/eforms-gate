"""Typed domain models for EU TED eForms SDK UBL 2.3 Schematron Gate."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Literal

Severity = Literal["ERROR", "WARNING", "INFO"]
NoticeRootType = Literal["ContractNotice", "PriorInformationNotice", "ContractAwardNotice"]


@dataclass(frozen=True, slots=True)
class ValidationFinding:
    """Single deterministic Schematron/BT finding for an eForms notice."""

    rule_id: str
    bt_id: str
    severity: Severity
    field: str
    message: str
    lot_index: int | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize finding to a JSON-compatible dictionary."""
        return {
            "rule_id": self.rule_id,
            "bt_id": self.bt_id,
            "severity": self.severity,
            "field": self.field,
            "message": self.message,
            "lot_index": self.lot_index,
        }


@dataclass(frozen=True, slots=True)
class EFormsLot:
    """Procurement Lot (BT-137) with CPV, NUTS, and estimated/awarded value."""

    lot_id: str
    title: str
    description: str
    cpv_code: str
    nuts_code: str
    estimated_value: Decimal
    currency_iso4217: str
    award_value: Decimal | None = None
    conclusion_date: date | None = None


@dataclass(frozen=True, slots=True)
class EFormsNotice:
    """EU TED eForms SDK UBL 2.3 Notice."""

    root_type: NoticeRootType
    ubl_version_id: str
    customization_id: str
    notice_id: str
    issue_date: date
    notice_subtype: str
    legal_basis: str
    notice_type: str
    form_type: str
    buyer_name: str
    buyer_country_iso2: str
    procedure_code: str
    lots: tuple[EFormsLot, ...]


@dataclass(frozen=True, slots=True)
class GateReport:
    """Complete eForms Schematron report with canonical SHA-256 receipt."""

    valid: bool
    notice_id: str
    notice_subtype: str
    lot_count: int
    error_count: int
    warning_count: int
    total_estimated_value: str
    findings: tuple[ValidationFinding, ...]
    receipt_sha256: str
    engine_version: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize report to a JSON-compatible dictionary."""
        return {
            "valid": self.valid,
            "notice_id": self.notice_id,
            "notice_subtype": self.notice_subtype,
            "lot_count": self.lot_count,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "total_estimated_value": self.total_estimated_value,
            "findings": [f.to_dict() for f in self.findings],
            "receipt_sha256": self.receipt_sha256,
            "engine_version": self.engine_version,
        }
