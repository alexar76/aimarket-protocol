#!/usr/bin/env python3
"""Generate the receipt binding version 3 vector (spec §7.3.9). Deterministic: re-running it
rewrites receipt-binding-v3-signed.json byte for byte. Uses the RFC 8032 test seed of
generate.py; DO NOT USE THIS KEY IN PRODUCTION.

Version 3 names what its digests are over: `canonicalization` is `rfc8785`, so `input_sha256`,
`output_sha256` and the signed bytes are SHA-256 over RFC 8785 (JCS) bytes, which a client in
any language can produce from the parsed answer. The canonicalizer below is written out here on
purpose: this folder does not import the hub, so the vector and the hub's code check each other.
verify_binding_v3.mjs recomputes everything with Node and nothing else.
"""

import base64
import hashlib
import json
import pathlib
from decimal import Decimal

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

HERE = pathlib.Path(__file__).resolve().parent
SEED = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
priv = Ed25519PrivateKey.from_private_bytes(SEED)
PUBLIC_KEY_B64 = base64.b64encode(priv.public_key().public_bytes_raw()).decode()

BINDING_FIELDS_V3 = (
    "v", "hub", "receipt_nonce", "receipt_signer", "canonicalization", "input_sha256",
    "output_member", "output_media_type", "output_sha256", "client_nonce", "timestamp", "payment",
)
ESCAPES = {8: "\\b", 9: "\\t", 10: "\\n", 12: "\\f", 13: "\\r", 34: '\\"', 92: "\\\\"}


def es_number(x: float) -> str:
    """A double as ECMAScript writes it (RFC 8785 section 3.2.2.3)."""
    if x == 0:
        return "0"
    sign = "-" if x < 0 else ""
    _, digit_tuple, exponent = Decimal(repr(abs(x))).as_tuple()
    digits = "".join(map(str, digit_tuple)).rstrip("0")
    exponent += len(digit_tuple) - len(digits)
    k, n = len(digits), len(digits) + exponent
    if k <= n <= 21:
        return sign + digits + "0" * (n - k)
    if 0 < n <= 21:
        return sign + digits[:n] + "." + digits[n:]
    if -6 < n <= 0:
        return sign + "0." + "0" * -n + digits
    e = n - 1
    return "%s%s%se%s%d" % (sign, digits[0], "." + digits[1:] if k > 1 else "", "+" if e > 0 else "-", abs(e))


def jcs(value) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        assert abs(value) <= 2 ** 53 - 1, "not an I-JSON integer"
        return str(value)
    if isinstance(value, float):
        assert value == value and abs(value) != float("inf"), "not a JSON number"
        return es_number(value)
    if isinstance(value, str):
        return '"' + "".join(ESCAPES.get(ord(c)) or ("\\u%04x" % ord(c) if ord(c) < 32 else c) for c in value) + '"'
    if isinstance(value, list):
        return "[" + ",".join(jcs(item) for item in value) + "]"
    # Property names sort as arrays of UTF-16 code units (section 3.2.3).
    return "{" + ",".join(jcs(key) + ":" + jcs(value[key])
                          for key in sorted(value, key=lambda name: name.encode("utf-16-be"))) + "}"


def jcs_sha256(value) -> str:
    return hashlib.sha256(jcs(value).encode("utf-8")).hexdigest()


def binding_canonical(binding: dict) -> str:
    assert binding["v"] == 3
    return "receipt_binding:3|" + jcs_sha256({k: binding.get(k) for k in BINDING_FIELDS_V3})


def signed(binding: dict) -> tuple[dict, str]:
    canonical = binding_canonical(binding)
    return {**binding, "signature": {
        "algorithm": "ed25519",
        "public_key": PUBLIC_KEY_B64,
        "value": base64.b64encode(priv.sign(canonical.encode())).decode(),
    }}, canonical


