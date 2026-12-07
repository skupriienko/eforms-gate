"""Property-based tests for CPV check digits, NUTS, and canonical receipts."""

from __future__ import annotations

import random
from datetime import date
from decimal import Decimal

from ted_eforms_schematron_gate.engine import (
    compute_cpv_check_digit,
    validate_cpv_code,
    validate_notice,
)
from ted_eforms_schematron_gate.models import EFormsLot, EFormsNotice


def test_property_cpv_check_digit_roundtrip() -> None:
    rng = random.Random(606)
    for _ in range(50):
        body = "".join(str(rng.randint(0, 9)) for _ in range(8))
        code = f"{body}-{compute_cpv_check_digit(body)}"
        assert validate_cpv_code(code)[0] is True


def test_property_receipt_deterministic() -> None:
    lot = EFormsLot("L-1", "Title", "Desc", "45000000-7", "DE300", Decimal("1000.00"), "EUR")
    notice = EFormsNotice(
        root_type="ContractNotice",
        ubl_version_id="2.3",
        customization_id="urn:fdc:peppol.eu:eforms:1.10",
        notice_id="12345678-1234-1234-1234-1234567890ab",
        issue_date=date(2026, 6, 15),
        notice_subtype="16",
        legal_basis="32014L0024",
        notice_type="cn-standard",
        form_type="competition",
        buyer_name="Agency",
        buyer_country_iso2="DE",
        procedure_code="open",
        lots=(lot,),
    )
    assert validate_notice(notice).receipt_sha256 == validate_notice(notice).receipt_sha256


def test_property_invalid_cpv_lengths_rejected() -> None:
    for bad in ("4500-7", "450000007", "abcdefgh-1"):
        assert validate_cpv_code(bad)[0] is False
