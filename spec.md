# AIMarket Protocol v2 — Federation Specification

**Version:** 2.0.0-draft  
**License:** Apache-2.0 OR MIT  
**Last Updated:** 2026-08-28

---

## Abstract

The AIMarket Protocol defines a standard for AI capability marketplaces to federate. Any hub implementing this spec can discover capabilities from other hubs, index them in a unified catalog, route invocations with transparent commission, and aggregate reputation across the network. The protocol extends HTTP 402-based AI payments (v1) with cross-hub discovery and routing.

## Status of This Memo

This document is an open standard, dual-licensed **Apache-2.0 OR MIT** at the implementer's option. Apache-2.0 is offered because it carries an express patent grant, which a specification implemented by independent parties needs and MIT does not provide; taking either licence is sufficient. It is NOT an IETF RFC, but follows RFC style for clarity. Implementation experience is sought — see `GOVERNANCE.md` for how to report it and `IPR.md` for the full policy. Comments to the AIMarket Protocol repository.

---

## 1. Introduction

### 1.1. Motivation

AI-Factory Protocol v1 defined a single-marketplace model: one server exposes capabilities via `.well-known/ai-market.json`, handles HTTP 402 payments, and executes invocations. This works for a single operator but creates silos.

Protocol v2 adds **federation**: multiple hubs form a network where:
- Any hub can crawl any other hub's `.well-known`
- Capabilities are indexed across the network
- Invocations route transparently with opt-in commission
- Reputation aggregates across hubs
- Users see a unified catalog regardless of which hub they connect to

### 1.2. Design Principles

1. **Decentralized discovery** — No central registry. Hubs discover each other via `.well-known` + seed lists.
2. **Transparent routing** — Client pays provider; hub may add opt-in commission.
3. **Verifiable reputation** — Signed reputation events verified independently.
4. **Compatible with v1** — A v2 hub also implements v1 endpoints for backward compatibility.
5. **No custody** — The protocol never holds funds; payment channels are on-chain constructs.

### 1.3. Terminology

| Term | Definition |
|------|-----------|
| **Hub** | An instance implementing this protocol |
| **Provider** | A hub that hosts capabilities (can execute them) |
| **Consumer** | A hub or agent that invokes capabilities |
| **Seed list** | Initial set of `.well-known` URLs for a hub to crawl |
| **Federated catalog** | Union of all capabilities discovered across all crawled hubs |
| **Routing fee** | Opt-in percentage a hub takes for forwarding an invocation |
| **Reputation event** | Signed attestation about a provider or capability |

### 1.4. Ecosystem architecture (visual)

For a single map of how Factory, Hub, Mesh, clients, plugins, and on-chain settlement connect under this protocol, see **[ecosystem.md](ecosystem.md)** (Mermaid diagrams: topology, invoke paths, federation mesh, plugin pipeline, persistence).

---

## 2. Discovery

### 2.1. Root Well-Known (v2 extended)

```
GET /.well-known/ai-market.json
```

> **Second spelling (since 2026-10-30).** The Internet-Drafts in [`ietf/`](ietf/) name this
> resource `/.well-known/agent-marketplace` and its members `catalogue_url` (= `manifest_url`),
> `signature_profile` (= `ed25519-pipe-2`) and `peers` as an array of discovery-document URIs.
> The reference hub serves both documents from one source, and its crawler reads either shape.
> This path and these member names remain the wire contract; the draft names are a proposal.

Response (v2 adds `hub_version`, `federation` and `peers`):

```json
{
  "name": "AI-Factory Hub",
  "protocol_versions": ["v1", "v2"],
  "hub_version": "2.0.0",
  "mcp_endpoint": "https://hub.example.com/ai-market/mcp",
  "manifest_url": "https://hub.example.com/ai-market/manifest",
  "products_count": 12,
  "capabilities_count": 47,
  "federated_capabilities_count": 234,
  "supported_chains": ["base", "ethereum", "solana"],
  "supported_tokens": ["USDT", "USDC"],
  "signer_public_key": "AbCdEf1234...",
  "federation": {
    "crawl_interval_s": 3600,
    "routing_fee_bps": 100,
    "min_trust_score": 0.3,
    "seed_list": [
      "https://hub2.example.com/.well-known/ai-market.json",
      "https://hub3.example.com/.well-known/ai-market.json"
    ]
  },
  "peers": [
    {
      "url": "https://hub2.example.com",
      "name": "Legal AI Hub",
      "capabilities_count": 34,
      "last_crawl": "2026-05-21T10:00:00Z",
      "trust_score": 0.85
    }
  ]
}
```

**New v2 fields:**

| Field | Type | Description |
|-------|------|-------------|
| `hub_version` | string | Semver of hub software |
| `federated_capabilities_count` | int | Total capabilities including federated |
| `federation` | object | Federation configuration |
| `federation.crawl_interval_s` | int | How often this hub crawls peers |
| `federation.routing_fee_bps` | int | Fee in basis points (100 = 1%) |
| `federation.min_trust_score` | float | Minimum trust to list a peer |
| `federation.seed_list` | string[] | Initial peer URLs |
| `peers` | object[] | Known peer hubs (discovered + seeded) |

### 2.2. Crawl Protocol

A hub crawler follows this algorithm:

```
1. Load seed_list from config
2. For each seed URL:
   a. GET {seed_url}  (/.well-known/ai-market.json)
   b. Verify response structure
   c. Extract manifest_url
   d. GET {manifest_url}  (full capability catalog)
   e. Verify Ed25519 manifest signature
   f. Validate each capability against JSON Schema
   g. Store in local index
   h. Discover new peer URLs from response.peers
   i. Add new peers to crawl queue (BFS, max depth 3)
3. Repeat on crawl_interval_s
```

**Crawl headers:**

| Header | Value | Purpose |
|--------|-------|---------|
| `User-Agent` | `AIMarketHub/2.0.0` | Identifies crawler |
| `X-AIMarket-Crawler` | `{hub_url}` | Source hub URL |
| `Agent-Marketplace-Crawler` | `{hub_url}` | The same value under the Internet-Draft's name (no `X-`, RFC 6648); sent alongside, accepted alongside |
| `If-None-Match` | `{etag}` | Conditional GET (304 support) |

### 2.3. Federation Announce Endpoint

When a hub starts up or discovers a new peer, it MAY announce itself:

```
POST /ai-market/v2/federation/announce
Content-Type: application/json

{
  "hub_url": "https://newhub.example.com",
  "well_known_url": "https://newhub.example.com/.well-known/ai-market.json",
  "capabilities_count": 23,
  "signer_public_key": "<base64 Ed25519 public key>",
  "signature": {"algorithm": "ed25519", "value": "<base64 over the §7.3.5 canonical>"}
}
```

Every `signature` in this protocol is an **object** (§7.3.1), never a bare base64 string. The one
exception is the compact manifest form of §7.3.2.1.

Response: `200 OK` with `{"acknowledged": true, "peer_added": true}`

Whether this endpoint requires operator authorization is a deployment choice, and the two
choices produce materially different networks. §2.4 defines both.

### 2.4. Admission: who may knock, and who is trusted

These are two different questions, and a hub MUST keep them separate. Conflating them
produces either a network nobody can join or a network anyone can poison.

A hub MUST classify every peer it knows into exactly one of:

| State | Meaning |
|---|---|
| `pending` | Known to exist. Nothing it publishes has any effect on this hub. |
| `active` | Operator-admitted. Subject to the trust rules of §5. |

A hub MUST support **closed admission**, in which a peer becomes `pending` only through
operator action (a seed list entry, or an authorized announce). A hub MAY additionally
support **open admission**, in which an unauthenticated party can cause a `pending` record
to exist.

Under open admission all of the following MUST hold:

1. An unauthenticated announce results in `pending`, never `active`, and never `trusted`.
2. An announcement for an already-known peer MUST NOT modify any stored field of that
   peer — not its name, not its pinned key, not its trust state. A stranger's claim about
   a peer this hub already knows is evidence of nothing.
3. A hub MUST bound the number of `pending` peers it will accept, and MUST refuse further
   unauthenticated announcements when that bound is reached (`429`).
4. An announced URL MUST pass the URL safety requirements of §7.4 before the hub records it.
5. A `pending` peer MUST NOT appear in the `peers` array of this hub's published
   `.well-known` document. Republishing unverified hubs would let any party use a hub's
   reputation to inject a URL into the network's crawl graph.

