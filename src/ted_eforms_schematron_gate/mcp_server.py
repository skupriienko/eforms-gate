"""MCP 2026-07-28 stdio JSON-RPC 2.0 server for ted-eforms-schematron-gate."""

from __future__ import annotations

import json
import sys
from typing import Any, BinaryIO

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

MCP_PROTOCOL_VERSION = "2026-07-28"
MAX_MESSAGE_BYTES = 4 * 1024 * 1024  # 4 MiB frame guard

TOOLS_SPEC: list[dict[str, Any]] = [
    {
        "name": "validate_eforms_notice",
        "description": (
            "Validate an EU TED eForms SDK UBL 2.3 XML or JSON notice and return "
            "BT/Schematron findings plus a canonical SHA-256 audit receipt."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "payload": {"type": "string", "description": "XML or JSON notice text."},
                "format": {"type": "string", "enum": ["auto", "xml", "json"], "default": "auto"},
            },
            "required": ["payload"],
        },
    },
    {
        "name": "validate_cpv_code",
        "description": "Validate an EU CPV 8-digit + check-digit code (e.g. 45000000-7).",
        "inputSchema": {
            "type": "object",
            "properties": {"code": {"type": "string"}},
            "required": ["code"],
        },
    },
    {
        "name": "validate_nuts_code",
        "description": "Validate an EU/EEA NUTS region code (e.g. DE300).",
        "inputSchema": {
            "type": "object",
            "properties": {"code": {"type": "string"}},
            "required": ["code"],
        },
    },
    {
        "name": "verify_audit_receipt",
        "description": "Verify canonical SHA-256 receipt against an eForms notice.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "payload": {"type": "string"},
                "expected_sha256": {"type": "string"},
                "format": {"type": "string", "enum": ["auto", "xml", "json"], "default": "auto"},
            },
            "required": ["payload", "expected_sha256"],
        },
    },
]


def _parse_payload(payload: str, fmt: str) -> EFormsNotice:
    resolved = fmt
    if resolved == "auto":
        resolved = "xml" if payload.lstrip().startswith("<") else "json"
    if resolved == "xml":
        return parse_eforms_xml(payload)
    if resolved == "json":
        obj = json.loads(payload)
        if not isinstance(obj, dict):
            raise ValueError("JSON notice root must be an object.")
        return parse_eforms_json(obj)
    raise ValueError(f"Unsupported format: {fmt}")


def _call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "validate_eforms_notice":
        notice = _parse_payload(str(arguments["payload"]), str(arguments.get("format", "auto")))
        return validate_notice(notice).to_dict()

    if name == "validate_cpv_code":
        ok, reason = validate_cpv_code(str(arguments["code"]))
        return {"valid": ok, "reason": reason}

    if name == "validate_nuts_code":
        ok, reason = validate_nuts_code(str(arguments["code"]))
        return {"valid": ok, "reason": reason}

    if name == "verify_audit_receipt":
        notice = _parse_payload(str(arguments["payload"]), str(arguments.get("format", "auto")))
        report = validate_notice(notice)
        verified = verify_receipt(notice, str(arguments["expected_sha256"]))
        return {
            "verified": verified,
            "computed_sha256": report.receipt_sha256,
            "valid": report.valid,
        }

    raise KeyError(f"Unknown tool: {name}")


def handle_jsonrpc_request(request: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 request and return a response dict (or None for notify)."""
    req_id = request.get("id")
    method = request.get("method")
    params = request.get("params") or {}

    if not isinstance(method, str):
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32600, "message": "Invalid Request: missing method."},
        }

    if method == "notifications/initialized":
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {
                    "name": "ted-eforms-schematron-gate-mcp",
                    "version": ENGINE_VERSION,
                },
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_SPEC}}

    if method == "tools/call":
        try:
            require_license()
        except LicenseError as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32002, "message": str(exc)},
            }
        tool_name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(tool_name, str) or not isinstance(arguments, dict):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid tools/call parameters."},
            }
        try:
            result = _call_tool(tool_name, arguments)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(result)}],
                    "isError": False,
                },
            }
        except KeyError as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": str(exc)},
            }
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}],
                    "isError": True,
                },
            }

    if req_id is None:
        return None
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def _read_framed_message(stream: BinaryIO) -> bytes | None:
    """Read either a Content-Length framed or newline-delimited message with 4 MiB guard."""
    first_line = stream.readline(MAX_MESSAGE_BYTES + 1)
    if not first_line:
        return None
    if len(first_line) > MAX_MESSAGE_BYTES:
        raise ValueError("Payload exceeds 4 MiB maximum message size.")

    stripped = first_line.strip()
    if not stripped:
        return b""

    if stripped.lower().startswith(b"content-length:"):
        _, _, len_val = stripped.partition(b":")
        content_length = int(len_val.strip())
        if content_length < 0 or content_length > MAX_MESSAGE_BYTES:
            raise ValueError(f"Content-Length {content_length} exceeds 4 MiB guard.")
        while True:
            hdr = stream.readline(MAX_MESSAGE_BYTES + 1)
            if not hdr or hdr in {b"\r\n", b"\n"}:
                break
        body = stream.read(content_length)
        if len(body) != content_length:
            raise ValueError("Truncated Content-Length body.")
        return body

    return stripped


def serve_stdio(
    stdin: BinaryIO | None = None,
    stdout: BinaryIO | None = None,
) -> int:
    """Run the MCP 2026-07-28 stdio JSON-RPC 2.0 loop."""
    in_stream = stdin or sys.stdin.buffer
    out_stream = stdout or sys.stdout.buffer

    while True:
        try:
            raw = _read_framed_message(in_stream)
        except ValueError as exc:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": str(exc)},
            }
            out_stream.write((json.dumps(err_resp) + "\n").encode("utf-8"))
            out_stream.flush()
            continue

        if raw is None:
            break
        if not raw:
            continue

        try:
            req = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            out_stream.write((json.dumps(err_resp) + "\n").encode("utf-8"))
            out_stream.flush()
            continue

        if not isinstance(req, dict):
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Invalid Request: expected JSON object."},
            }
            out_stream.write((json.dumps(err_resp) + "\n").encode("utf-8"))
            out_stream.flush()
            continue

        resp = handle_jsonrpc_request(req)
        if resp is not None:
            out_stream.write((json.dumps(resp) + "\n").encode("utf-8"))
            out_stream.flush()

    return 0


def main() -> int:
    """MCP server CLI entrypoint."""
    return serve_stdio()


if __name__ == "__main__":
    raise SystemExit(main())
