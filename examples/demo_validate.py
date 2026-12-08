"""Standalone example: validate an EU TED eForms UBL 2.3 notice, CPV, and NUTS codes."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

from eforms_gate import (
    EFormsLot,
    EFormsNotice,
    validate_cpv_code,
    validate_notice,
    validate_nuts_code,
)


def main() -> None:
    notice = EFormsNotice(
        root_type="ContractNotice",
        ubl_version_id="2.3",
        customization_id="urn:fdc:peppol.eu:poacc:trns:eforms:1",
        notice_id="3f2504e0-4f89-11d3-9a0c-0305e82c3301",
        issue_date=date(2026, 12, 8),
        notice_subtype="16",
        legal_basis="32014L0024",
        notice_type="cn-standard",
        form_type="competition",
        buyer_name="City Procurement Office",
        buyer_country_iso2="DE",
        procedure_code="open",
        lots=(
            EFormsLot(
                lot_id="LOT-0001",
                title="Road Maintenance Works",
                description="Municipal road resurfacing and drainage",
                cpv_code="45000000-7",
                nuts_code="DE300",
                estimated_value=Decimal("250000.00"),
                currency_iso4217="EUR",
            ),
        ),
    )

    report = validate_notice(notice)
    print(
        json.dumps(
            {
                "cpv_45000000_7_valid": validate_cpv_code("45000000-7"),
                "nuts_DE300_valid": validate_nuts_code("DE300"),
                "report": report.to_dict(),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
