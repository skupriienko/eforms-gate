"""Deterministic EU TED eForms SDK UBL 2.3 & CPV/NUTS Schematron engine."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import xml.etree.ElementTree as ET
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from ted_eforms_schematron_gate.models import (
    EFormsLot,
    EFormsNotice,
    GateReport,
    NoticeRootType,
    ValidationFinding,
)

ENGINE_VERSION = "0.1.0"

_CPV_WEIGHTS = (3, 7, 1, 3, 7, 1, 3, 7)
_CPV_PATTERN = re.compile(r"^(\d{8})-(\d)$")
_NUTS_PATTERN = re.compile(r"^[A-Z]{2}[A-Z0-9]{1,3}$")
_UUID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)
_ISO4217_PATTERN = re.compile(r"^[A-Z]{3}$")
_XXE_PATTERN = re.compile(r"<!\s*(DOCTYPE|ENTITY)\b", re.IGNORECASE)

_EU_EEA_COUNTRY_CODES = frozenset(
    {
        "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR",
        "DE", "GR", "EL", "HU", "IE", "IT", "LV", "LT", "LU", "MT",
        "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE", "IS", "LI",
        "NO", "CH", "UK",
    }
)
_SUBTYPE_TO_FORM = {
    "7": ("planning", "PriorInformationNotice"),
    "16": ("competition", "ContractNotice"),
    "17": ("competition", "ContractNotice"),
    "18": ("competition", "ContractNotice"),
    "29": ("result", "ContractAwardNotice"),
    "30": ("result", "ContractAwardNotice"),
    "31": ("result", "ContractAwardNotice"),
}


def compute_cpv_check_digit(digits8: str) -> str:
    """Compute the EU CPV weighted Mod-10 check digit for an 8-digit CPV body."""
    cleaned = digits8.strip()
    if len(cleaned) != 8 or not cleaned.isdigit():
        raise ValueError("CPV body must be exactly 8 digits.")
    total = sum(int(ch) * w for ch, w in zip(cleaned, _CPV_WEIGHTS, strict=True))
    return str(total % 10)


def validate_cpv_code(code: str) -> tuple[bool, str]:
    """Validate an EU CPV code (XXXXXXXX-Y) including its check digit."""
    cleaned = code.strip()
    m = _CPV_PATTERN.match(cleaned)
    if not m:
        return (False, "CPV code must match XXXXXXXX-Y (e.g. 45000000-7).")
    body, check = m.groups()
    expected = compute_cpv_check_digit(body)
    if check != expected:
        return (False, f"Invalid CPV check digit: expected {expected}, got {check}.")
    return (True, f"Valid CPV code ({cleaned}).")


def validate_nuts_code(code: str) -> tuple[bool, str]:
    """Validate an EU/EEA NUTS 2021/2024 region code (BT-5071)."""
    cleaned = code.strip().upper()
    if not _NUTS_PATTERN.match(cleaned):
        return (False, "NUTS code must be 2-letter country + 1..3 alnum chars (e.g. DE300).")
    country = cleaned[:2]
    if country not in _EU_EEA_COUNTRY_CODES:
        return (False, f"Unrecognized EU/EEA NUTS country prefix: {country}.")
    return (True, f"Valid NUTS code ({cleaned}).")


def validate_notice(notice: EFormsNotice) -> GateReport:
    """Execute all EU TED eForms SDK UBL 2.3 & Schematron validation rules."""
    findings: list[ValidationFinding] = []

    # RULE-01-EFORMS-UBL-SCHEMA
    if notice.ubl_version_id.strip() != "2.3":
        findings.append(
            ValidationFinding(
                rule_id="RULE-01-EFORMS-UBL-SCHEMA",
                bt_id="UBLVersionID",
                severity="ERROR",
                field="ubl_version_id",
                message=f"eForms requires UBLVersionID '2.3', got {notice.ubl_version_id!r}.",
            )
        )
    if "eforms" not in notice.customization_id.lower():
        findings.append(
            ValidationFinding(
                rule_id="RULE-01-EFORMS-UBL-SCHEMA",
                bt_id="CustomizationID",
                severity="ERROR",
                field="customization_id",
                message="CustomizationID must reference eForms SDK.",
            )
        )
    if not _UUID_PATTERN.match(notice.notice_id.strip()):
        findings.append(
            ValidationFinding(
                rule_id="RULE-01-EFORMS-UBL-SCHEMA",
                bt_id="BT-701",
                severity="ERROR",
                field="notice_id",
                message="Notice ID (BT-701) must be a valid UUID.",
            )
        )

    # RULE-02-NOTICE-SUBTYPE-BT
    subtype = notice.notice_subtype.strip()
    if subtype not in _SUBTYPE_TO_FORM:
        findings.append(
            ValidationFinding(
                rule_id="RULE-02-NOTICE-SUBTYPE-BT",
                bt_id="OPP-070",
                severity="ERROR",
                field="notice_subtype",
                message=f"Unsupported eForms notice_subtype: {subtype!r}.",
            )
        )
    else:
        expected_form, expected_root = _SUBTYPE_TO_FORM[subtype]
        if notice.form_type.strip().lower() != expected_form:
            findings.append(
                ValidationFinding(
                    rule_id="RULE-02-NOTICE-SUBTYPE-BT",
                    bt_id="BT-03",
                    severity="ERROR",
                    field="form_type",
                    message=(
                        f"Sub-type {subtype} requires form_type {expected_form!r}, "
                        f"got {notice.form_type!r}."
                    ),
                )
            )
        if notice.root_type != expected_root:
            findings.append(
                ValidationFinding(
                    rule_id="RULE-02-NOTICE-SUBTYPE-BT",
                    bt_id="BT-02",
                    severity="ERROR",
                    field="root_type",
                    message=f"Sub-type {subtype} requires UBL root <{expected_root}>.",
                )
            )

    for bt_id, field, val in (
        ("BT-01", "legal_basis", notice.legal_basis),
        ("BT-500", "buyer_name", notice.buyer_name),
        ("BT-105", "procedure_code", notice.procedure_code),
    ):
        if not val.strip():
            findings.append(
                ValidationFinding(
                    rule_id="RULE-02-NOTICE-SUBTYPE-BT",
                    bt_id=bt_id,
                    severity="ERROR",
                    field=field,
                    message=f"Mandatory eForms field {bt_id} ({field}) must not be empty.",
                )
            )

    if not notice.lots:
        findings.append(
            ValidationFinding(
                rule_id="RULE-02-NOTICE-SUBTYPE-BT",
                bt_id="BT-137",
                severity="ERROR",
                field="lots",
                message="eForms notice must declare at least one ProcurementProjectLot.",
            )
        )

    total_est = Decimal("0")
    is_award = notice.root_type == "ContractAwardNotice"
    for idx, lot in enumerate(notice.lots):
        if not lot.lot_id.strip() or not lot.title.strip() or not lot.description.strip():
            findings.append(
                ValidationFinding(
                    rule_id="RULE-02-NOTICE-SUBTYPE-BT",
                    bt_id="BT-21/24",
                    severity="ERROR",
                    field="title",
                    message="Lot requires non-empty lot_id, BT-21 title, and BT-24 description.",
                    lot_index=idx,
                )
            )
        if lot.estimated_value < Decimal("0"):
            findings.append(
                ValidationFinding(
                    rule_id="RULE-02-NOTICE-SUBTYPE-BT",
                    bt_id="BT-27",
                    severity="ERROR",
                    field="estimated_value",
                    message="BT-27 estimated_value cannot be negative.",
                    lot_index=idx,
                )
            )
        if not _ISO4217_PATTERN.match(lot.currency_iso4217.strip().upper()):
            findings.append(
                ValidationFinding(
                    rule_id="RULE-02-NOTICE-SUBTYPE-BT",
                    bt_id="BT-27",
                    severity="ERROR",
                    field="currency_iso4217",
                    message="Lot currency_iso4217 must be a 3-letter ISO 4217 code.",
                    lot_index=idx,
                )
            )
        if is_award and (lot.award_value is None or lot.award_value < Decimal("0")):
            findings.append(
                ValidationFinding(
                    rule_id="RULE-02-NOTICE-SUBTYPE-BT",
                    bt_id="BT-3201",
                    severity="ERROR",
                    field="award_value",
                    message="ContractAwardNotice lot requires non-negative BT-3201 award_value.",
                    lot_index=idx,
                )
            )

        # RULE-03-CPV-CODES
        cpv_ok, cpv_msg = validate_cpv_code(lot.cpv_code)
        if not cpv_ok:
            findings.append(
                ValidationFinding(
                    rule_id="RULE-03-CPV-CODES",
                    bt_id="BT-262",
                    severity="ERROR",
                    field="cpv_code",
                    message=cpv_msg,
                    lot_index=idx,
                )
            )

        # RULE-04-NUTS-LOCATION
        nuts_ok, nuts_msg = validate_nuts_code(lot.nuts_code)
        if not nuts_ok:
            findings.append(
                ValidationFinding(
                    rule_id="RULE-04-NUTS-LOCATION",
                    bt_id="BT-5071",
                    severity="ERROR",
                    field="nuts_code",
                    message=nuts_msg,
                    lot_index=idx,
                )
            )

        total_est += lot.estimated_value

    findings_tuple = tuple(findings)
    error_count = sum(1 for f in findings_tuple if f.severity == "ERROR")
    warning_count = sum(1 for f in findings_tuple if f.severity == "WARNING")
    valid = error_count == 0
    receipt = compute_canonical_receipt(notice, findings_tuple, valid)

    return GateReport(
        valid=valid,
        notice_id=notice.notice_id,
        notice_subtype=notice.notice_subtype,
        lot_count=len(notice.lots),
        error_count=error_count,
        warning_count=warning_count,
        total_estimated_value=f"{total_est:.2f}",
        findings=findings_tuple,
        receipt_sha256=receipt,
        engine_version=ENGINE_VERSION,
    )


def compute_canonical_receipt(
    notice: EFormsNotice,
    findings: tuple[ValidationFinding, ...],
    valid: bool,
) -> str:
    """Compute deterministic canonical SHA-256 receipt over the eForms notice."""
    canonical_obj = {
        "engine_version": ENGINE_VERSION,
        "notice_id": notice.notice_id.strip().lower(),
        "notice_subtype": notice.notice_subtype,
        "issue_date": notice.issue_date.isoformat(),
        "valid": valid,
        "lots": [
            {
                "lot_id": lot.lot_id,
                "cpv_code": lot.cpv_code,
                "nuts_code": lot.nuts_code.upper(),
                "estimated_value": f"{lot.estimated_value:.2f}",
            }
            for lot in notice.lots
        ],
        "findings": [f.to_dict() for f in findings],
    }
    encoded = json.dumps(canonical_obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def verify_receipt(notice: EFormsNotice, expected_sha256: str) -> bool:
    """Re-run deterministic validation and compare canonical SHA-256 receipt."""
    report = validate_notice(notice)
    return hmac.compare_digest(report.receipt_sha256, expected_sha256.strip().lower())


def _find_text(elem: ET.Element, local_name: str, default: str = "") -> str:
    for child in elem.iter():
        if child.tag.split("}")[-1] == local_name and child.text is not None:
            return child.text.strip()
    return default


def _dec(raw: Any, field: str) -> Decimal:
    try:
        return Decimal(str(raw))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid decimal for {field}: {raw!r}") from exc


def _root_type(raw: str) -> NoticeRootType:
    if raw == "PriorInformationNotice":
        return "PriorInformationNotice"
    if raw == "ContractAwardNotice":
        return "ContractAwardNotice"
    return "ContractNotice"


def parse_eforms_xml(xml_text: str) -> EFormsNotice:
    """Safely parse an EU TED eForms UBL 2.3 XML notice (XXE-protected)."""
    if _XXE_PATTERN.search(xml_text):
        raise ValueError("XML DOCTYPE/ENTITY declarations are forbidden (XXE protection).")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ValueError(f"Malformed eForms XML: {exc}") from exc

    local_root = root.tag.split("}")[-1]
    if local_root not in {"ContractNotice", "PriorInformationNotice", "ContractAwardNotice"}:
        raise ValueError(f"Unsupported UBL root element: <{local_root}>.")

    ubl_ver = _find_text(root, "UBLVersionID")
    custom_id = _find_text(root, "CustomizationID")
    notice_id = _find_text(root, "ID")
    issue_raw = _find_text(root, "IssueDate")
    if not issue_raw:
        raise ValueError("Missing <IssueDate>.")
    issue_date = date.fromisoformat(issue_raw)

    subtype = _find_text(root, "NoticeSubTypeCode")
    legal_basis = _find_text(root, "RegulatoryDomain", "32014L0024")
    notice_type = _find_text(root, "NoticeTypeCode")
    form_type = _find_text(root, "FormTypeCode")
    buyer_name = _find_text(root, "BuyerName")
    buyer_country = _find_text(root, "BuyerCountryCode", "DE")
    proc_code = _find_text(root, "ProcedureCode", "open")

    lots: list[EFormsLot] = []
    for node in root.iter():
        if node.tag.split("}")[-1] != "ProcurementProjectLot":
            continue
        lot_id = _find_text(node, "ID", "LOT-0001")
        title = _find_text(node, "Name")
        desc = _find_text(node, "Description")
        cpv = _find_text(node, "ItemClassificationCode")
        nuts = _find_text(node, "CountrySubentityCode")
        est_raw = _find_text(node, "EstimatedOverallContractAmount", "0")
        curr = "EUR"
        for sub in node.iter():
            if sub.tag.split("}")[-1] == "EstimatedOverallContractAmount":
                curr = sub.attrib.get("currencyID", "EUR")
                break
        award_raw = _find_text(node, "AwardAmount")
        lots.append(
            EFormsLot(
                lot_id=lot_id,
                title=title,
                description=desc,
                cpv_code=cpv,
                nuts_code=nuts,
                estimated_value=_dec(est_raw, "EstimatedOverallContractAmount"),
                currency_iso4217=curr,
                award_value=_dec(award_raw, "AwardAmount") if award_raw else None,
            )
        )

    return EFormsNotice(
        root_type=_root_type(local_root),
        ubl_version_id=ubl_ver,
        customization_id=custom_id,
        notice_id=notice_id,
        issue_date=issue_date,
        notice_subtype=subtype,
        legal_basis=legal_basis,
        notice_type=notice_type,
        form_type=form_type,
        buyer_name=buyer_name,
        buyer_country_iso2=buyer_country,
        procedure_code=proc_code,
        lots=tuple(lots),
    )


def parse_eforms_json(data: dict[str, Any]) -> EFormsNotice:
    """Parse a JSON dictionary into an EFormsNotice."""
    lots = tuple(
        EFormsLot(
            lot_id=str(lot["lot_id"]),
            title=str(lot["title"]),
            description=str(lot["description"]),
            cpv_code=str(lot["cpv_code"]),
            nuts_code=str(lot["nuts_code"]),
            estimated_value=_dec(lot["estimated_value"], "estimated_value"),
            currency_iso4217=str(lot.get("currency_iso4217", "EUR")),
            award_value=(
                _dec(lot["award_value"], "award_value")
                if lot.get("award_value") is not None
                else None
            ),
            conclusion_date=(
                date.fromisoformat(str(lot["conclusion_date"]))
                if lot.get("conclusion_date")
                else None
            ),
        )
        for lot in data.get("lots", [])
    )
    return EFormsNotice(
        root_type=_root_type(str(data.get("root_type", "ContractNotice"))),
        ubl_version_id=str(data.get("ubl_version_id", "2.3")),
        customization_id=str(data["customization_id"]),
        notice_id=str(data["notice_id"]),
        issue_date=date.fromisoformat(str(data["issue_date"])),
        notice_subtype=str(data["notice_subtype"]),
        legal_basis=str(data.get("legal_basis", "")),
        notice_type=str(data.get("notice_type", "")),
        form_type=str(data.get("form_type", "")),
        buyer_name=str(data.get("buyer_name", "")),
        buyer_country_iso2=str(data.get("buyer_country_iso2", "DE")),
        procedure_code=str(data.get("procedure_code", "")),
        lots=lots,
    )
