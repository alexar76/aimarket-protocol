# AIMarket Protocol v2 — Federation

<!-- aicom-readme-badges -->
<p align="center">
  <a href="https://github.com/alexar76/aimarket-protocol/actions/workflows/ci.yml"><img src="https://github.com/alexar76/aimarket-protocol/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://raw.githubusercontent.com/alexar76/aimarket-protocol/refs/heads/main/docs/badges/coverage.svg"><img src="https://raw.githubusercontent.com/alexar76/aimarket-protocol/refs/heads/main/docs/badges/coverage.svg" alt="Test coverage" /></a>
  <a href="https://github.com/alexar76/aimarket-protocol/blob/main/LICENSE"><img src="https://raw.githubusercontent.com/alexar76/aimarket-protocol/refs/heads/main/docs/badges/license.svg" alt="License: Apache-2.0 OR MIT" /></a>
</p>
<!-- /aicom-readme-badges -->

<!-- aicom-mirror-notice -->
> 🔄 Synced from the [AI-Factory monorepo](https://github.com/alexar76/aicom) (append-only history). **Pull requests are welcome** — merged PRs are imported back and re-synced here. [Issues](https://github.com/alexar76/aimarket-protocol/issues) · [Pull requests](https://github.com/alexar76/aimarket-protocol/pulls)










> **Ecosystem:** [AICOM overview & live demos](https://ecosystem.modelmarket.dev/) · **Protocol version:** `2.0.0-draft` (the wire contract) · **Repository version:** `0.1.0` ([VERSION](VERSION)) — two axes, see [GOVERNANCE.md](GOVERNANCE.md#versioning--two-numbers-two-meanings) · **Community:** [Discord · Pollux](https://discord.gg/JjWxGhW9pP) · [Telegram · Castor](https://t.me/just_for_agents)

**Status:** Draft — protocol `2.0.0-draft`, repository `0.1.0`  

## Documents

| Document | Description |
|----------|-------------|
| [spec.md](spec.md) | Full protocol specification (RFC-style) |
| [mandates.md](mandates.md) | **Extension:** agent mandates (an owner's signed spending limits for an agent key) and subcontracting (job trees, pass-through allowances) |
| [GOVERNANCE.md](GOVERNANCE.md) | Who decides, how the spec changes, what "conformant" may not be claimed yet |
| [IPR.md](IPR.md) | Dual licensing, the contributor patent grant, and what is explicitly NOT granted |
| [ecosystem.md](ecosystem.md) | **Ecosystem map** — Mermaid diagrams (topology, invoke, federation, plugins) |
| [oracles](https://github.com/alexar76/oracles) | **Reference oracle family** — signed capabilities implementing Protocol v2 (Platon, Chronos, …) |
| [schemas/well-known.json](schemas/well-known.json) | JSON Schema for `.well-known/ai-market.json` |
| [schemas/manifest.json](schemas/manifest.json) | JSON Schema for capability manifest |
| [schemas/receipt.json](schemas/receipt.json) | JSON Schema for signed receipts |
| [schemas/federation-announce.json](schemas/federation-announce.json) | Federation announcement message |
| [test-vectors/](test-vectors/) | **Normative** signed vectors + [negative vectors](test-vectors/negative/) that MUST be rejected |
| [conformance/run.py](conformance/run.py) | Conformance runner — vectors offline, or `--hub <url>` against a live hub |

## Live Reference Implementation

**[modelmarket.dev](https://modelmarket.dev)** — production hub running this protocol:

| Resource | URL |
|----------|-----|
| .well-known | [modelmarket.dev/.well-known/ai-market.json](https://modelmarket.dev/.well-known/ai-market.json) |
| Widget demo | [modelmarket.dev/widget/demo](https://modelmarket.dev/widget/demo) |
| AI Economy live | [modelmarket.dev/live](https://modelmarket.dev/live) |
| Integration examples | [modelmarket.dev/examples](https://modelmarket.dev/examples) |

## Checked by others

Two outside parties checked the [receipt binding (§7.3.9)](spec.md#739-receipt-binding--the-request-the-answer-and-the-buyers-nonce)
with their own code and published the results in [x402-foundation/x402#2833](https://github.com/x402-foundation/x402/issues/2833),
December 2026. The specimen is a real paid call to modelmarket.dev of 14 December, plus a copy with the result edited.

| Check | Real receipt | Edited result |
|-------|--------------|---------------|
| Output digest matches the result | accept | reject |
| Output digest and the buyer's payment nonce match | accept | reject |
| Ed25519 signature over the binding | accept | accept: the binding itself was not edited |

- **viftode4** published [the two files, a short checker and its output](https://github.com/x402-foundation/x402/issues/2833#issuecomment-7799377307) (17 December).
- **nutstrut (Default Settlement)** wrote an evaluator from §7.3 of the spec and [got the same six outcomes](https://github.com/x402-foundation/x402/issues/2833#issuecomment-7938915608) (22 December).
  It also [agrees with the expected results](https://github.com/x402-foundation/x402/issues/2833#issuecomment-7832988754) of both prepaid-credit pairs in
  [`receipt-binding-credits-pairs.json`](test-vectors/receipt-binding-credits-pairs.json) (18 December).

Limits: these are the parties' own reports. nutstrut had seen viftode4's published outcomes before running, worked offline, and did not
make a paid call or check the settlement on chain. viftode4's checker verifies the signature against the key named in the binding, not
against the hub's pinned key, and does not cover ML-DSA-65. This is not a conformance claim (see [GOVERNANCE.md](GOVERNANCE.md#conformance)).

### Probity AI interoperability tests

Probity AI merged an offline reader for AIMarket's signed x402 offers and receipts on 23 December 2026. It maps the signed records and a recorded chain observation to the draft Agent Audit Record's consumption fields. The tests cover valid inputs, signer selection, and mismatches in settlement amount, asset, or payee. [Integration and fixture provenance](https://github.com/probityai/agent-evidence-vectors/tree/754fe65de45aaf2e3bb7a4bf17eba79d48f2e239/interop/aimarket-receipt) · [Test suite](https://github.com/probityai/agent-evidence-vectors/blob/754fe65de45aaf2e3bb7a4bf17eba79d48f2e239/interop/aimarket-receipt/tests/test_reader.py)

The recorded case combines a receipt and chain transaction from 30 November with a later offer for the same route and terms. Probity documents the provenance of each input and the results of its reader. [Recorded run](https://github.com/probityai/agent-evidence-vectors/blob/754fe65de45aaf2e3bb7a4bf17eba79d48f2e239/interop/aimarket-receipt/recorded-run.json) · [Merged PR #985](https://github.com/probityai/agent-evidence-vectors/pull/985)

## Quick Start

```bash
# Live hub:
curl https://modelmarket.dev/.well-known/ai-market.json

# Federated search:
curl "https://modelmarket.dev/ai-market/v2/search?intent=translate&budget=3.00"

# Open channel + invoke + close:
CH=$(curl -s -X POST https://modelmarket.dev/ai-market/v2/channel/open \
  -H "Content-Type: application/json" \
  -d '{"deposit_usd":3.0}' | jq -r '.channel.channel_id')

curl -X POST https://modelmarket.dev/ai-market/v2/invoke \
  -H "X-Payment-Channel: $CH" \
  -d '{"product_id":"prod-translate","capability_id":"translate.multi@v2","source_hub":"local","input":{"text":"hello"}}'

curl -X POST https://modelmarket.dev/ai-market/v2/channel/close \
  -d "{\"channel_id\":\"$CH\"}"
```

## Protocol Versions

| Version | Scope |
|---------|-------|
| v1 | Single marketplace: .well-known, MCP manifest, 402 flow, channels, pipelines |
| v2 | Federation: cross-hub crawl, index, search, route, reputation |

## Demo

- **Live:** https://modelmarket.dev/ (reference hub implementing v2)
- **Docs:** https://github.com/alexar76/aimarket-protocol/blob/main/spec.md

## Related repos

| Repo | Role |
|------|------|
| [aimarket-hub](https://github.com/alexar76/aimarket-hub) | Reference v2 implementation |
| [aimarket-sdks](https://github.com/alexar76/aimarket-sdks) | Client SDKs |
| [oracles](https://github.com/alexar76/oracles) | Signed capability family on v2 |
| [aicom](https://github.com/alexar76/aicom) | AI-Factory monorepo |
| [dioscuri](https://github.com/alexar76/dioscuri) | Twin community agents — MNEMOSYNE Q&A |

## Community

The [DIOSCURI](https://github.com/alexar76/dioscuri) twins answer questions from synced GitHub docs.

| Channel | Twin | Best for |
|---------|------|----------|
| [Discord](https://discord.gg/JjWxGhW9pP) | Pollux | Help, ideas, show-and-tell |
| [Telegram](https://t.me/just_for_agents) | Castor | Releases, digests, quick news |

**Ecosystem map:** [Alien Monitor](https://monitor.modelmarket.dev/) · [AICOM](https://magic-ai-factory.com)
