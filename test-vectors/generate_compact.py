#!/usr/bin/env python3
"""Generate the compact manifest vector (spec §7.3.2.1). Deterministic: re-running it rewrites
manifest-compact-signed.json byte for byte, as long as manifest-signed.json is unchanged.
Uses the RFC 8032 test seed of generate.py; DO NOT USE THIS KEY IN PRODUCTION.

The vector is manifest-signed.json with two changes:
- the first tool's description carries non-ASCII text, so a verifier that serializes with
  ensure_ascii=true computes other bytes and fails, as it would on a real catalogue;
- `signature` is a bare base64 Ed25519 string over the whole manifest without its `signature`
  member (sort_keys, ensure_ascii=false, separators (",", ":")), the canonical the
  well-known document is signed with. The key is the hub's advertised `signer_public_key`,
  which a verifier pins; the form carries none of its own.

The same bytes do NOT verify over the five-field §7.3.2 canonical. A bare string over that
canonical is a different thing, the shape error in negative/manifest-signature-bare-string.json.
"""

import base64
import json
import pathlib

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

HERE = pathlib.Path(__file__).resolve().parent
SEED = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
priv = Ed25519PrivateKey.from_private_bytes(SEED)
PUBLIC_KEY_B64 = base64.b64encode(priv.public_key().public_bytes_raw()).decode()


def compact_canonical(manifest: dict) -> str:
    """Spec §7.3.2.1: the whole manifest without `signature`, as compact sorted JSON."""
    return json.dumps({k: v for k, v in manifest.items() if k != "signature"},
                      sort_keys=True, ensure_ascii=False, separators=(",", ":"))


manifest = json.loads((HERE / "manifest-signed.json").read_text(encoding="utf-8"))
manifest.pop("signature", None)
manifest["tools"][0]["description"] = "Translate text to multiple locales (français, 日本語, Ελληνικά)"
manifest["signature"] = base64.b64encode(priv.sign(compact_canonical(manifest).encode())).decode()

(HERE / "manifest-compact-signed.json").write_text(
    json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("canonical bytes:", len(compact_canonical(manifest).encode()))
print("signer_public_key:", PUBLIC_KEY_B64)
print("Wrote manifest-compact-signed.json")
