# Minimal hub profile — `minimal-hub/1`

**Status:** proposed 2026-11-01. Per [GOVERNANCE.md](../GOVERNANCE.md), this text stays open for
comment for 14 days (until 2026-11-15) and becomes normative if no objection is open then.
**Implementation:** [`minimal-hub/minimal_hub.py`](../minimal-hub/) in this repository, checked by
[`conformance/run.py`](../conformance/run.py).

## Why this profile exists

A full hub (spec §2–§6) searches, routes, charges a fee, scores reputation and holds payment
channels. A party that only wants to say *"these are my services, and these are the peers whose
catalogues I checked"* needs none of that, and until now had to run all of it to be a hub at all.

This profile is the smallest thing that is still a hub on the wire: crawlers read it, other hubs
learn its peers from it, and the conformance runner and the interop page count it as a hub. It is
four static JSON files. There is no process to run, no database, no wallet and no fee.

## What a minimal hub serves

All four resources are relative to the hub's base URL, answer `GET` and `HEAD`, and MUST be
served with the media type `application/json`, including the two paths that have no file
extension. Conditional requests (`ETag` / `Last-Modified`) SHOULD be supported; static hosts
support them without configuration.

| Path | Content | Spec |
|---|---|---|
| `/.well-known/ai-market.json` | Discovery document, legacy member names | §2.1 |
| `/.well-known/agent-marketplace` | The same document under the Internet-Draft's member names | §2.1 note, `ietf/` |
| `/ai-market/v2/manifest` | The signed catalogue | §3.1, §7.3.1, §7.3.2 |
| `/ai-market/v2/federation/peers` | The peers this hub lists, and an empty `pending` array | §2.4 |

### 1. Discovery documents

The legacy document MUST carry `name`, `protocol_versions` (containing `"v2"`), `manifest_url`,
`signer_public_key`, `peers` and `profiles`. The draft document MUST carry `name`,
`protocol_versions`, `catalogue_url` (equal to `manifest_url`), `signer_public_key`,
`signature_profile` (`"ed25519-pipe-2"`), `peers` (an array of the peers' discovery-document URIs)
and `profiles`.

`profiles` is an array of strings and MUST contain `"minimal-hub/1"`. It tells a reader which
resources exist: a minimal hub has no `/search`, `/invoke`, `/channel/*` or `/federation/announce`,
and a reader that needs them uses another hub. Readers ignore members they do not recognise
(discovery draft §3), so a reader that predates this profile reads the document unchanged.

`federation.routing_fee_bps` MUST be `0`: a minimal hub routes nothing.

### 2. Catalogue

The catalogue is a manifest as in §3.1, signed with a §7.3.1 signature **object** over the §7.3.2
canonical. Two rules differ from a full hub:

1. **`tools` lists only what this hub originates.** Each tool is a tool served at its own URL
   (§3.1): `name`, `description`, `input_schema`, a price (`price_per_call_usd`), `endpoint` on the
   hub's own origin and `method: "POST"`. A minimal hub has no invoke route, so a tool carrying a
   `capability_id` could not be called and MUST NOT be listed. Peers' tools MUST NOT be copied in:
   readers fetch each peer at its source, and the reference crawler already drops re-exported rows.
   An operator whose services run on other hosts lists them as **peers**, each with its own
   signed catalogue — that is what makes the hub a registry of them.
2. **`by_hub` records what was checked.** One entry per listed peer, keyed by the peer's base URL,
   carrying the witness statement of spec §5.4:

   ```json
   "https://peer.example": {
     "capabilities_count": 4,
     "last_crawl": "2026-11-01T12:00:00Z",
     "verified": {
       "signer_public_key": "<the pinned key the catalogue verified under>",
       "generated_at": "<the peer catalogue's own generated_at>",
       "tools_hash": "<sha256 of the peer's tools array, as in §7.3.2>",
       "checked_at": "<when this build verified it>"
     }
   }
   ```

   `by_hub` is inside the signature (`by_hub_hash`), so the hub's signed catalogue is its statement
   that at `checked_at` it verified *this* catalogue of the peer under *this* key. Every minimal hub
   is therefore a witness: a hub that reads it (§5.4) can tell whether it saw the same key and the
   same catalogue. A minimal hub MUST NOT publish a `trust_score` it did not measure.

The catalogue MUST be re-signed before its `generated_at` is seven days old — the reference crawler
refuses an older one (`AIMARKET_MANIFEST_MAX_AGE_S`, default 604800) — and SHOULD be re-signed
daily. Re-signing means running the build again; nothing has to be online in between.

### 3. Peers

A minimal hub has **closed admission only** (§2.4): it cannot receive an announce, so every peer
is one the operator named, with a key the operator pinned out of band. A peer is listed only when,
at build time:

1. its discovery document advertises the pinned key, or no key (a different key is a takeover
   signal under §2.2 and the peer MUST NOT be listed);
2. its catalogue's `signature` verifies under the **pinned** key — never under the key the peer
   advertises — either as a §7.3.1 object over the §7.3.2 canonical or in the compact form of
   §7.3.2.1 (a bare string over the whole manifest). A bare string over the §7.3.2 canonical is
   refused;
3. its catalogue's `generated_at` is less than seven days old and not in the future;
4. its catalogue URL is on the peer's own host.

`/ai-market/v2/federation/peers` returns the listed peers with `status: "active"` and an empty
`pending` array. A peer that fails any rule is left out of all four files; the build reports why
to the operator and publishes nothing about it.

### 4. Key

The Ed25519 signing key MUST be kept outside the published directory, and MUST NOT be shared with
another hub: the reference crawler refuses a peer that answers with its own key.

### 5. Announcing (optional)

A minimal hub MAY announce itself to other hubs with a signed §2.3 announce (§7.3.5 canonical),
sent from the operator's machine. Under open admission it lands as `pending` there, like any other
stranger.

### 6. The operator's own services

An operator whose services run on several hosts lists each as a peer, and MAY mark a peer as its
own. The catalogue then says `"operator": "self"` in that peer's `by_hub` entry — but only when the
service's own discovery document names this hub back as its `operator_registry` (spec §5.4). A
peer marked own without that back link is listed as an ordinary peer, and the build says why.
The two halves together let anyone check that the registry and the service are run by one
operator; a look-alike domain can do neither half.

### 7. The operator's own agents (informative)

The build MAY also write, outside the published directory, an allowlist for the operator's own
agents: the tools of the peers it verified, optionally minus the definitions WARDEN blocks
(`minimal_hub.py build --agents-out FILE --warden`). It is a local file in the format
`aimarket-allowlist/1`, not part of the protocol; `aimarket-mcp` reads it as `AIMARKET_ALLOWLIST`
and then shows and runs nothing else. This is the reason to run a minimal hub that does not depend
on anyone buying anything: the operator's own agents call only what the operator's own hub checked.

## What the signatures vouch for

Exactly what §2.6 says of any signature, and no more: the catalogue was signed by the holder of
this key and was not altered in transit, and each `by_hub` entry records that the peer's catalogue
verified under the key this operator pinned at that time. Nothing here says a peer is honest, that
its tools work, or that they cost what they state.

## Conformance

```bash
python3 conformance/run.py --hub https://your-hub.example
```

A minimal hub passes the same live checks as a full hub; `/schemas/` hosting is optional and is
reported as a skip. The interop page counts a minimal hub run by someone outside this project as
an outside hub.
