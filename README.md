# ted-eforms-schematron-gate

Zero-dependency **EU Public Procurement TED eForms SDK UBL 2.3** Notice, BT-Field Cardinality, Notice Sub-Type & CPV/NUTS Schematron Gate.

## Features

- **Zero Runtime Dependencies**: Pure Python `>=3.11` standard library (`xml.etree.ElementTree`, `decimal`, `hashlib`, `json`).
- **5 Deterministic Rules**:
  1. `RULE-01-EFORMS-UBL-SCHEMA`: XXE-safe UBL 2.3 XML parsing (`ContractNotice`, `PriorInformationNotice`, `ContractAwardNotice`), `UBLVersionID == "2.3"`, `CustomizationID`, UUID `ID`, `IssueDate`.
  2. `RULE-02-NOTICE-SUBTYPE-BT`: Notice Sub-Type (`7`, `16`, `29`, etc.) and mandatory BT-field cardinality (`BT-01`, `BT-02`, `BT-03`, `BT-21`, `BT-22`, `BT-24`, `BT-27`, plus award `BT-3201`/`BT-145`).
  3. `RULE-03-CPV-CODES`: EU CPV 8-digit + check-digit (`XXXXXXXX-Y`) validation.
  4. `RULE-04-NUTS-LOCATION`: EU/EEA NUTS region code (`BT-5071`) validation.
  5. `RULE-05-CANONICAL-RECEIPT`: Canonical SHA-256 audit receipt generation and verification.

## CLI Usage

```bash
ted-eforms-schematron-gate validate path/to/eforms_notice.xml
ted-eforms-schematron-gate check-cpv 45000000-7
ted-eforms-schematron-gate check-nuts DE300
ted-eforms-schematron-gate-mcp
```

## Verification

```bash
PYTHONPATH=src pytest -W error
ruff check .
mypy --strict src
```
