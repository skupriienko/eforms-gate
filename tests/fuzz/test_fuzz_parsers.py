"""Fuzz tests for CPV/NUTS validators, XML parser, and MCP 4 MiB frame guard."""

from __future__ import annotations

import io
import random
import string

import pytest

from ted_eforms_schematron_gate.engine import (
    parse_eforms_xml,
    validate_cpv_code,
    validate_nuts_code,
)
from ted_eforms_schematron_gate.mcp_server import MAX_MESSAGE_BYTES, serve_stdio


def test_fuzz_arbitrary_cpv_and_nuts_strings() -> None:
    rng = random.Random(1010)
    for _ in range(60):
        s = "".join(rng.choice(string.printable) for _ in range(rng.randint(0, 20)))
        assert isinstance(validate_cpv_code(s)[0], bool)
        assert isinstance(validate_nuts_code(s)[0], bool)


def test_fuzz_malformed_eforms_xml_raises_value_error() -> None:
    rng = random.Random(2020)
    for _ in range(30):
        s = "".join(rng.choice(string.ascii_letters + "<>/") for _ in range(40))
        with pytest.raises(ValueError):
            parse_eforms_xml(s)


def test_fuzz_mcp_oversized_frame_rejected() -> None:
    oversized = b"{" + b"x" * (MAX_MESSAGE_BYTES + 16) + b"\n"
    in_buf = io.BytesIO(oversized)
    out_buf = io.BytesIO()
    serve_stdio(stdin=in_buf, stdout=out_buf)
    output = out_buf.getvalue().decode("utf-8")
    assert '"error"' in output
    assert "4 MiB" in output
