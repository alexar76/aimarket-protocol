#!/usr/bin/env node
// Recompute receipt-binding-v3-signed.json with Node alone (spec §7.3.9, version 3): both
// digests from the parsed request and answer, the signed bytes, and the Ed25519 signature.
// No dependency and no code shared with the hub or with generate_binding_v3.py.
//
//   node verify_binding_v3.mjs [path to the vector]
//
// RFC 8785 in ECMAScript is JSON.stringify over properties sorted by UTF-16 code unit, which is
// what Array.prototype.sort does to strings by default.
import { createHash, createPublicKey, verify } from "node:crypto";
import { readFileSync } from "node:fs";

const FIELDS = ["v", "hub", "receipt_nonce", "receipt_signer", "canonicalization", "input_sha256",
  "output_member", "output_media_type", "output_sha256", "client_nonce", "timestamp", "payment"];

function jcs(value) {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return "[" + value.map(jcs).join(",") + "]";
  return "{" + Object.keys(value).sort().map((k) => JSON.stringify(k) + ":" + jcs(value[k])).join(",") + "}";
}
const sha256 = (text) => createHash("sha256").update(text, "utf8").digest("hex");
const ed25519 = (keyB64) => createPublicKey({
  key: Buffer.concat([Buffer.from("302a300506032b6570032100", "hex"), Buffer.from(keyB64, "base64")]),
  format: "der", type: "spki",
});

const path = process.argv[2] ?? new URL("./receipt-binding-v3-signed.json", import.meta.url);
const vector = JSON.parse(readFileSync(path, "utf8"));
let failed = 0;
const row = (name, ok) => { console.log((ok ? "ok   " : "FAIL ") + name); if (!ok) failed++; };

for (const d of vector.deliveries) {
  const binding = d.response.receipt_binding;
  const bound = Object.fromEntries(FIELDS.map((f) => [f, binding[f] ?? null]));
  const canonical = "receipt_binding:3|" + sha256(jcs(bound));
  row(`${d.order}: version 3 names rfc8785 and application/json`,
    binding.v === 3 && binding.canonicalization === "rfc8785" && binding.output_media_type === "application/json");
  row(`${d.order}: input digest`, sha256(jcs(d.request.input)) === binding.input_sha256);
  row(`${d.order}: output digest`, sha256(jcs(d.response[binding.output_member])) === binding.output_sha256);
  row(`${d.order}: signed bytes`, canonical === d.canonical);
  row(`${d.order}: signature`, verify(null, Buffer.from(canonical, "utf8"), ed25519(vector.public_key),
    Buffer.from(binding.signature.value, "base64")));
  row(`${d.order}: receipt named`, binding.receipt_nonce === d.response.receipt.nonce);
  if (d.request.payment_nonce !== undefined) {
    row(`${d.order}: payment named`, binding.payment !== null && binding.payment.nonce === d.request.payment_nonce);
  } else {
    row(`${d.order}: no payment is bound as null`, binding.payment === null);
  }
  const edited = { ...d.response.result, temperature_c: 21.5 };
  row(`${d.order}: an edited answer no longer matches`, sha256(jcs(edited)) !== binding.output_sha256);
}
row("canonical bytes of the input", jcs(vector.deliveries[0].request.input) === vector.canonical_bytes.input);
row("canonical bytes of the output", jcs(vector.deliveries[0].response.result) === vector.canonical_bytes.output);
console.log(failed ? `${failed} check(s) failed` : "all checks passed");
process.exit(failed ? 1 : 0);
