"""Mutation tests verifying single-digit/field perturbations are caught."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

from ted_eforms_schematron_gate.engine import validate_cpv_code, validate_notice
from ted_eforms_schematron_gate.models import EFormsLot, EFormsNotice


def _base_notice() -> EFormsNotice:
    lot = EFormsLot(
        "L-1", "Works", "Road construction", "45000000-7", "FR101", Decimal("1000"), "EUR"
    )
    return EFormsNotice(
        root_type="ContractNotice",
        ubl_version_id="2.3",
        customization_id="urn:fdc:peppol.eu:eforms:1.10",
        notice_id="12345678-1234-1234-1234-1234567890ab",
        issue_date=date(2026, 6, 15),
        notice_subtype="16",
        legal_basis="32014L0024",
        notice_type="cn-standard",
        form_type="competition",
        buyer_name="Mairie",
        buyer_country_iso2="FR",
        procedure_code="open",
        lots=(lot,),
    )


def test_mutation_cpv_check_digit_flip_detected() -> None:
    assert validate_cpv_code("45000000-7")[0] is True
    assert validate_cpv_code("45000000-8")[0] is False


def test_mutation_subtype_form_mismatch_detected() -> None:
    bad = replace(_base_notice(), form_type="result")
    rep = validate_notice(bad)
    assert rep.valid is False
    assert any(f.bt_id == "BT-03" for f in rep.findings)


def test_mutation_ubl_version_2_1_rejected() -> None:
    bad = replace(_base_notice(), ubl_version_id="2.1")
    rep = validate_notice(bad)
    assert rep.valid is False
    assert any(f.field == "ubl_version_id" for f in rep.findings)
