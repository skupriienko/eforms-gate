---
name: ted-eforms-schematron-gate
description: Validate EU TED eForms SDK UBL 2.3 procurement notices, BT-field cardinality, notice sub-types, CPV check digits, and NUTS codes.
---

# ted-eforms-schematron-gate Skill

Zero-dependency EU TED eForms UBL 2.3 pre-flight Schematron gate.

## Commands

- `ted-eforms-schematron-gate validate <file>` — Validate eForms UBL 2.3 XML or JSON notice and emit canonical SHA-256 receipt.
- `ted-eforms-schematron-gate check-cpv <code >` — Validate EU CPV 8-digit + check-digit (`45000000-7`).
- `ted-eforms-schematron-gate check-nuts <code >` — Validate EU/EEA NUTS region code (`DE300`).
- `ted-eforms-schematron-gate verify-receipt <file> <sha256>` — Verify canonical SHA-256 receipt.
- `ted-eforms-schematron-gate-mcp` — Run MCP 2026-07-28 stdio JSON-RPC 2.0 server (4 MiB frame guard).

## Deterministic Rules

1. `RULE-01-EFORMS-UBL-SCHEMA`: XXE-safe UBL 2.3 XML parsing, `UBLVersionID`, `CustomizationID`, UUID `ID`, `IssueDate`.
2. `RULE-02-NOTICE-SUBTYPE-BT`: Notice sub-type (`7`, `16`, `29`, etc.) and mandatory BT-field cardinality.
3. `RULE-03-CPV-CODES`: EU CPV 8-digit + weighted Mod-10 check digit (`XXXXXXXX-Y`).
4. `RULE-04-NUTS-LOCATION`: EU/EEA NUTS region code (`BT-5071`) validation.
5. `RULE-05-CANONICAL-RECEIPT`: Deterministic canonical SHA-256 audit receipt generation and verification.

## MCP Tools

- `validate_eforms_notice`
- `validate_cpv_code`
- `validate_nuts_code`
- `verify_audit_receipt`