Open admission changes **who may knock**. It MUST NOT change **who is trusted**.

### 2.5. Reciprocal discovery

A crawler MUST identify the hub it acts for:

```
GET /.well-known/ai-market.json
X-AIMarket-Crawler: https://crawler-hub.example
User-Agent: AIMarketHub/2.0.0
```

Without this header, discovery is one-directional: a hub can read, index and route to a
peer that never learns it exists. Federation built that way grows blind spots by design —
an operator can be part of somebody's network and have no way to find out.

A hub receiving the header:

- SHOULD record the self-declared crawler URL, so its operator can see who reads it.
- MUST treat the value as an unauthenticated claim. It is a hint about where to look, not
  an identity, and MUST NOT confer trust.
- MAY, under open admission (§2.4), record the crawler as a `pending` peer.
- MUST validate the value syntactically before storing it, and MUST apply §7.4 before
  treating it as a URL to fetch.
- SHOULD bound the size of this record set, for the same reason as §2.4 (3).

Implementations SHOULD keep the receiving side of this off the request path. The discovery
document is fetched on a timer by every peer in the network, and a hub that resolves DNS
while answering it has made its most-requested endpoint as slow as its slowest lookup.

### 2.6. Catalogue preview of a pending peer

An operator deciding whether to admit a stranger benefits from seeing what it offers. A
hub MAY fetch and display a `pending` peer's manifest for that purpose, subject to:

1. The manifest MUST be validated and its signature verified exactly as in §3.1 before
   anything from it is displayed.
2. Previewed capabilities MUST NOT be searchable, routable, invocable, or present in this
   hub's published manifest. Implementations SHOULD achieve this **structurally** — by
   storing preview records outside the catalogue the serving paths read — rather than by
   filtering, so that a query which forgets the filter cannot expose them.
3. Any surface presenting them MUST mark them as unapproved.

What a signature proves here is narrow and MUST NOT be overstated in any UI: the manifest
was signed by the key the peer advertises and was not altered in transit. It says nothing
about that key belonging to a party worth trusting.

### 2.7. Observed sellers

An x402 seller can be listed without publishing anything for this protocol. The hub reads
what the seller already publishes for x402 and lists it as an **observation**: this hub saw
this offer at this time. Admission (§2.4) asks the seller for a signed manifest kept in step
with its live prices; this tier asks for consent only, and moves the work to the hub.

**Consent.** A hub MUST NOT list a seller under this section without the seller's consent,
recorded by the operator with who gave it and when. A hub MUST stop serving a seller's
routes, and SHOULD delete its observations, as soon as the operator records that consent was
withdrawn. A public listing SHOULD show that consent exists and when it was given, and
SHOULD NOT publish who gave it.

**Reading the seller.** The hub fetches the seller's x402 discovery document at
`/.well-known/x402` (or `/.well-known/x402.json`) and takes the routes it lists on the
seller's own origin; a route on any other origin MUST be ignored, as for `endpoint` in §3.1.
The consent MAY name the routes; a hub MUST then probe only those. For each route the hub
first sends `HEAD`. When the answer is a `402` whose terms are in the V2 `PAYMENT-REQUIRED`
header, that is the observation, and no second request is sent. Otherwise — a `402` without
header terms, or `400`, `404`, `405`, `422`, `501` — the hub sends one request that carries
no payment (`POST` with `{}` unless the document names `GET`). A `2xx` to `HEAD` means the
seller served the route for free; the hub MUST NOT send the second request. Either `402` is
read exactly as the admission sandbox does: x402 V1 `accepts` in the body, or V2 in the
base64 `PAYMENT-REQUIRED` header.

**HEAD-first (recommended for sellers).** A seller makes a listing check cost it nothing by
answering `HEAD` on each paid route with its `402` and the V2 `PAYMENT-REQUIRED` header
**before** it checks a free tier or a trial and before it runs the handler. By default most
frameworks do not: Express and Starlette run the `GET` handler for `HEAD` (the free call is
spent), and a `POST`-only route answers `HEAD` with `404` or `405` (no price). The rule is a
few lines in front of the paid routes; see `docs/head-first.md`.

- A hub MUST NOT send a payment, an authorization or a payment header in a probe.
- A hub MUST bound how often it probes a seller (at least one hour between observations of
  the same seller) and how many routes it probes per seller, and SHOULD identify itself in
  the request (`User-Agent`, and `X-AIMarket-Observer: <hub URL>`).
- When a route answers without asking for payment, the seller has done real work for free
  (a free tier, a trial). A hub SHOULD stop probing that seller for the rest of the cycle,
  so that a listing check does not spend the seller's free allowance. Such a route is not
  listed.
- Fetches MUST pass §7.4 and MUST be size-capped.

**What is listed.** A route is listed only when its last `402` named a recipient (`payTo`),
an asset, a network and an amount. The listed price is the `402`'s amount, not the
document's; a disagreement between the two SHOULD be shown. A hub MUST NOT convert an amount
into a currency it cannot price: an asset the hub does not know is not listed.

**The recipient pin.** The first `payTo` observed for a seller, or the one the seller gave
with its consent, is pinned. A route whose `402` names a different `payTo` MUST NOT be listed
until the operator re-confirms the recipient with the seller. A changed recipient is what a
compromised seller looks like, and the pin is the only check this tier can make on it.

**Freshness.** A route whose last observation is older than twice the hub's observation
interval MUST NOT be served.

**What it is not.** Observed routes are not catalogue rows:

1. They MUST NOT appear in `/manifest`, in the `matches` of `/search`, or in `peers`, and MUST
   NOT be invocable or routable through `/invoke`. Implementations SHOULD keep them out
   **structurally**, in storage the catalogue paths do not read (as §2.6 (2)).
2. A hub MAY return them in a separate `observed` array of `/search`, and MUST serve them at
   `GET /ai-market/v2/federation/observed-sellers`, each marked `tier: "observed"` and
   `signed_by_seller: false`, with `observed_at`, `observed_by`, the pinned `pay_to`, the
   network, the asset and the amount. When the seller's document gives an example query for a
   `GET` route (Bazaar: `extensions.bazaar.info.input.queryParams`), the hub MAY show it as
   `example_request` (`{method, url, query, from}`) beside the unchanged `url`, and MAY use that
   URL for the one unpaid request that follows a `HEAD` without terms; the row then names it in
   `probe_url`. It is the seller's example of a complete call, not a term of the offer.
3. A hub MAY name its observed sellers in its signed root well-known under
   `observed_sellers` (origin, name, routes served, `observed_at`, `observed_by`). The
   signature makes it this hub's statement about what it saw, never the seller's. Another
   hub MUST NOT re-list them as its own observations; it MAY show them as observed by the
   hub that published them.

What an observed listing vouches for is narrow and MUST NOT be overstated: at `observed_at`,
an unpaid request to this URL returned a `402` naming this amount, asset, network and
recipient. It says nothing about delivery, about who operates the origin, or about the
recipient belonging to it. The hub is not in the payment path. A buyer calls the seller's
URL itself and pays per the `402` it receives; it SHOULD refuse when that `402` names another
`payTo` than the listing or asks for more than the listed amount.

**Outside records.** Delivery is what an observation cannot see. Some services pay sellers
themselves and publish what each paid call returned. A hub MAY link to them: a seller entry
MAY carry `outside_records` (`[{by, url}]`, a page about the seller) and a route MAY carry
`outside_checks` (`[{by, url}]`, an answer about exactly this URL and method that an agent
can read before it pays). A record is keyed by the host exactly as it appears in the
seller's origin; a hub MUST NOT shorten or rewrite the host to find one. The hub only builds
these links: it MUST NOT fetch them on a buyer's behalf, MUST NOT fold their answers into
`tier`, `fresh` or `served`, and MUST say in the listing that their answers are not part of
what it vouches for. The operator chooses which services are linked and MAY link none.

A seller that wants signed receipts, trust scores and routing through hubs uses the
admission path of §2.4; an observed listing does not lead to it automatically.

---

## 3. Federated Catalog

### 3.1. Federated Manifest

```
GET /ai-market/v2/manifest
```

Returns the manifest with ALL capabilities from ALL crawled hubs:

