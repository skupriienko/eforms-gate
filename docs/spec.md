# `eforms-gate` Specification (`v0.1.1`)

## 1. Purpose
`eforms-gate` validates EU Public Procurement TED eForms SDK UBL 2.3 notices locally before portal submission, catching missing BT-fields, invalid CPV check digits, bad NUTS codes, and malformed XML/JSON early.

## 2. Deterministic Rules (`eforms_gate.engine`)
1. `RULE-01-EFORMS-UBL-SCHEMA`: XXE-safe UBL 2.3 XML parsing (`ContractNotice`, `PriorInformationNotice`, `ContractAwardNotice`), `UBLVersionID == "2.3"`, `CustomizationID`, UUID `ID`, and `IssueDate`.
2. `RULE-02-NOTICE-SUBTYPE-BT`: Notice sub-type (`7`, `16`, `29`, etc.) and mandatory BT-field cardinality (`BT-01`, `BT-02`, `BT-03`, `BT-21`, `BT-22`, `BT-24`, `BT-27`, plus award `BT-3201`/`BT-145`).
3. `RULE-03-CPV-CODES`: EU CPV 8-digit + weighted Mod-10 check-digit (`XXXXXXXX-Y`) validation.
4. `RULE-04-NUTS-LOCATION`: EU/EEA NUTS region code (`BT-5071`) validation.
5. `RULE-05-CANONICAL-RECEIPT`: Deterministic canonical SHA-256 audit receipt generation and verification (`compute_canonical_receipt`, `verify_receipt`).

## 3. CLI (`eforms-gate`) & MCP Server (`eforms-gate-mcp`)
- CLI subcommands: `validate <file>`, `check-cpv <code>`, `check-nuts <code>`, `verify-receipt <file> <sha256>`.
- MCP `2026-07-28` stdio JSON-RPC 2.0 server (`4 MiB` frame guard) exposing `validate_eforms_notice`, `validate_cpv_code`, `validate_nuts_code`, and `verify_audit_receipt`.
