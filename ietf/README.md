# IETF Internet-Drafts

The IETF Datatracker lists [discovery revision -03](https://datatracker.ietf.org/doc/draft-artamokhov-dawn-marketplace-discovery/03/)
and [federation revision -01](https://datatracker.ietf.org/doc/draft-artamokhov-dawn-index-federation/01/)
as active individual Internet-Drafts as of 2026-11-12. Neither has an RFC stream or working-group
adoption. The local files below are newer, unsubmitted revisions. Their requested categories are
the author's proposals.

| File | Subject | Requested category | Where it is aimed |
|---|---|---|---|
| `draft-artamokhov-dawn-marketplace-discovery-05.md` | the discovery document at a well-known URI, the signed catalogue, key pinning, catalogue freshness, the `ed25519-pipe-2` signature profile (= spec §2.1, §7.3.1–7.3.2, §7.3.7) | Standards Track | the discovery document: DAWN's minimum public discovery information for "a service such as a catalog"; the catalogue, its profile, key pinning and freshness: adjacent work, labelled so in §1.2 since -03 |
| `draft-artamokhov-dawn-index-federation-02.md` | crawl, reciprocal identification, announcement, admission (pending ≠ admitted), catalogue preview (= spec §2.2–2.6) | Experimental | input to DAWN's gap analysis — `draft-jimenez-dawn-discovery-landscape` §6.2 names "no interoperable federation between directories" |

The IETF formed the **DAWN working group** (Discovery of Agents With Names, charter-ietf-dawn-01)
on 2026-10-22: chairs Dapeng Liu and Frank Brockners, AD Éric Vyncke, list
`dawn@ietf.org`. Its phase-one charter covers initial discovery and integrity and excludes
catalogues, Internet-wide search, identity and trust — which is why the material is split as
above rather than submitted as one document.

On 2026-11-02 the AD restated the charter on the list ("[Dawn] About the DAWN charter"): in DAWN,
discovery only means learning how to connect to an agent, i.e. the properties needed to select a
protocol (like `alpn` in an SVCB record); "select" does not mean search, and open-ended search,
semantic matchmaking, ranking and selection by capability or intent are out. Adjacent work is welcome
on the list if it is labelled as such. The same day draft-farrel-dawn-terminology-07 put this into its
definition of Discovery, and DNS-AID became draft-mozleywilliams-dawn-dnsaid-00, whose
`_index._agents.<domain>` record points to a catalog and leaves its content out of scope. Discovery
-03 follows from these three messages.

## Status

Author fields filled on 2026-10-30 (A. Artamokhov, alexar76@rambler.ru — the repository's git identity). Submission
state is recorded below this line as it happens.

- **2026-10-30 (datatracker shows 2026-10-29 UTC):** both drafts uploaded through the datatracker web form,
  passed the submission checks (idnits: 1 warning each, nothing blocking), submitter set to the author.
  Status **Awaiting Submitter Authentication**: a confirmation email went to alexar76@rambler.ru for each;
  the drafts are posted when those links are followed. Status pages:
  `https://datatracker.ietf.org/submit/status/171295/` (discovery), `https://datatracker.ietf.org/submit/status/171296/`
  (federation). Trap: the post form's `replaces` field must be omitted, not sent empty.
- **2026-10-30 06:51 UTC — POSTED.** The author confirmed both emails; the datatracker lists
  https://datatracker.ietf.org/doc/draft-artamokhov-dawn-marketplace-discovery/ and
  https://datatracker.ietf.org/doc/draft-artamokhov-dawn-index-federation/ at revision 00. They expire
  on 2027-05-03 unless a -01 is posted; the next step is the note to dawn@ietf.org.
- **2026-10-30 ~07:10 UTC — announced on the list.** The author's note to dawn@ietf.org is archived at
  https://mailarchive.ietf.org/arch/msg/dawn/4NQ7qA-xngkbi3pHhSXu5aomu_Q/ (a first attempt through
  Outlook over rambler's SMTP bounced with `554 5.7.1 Spam message rejected`; the web mail client
  delivered). Replies go to the list; they feed -01.
- **-01 POSTED 2026-10-30 10:49 UTC** (author approved; both expire 2027-05-03). Submitted (status pages 171324 discovery, 171325 federation; idnits3 reports only SUBMISSION_TYPE_UNEXPECTED, harmless for individual drafts; awaiting the author's approval by email): editorial revision of both drafts after the DAWN list
  showed low tolerance for prose that reads as generated (Stephen Farrell, 2026-10-30). Same requirements,
  about 30% shorter, explanations moved to an "Implementation experience" appendix that cites only
  incidents found in the repository history; Implementation Status updated (two unrelated parties'
  catalogues verify under the profile). One wording fix in discovery: "a reader", not "an index", ignores
  unknown members.
- **Discovery -02 SUBMITTED 2026-11-02 ~13:10 UTC** (owner: «сам перепроверь и отправь»; status page
  171879, Awaiting Approval from Previous Version Authors: the approval email went to alexar76@rambler.ru and
  the revision is posted once the author follows its link). The federation draft stays at -01. One addition:
  an appendix mapping the discovery document onto the MDI information model of draft-cui-dawn-mdi-model-02,
  posted the same day, whose acknowledgements name the author; a pointer in the Introduction; MDI as an
  informative reference; Chenguang Du and Siyu Deng in the acknowledgements. No requirement changed. Every
  claim in the appendix was checked on the live indexes that day: five of the six documents carry
  `mcp_endpoint`, both documents answer without authentication, and two catalogues fetched 72 s apart had
  different `generated_at`, the same capabilities digest, and verified under the pinned key, while the same
  catalogue with an older `generated_at` did not. idnits (author-tools): the same two RFC 6234/8032 downrefs
  and the non-ASCII author name in a fetched reference as -01, nothing new. Cut-off before IETF 127:
  2 November 23:59 UTC. Posted at 13:13:29 UTC (author approved).
- **Discovery -03 PREPARED 2026-11-02 ~19:00 UTC, not submitted** (owner: «Да, готовь -03»). Two
  additions, no requirement changed: §1.2 "Relation to the DAWN charter" (the discovery document is
  discovery information for a catalog-type service; the catalogue, its signature profile and key
  pinning are labelled adjacent work; search and selection are not specified) and §2.3 "Locating the
  document through DNS" (a DNS-AID `_index._agents` SVCB example with `well-known=agent-marketplace`,
  not deployed on our domains). Informative references added: the charter, terminology -07, DNS-AID -00.
  Abstract and Scope also exclude search now. idnits (author-tools): the same two downrefs and non-ASCII
  name as -02, plus a comment that its cache knows terminology only up to -06 (-07 was posted the same
  day). If submitted after the cut-off window (from 21 November), set `date:` to the submission day.
- **Discovery -03 SUBMITTED 2026-11-02 ~19:10 UTC** (owner: «Да, отправляй»; status page 172079, Awaiting
  Approval from Previous Version Authors: the approval email went to alexar76@rambler.ru, and the revision is
  posted once the author follows its link, before the 23:59 UTC cut-off). Submission checks passed; idnits
  1 warning; idnits3 1 error (SUBMISSION_TYPE_UNEXPECTED) and 83 DEPRECATED_ELEMENT warnings, the same
  kinds as -02 (80), non-blocking. **Posted 2026-11-02 19:29:26 UTC** (author approved); expires
  2027-05-06. Checked the next morning against the list: Adrian Farrel (22:32 UTC) keeps "Selection" as
  the choice among search results, out of scope, and reads the AD's "select" as "determine"; -03 uses
  "selected" only in that out-of-scope sense, so no wording change is needed.
- **Discovery -04 and federation -02 PREPARED 2026-11-04, not submitted** (owner: «Да, внеси»). After
  reading draft-raskar-agentic-web-federated-resolution-02 (registry-assisted resolution of known
  subjects; it leaves registry discovery and communication between registries out of scope, which is
  what the federation draft covers). Discovery: new §5 Catalogue freshness (a reader SHOULD reject a
  catalogue whose signed `generated_at` is earlier than the last one it verified under the same key, MAY
  apply a maximum age, SHOULD reject one dated ahead of its clock; Implementation Status says the hub
  applies all three, the first added 2026-11-04 in `crawler.py` `_catalogue_rolled_back` with migration
  066, live on the six hubs since 2026-11-04 ~20:47Z, artifacts/catalogue-floor-rollout-2026-11-04), §7.3 Privacy (a catalogue can be listed
  in full, so no entries identifying a person without their request), the scope of a signature stated as
  provenance, not authority evidence. Federation: Privacy asks an index to replace a peer's stored entries
  at each successful retrieval and keep them when a retrieval fails (as `crawler.py` `_prune_unlisted`
  does), the 96-stale-entries incident in Implementation experience, Raskar in Relationship to other work,
  DISCOVERY now -04. Both built with `./build.sh`; idnits (author-tools): discovery the same two RFC
  6234/8032 downrefs and one non-ASCII line as -03, federation 0 errors and the same non-ASCII warning.
  Submission is closed until the window reopens (see Timing); set `date:` to the submission day.
- **2026-11-05, same unsubmitted -04/-02, aligned with the AD's charter reading** (owner: «все поправляй»).
  Éric Vyncke, "About the DAWN charter", dawn@ietf.org 2026-11-02
  (https://mailarchive.ietf.org/arch/msg/dawn/EFmwgnuukscABvacJiulowm2uss/, reference `DAWN-SCOPE`):
  discovery in DAWN = learning how to connect; the properties are those that select a protocol (like SVCB
  `alpn`), not search or selection by capability. Discovery §1.2 now puts only `catalogue_url`,
  `protocol_versions` and the DNS record within the charter and marks the other members as adjacent work;
  the Abstract says so. New §7.1 Integrity of discovery information (HTTPS for the document, DNSSEC for the
  SVCB record, otherwise use only a host in the queried domain), normative RFC 9364. Federation: Abstract and
  Introduction call it adjacent work, add "indexing across the wider Internet" to the excluded list, and
  point to the gap in the jimenez landscape draft instead of a "gap analysis", which the charter does not
  list. idnits unchanged (discovery 2 downrefs + 1 non-ASCII, federation 0 errors + 1 non-ASCII).
- **2026-11-26, same unsubmitted federation -02: a bound on entries kept after a failed retrieval.** Roberto
  Pioli on dawn@ietf.org (thread on draft-king-dawn-requirements-02) proposed REQ-PROP-6 (information copied
  from another source not returned as valid past its validity) and cited our 96-entries case, noting that a
  failed read kept a peer's entries with no limit. Privacy now keeps them for a bounded period only, past which
  an index MUST NOT return them and SHOULD delete them, and asks an index to say when it last verified the
  catalogue an entry came from; Implementation experience adds the hub's 48-hour bound
  (`AIMARKET_FEDERATED_MAX_UNVERIFIED_S`, `database.py` `_SERVABLE`, `crawler.py` expiry at the end of a crawl).
  Built with `./build.sh` (only the expected date warning).
- **2026-12-14, same unsubmitted discovery -04, for the DAWN interims** (owner: «давай сделаем»: submit -04, then a
  note to the list before the interims). The chairs announced virtual interims on 26 January 2027 ("What DAWN
  information should go into DNS?") and 17 February 2027 ("How should DAWN information be represented in DNS?", which
  RR types and whether and how to use /.well-known/), 15:00-17:00 UTC, and asked at IETF 127 for contributions that
  answer those questions rather than present drafts (minutes-127-dawn-01; EKR there: .well-known would be simpler).
  §2.3 now says the DNS record is optional: the well-known path is fixed, a reader that knows the domain needs no
  lookup beyond those of any HTTPS request, and the record adds information only when the document is on another host.
  Implementation Status: none of the six indexes publishes `_index._agents` (NXDOMAIN via 1.1.1.1 on 2026-12-14).
  `date:` 2026-12-14 (set it to the submission day), RFC 9460 informative. Built with `./build.sh`; idnits
  (author-tools): the same two RFC 6234/8032 downrefs and one non-ASCII line as before. Not yet submitted: the
  owner confirms the submission email. Draft list note:
  `../../../PromoMaterials/outreach/dawn-interim-dns-data-2026-12-14.md` (unsent; about 19 January 2027).
- **Discovery -04 SUBMITTED 2026-12-14 ~19:12 UTC** (owner: «Сначала покажи текст», then «да отправь»; status page
  https://datatracker.ietf.org/submit/status/174270/ , Awaiting Approval from Previous Version Authors: the approval
  email went to alexar76@rambler.ru, and the revision is posted once the author follows its link). Submission checks
  passed: idnits 1 warning; idnits3 94 warnings and 3 comments, none blocking. Submitter set to the author, replaces
  (none). The federation draft stays at -01 (-02 still unsubmitted).
  **Posted 2026-12-14 20:03:14 UTC** (author approved; datatracker rev 04, expires 2027-06-17;
  https://www.ietf.org/archive/id/draft-artamokhov-dawn-marketplace-discovery-04.txt answers 200).
- **Discovery -05, local only, NOT submitted (2026-12-30).** The file was renamed from -04, which stays the posted
  revision. One change, in the appendix "Relation to the MDI model": it now follows draft-cui-dawn-mdi-model-04
  (20 December). MDI is expanded as Minimum Discoverable Information (-04 used the words of that draft's title); the
  table has the eight elements of -04 (Trust Reference is gone, so the key and the signature profile are Extensions;
  `generated_at` is no longer mapped to Freshness, which is a validity period); "entity" became "resource". No
  requirement changed. Builds clean. Before submitting: on 30 December Adrian Farrel asked the list whether to rename
  MDI, MVD and Discovery Information (proposed: Discovery Input Information, Core Discovery Information, Discovery
  Output Information); if the names change, change them here once. Aim: one submission before the interim of
  26 January 2027.
- The datatracker API (`/api/submission`) needs a datatracker account on the author's email; without one it
  answers `No such user`. The web form needs no account.

## Build

`./build.sh` renders every `draft-*.md` here to XML, text and HTML in `ietf/build/`
(git-ignored). It uses `kramdown-rfc` from the Homebrew Ruby (`/opt/homebrew/opt/ruby`,
Ruby ≥ 3.2 — the system Ruby 2.6 cannot run it) and installs `xml2rfc` into
`ietf/.venv-xml2rfc` on first run. Both drafts built on 2026-10-30 with no errors and one cosmetic
width warning on the example document.

Without the toolchain, https://author-tools.ietf.org/ accepts the `.md` directly, returns XML,
text and HTML, and runs `idnits`. Either way the XML is what goes to
https://datatracker.ietf.org/submit/.

`ipr: trust200902` in the front matter generates the "Status of This Memo" and Copyright
Notice. **Do not hand-write that boilerplate** — a draft missing or mangling it is rejected
outright.

## Timing

IETF 127 is 14–20 November 2026 (San Francisco). The Internet-Draft cut-off is the Monday two
weeks before the meeting — **2 November 2026, 23:59 UTC** — check "Important dates" on the
datatracker meeting page. Between the cut-off and the end of the meeting no drafts are
accepted; from 21 November submissions reopen. Missing the cut-off costs three weeks, nothing
more.

After submission: ten lines to `dawn@ietf.org` (subscribe at
https://mailman3.ietf.org/mailman3/lists/dawn.ietf.org/) naming both drafts and the live
instance. No presentation slot is needed; the archive of the list and the datatracker entry
are the durable record. `draft-kay-dawn-use-cases-01` §8 carries "TBD" slots for use-case
classes; "cooperating capability indexes exchanging catalogues" is the one these drafts fill.

## What to expect

- **No working group adoption is required** to submit. Anyone may submit
  `draft-<surname>-<subject>-00`. Only names beginning `draft-ietf-<wg>-` need chair approval.
- **Drafts expire after 185 days.** Expiry is normal and not a rejection; repost a `-01`.
- Submitting is not publishing. It makes the text citable, dated and public, which is the
  point at this stage.
- **The space is crowded.** Roughly a dozen individual drafts sit adjacent to agent discovery
  (AIDIP, ADP, DNS-AID, AID, ARDP, AGNTCY ADS, …). Each draft's §1.1 says plainly what it does
  *not* specify; do not trim it.
- **Implementation Status.** Discovery records three further implementations written by the
  same author from the text and vectors, without the reference source. Two unrelated operators
  publish catalogues that passed the verifier, with the software they used still unknown. Both
  drafts record that no implementation written by another party from the draft is known.

## Relationship to the rest of this repository

Both drafts are rewritten from `../spec.md` to IETF conventions and stripped of everything
specific to one implementation. Where the two disagree, `spec.md` is what the reference
implementation follows; the drafts are what is being proposed for wider review. They are kept
deliberately separate so that a change to the protocol does not silently become a change to a
submitted document.

Intentional differences:

- Well-known suffix `agent-marketplace`, not `ai-market.json`; header field
  `Agent-Marketplace-Crawler`, not `X-AIMarket-Crawler` (RFC 6648). The reference hub serves,
  sends and accepts both spellings since 2026-10-30 (`aimarket_hub/discovery_names.py`,
  hub docs `discovery-names.md`); `conformance/run.py --hub` checks the draft path and skips,
  not fails, on a hub that serves only the legacy one.
- Member names `catalogue_url` / `capabilities` in place of `manifest_url` / `tools`; the
  canonical string keeps the pair name `tools_hash`, so signatures are byte-identical under
  both. The discovery draft's appendix carries the mapping table.
- The discovery draft names the deployed canonicalisation `ed25519-pipe-2` and says in §5.3
  that moving to RFC 8785 would be a new profile name, decided by a working group.
- The federation draft's announcement message uses `index_url` / `discovery_url`; the canonical
  string keeps `hub_url` / `well_known_url` as pair names for the same reason.
