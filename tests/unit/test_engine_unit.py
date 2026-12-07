"""Unit tests for EU TED eForms SDK UBL 2.3 & CPV/NUTS Schematron gate."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from ted_eforms_schematron_gate.engine import (
    compute_cpv_check_digit,
    parse_eforms_xml,
    validate_cpv_code,
    validate_notice,
    validate_nuts_code,
    verify_receipt,
)
from ted_eforms_schematron_gate.license_guard import LicenseError, check_license, require_license
from ted_eforms_schematron_gate.models import EFormsLot, EFormsNotice


def _lot() -> EFormsLot:
    return EFormsLot(
        lot_id="LOT-0001",
        title="Cloud Infrastructure Services",
        description="Managed EU sovereign cloud hosting",
        cpv_code="72000000-5",
        nuts_code="DE300",
        estimated_value=Decimal("500000.00"),
        currency_iso4217="EUR",
    )


def _notice(**overrides: object) -> EFormsNotice:
    base = EFormsNotice(
        root_type="ContractNotice",
        ubl_version_id="2.3",
        customization_id="urn:fdc:peppol.eu:eforms:1.10",
        notice_id="12345678-1234-1234-1234-1234567890ab",
        issue_date=date(2026, 6, 15),
        notice_subtype="16",
        legal_basis="32014L0024",
        notice_type="cn-standard",
        form_type="competition",
        buyer_name="Federal Procurement Agency",
        buyer_country_iso2="DE",
        procedure_code="open",
        lots=(_lot(),),
    )
    if not overrides:
        return base
    return replace(base, **overrides)  # type: ignore[arg-type]


def test_cpv_and_nuts_validation() -> None:
    assert compute_cpv_check_digit("45000000") == "7"
    assert validate_cpv_code("45000000-7")[0] is True
    assert validate_cpv_code("72000000-5")[0] is True
    assert validate_cpv_code("30200000-1")[0] is True
    assert validate_cpv_code("45000000-0")[0] is False

    assert validate_nuts_code("DE300")[0] is True
    assert validate_nuts_code("FR101")[0] is True
    assert validate_nuts_code("ZZ999")[0] is False


def test_valid_eforms_notice_and_receipt() -> None:
    notice = _notice()
    rep = validate_notice(notice)
    assert rep.valid is True
    assert rep.error_count == 0
    assert verify_receipt(notice, rep.receipt_sha256) is True


def test_award_notice_requires_bt3201_award_value() -> None:
    award = _notice(
        root_type="ContractAwardNotice",
        notice_subtype="29",
        form_type="result",
    )
    rep = validate_notice(award)
    assert rep.valid is False
    assert any(f.bt_id == "BT-3201" for f in rep.findings)


def test_xxe_rejected_in_eforms_xml() -> None:
    xxe = '<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><ContractNotice/>'
    with pytest.raises(ValueError, match="XXE"):
        parse_eforms_xml(xxe)


def test_license_guard_community_and_enforced(tmp_path: Path) -> None:
    assert check_license(enforce=False).authorized is True
    missing = tmp_path / "missing"
    assert check_license(enforce=True, license_key="bad", key_path=missing).authorized is False
    with pytest.raises(LicenseError):
        require_license(enforce=True, license_key="bad", key_path=missing)

    key_file = tmp_path / "license.key"
    key_file.write_text("ted_eforms_live_token_123456", encoding="utf-8")
    status = require_license(enforce=True, key_path=key_file)
    assert status.authorized is True
    assert status.tier == "enterprise"
