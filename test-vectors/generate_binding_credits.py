#!/usr/bin/env python3
"""Generate receipt-binding-credits-pairs.json (spec §7.3.9): two calls paid from prepaid credits, as
pairs of buyer orders. Deterministic: re-running it rewrites the file byte for byte. Uses the RFC 8032
test seed of generate.py; DO NOT USE THIS KEY IN PRODUCTION.

A call paid from credits carries no x402 payment, so its binding is version 1. The receipt nonce is
chosen by the hub (`rcpt_` and 16 random bytes; the credit ledger holds the price under it), so the
buyer learns it only from the response.

- Pair `no_buyer_nonce`: two distinct orders, identical input and output, no X-Client-Nonce. Both
  bindings are valid and differ only in `receipt_nonce` and `timestamp`, both hub-chosen. Nothing in
  either binding was chosen by the buyer, so nothing in it ties the delivery to one order rather than
  the other: attribution to the intended order is unresolved.
- Pair `distinct_buyer_nonces`: the same two orders, each sent with its own X-Client-Nonce. Each
  binding matches its own order's nonce and not the other's (the positive control).

Values are synthetic. Generated for x402-foundation/x402#2833 (nutstrut, 2026-12-17)."""

import base64
import hashlib
import json
import pathlib

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

HERE = pathlib.Path(__file__).resolve().parent
SEED = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
priv = Ed25519PrivateKey.from_private_bytes(SEED)
PUBLIC_KEY_B64 = base64.b64encode(priv.public_key().public_bytes_raw()).decode()
HUB = "https://test-hub.example.com"

BINDING_FIELDS = (
    "v", "hub", "receipt_nonce", "receipt_signer", "input_sha256",
    "output_member", "output_sha256", "client_nonce", "timestamp",
)


def sign(canonical: str) -> str:
    return base64.b64encode(priv.sign(canonical.encode())).decode()


def sha256_json(value) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def binding_canonical(binding: dict) -> str:
    return "receipt_binding:1|" + sha256_json({k: binding.get(k) for k in BINDING_FIELDS})


def receipt_canonical(receipt: dict) -> str:
    """v1 receipt canonical, the seven fields of generate.py's sign_receipt."""
    return (
        f"nonce:{receipt['nonce']}"
        f"|product_id:{receipt['product_id']}"
        f"|capability_id:{receipt['capability_id']}"
        f"|price_usd:{receipt['price_usd']}"
        f"|timestamp:{receipt['timestamp']}"
        f"|success:{1 if receipt.get('success') else 0}"
        f"|latency_ms:{receipt.get('latency_ms', 0)}"
    )


REQUEST_INPUT = {"text": "Grüß Gott", "target": "en"}
RESULT = {"translation": "Good day", "detected": "de"}

# Two orders. The receipt nonces stand for the hub's random `rcpt_` ids; fixed here so the file is
# deterministic.
ORDERS = [
    {"order": "A", "receipt_nonce": "rcpt_" + "0a" * 16, "receipt_ts": "2026-12-17T10:00:00Z",
     "binding_ts": "2026-12-17T10:00:01Z", "buyer_nonce": "order-A-7f3c1e"},
    {"order": "B", "receipt_nonce": "rcpt_" + "0b" * 16, "receipt_ts": "2026-12-17T10:05:00Z",
     "binding_ts": "2026-12-17T10:05:01Z", "buyer_nonce": "order-B-2d9a64"},
]


def delivery(order: dict, client_nonce) -> dict:
    receipt = {
        "nonce": order["receipt_nonce"],
        "product_id": "prod-001",
        "capability_id": "translate.multi@v2",
        "price_usd": 0.4,
        "latency_ms": 8100,
        "success": True,
        "timestamp": order["receipt_ts"],
    }
    receipt["signature"] = {"algorithm": "ed25519", "value": sign(receipt_canonical(receipt))}
    response = {"success": True, "result": RESULT, "receipt": receipt}
    binding = {
        "v": 1,
        "hub": HUB,
        "receipt_nonce": receipt["nonce"],
        "receipt_signer": PUBLIC_KEY_B64,
        "input_sha256": sha256_json(REQUEST_INPUT),
        "output_member": "result",
        "output_sha256": sha256_json(RESULT),
        "client_nonce": client_nonce,
        "timestamp": order["binding_ts"],
    }
    canonical = binding_canonical(binding)
    binding["signature"] = {"algorithm": "ed25519", "public_key": PUBLIC_KEY_B64, "value": sign(canonical)}
    response["receipt_binding"] = binding
    headers = {"X-Client-Nonce": client_nonce} if client_nonce else {}
    return {
        "order": order["order"],
        "request": {"headers": headers, "input": REQUEST_INPUT},
        "response": response,
        "receipt_canonical": receipt_canonical(receipt),
        "canonical": canonical,
    }


no_nonce = [delivery(o, None) for o in ORDERS]
with_nonce = [delivery(o, o["buyer_nonce"]) for o in ORDERS]

vector = {
    "description": "Receipt binding (spec §7.3.9) for calls paid from prepaid credits: two pairs of "
                   "distinct buyer orders with identical input and output. Version 1 (no x402 payment). "
                   "Synthetic values, test key: not evidence of any real call.",
    "public_key": PUBLIC_KEY_B64,
    "hub": HUB,
    "pairs": {
        "no_buyer_nonce": {
            "description": "No X-Client-Nonce. Both bindings verify against the test key, and input and "
                           "output match for both. They differ only in receipt_nonce and timestamp, "
                           "which the hub chose; the buyer held nothing that either binding names.",
            "deliveries": no_nonce,
            "expected": {
                "signature_valid": [True, True],
                "input_matches": [True, True],
                "output_matches": [True, True],
                "receipt_matches": [True, True],
                "differing_signed_fields": ["receipt_nonce", "timestamp"],
                "binding_of_one_with_response_of_other": {"receipt_matches": False},
                "complete_response_of_one_presented_for_the_other_order":
                    "every check passes: the buyer of the other order holds no value to compare",
                "order_attribution": "unresolved: no buyer-chosen value is bound",
            },
        },
        "distinct_buyer_nonces": {
            "description": "Each order sent its own X-Client-Nonce. Each binding names its own order's "
                           "nonce; checked against the other order's nonce, client_nonce_matches is false.",
            "deliveries": with_nonce,
            "expected": {
                "signature_valid": [True, True],
                "client_nonce_matches_own": [True, True],
                "client_nonce_matches_other": [False, False],
                "differing_signed_fields": ["client_nonce", "receipt_nonce", "timestamp"],
                "binding_of_one_with_response_of_other": {"receipt_matches": False},
                "complete_response_of_one_presented_for_the_other_order":
                    "client_nonce_matches is false against the other order's nonce",
                "order_attribution": "resolved by client_nonce",
            },
        },
    },
}
(HERE / "receipt-binding-credits-pairs.json").write_text(json.dumps(vector, indent=2, ensure_ascii=False) + "\n")
print("Wrote receipt-binding-credits-pairs.json")
