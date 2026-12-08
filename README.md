# `eforms-gate`

![Version](https://img.shields.io/badge/version-0.1.1-blue)

**One missing BT-field, one wrong CPV Mod-10 check digit, or one malformed NUTS code gets an entire EU TED eForms notice rejected at portal submission.**

`eforms-gate` is a zero-dependency Python `>=3.11` Schematron pre-flight gate and MCP server that validates UBL 2.3 XML/JSON notices, BT-field cardinality, CPV check digits, and NUTS location codes before you hit TED.

## Why Teams Hit This in Production

- **Late TED portal rejections delay procurement timelines:** Catching `RULE-01` / `RULE-02` BT-field omissions in CI prevents last-minute submission failures.
- **CPV check digits fail silently in manual spreadsheets:** `45000000-7` requires an exact weighted Mod-10 check digit.
- **XXE and XML parser quirks:** `eforms-gate` parses UBL 2.3 XML safely using Python's standard library with zero external runtime dependencies.

## Verified Examples

### CLI

```bash
eforms-gate check-cpv 45000000-7
eforms-gate check-nuts DE300
eforms-gate validate path/to/eforms_notice.xml
```

### Python

```bash
python examples/demo_validate.py
```

## Technical Architecture & Specialist Reference

- **5 Deterministic Rules (`eforms_gate.engine`):**
  - `RULE-01-EFORMS-UBL-SCHEMA`: XXE-safe UBL 2.3 XML parsing (`ContractNotice`, `PriorInformationNotice`, `ContractAwardNotice`), `UBLVersionID == "2.3"`, `CustomizationID`, UUID `ID`, `IssueDate`.
  - `RULE-02-NOTICE-SUBTYPE-BT`: Notice sub-type (`7`, `16`, `29`, etc.) and mandatory BT-field cardinality (`BT-01`, `BT-02`, `BT-03`, `BT-21`, `BT-22`, `BT-24`, `BT-27`, plus award `BT-3201`/`BT-145`).
  - `RULE-03-CPV-CODES`: EU CPV 8-digit + weighted Mod-10 check-digit (`XXXXXXXX-Y`) validation.
  - `RULE-04-NUTS-LOCATION`: EU/EEA NUTS region code (`BT-5071`) validation.
  - `RULE-05-CANONICAL-RECEIPT`: Canonical SHA-256 audit receipt generation and verification.
- **MCP `2026-07-28` Stdio Server (`eforms-gate-mcp`):** Exposes `validate_eforms_notice`, `validate_cpv_code`, `validate_nuts_code`, and `verify_audit_receipt` with a 4 MiB frame guard.
- **Full Spec:** See [docs/spec.md](docs/spec.md).

## When NOT to Use

- You do not publish EU Public Procurement TED eForms UBL 2.3 notices.
- You require full XSLT/Saxon-HE execution of the entire official eForms SDK Schematron bundle rather than fast pre-flight BT-field, CPV, and NUTS gating.

## Maintainer

Serhii Kupriienko (@skupriienko) — https://github.com/skupriienko · https://skupriienko.github.io/