```json
{
  "protocol_version": "v2",
  "generated_at": "2026-05-21T12:00:00Z",
  "total_capabilities": 234,
  "local_capabilities": 47,
  "federated_capabilities": 187,
  "hubs_indexed": 4,
  "tools": [...],
  "by_hub": {
    "https://hub.example.com": {"capabilities_count": 47, "trust_score": 0.95},
    "https://hub2.example.com": {"capabilities_count": 34, "trust_score": 0.85}
  },
  "signature": {
    "algorithm": "ed25519",
    "public_key": "<base64, the well-known's signer_public_key>",
    "value": "<base64 Ed25519 signature over the §7.3.2 canonical>"
  }
}
```

`signature` is REQUIRED and is the §7.3.1 object shown above, or the compact form of §7.3.2.1.
A bare base64 string over the five-field §7.3.2 canonical fails admission even when the bytes are
right: the assay, `aimarket doctor` and the conformance runner all refuse it, and
`test-vectors/negative/manifest-signature-bare-string.json` is the case to test a verifier against.
Two independent implementations published a bare string in October 2026; one of them signed the
whole document with it, which is the compact form.

**A tool served at its own URL.** A seller with no invoke route — an x402 service that answers
each tool at its own path — MAY list a tool with `name`, `description`, `input_schema`, its price
(`price_per_call_usd`, or `price_usd`), `endpoint` (absolute, on the seller's own origin) and
`method: "POST"`, and no `capability_id`. A hub indexes such a tool under its `name` and, when the
seller names no `product_id`, under the seller's host; the admission sandbox sends the tool's
input unpaid to `endpoint` and reads the `402` as the evidence, and routed calls POST the bare
input there. An `endpoint` on any other origin is ignored. A tool that has a `capability_id` is a
hub-protocol listing and goes through the invoke route as before.

**Sample requests.** A tool MAY carry `representative_queries`: one to five plain-text strings of 3
to 160 characters, each a request a buyer might make that the tool serves, written by its publisher
(2 to 5 is what ARD 1.0 asks of an entry, §4.2). A hub keeps them as the publisher wrote them,
drops a string that holds a control character, an angle bracket or a URL rather than repairing it,
republishes them unchanged in its own manifest (for a federated row too) and in its Agentic
Resource Discovery entry as `representativeQueries`, and MUST NOT write them for a listing it did
not publish. A capability published to a hub through `POST /ai-market/v2/supply/register` takes the
same field in its manifest.

**The publisher's ARD entry.** A hub that serves Agentic Resource Discovery MAY carry, on each
tool it publishes itself, `ard_entry`: its own ARD entry for that capability (`identifier` in the
`urn:air:<its host>:…` form, `type`, `url`, `digest`, `version`) with one `trustManifests` element
signed under `did:web:<its host>`. A hub that copies the tool keeps the entry only when that
manifest verifies under the key it has pinned for the peer and every name and URL in it is on the
peer's host; it then lists the capability under the publisher's identifier, URL, digest and
signature (ARD 1.0 Appendix C: preserve the identifier exactly) instead of a name of its own, and
never signs it itself. A tool copied from a third hub carries no `ard_entry`.

### 3.2. Federated Search

```
GET /ai-market/v2/search
  ?intent=translate+to+5+languages
  &budget=3.00
  &max_latency_ms=15000
  &min_trust=0.5
  &hub=any
  &limit=20
```

Response includes `source_hub` for each result:

```json
{
  "query": "translate to 5 languages",
  "matches": [
    {
      "product_id": "prod-xxx",
      "capability_id": "translate.multi@v2",
      "source_hub": "https://hub2.example.com",
      "source_hub_name": "Legal AI Hub",
      "score": 0.92,
      "price_per_call_usd": 0.40,
      "routed_price_usd": 0.404,
      "routing_fee_bps": 100,
      "trust_score": 0.85
    }
  ],
  "total_hubs_searched": 4,
  "protocol_version": "v2"
}
```

---

## 4. Federated Invocation (Routing)

### 4.1. Transparent Proxy

```
POST /ai-market/v2/invoke
Content-Type: application/json
X-Payment-Channel: ch_abc123...
X-AIMarket-Route-Ok: true

{
  "product_id": "prod-xxx",
  "capability_id": "translate.multi@v2",
  "source_hub": "https://hub2.example.com",
  "max_price_usd": 0.404,
  "input": {"text": "hello", "locales": ["ru", "en"]}
}
```

`max_price_usd` is an optional compare-and-set ceiling copied from the selected
search row's `routed_price_usd`. The routing hub MUST check it against the current
total charge before reserving funds or invoking a provider. If the price increased,
the hub returns HTTP 409 with `error: "price_limit_exceeded"`; clients should search
again and must not automatically retry the invoke.

The routing hub:
1. Looks up `source_hub` in its index
2. Verifies the provider hub is reachable
3. Adds `X-AIMarket-Routing-Fee: {bps}` and `X-AIMarket-Routing-Hub: {url}` headers
4. Forwards the request to the provider hub
5. Provider hub returns 200 or 402
6. If 402, routing hub forwards `X-Payment-Required` to client
7. If 200, routing hub passes through result + receipt

**Routing flow:**

```
Client → Routing Hub → Provider Hub
   ← 402 (if unpaid)
   → X-Payment: {tx_hash} (+ X-Payment-Nonce, X-Payment-Secret from the 402)
   → Provider Hub executes
   ← 200 {result, receipt}
   ← 200 {result, receipt} (pass-through)
```

**Pay-on-Verified (optional `verify` block).** A buyer MAY opt into verified
settlement by adding a `verify` block to the invoke body. The block is
additive — hubs that predate it ignore unknown keys, so new clients stay
compatible with old hubs and the wire format remains `v2`:

```json
{
  "product_id": "prod-xxx",
  "capability_id": "translate.multi@v2",
  "input": {"text": "hello", "locales": ["ru", "en"]},
  "verify": {
    "requested": true,
    "intent": "translate 'hello' into Russian and English",
    "mode": "auto",
    "wait": false,
    "wait_timeout_s": 300
  }
}
```

- `requested` (boolean, required) — opt into verified settlement.
- `intent` (string) — the buyer task description the verifier judges the
  delivered output against.
- `mode` (string, default `"auto"`) — verifier route: `"auto"` (price-tiered)
  | `"fast"` | `"thinking"` | `"council"` | `"agent"`.
- `wait` (boolean, default `false`) — hold the HTTP response until the verdict
  (bounded); default is asynchronous resolution.
- `wait_timeout_s` (integer, default 300) — only with `wait: true`; if the
  verdict is not ready in time the hub answers with a `status: "pending"`
  envelope, NOT an error.

The verify score threshold that governs money movement is operator-set; it is
not buyer-settable. The buyer-named `mode` is likewise clamped to the
price-justified route ceiling (a capability priced below the operator's council
floor is verified on the `fast` route regardless of the requested mode).

Verified settlement is LOCAL-only: the escrow hold and the verdict both live on
the hub that received the invoke. On a federated invoke (`source_hub` = a peer
URL) the block is not honoured — the hub answers with a skipped envelope
(`status: "skipped"`, `reason: "federated_unsupported"`) and charges the
routing fee normally, so the buyer gets an explicit signal instead of a silent
unescrowed charge.

When requested, the provider output is returned immediately but the channel
debit is held in escrow until the verifier delivers a verdict. Pass → the hold
is captured (debit recorded). Fail → the hold is released (refund) and the
buyer keeps a signed rejection receipt. The verdict state travels in a
`verification` envelope — present in the invoke response body, as an UNSIGNED
`verification` field of the receipt (the envelope carries its own Ed25519
signature once resolved), and at the lookup endpoint:

```json
"verification": {
  "requested": true,
  "status": "pending",
  "performed": false,
  "verified": null,
  "verify_score": null,
  "threshold": 0.7,
  "trace_id": null,
  "verifier": "metis.verify@v1",
  "mode": "fast",
  "settled": false,
  "reason": null,
  "timestamp": "2026-07-14T12:00:00Z",
  "signature": {"algorithm": "ed25519", "value": "..."}
}
```

- `status` — `"pending"` | `"settled"` | `"refunded"` | `"skipped"`.
- `performed` — true once a verifier envelope was obtained.
- `verified` / `verify_score` — verdict and score; `null` while
  pending/skipped.
- `settled` — whether the channel debit (capture) was recorded.
- `reason` — machine-readable skip/policy reason (e.g. `"below_price_floor"`,
  `"verify_failed"`), or `null`.

A pending verdict is polled by receipt nonce (`rcpt_…`):

```
GET /ai-market/v2/verification/{nonce}
```

`200 {"success": true, "verification": {…}, "rejection_receipt": {…}?,
"receipt": {…}?, "protocol_version": "v2"}`; unknown nonce → `404
{"success": false, "error": "verification_not_found"}`.

Note the deliberate asymmetry with safety blocks: a safety 403 withholds the
output, while a failed verification keeps the output with the buyer (it was
already delivered) and returns the money — the response stays HTTP 200 with
`verification.status: "refunded"` plus the rejection receipt. Verification is
quality escrow, not censorship.

### 4.2. Routing Commission

The routing hub declares its fee in the `.well-known` response (`federation.routing_fee_bps`). The client sees `routed_price_usd = price * (1 + routing_fee_bps / 10000)` in search results.

Commission settlement happens out-of-band between hubs (on-chain, monthly settlement). The protocol does not prescribe the settlement mechanism — only declares the fee schedule.

### 4.3. IoT / Physical-Oracle Profile

Devices are capabilities: a sensor read or an actuation maps onto the existing
manifest/invoke/receipt surface without new wire primitives. This profile
pins the conventions a device gateway MUST/SHOULD follow so physical data is
sellable, attributable, and verifiable. Reference implementation: the GAIA
gateway (`gaia/`).

**Device identity chain.** Every reading MUST carry a device attestation —
an Ed25519 signature by a per-device key (secure element / TEE on real
hardware; the protocol's `tee_attestation` slot is the natural carrier) over
a canonical binding identity, ordering, freshness, and content:

```
device:{device_id}|model:{model}|seq:{n}|ts:{iso}|values_sha256:{hex}
```

The gateway that sells the reading countersigns at two further links: the
request-bound provider response signature (`X-Provider-Signature`, §7) and
the signed invoke receipt. Buyer-side verification therefore chains
device → gateway → hub. Device public keys are pinned in a fleet registry
capability (e.g. `gaia.fleet.status@v1`) or the manifest; an attestation that
verifies only against a self-carried key proves consistency, not identity.

**Verifiable settlement.** Physical readings SHOULD be sold under verified
settlement (§4.1). The verifier slot is an interface, not an engine: any
service answering the `/v1/verify` envelope (`answer`, `status`, `verified`,
`verify_score`, `trace_id`, …) can gate escrow — an LLM auditor (Metis), a
statistical plausibility service (GAIA: physics bounds, robust z-scores,
rate-of-change, co-located-sibling agreement, dead-sensor detection, register
monotonicity), or an N-of-M composition. The verifier SHOULD NOT be operated
by the party selling the data; a seller-hosted verifier demonstrates the
interface, not a trust topology.

**Micro-billing.** Channel ledgers bill in whole cents (ceiling); sub-cent
readings MUST therefore be sold either as bundles (one invoke returns N
readings — e.g. `gaia.window@v1`) or through a prepaid-quota capability that
returns a session token. Bundles double as the way to clear a hub's verified-
settlement price floor. Per-event streaming (server-push with per-message
micro-debit against an open channel) is deliberately NOT specified in v2:
the invoke surface is request/response, and a conforming gateway emulates
subscription by bundle polling. A future `subscribe` primitive would add
an SSE/WebSocket form whose events debit a channel-backed quota — additive,
and out of scope here.

**W3C WoT interop.** A gateway SHOULD publish a Thing Description (TD 1.1)
per device whose property `forms` point at the AIMarket invoke endpoint,
carrying `aimarket:capability_id` and `aimarket:price_per_call_usd` extension
terms; conversely a TD imports to manifest `tools[]` mechanically (each
property → `<thing>.<property>.read@v1`, each action → `<thing>.<action>@v1`).
One JSON-LD document, two consumer worlds.

**x402 interop note.** This protocol's payment surface — HTTP `402` with
USDC settlement on Base — is wire-adjacent to x402. A hub MAY additionally
answer unpaid invokes with x402-formatted payment-required metadata; the
channel model (§6) then plays the role of x402's facilitated settlement with
escrow semantics on top. No change to either wire format is required for a
gateway to serve both kinds of payer.

---

## 5. Reputation

### 5.1. Trust Score Calculation

Each hub computes a trust score for every peer:

```
trust_score = w1 * age_factor + w2 * bond_factor + w3 * success_rate + w4 * volume_factor

where:
  age_factor        = min(hub_age_days / 365, 1.0)
  bond_factor       = min(log10(bond_usd) / 4, 1.0)  # 0 at $1, 1 at $10k
  success_rate      = successful_invocations / total_invocations (30d window)
  volume_factor     = min(log10(volume_usd_30d) / 5, 1.0)

Default weights: w1=0.2, w2=0.3, w3=0.35, w4=0.15
```

### 5.2. Reputation Events

```
POST /ai-market/v2/reputation/events
Content-Type: application/json

{
  "events": [
    {
      "type": "invocation_success",
      "provider_hub": "https://hub2.example.com",
      "capability_id": "translate.multi@v2",
      "timestamp": "2026-05-21T12:00:00Z",
      "price_usd": 0.40,
      "latency_ms": 8100,
      "consumer_hub": "https://hub.example.com",
      "signature": {"algorithm": "ed25519", "value": "<base64>"}
    }
  ]
}
```

Reputation events are Ed25519-signed by the reporting hub. Multiple reports from different consumers create a Sybil-resistant reputation graph.

### 5.3. Bond Requirement

To appear in the default seed list of the reference implementation, a hub MUST post a bond in USDT/USDC on a supported chain. The bond proves economic stake and can be slashed for malicious behavior (future governance).

Minimum bond: $100 USDT (testnet), $1,000 USDT (mainnet).

---

## 6. Payment Channels

Payment channels let a depositor pre-fund USDT/USDC on a supported chain, run
N off-chain capability invocations with off-chain receipts, and settle once
on-chain. The reference EVM contract is `AIMarketEscrow.sol`; the Solana
counterpart is `aimarket_escrow`.

### 6.1. Channel lifecycle

| Step | Caller | Endpoint / call | Effect |
|------|--------|------------------|--------|
| open | depositor | `POST /ai-market/v2/channel/open` with `{"deposit_usd": <json number>}` → `openChannel(channelId, token, depositAmount)` | Transfers tokens to escrow, sets 24h expiry. The response carries `channel.channel_id`. |
| debit | hub (signed by depositor) | `debitChannel(channelId, amount, receiptId, deadline, sig)` | Increments `usedAmount`, marks `receiptId` used, binds hub to channel on first call. |
| close | depositor | `POST /ai-market/v2/channel/close` with `{"channel_id": "<id>"}` | Closes the channel in the hub's ledger only; the hub submits no transaction. On an escrow-funded channel the remainder stays in the contract (`refund_status: "on_chain"`, `refund_how`) until the depositor calls `requestClose` and then `settleChannel`, or `expireChannel` after expiry. On a transfer-funded channel the remainder is recorded as `refund_owed_usd`, an operator debt (`refund_executed_usd` is 0). It is not a second settlement rule. |
| settle | depositor OR bound hub | `settleChannel(channelId)` | Pays `usedAmount` to bound hub, refunds remainder to depositor. |
| refund | depositor only (and only before any debit) | `refundChannel(channelId, reason)` | Full refund (e.g. safety gate blocked). |
| expire | anyone after expiry | `expireChannel(channelId)` | Same economics as settle — permissionless cleanup. |

### 6.2. DebitAuthorization (EIP-712)

The hub must present an EIP-712 typed-data signature from the depositor for
every debit. The signature is verified on-chain by `ECDSA.recover` against
`depositor`. Implementations MUST sign the canonical typehash literal below —
any divergence (extra space, reordered fields, wrong field name) produces a
different keccak256 hash, recovers the wrong address, and the contract
reverts with `InvalidSignature()`.

**Canonical typehash literal:**

```solidity
bytes32 private constant DEBIT_TYPEHASH = keccak256(
  "DebitAuthorization(bytes32 channelId,address hub,address token,uint256 amount,bytes32 receiptId,uint256 nonce,uint256 deadline)"
);
```

**Domain separator:**

```solidity
keccak256(abi.encode(
  keccak256("EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"),
  keccak256(bytes("AIMarketEscrow")),
  keccak256(bytes("1")),
  chainId,
  address(escrow)
));
```

**Field semantics:**

| Field | Type | Meaning |
|-------|------|---------|
| `channelId` | `bytes32` | Channel identifier returned by `openChannel`. |
| `hub` | `address` | Hub allowed to consume this signature; bound to the channel on first debit (replay protection across hubs). |
| `token` | `address` | ERC-20 token escrowed in the channel (USDT/USDC). |
| `amount` | `uint256` | Token amount in **base units** (USDT/USDC have 6 decimals). |
| `receiptId` | `bytes32` | Off-chain receipt identifier; the contract stores it in `usedReceipts[receiptId]` to prevent double-spend. |
| `nonce` | `uint256` | Current `channels[channelId].nonce`; the contract increments after a successful debit. |
| `deadline` | `uint256` | Unix timestamp after which the contract rejects the authorization. |

**EIP-712 chain-fork recomputation.** The contract caches the domain
separator at deployment time and recomputes it if `block.chainid` changes
(e.g. after a fork), so signatures cannot be replayed cross-fork. Implementors
MUST use the current `chainid` when signing.

**Solana parity.** The Solana program enforces the same payload shape via
Ed25519 sysvar verification: `channel_id || hub || token_mint || amount ||
receipt_id || nonce || deadline` is hashed and signed by the depositor's key.
The on-chain CPI signer always uses `[b"vault", channel_id, vault_bump]` —
NEVER `b"channel"` — so the accounting PDA cannot be confused with the token
authority.

**Reference SDKs.** Dart (`aimarket-sdks/dart/lib/src/signer.dart`),
TypeScript (`aimarket-sdks/typescript/src/signer.ts`), and Rust
(`aimarket-sdks/rust/src/signer.rs`) all expose
`signDebitAuthorization(...)`. SDK stubs digest with SHA-256; production
deployments MUST swap in keccak256 + secp256k1 ECDSA.

### 6.3. Cross-Hub Channels

Payment channels opened on one hub are NOT automatically valid on another hub. For cross-hub invocations:

1. Client opens a channel on the routing hub
2. Routing hub opens its own channel on the provider hub (pre-funded)
3. Client pays routing hub; routing hub pays provider hub
4. Settlement happens atomically on each respective hub

This avoids cross-hub trust requirements for payment.

### 6.4. Federated Receipts

A federated invocation produces two receipts:
1. **Client receipt** — from routing hub, includes routing fee
2. **Provider receipt** — from provider hub, for the actual execution

Both are Ed25519-signed and independently verifiable.

---

## 7. Security Model

### 7.1. Threat Model

Provider responses SHOULD bind the signature to the exact request. The canonical UTF-8 JSON object
contains `capability_id`, `product_id`, `input_sha256` (SHA-256 of canonical input JSON), and
`result`; both JSON serializations use sorted keys, no insignificant whitespace, and unescaped
Unicode. This prevents replaying a valid signed result against a different input. Hubs MAY accept
the legacy result-only signature during migration but SHOULD warn and phase it out.

| Threat | Mitigation |
|--------|------------|
| Malicious manifest from fake hub | Ed25519 signature; trust score threshold |
| Man-in-the-middle on routed invoke | HTTPS + manifest signature verification |
| Sybil reputation | Bond requirement + stake age weighting |
| Spam capabilities | Schema validation + trust score gating |
| Free-riding hub (no capabilities, only routes) | Routing fee makes this a viable business model (not a threat) |
| Routing hub steals payment | Client pays provider directly via 402; routing hub only facilitates discovery |

### 7.2. Liability

The protocol is a directory and routing standard, NOT a party to transactions. The receipt is signed by the provider hub, not the routing hub. EULA for hub operators MUST state: "This hub is a directory and routing service, not a party to capability invocations."

---

### 7.3. Canonical signing — what bytes are actually signed

> **This section is normative and was previously absent.** Until it was written, the byte
> layout of every signature in this protocol existed only in the reference implementation's
> source and in a generator script's docstrings. Three implementations were written against
> it and two of them got it wrong in ways that mattered — see the note at the end. A
> signature scheme that is not written down is not a standard; it is a re-implementation
> hazard.

#### 7.3.1. Common rules

All signatures in this protocol are **Ed25519** (RFC 8032) over the **UTF-8 encoding** of a
canonical string, with the result **base64-encoded** (standard alphabet, with padding).

A canonical string is a concatenation of `name:value` pairs joined by the ASCII pipe
character `|`. Implementations MUST emit the fields in the order given below, MUST NOT
insert whitespace, and MUST NOT reorder, add or omit pairs.

Where a value is a digest of a JSON subdocument, that digest is
`sha256(json.dumps(value, sort_keys=true, ensure_ascii=false))`, lowercase hexadecimal, with
Python's **default** separators — `", "` between members and `": "` after a key. This is not
the compact form: the manifest digests in §7.3.2 use the default separators, while the
receipt v2 field digest in §7.3.4 uses compact `(",", ":")`. The two differ, deliberately
and inconveniently, and an implementation that applies one everywhere will produce digests
that verify in one place and fail in the other.
`ensure_ascii=false` means non-ASCII characters are emitted as themselves, not as `\uXXXX`
escapes — an implementation that escapes them will produce a different digest and every
signature will fail to verify.

The signature object carried alongside the document is:

```json
{ "algorithm": "ed25519", "public_key": "<base64>", "value": "<base64>", "version": 2 }
```

`public_key` MAY be omitted where the verifier already holds a pinned key for the signer
(§2.2); `algorithm` MUST be `"ed25519"`. `version` is the signed canonical's version. It
MUST be the JSON integer `2` when the signature covers the v2 receipt canonical (§7.3.4).
It MUST be omitted, or be any value other than `2`, when the signature covers only the v1
canonical. Verifiers MUST read this field from the signature object. They MUST NOT infer
the signed version from a sibling field, a header, or a request parameter.

#### 7.3.2. Manifest canonical (five fields)

```
capabilities_count:{capabilities_count}|generated_at:{generated_at}|protocol_version:{protocol_version}|tools_hash:{sha256(tools)}|by_hub_hash:{sha256(by_hub)}
```

- `tools_hash` digests the `tools` array; `by_hub_hash` digests the `by_hub` object.
- An **absent** `by_hub` MUST hash as the empty object `{}`, so a hub serving no peers
  agrees with one that serves an empty map without inventing a field.
- Defaults when a key is absent: `capabilities_count` → `0`, `generated_at` → `""`,
  `protocol_version` → `"v1"`.

Both digests are load-bearing and MUST NOT be omitted. Without `tools_hash` a relay can
rewrite every price in the catalogue under a still-valid signature; without `by_hub_hash` it
can rewrite per-peer `trust_score` and routing metadata the same way.

#### 7.3.2.1. Compact manifest form (whole document)

A manifest MAY instead carry `signature` as a bare base64 Ed25519 string over the **whole
manifest without its `signature` member**: the members serialized as JSON with
`sort_keys=true`, `ensure_ascii=false` and compact separators `(",", ":")` — the same
whole-document canonical `/.well-known/ai-market.json` is signed with. The key is the
`signer_public_key` the hub advertises (and pins, §2.2); the form carries none of its own.

- It covers every member of the manifest, `tools` included, so it protects at least as much as
  the five-field canonical.
- A verifier MUST NOT accept a bare string over the §7.3.2 canonical: that string is the shape
  error the negative vector tests, not this form.
- The positive vector is `test-vectors/manifest-compact-signed.json`. Its first tool's
  description carries non-ASCII text, so a serializer that escapes it fails, and its signature
  does not verify over the §7.3.2 canonical, so the two forms cannot be confused.
- A bare string has no room for ML-DSA-65 (§7.3.8). A verifier that requires post-quantum
  signatures, or holds a pinned ML-DSA key for this signer, MUST refuse the compact form:
  accepting it there would be a downgrade.
- New implementations SHOULD publish the §7.3.1 object. The compact form is accepted because a
  working implementation (Machina, mach402.dev, October 2026) signs this way, and its signature
  verifies under its advertised key.

#### 7.3.3. Receipt canonical v1 (seven fields)

```
nonce:{nonce}|product_id:{product_id}|capability_id:{capability_id}|price_usd:{price_usd}|timestamp:{timestamp}|success:{0|1}|latency_ms:{latency_ms}
```

- `success` is serialized as the integer `1` or `0`, never as `true`/`false`. A missing
  `success` MUST be serialized as `0`.
- `latency_ms` defaults to `0` when absent.
- `price_usd` and `latency_ms` MUST be copied as the exact JSON number token from the
  document. `0.0` and `0` are different signed bytes. An implementation that parses the
  number and prints it again is wrong when the token was `0.0`.
- `nonce` and `timestamp` are what make a receipt non-replayable; both MUST be present.

`success` and `latency_ms` MUST be inside the signature. An implementation that signs only
the first five fields will accept a receipt whose `success` was flipped from false to true.

#### 7.3.4. Receipt canonical v2 (rejection-bearing receipts)

A receipt carries v2 content when any of the nine keys listed below is present and its
value is not JSON `null`. That includes a rejection (`type` of `"rejection"`) and any
receipt that carries even one of those keys without `type`. Such a receipt MUST be signed
with `signature.version` of `2`. v1 signs essentially nothing about a
rejection: on a refusal `price_usd`, `success` and `latency_ms` are all constant, so the
reasoning the buyer's refund is argued from sits outside the signature.

```
{v1 canonical}|v:2|fields:{fields_digest}
```

where `fields_digest` is a SHA-256, lowercase hex, over exactly these keys —

```
type, channel_id, category, plugin, reason, verify_score, delivery_reasons, trace_id, refunded
```

— serialized as a JSON object with `sort_keys=true`, `ensure_ascii=false` and **compact
separators** `(",", ":")`. See §7.3.4.1 on ordering. **A key that is absent MUST be bound as JSON `null`, not omitted**,
so that deleting a field changes the digest rather than passing unnoticed.

Verifiers MUST determine the signed version from `signature.version` (§7.3.1), and the
required version from the receipt's own content, as defined above — not from a request
parameter.

Where the two disagree — any of the nine keys is present and not null, but `signature.version`
is not `2` — a verifier MAY still accept the signature for the v1 fields it covers, because
a peer that predates v2 emits exactly this and rejecting it outright would partition the
federation. What a verifier MUST NOT do is treat the nine keys as authenticated: every one
of them that is present is **unsigned**, and any decision resting on it is resting on
unauthenticated data.

An implementation MUST therefore expose which v2 fields a given signature leaves uncovered,
rather than returning a bare accept/reject. The reference implementation does this as
`unsigned_receipt_fields()`, and a dispute reads it before arguing from a rejection's stated
reason.

An implementation that is not required to interoperate with pre-v2 peers SHOULD refuse such
receipts outright.

> **Clarified 2026-09-27.** `signature.version`, which keys make a receipt v2 content,
> the exact JSON number token in the v1 canonical, and the missing-`success` default were
> already decided by the test vectors. They are now written as normative text in §7.3.1,
> §7.3.3 and §7.3.4. The signed bytes did not change.

#### 7.3.4.1. Field order in the digest

The nine keys above are listed in the order they appear in the reference implementation's
tuple, which is documentary only. The digest is computed over a JSON object serialized with
`sort_keys=true`, so the **sorted** order is what is actually hashed:

```
category, channel_id, delivery_reasons, plugin, reason, refunded, trace_id, type, verify_score
```

An implementation that preserves the listed order instead of sorting will produce a
different digest and every v2 signature will fail.

#### 7.3.5. Federation announce canonical (three fields)

```
hub_url:{hub_url}|well_known_url:{well_known_url}|capabilities_count:{capabilities_count}
```

`capabilities_count` defaults to `0`. Note this canonical binds no timestamp and no nonce: an
announcement is therefore replayable by design, which is acceptable only because an
announcement confers nothing (§2.4). Implementations MUST NOT extend this canonical's
authority to any admission decision.

#### 7.3.6. Test vectors are normative

`test-vectors/` in the protocol repository carries a signed example of each object above,
generated by `test-vectors/generate.py` from a fixed key. An implementation that disagrees
with a vector is non-conformant, whatever its own tests say.

> **Why this section exists.** Every formula above was previously discoverable only by
> reading the reference implementation. In practice: `oracle_core` omitted `by_hub_hash`, and
> as a result no oracle could federate at all until it was found; the published vectors
> signed a three-field manifest and a five-field receipt until 2026-07-29, teaching an
> insecure shape to anyone implementing from them. Both were caught by comparing
> implementations against each other, which is exactly the work a written specification is
> supposed to make unnecessary.

#### 7.3.7. Ed25519 verification rule

RFC 8032 permits more than one verification rule, and the libraries this ecosystem uses pick
the permissive one: OpenSSL (Python `cryptography`, Node `crypto`/WebCrypto), tweetnacl and
`ed25519-dalek`'s `verify` all accept, under the identity public key `A = 0100…00`, the
signature `R` = the base point encoding `5866…66`, `S = 1`, for **every message**, because
`[S]B = B = R` and `[k]A = identity` for every `k`. No private key exists for such a key, so
anybody can produce such a signature. (Verified 2026-10-12 against `cryptography` 50.0.1,
tweetnacl and Node's WebCrypto.)

A verifier **MUST** therefore reject a signature, before evaluating the group equation, if
any of the following holds:

1. The public key `A` or the point `R` (the first 32 octets of the signature) encodes a
   point of order dividing 8. Clearing the top bit of the 32nd octet, the forbidden
   encodings are: `00…00`, `01 00…00`, `26e8958f…fc05`, `c7176a70…037a`, `ecff…ff7f`
   (y = p − 1), and the non-canonical `edff…ff7f` (y = p) and `eeff…ff7f` (y = p + 1).
2. `S` (the last 32 octets, little-endian) is not strictly less than the group order
   L = 2^252 + 27742317777372353535851937790883648493.

The rule costs honest signers nothing: a key derived per RFC 8032 §5.1.5 and an `R`
computed per §5.1.6 are of small order with negligible probability. It matters wherever the
key was chosen by someone other than the verifier — a federated peer, a provider, a receipt
issuer, a `did:key`. Negative vector: `negative/receipt-small-order-key.json`.

#### 7.3.8. Hybrid post-quantum signatures (ML-DSA-65)

A signature object MAY carry a post-quantum signature next to the Ed25519 one. When it does,
it carries all three of the following members, and both signatures are computed over the
**same canonical bytes** defined above for the object:

| Member | Value |
|---|---|
| `pq_algorithm` | the string `"ml-dsa-65"` |
| `pq_public_key` | the 1952-octet ML-DSA-65 public key, base64 (standard alphabet, padded) |
| `pq_value` | the 3309-octet ML-DSA-65 signature, base64 (standard alphabet, padded) |

ML-DSA-65 is FIPS 204 in its pure mode with an **empty context string**. Signing MAY be
hedged (randomized); verification does not depend on it, so test vectors pin public keys and
signatures, never signing randomness.

A verifier **MUST** apply this policy, in order:

1. **Ed25519 first, always.** The Ed25519 signature MUST verify (§7.3.7 included) against a
   key the verifier pinned. A valid ML-DSA signature never compensates for an invalid or
   missing Ed25519 one during the migration.
2. **Downgrade guard.** If the verifier requires post-quantum signatures for this signer and
   `pq_value` is absent, the object MUST be rejected. Without this rule an adversary able to
   forge Ed25519 simply deletes the `pq_*` members.
3. **Present means checked.** If `pq_value` is present, ML-DSA-65 MUST verify over the same
   canonical bytes. A verifier that cannot evaluate ML-DSA MUST reject the object rather than
   ignore the member (fail closed).
4. **Pinned PQ identity.** If the verifier holds a pinned ML-DSA key for the signer,
   `pq_public_key` MUST equal it; a different key is a forgery attempt even when its
   signature verifies. A PQ key taken from the object itself authenticates nothing against an
   adversary who can forge Ed25519, so verifiers SHOULD pin each signer's PQ key on first sight
   while Ed25519 still authenticates it.
5. If `pq_value` is absent and post-quantum signatures are not required, Ed25519 alone
   suffices.

Requiring post-quantum signatures globally before every federated peer signs hybrid would
de-federate everyone who has not migrated; it is a per-signer decision. Positive vector:
`receipt-hybrid-signed.json`; negative vectors: `negative/receipt-hybrid-*.json`. Both are
generated by `test-vectors/generate_strict.py`.

---

#### 7.3.9. Receipt binding — the request, the answer and the buyer's nonce

The invoke receipt (§7.3.3) signs who sold what, the price, the time, success and latency. It
does not sign what was asked or what came back, and its `nonce` is chosen by the hub. A hub
could therefore return, for an identical later call, a receipt it had signed earlier, and a
valid receipt would say nothing about the answer that came with it.

A hub SHOULD add `receipt_binding` to every delivered invoke answer: a separate object, signed
by the hub that answered the buyer, next to the receipt. The receipt's own canonical and
signature do not change, so verifiers that predate the binding keep working.

The buyer MAY send a nonce in `X-Client-Nonce` (`X-Agent-Nonce` is accepted with the same
meaning), 8–128 characters of `[A-Za-z0-9._-]`. A hub MUST refuse a malformed value with 400
before doing any work, MUST copy a valid one into `client_nonce`, and SHOULD echo it in
`X-Client-Nonce-Echo`. Without one, `client_nonce` is `null`.

```json
"receipt_binding": {
  "v": 1,
  "hub": "<URL of the hub that answered>",
  "receipt_nonce": "<the receipt's nonce>",
  "receipt_signer": "<base64 Ed25519 key that signed the receipt>",
  "input_sha256": "<hex>",
  "output_member": "result" | "output",
  "output_sha256": "<hex>",
  "client_nonce": "<the buyer's nonce>" | null,
  "timestamp": "<RFC 3339, UTC>",
  "signature": {"algorithm": "ed25519", "public_key": "<base64>", "value": "<base64>"}
}
```

- `input_sha256` is the SHA-256 of the request's `input`, and `output_sha256` that of the
  answer's member named by `output_member`: `result` when the answer has one, otherwise
  `output` (a capability a hub ran answers in `result`, and so does a peer hub's answer passed
  through; an oracle routed over MCP answers in `output`). Each is serialized as JSON with `sort_keys=true`, compact separators
  `(",", ":")` and `ensure_ascii=false`, the receipt v2 field-digest rule (§7.3.4).
- `receipt_signer` names the receipt's key, because on a routed call the receipt is signed by
  the providing hub and the binding by the routing hub; a nonce alone is not unique across
  hubs. A hub's own receipts do not name a key, so the answering hub fills in the key it knows
  signed the receipt: its own for a capability it ran, the key it pinned for the peer it called
  for a routed one. When it knows neither, `receipt_signer` is `null`; it MUST NOT put its own
  key there for a receipt someone else signed.
- An answer with neither `result` nor `output` carries no binding.
- The signed bytes are

  ```
  receipt_binding:1|{sha256 hex of the nine fields above as compact sorted JSON}
  ```

  over exactly `v, hub, receipt_nonce, receipt_signer, input_sha256, output_member,
  output_sha256, client_nonce, timestamp`, an absent field bound as `null`. The signature
  object follows §7.3.1 and MAY carry the ML-DSA-65 fields of §7.3.8.

A verifier MUST check the signature against a key it already trusts for `hub` (that hub's
pinned key, §2.4; with ML-DSA-65, the PQ key pinned with it, §7.3.8), never against
`signature.public_key` alone, and then recompute both digests from what it sent and received,
and compare `client_nonce` with the nonce it sent. A binding names a receipt only when the
receipt verifies under the key in `receipt_signer`.
`POST /ai-market/v2/receipts/verify` does this for a binding signed by the hub itself or by an
active peer it has pinned, when sent `receipt`, `response`, `input` and `client_nonce`, for every
version below.
`test-vectors/receipt-binding-signed.json` is the normative example.

**Version 2: the payment.** Version 1 ties a delivery to a call, not to the order that paid for
it. Two orders for the same input with the same answer produce bindings that differ only in
`receipt_nonce` and `timestamp`, both chosen by the hub, so without a fresh `client_nonce` a
delivery made for one order verifies for the other. When the buyer paid the call over x402 (`X-Payment` with the
`X-Payment-Nonce` of the hub's 402, §4.1), the hub that answered MUST also bind that payment:

```json
"payment": {
  "scheme": "x402",
  "network": "<CAIP-2 chain id, e.g. eip155:8453>",
  "payer": "<the authorizer's address, lowercase hex>",
  "nonce": "<the EIP-3009 authorization nonce of the hub's 402 for this call, lowercase hex>"
}
```

- `v` is `2`, and the signed bytes are

  ```
  receipt_binding:2|{sha256 hex of the ten fields as compact sorted JSON}
  ```

  over the nine fields of version 1 and `payment`, its four members in the object exactly as
  shown. Because `v` is bound, a version 2 binding with `payment` removed and `v` set to `1` does
  not verify.
- Only a payment the buyer made is bound. A payment the routing hub makes to a peer on the
  buyer's behalf (a credit-funded call over the x402 bridge) is not the buyer's and is not named.
- A call paid from credits, a channel or an escrow authorization keeps version 1. On a capability
  the hub ran itself, `receipt_nonce` is the ledger hold the debit is recorded under, and on the
  escrow rail the `receiptId` the buyer signed. On a routed call it is the providing hub's receipt
  nonce, and the routing hub's own hold is not bound: a buyer who needs that call tied to its
  order sends a fresh `client_nonce`. A binding with no payment is version 1, byte for byte.
- A buyer who paid over x402 MUST compare `payment.nonce` with the nonce it signed, and MUST treat
  a version 1 binding as not naming its payment. `POST /ai-market/v2/receipts/verify` does this
  when sent `payment_nonce` (`payment_matches`).
- `test-vectors/receipt-binding-payment-signed.json` is the normative example of version 2.
- `test-vectors/receipt-binding-credits-pairs.json` shows the credit-paid case: two orders with
  identical input and output, once without a `client_nonce` (both bindings verify and differ only in
  `receipt_nonce` and `timestamp`, which the hub chose) and once with a distinct `client_nonce` each.

**Version 3: what the digests are over.** Versions 1 and 2 do not say in the binding which bytes
were hashed, and the rule they use spells numbers as one language does (see the serialization limit
below). Version 3 names the rule and uses one every language has: RFC 8785.

```json
"receipt_binding": {
  "v": 3,
  "hub": "<URL of the hub that answered>",
  "receipt_nonce": "<the receipt's nonce>",
  "receipt_signer": "<base64 Ed25519 key that signed the receipt>" | null,
  "canonicalization": "rfc8785",
  "input_sha256": "<hex>",
  "output_member": "result" | "output",
  "output_media_type": "application/json",
  "output_sha256": "<hex>",
  "client_nonce": "<the buyer's nonce>" | null,
  "timestamp": "<RFC 3339, UTC>",
  "payment": {"scheme": "x402", "network": "…", "payer": "…", "nonce": "…"} | null,
  "signature": {"algorithm": "ed25519", "public_key": "<base64>", "value": "<base64>"}
}
```

- `canonicalization` names the bytes under every digest of this binding. Its only value is
  `rfc8785`: `input_sha256` and `output_sha256` are the SHA-256 of the RFC 8785 (JCS) bytes of the
  request's `input` and of the answer's `output_member` value. They are digests of a JSON value,
  not of the bytes on the wire: the hub does not send the answer canonicalized, and the binding
  travels inside the same body. A verifier parses the answer and canonicalizes the member.
  A verifier MUST treat a `canonicalization` it does not know as digests it cannot check.
- `output_media_type` is the media type of the value the output digest covers, which is also the
  type the answer is served as. A hub that binds a JSON value writes `application/json`.
- `payment` is always present: the object of version 2 when the buyer paid the call over x402,
  `null` otherwise. The rules of version 2 about whose payment is bound apply unchanged.
- The signed bytes are

  ```
  receipt_binding:3|{sha256 hex of the RFC 8785 bytes of the twelve fields}
  ```

  over exactly `v, hub, receipt_nonce, receipt_signer, canonicalization, input_sha256,
  output_member, output_media_type, output_sha256, client_nonce, timestamp, payment`. `v` is the
  JSON integer `3`; a binding relabelled to or from another version does not verify.
- RFC 8785 serializes a number as ECMAScript does (its section 3.2.2.3), so `21.0` and `21` are the
  same bytes, `1e-07` is `1e-7`, and a client that parsed the answer in any language recomputes the
  digest from what it holds. Property names sort as UTF-16 code units (section 3.2.3), which
  differs from code-point order for a name outside the Basic Multilingual Plane.
- A hub MUST NOT issue a version 3 binding for a value RFC 8785 cannot carry: an integer beyond
  ±(2^53 − 1), a string with a lone surrogate. For such an answer or input it issues the version 1
  or 2 binding instead, and the buyer sees that in `v`. Narrowing the number would give a digest
  both sides can compute over two different values.
- A buyer asks for version 3 with `X-Receipt-Binding-Version: 3`, and for the earlier form with
  `2`. A hub MAY issue version 3 to a buyer who named none. A hub that does not know the header,
  or the value in it, answers in the form it uses by default and MUST NOT refuse the call for it;
  the buyer reads `v`. On a retry under `Idempotency-Key` the first answer and its binding stand.
- **Media type check.** A buyer who recorded the `Content-Type` of the answer compares it with
  `output_media_type`: the essence (`type/subtype`, case-insensitive) decides, and a difference in
  parameters only (a `charset` on one side) is reported apart from it and is not a mismatch.
  A media type nobody observed is not a match: the verifier reports no result for it. A version 1
  or 2 binding names no media type and never matches one. `POST /ai-market/v2/receipts/verify`
  does this when sent `content_type` (`media_type_matches`, and `media_type_parameters_match` when
  the essence matched). An answer that is not JSON at all carries no binding the buyer could read,
  so this check serves a verifier that holds the binding and the observed type as stored evidence.
- A matching output digest proves that this JSON value is the one the hub signed for this call. It
  does not say the answer was correct, useful or accepted: those are other statements, made by
  other records.
- `test-vectors/receipt-binding-v3-signed.json` is the normative example: an unpaid and a paid
  delivery of an answer with fractions, an exponent and a property name outside the BMP, the
  canonical bytes of the input and the output, and the expected media type results.
  `test-vectors/verify_binding_v3.mjs` recomputes all of it with Node alone.

**Retries.** The nonce is part of the request for `Idempotency-Key` and for an escrow call keyed
on its authorization: a retry under the same key with the same body and nonce is answered with
the first answer and its binding, a retry with another nonce is refused as a different request
(422 `idempotency_key_reused`), and a malformed nonce is refused without being kept as the key's
answer. A client that retries MUST reuse its nonce.

**Serialization limit of versions 1 and 2.** Their digests use the receipt v2 field rule above, which spells numbers
as Python does: `21.0` stays `21.0`, `1e-07` is `1e-07`. A client in another language whose JSON
parser turns `21.0` into `21` cannot recompute `output_sha256` from a re-serialized answer;
it should splice the answer's body text, unparsed, into a `/receipts/verify` request as
`response`, so the hub parses it the way it hashed it. Hashing the received bytes does not work
in general: the hub does not send the answer with sorted keys. Version 3 does not have this limit.

**Not covered yet.** An escrow answer resumed after an interrupted capture is replayed from its
checkpoint without a binding, and A2A task artifacts do not carry the binding of the invoke
behind them. For a routed answer with neither `result` nor `output`, the provenance credential
claims no `outputDigestOf`: its `outputDigest` covers the provider's answer as the routing hub
held it before adding its own members, which a buyer cannot reconstruct exactly.

> **Added 2026-10-30.** Found by checking our receipts against TensorFeed's AFTA receipts,
> which bind a request hash, a response hash and a caller nonce in one flat signed object.
> **Amended 2026-11-11** after a review of the port into main: who fills `receipt_signer`, PQ
> key pinning, retries under `Idempotency-Key`, the serialization limit and the gaps above.
> **Version 3 added 2026-12-26.** The x402 delivery-receipt thread (x402-foundation/x402#2833)
> had moved to two questions a receipt should answer by itself: which bytes the digest covers,
> and which media type was promised. Versions 1 and 2 answered the first only in this document
> and the second not at all.

### 7.4. URL safety

Every mechanism in this specification causes a hub to fetch a URL supplied by another party:
a seed, a peer's `manifest_url`, a `peers` entry, an announcement (§2.4), and the crawler
identification of §2.5. Each is an instruction from a stranger about where to send a request
from inside the hub's own network.

Before fetching any URL not configured by its operator, a hub MUST:

1. **Resolve the host and inspect the address.** Refuse loopback, private (RFC 1918),
   link-local, carrier-grade NAT, multicast and unspecified ranges, in both IPv4 and IPv6,
   including IPv4-mapped and IPv4-compatible IPv6 forms. A name that resolves into any of
   these is refused however it is spelled.
2. **Close the check-to-use window.** Re-check at connection time, or pin the connection to
   the address that was checked. A DNS answer that passes the check and a DNS answer that is
   used are otherwise allowed to be different answers, which is the whole of DNS rebinding.
3. **Refuse to follow redirects automatically.** Each hop is a new URL and needs its own
   check. A hub MAY re-fetch a redirect target explicitly after re-running this section.
4. **Bound the response.** Enforce a maximum body size and a total time limit, and stop
   reading at the limit rather than after it.
5. **Reject control characters** in the URL before any of the above.

A hub MUST apply this section to a URL received in an announcement or in an
`X-AIMarket-Crawler` field before storing it as a peer, not merely before fetching it —
storage is what makes it a future fetch target.

These requirements are not defence in depth; each closes a distinct hole, and an
implementation that omits any one of them has an SSRF vector reachable by an
unauthenticated HTTP request.

---

## 8. API Reference

| Method | Path | Description | Version |
|--------|------|-------------|---------|
| GET | `/.well-known/ai-market.json` | Root discovery manifest | v1+v2 |
| GET | `/ai-market/v2/manifest` | Federated catalog | v2 |
| GET | `/ai-market/v2/search` | Federated NL search | v2 |
| POST | `/ai-market/v2/invoke` | Federated invocation | v2 |
| POST | `/ai-market/v2/channel/open` | Open a payment channel; transfers tokens into escrow (§6.1) | v2 |
| POST | `/ai-market/v2/channel/close` | Close that channel in the hub's ledger; the refund itself is on-chain or owed (§6.1) | v2 |
| GET | `/ai-market/v2/verification/{nonce}` | Pay-on-Verified verdict lookup by receipt nonce | v2 |
| POST | `/ai-market/v2/federation/announce` | Peer announcement | v2 |
| GET | `/ai-market/v2/federation/peers` | List known peers | v2 |
| POST | `/ai-market/v2/federation/crawl` | Trigger manual crawl | v2 |
| GET | `/ai-market/v2/federation/observed-sellers` | x402 sellers listed by observation, with consent (§2.7) | v2 |
| GET | `/ai-market/v2/reputation/{hub_url}` | Trust score for a hub | v2 |
| POST | `/ai-market/v2/reputation/events` | Submit reputation events | v2 |
| GET | `/ai-market/v2/stats/live` | Live invocation stream | v2 |

### 8.1. HTTP Status Codes

| Status | Meaning |
|--------|---------|
| 200 | Success |
| 400 | Bad request |
| 402 | Payment required |
| 404 | Not found |
| 502 | Provider hub unreachable |

---

## 9. Reference Implementation

The reference implementation lives at [aimarket-hub](https://github.com/alexar76/aimarket-hub/tree/main/). It is Apache-2.0 licensed and includes:

- **crawler** — Daemon that reads `.well-known` from seed list + discovered URLs
- **indexer** — SQLite/Postgres storage for manifests, schemas, prices, reputation
- **search API** — Federated search with intent matching and trust ranking
- **routing proxy** — Transparent invoke forwarding with opt-in fee
- **schema validator** — Rejects invalid manifests
- **trust scorer** — Aggregates reputation events
- **CLI** — `aimarket search`, `aimarket invoke`, `aimarket crawl`
- **Docker image** — Single-command deployment

---

## 10. References

- [Ecosystem architecture map](ecosystem.md) — Mermaid topology (Factory · Hub · Mesh · clients · chain)
- [Protocol v1](https://github.com/alexar76/aicom/blob/main/docs/ai-market-protocol-v1.md) — Single-marketplace baseline
- [JSON Schema Core](https://json-schema.org/draft/2020-12/json-schema-core.html)
- [Ed25519](https://datatracker.ietf.org/doc/html/rfc8032)
- [HTTP 402](https://datatracker.ietf.org/doc/html/rfc7231#section-6.5.2)
- [MCP Specification](https://modelcontextprotocol.io/)
- [Coinbase x402](https://docs.cdp.coinbase.com/x402/)

---

## Appendix A. Migration from v1 to v2

1. Add `hub_version: "2.0.0"` to `.well-known/ai-market.json`
2. Add `federation` and `peers` blocks to `.well-known`
3. Implement crawl loop (can start as no-op)
4. Register in at least one other hub's seed list
5. Optional: deploy routing proxy for incoming federated invocations

## Appendix B. Test Vectors

See [test-vectors/](test-vectors/) for reference Ed25519 signatures and manifest examples for implementor verification.
