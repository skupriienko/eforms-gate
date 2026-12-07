"""End-to-end integration tests for CLI and MCP 2026-07-28 stdio server."""

from __future__ import annotations

import io
import json
from pathlib import Path

from ted_eforms_schematron_gate.cli import main as cli_main
from ted_eforms_schematron_gate.mcp_server import MCP_PROTOCOL_VERSION, serve_stdio

_SAMPLE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<ContractNotice>
  <UBLVersionID>2.3</UBLVersionID>
  <CustomizationID>urn:fdc:peppol.eu:eforms:1.10</CustomizationID>
  <ID>12345678-1234-1234-1234-1234567890ab</ID>
  <IssueDate>2026-06-15</IssueDate>
  <NoticeSubTypeCode>16</NoticeSubTypeCode>
  <RegulatoryDomain>32014L0024</RegulatoryDomain>
  <NoticeTypeCode>cn-standard</NoticeTypeCode>
  <FormTypeCode>competition</FormTypeCode>
  <BuyerName>Federal Procurement Agency</BuyerName>
  <BuyerCountryCode>DE</BuyerCountryCode>
  <ProcedureCode>open</ProcedureCode>
  <ProcurementProjectLot>
    <ID>LOT-0001</ID>
    <Name>Cloud Hosting</Name>
    <Description>Sovereign EU cloud hosting</Description>
    <ItemClassificationCode>72000000-5</ItemClassificationCode>
    <CountrySubentityCode>DE300</CountrySubentityCode>
    <EstimatedOverallContractAmount currencyID="EUR">500000.00</EstimatedOverallContractAmount>
  </ProcurementProjectLot>
</ContractNotice>
"""


def test_integration_cli_validate_and_verify_receipt(tmp_path: Path, capsys: object) -> None:
    xml_file = tmp_path / "notice.xml"
    xml_file.write_text(_SAMPLE_XML, encoding="utf-8")

    rc = cli_main(["validate", str(xml_file)])
    assert rc == 0
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    report = json.loads(captured.out)
    assert report["valid"] is True
    receipt = report["receipt_sha256"]

    assert cli_main(["verify-receipt", str(xml_file), receipt]) == 0
    assert cli_main(["check-cpv", "72000000-5"]) == 0
    assert cli_main(["check-nuts", "DE300"]) == 0


def test_integration_mcp_stdio_protocol_2026_07_28() -> None:
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "validate_eforms_notice",
                "arguments": {"payload": _SAMPLE_XML, "format": "xml"},
            },
        },
    ]
    raw_in = "\n".join(json.dumps(r) for r in requests) + "\n"
    in_buf = io.BytesIO(raw_in.encode("utf-8"))
    out_buf = io.BytesIO()
    assert serve_stdio(stdin=in_buf, stdout=out_buf) == 0

    lines = [json.loads(line) for line in out_buf.getvalue().decode("utf-8").splitlines() if line]
    assert len(lines) == 4
    assert lines[0]["result"]["protocolVersion"] == MCP_PROTOCOL_VERSION
    assert lines[1]["result"] == {}
    assert len(lines[2]["result"]["tools"]) >= 4

    val_result = json.loads(lines[3]["result"]["content"][0]["text"])
    assert val_result["valid"] is True
