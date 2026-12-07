"""Command-line interface for ted-eforms-schematron-gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ted_eforms_schematron_gate.engine import (
    ENGINE_VERSION,
    parse_eforms_json,
    parse_eforms_xml,
    validate_cpv_code,
    validate_notice,
    validate_nuts_code,
    verify_receipt,
)
from ted_eforms_schematron_gate.license_guard import LicenseError, require_license
from ted_eforms_schematron_gate.models import EFormsNotice


def _load_notice(path: Path, fmt: str) -> EFormsNotice:
    raw = path.read_text(encoding="utf-8")
    resolved = fmt
    if resolved == "auto":
        resolved = "xml" if raw.lstrip().startswith("<") else "json"
    if resolved == "xml":
        return parse_eforms_xml(raw)
    if resolved == "json":
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("JSON notice root must be an object.")
        return parse_eforms_json(data)
    raise ValueError(f"Unsupported format: {fmt}")


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="ted-eforms-schematron-gate",
        description="EU TED eForms SDK UBL 2.3 & CPV/NUTS Schematron Gate",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {ENGINE_VERSION}")

    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate an eForms XML or JSON notice.")
    p_val.add_argument("file", type=Path, help="Path to XML or JSON notice file.")
    p_val.add_argument("--format", choices=["auto", "xml", "json"], default="auto")

    p_cpv = sub.add_parser("check-cpv", help="Validate an EU CPV code (XXXXXXXX-Y).")
    p_cpv.add_argument("code", help="CPV code (e.g. 45000000-7).")

    p_nuts = sub.add_parser("check-nuts", help="Validate an EU/EEA NUTS region code.")
    p_nuts.add_argument("code", help="NUTS code (e.g. DE300).")

    p_rcpt = sub.add_parser("verify-receipt", help="Verify canonical SHA-256 receipt.")
    p_rcpt.add_argument("file", type=Path, help="Path to XML or JSON notice file.")
    p_rcpt.add_argument("sha256", help="Expected 64-char hex SHA-256 receipt.")
    p_rcpt.add_argument("--format", choices=["auto", "xml", "json"], default="auto")

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        require_license()
    except LicenseError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    if args.command == "validate":
        try:
            notice = _load_notice(args.file, args.format)
            report = validate_notice(notice)
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            print(json.dumps({"valid": False, "error": str(exc)}))
            return 1
        print(json.dumps(report.to_dict(), indent=2))
        return 0 if report.valid else 1

    if args.command == "check-cpv":
        ok, reason = validate_cpv_code(args.code)
        print(json.dumps({"valid": ok, "reason": reason}))
        return 0 if ok else 1

    if args.command == "check-nuts":
        ok, reason = validate_nuts_code(args.code)
        print(json.dumps({"valid": ok, "reason": reason}))
        return 0 if ok else 1

    if args.command == "verify-receipt":
        try:
            notice = _load_notice(args.file, args.format)
            verified = verify_receipt(notice, args.sha256)
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            print(json.dumps({"verified": False, "error": str(exc)}))
            return 1
        print(json.dumps({"verified": verified}))
        return 0 if verified else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