receipt = json.loads((HERE / "receipt-signed.json").read_text())
# An input and an answer that versions 1 and 2 could not carry across languages: `21.0` and
# `1e-07` are spelled differently by Python and by ECMAScript, and the property names include one
# outside the Basic Multilingual Plane, which sorts differently by code point and by UTF-16 unit.
request_input = {"city": "Zürich", "units": "metric", "threshold": 1e-07, "days": 2.0}
result = {
    "temperature_c": 21.0,
    "feels_like_c": 19.5,
    "pressure_trend": -1e-07,
    "humidity": 0.61,
    "sum_check": 0.1 + 0.2,
    "station_id": 9007199254740991,
    "note": "Föhn \"warm\"\twind",
    "\ufb33": "a name above U+E000",
    "\U0001f600": "a name outside the BMP",
    "hours": [1, 2.5, 3e21, 1e21, 123456789012345680000.0],
}


def delivery(order: str, *, client_nonce, timestamp, payment):
    response = {"success": True, "result": result, "receipt": receipt}
    binding, canonical = signed({
        "v": 3,
        "hub": "https://test-hub.example.com",
        "receipt_nonce": receipt["nonce"],
        "receipt_signer": PUBLIC_KEY_B64,
        "canonicalization": "rfc8785",
        "input_sha256": jcs_sha256(request_input),
        "output_member": "result",
        "output_media_type": "application/json",
        "output_sha256": jcs_sha256(result),
        "client_nonce": client_nonce,
        "timestamp": timestamp,
        "payment": payment,
    })
    headers = {"X-Receipt-Binding-Version": "3"}
    if client_nonce:
        headers["X-Client-Nonce"] = client_nonce
    request = {"headers": headers, "input": request_input}
    if payment:
        request["payment_nonce"] = payment["nonce"]
    return {"order": order, "request": request, "response": {**response, "receipt_binding": binding},
            "canonical": canonical}


vector = {
    "description": "Receipt binding version 3 (spec §7.3.9): the binding names its canonicalization "
                   "(rfc8785) and the media type of the value it digests, and always carries payment, "
                   "null when the buyer did not pay over x402. Both digests and the signed bytes are "
                   "SHA-256 over RFC 8785 bytes.",
    "public_key": PUBLIC_KEY_B64,
    "canonical_bytes": {
        "input": jcs(request_input),
        "output": jcs(result),
    },
    "deliveries": [
        delivery("credits", client_nonce="agent-task-0042", timestamp="2026-12-26T12:00:00Z", payment=None),
        delivery("x402", client_nonce=None, timestamp="2026-12-26T12:00:05Z", payment={
            "scheme": "x402",
            "network": "eip155:8453",
            "payer": "0x" + "6e" * 20,
            "nonce": "0x" + "a1" * 32,
        }),
    ],
    # What a verifier reports for a Content-Type the buyer observed on the answer. The essence
    # decides; a difference in parameters only is reported apart; with nothing observed there is
    # no row at all, which is not a match.
    "media_type_checks": [
        {"observed": "application/json", "media_type_matches": True, "media_type_parameters_match": True},
        {"observed": "Application/JSON; charset=UTF-8", "media_type_matches": True,
         "media_type_parameters_match": False},
        {"observed": "text/html; charset=utf-8", "media_type_matches": False},
        {"observed": "application/problem+json", "media_type_matches": False},
        {"observed": "not a media type", "media_type_matches": False},
        {"observed": None},
    ],
    # The same answer under the rule of versions 1 and 2 (Python's spelling of numbers): what a
    # client had to reproduce before, and could not from a parsed answer.
    "legacy_output_json": json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
}
(HERE / "receipt-binding-v3-signed.json").write_text(json.dumps(vector, indent=2, ensure_ascii=False) + "\n")
for item in vector["deliveries"]:
    print(item["order"], item["canonical"])
print("output bytes:", vector["canonical_bytes"]["output"])
print("Wrote receipt-binding-v3-signed.json")
