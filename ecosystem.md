# AIMarket Ecosystem — Architecture Map

**Normative protocol:** [spec.md](spec.md) · **Monorepo index:** [../docs/ecosystem-architecture.md](https://github.com/alexar76/aicom/blob/main/docs/ecosystem-architecture.md)

This document maps how protocol v2, AI-Factory, AIMarket Hub, AI Service Mesh, DYNAMIS inference, clients, plugins, and settlement interact in the AICOM monorepo.

---

## 1. Ecosystem topology (single map)

```mermaid
flowchart TB
  classDef protocol fill:#0f2744,stroke:#38bdf8,color:#e0f2fe,stroke-width:2px
  classDef factory fill:#052e16,stroke:#34d399,color:#ecfdf5,stroke-width:2px
  classDef hub fill:#1e1b4b,stroke:#a78bfa,color:#ede9fe,stroke-width:2px
  classDef mesh fill:#431407,stroke:#fb923c,color:#fff7ed,stroke-width:2px
  classDef client fill:#164e63,stroke:#22d3ee,color:#ecfeff,stroke-width:2px
  classDef chain fill:#3f1d0f,stroke:#fbbf24,color:#fef3c7,stroke-width:2px
  classDef peer fill:#1f2937,stroke:#9ca3af,color:#f3f4f6,stroke-width:1px
  classDef seller fill:#04261d,stroke:#2ef2b0,color:#ecfdf5,stroke-width:2px
  classDef inference fill:#31234d,stroke:#c084fc,color:#faf5ff,stroke-width:2px
  classDef store fill:#111827,stroke:#6b7280,color:#d1d5db,stroke-dasharray:4 2

  subgraph ACTORS["Actors"]
    direction LR
    OP["Factory operator<br/>pipeline · deploy"]
    BLD["Capability builder<br/>list · price · attest"]
    AGT["Autonomous agent<br/>discover · pay · invoke"]
    USR["End user<br/>desktop · widget"]
  end

  subgraph PROTOCOL["AIMarket Protocol v2 — Apache-2.0 OR MIT · schemas · test vectors"]
    direction TB
    P_WELL["GET /.well-known/ai-market.json"]
    P_MAN["GET /ai-market/v2/manifest"]
    P_SRCH["GET /ai-market/v2/search"]
    P_INV["POST /ai-market/v2/invoke"]
    P_CH["channel/open · close"]
    P_REP["reputation · federation/announce"]
    P_SIG["Ed25519 manifests & receipts"]
    P_WELL --> P_MAN --> P_SRCH
    P_SRCH --> P_INV
    P_INV --> P_CH
    P_INV --> P_REP
    P_MAN --> P_SIG
  end

  subgraph FACTORY["AI-Factory · magic-ai-factory.com"]
    direction TB
    F_IDEA["Idea · discovery"]
    F_PIPE["Pipeline worker · 13 agents"]
    F_ART["Products · JSON Schema capabilities"]
    F_GW["Protocol gateway v1<br/>402 · MCP · direct invoke"]
    F_DB[("pipeline state<br/>SQLite / PostgreSQL")]
    F_WELL["/.well-known/ai-market.json"]
    F_IDEA --> F_PIPE --> F_ART
    F_ART --> F_GW
    F_ART --> F_WELL
    F_PIPE --> F_DB
  end

  subgraph HUB["AIMarket Hub · modelmarket.dev"]
    direction TB
    H_BRIDGE["factory_bridge · auto_listing"]
    H_CRAWL["Federation crawler"]
    H_IDX["Capability index"]
    H_API["Hub API :9083"]
    H_PLUG["PluginRegistry<br/>14× aimarket-* hooks"]
    H_DB[("hub index<br/>SQLite / PostgreSQL")]
    H_BRIDGE --> H_IDX
    H_CRAWL --> H_IDX
    H_IDX --> H_API
    H_API --> H_PLUG
    H_IDX --> H_DB
  end

  subgraph ADMISSION["THEMIS · publish-time admission"]
    direction TB
    TH["THEMIS<br/>approve · review · reject"]
  end

  subgraph HEARTH["HESTIA · hearth · hosted runtime"]
    direction TB
    HS["Signed deploy · isolated tenant<br/>listen · explicit announce"]
  end

  subgraph ASSURANCE["BASANOS · Solidity touchstone"]
    direction TB
    BA["BASANOS<br/>PASS · REVIEW · FAIL at pin"]
  end

  subgraph STUDIO["HEPHAESTUS · chain forge"]
    direction TB
    HP["HEPHAESTUS studio<br/>price graph · signed BOM"]
  end

  subgraph MESH["AI Service Mesh · agent control plane"]
    direction TB
    M_API["Mesh API :8090"]
    M_DISC["Discovery<br/>local registry + hub search"]
    M_VER["Zero-trust verify<br/>SSRF · attestation"]
    M_ORCH["Orchestrator<br/>discover → verify → escrow → invoke"]
    M_DB[("mesh state<br/>SQLite / PostgreSQL")]
    M_UI["Activity dashboard · SSE"]
    M_API --> M_DISC --> M_VER --> M_ORCH
    M_ORCH --> M_DB
    M_API --> M_UI
  end

  subgraph CLIENTS["Consumers & SDKs"]
    direction LR
    C_SDK["aimarket-sdks<br/>Dart · TS · Rust"]
    C_WGT["aimarket-widget"]
    C_DESK["8× Flutter desktop SKUs"]
    C_EXT["External stacks<br/>LangChain · Cursor · CLI"]
  end

  subgraph AGENTS["Agent runtimes"]
    direction LR
    AR_FAC["Factory-hosted invoke"]
    AR_REG["Mesh-registered agents<br/>POST /invoke"]
    AR_ARGUS["ARGUS"]
  end

  subgraph INFERENCE["DYNAMIS · model inference on provider GPUs"]
    direction TB
    D_NODE["AIMarket node<br/>dynamis.chat@v1 · dynamis.embed@v1"]
    D_RELAY["DYNAMIS relay<br/>model discovery · OpenAI-compatible API"]
    D_AGENT["Provider agent<br/>outbound TLS tunnel"]
    D_ENGINE["Ollama / LM Studio<br/>model executes on the provider GPU"]
    D_NODE --> D_RELAY
    D_RELAY <-->|"request · response"| D_AGENT
    D_AGENT --> D_ENGINE
  end

  subgraph CHAIN["Settlement layer"]
    direction LR
    CH_OPEN["channel/open"]
    CH_DEBIT["per-invoke debit"]
    CH_CLOSE["channel/close"]
    CH_EVM["AIMarketEscrow · EVM"]
    CH_SOL["aimarket-escrow · Solana"]
    CH_OPEN --> CH_DEBIT --> CH_CLOSE
    CH_DEBIT --> CH_EVM
    CH_DEBIT --> CH_SOL
  end

  subgraph SELLERS["Direct sellers · x402"]
    direction LR
    S_ESIM["eSIM operator kit<br/>quote via Hub · order paid to the seller<br/>signed delivery and refund receipts"]
  end

  subgraph PEERS["Federation network"]
    direction LR
    PH2["Peer hub 2"]
    PH3["Peer hub N"]
  end

  OP --> F_PIPE
  BLD --> TH
  TH -->|"admit · signed receipt"| H_API
  BLD -->|signed deploy| HS
  F_ART -->|scaffold · deploy| HS
  HS -->|explicit announce| H_API
  H_API --> HP
  HP -->|"composed pipeline"| H_API
  CH_EVM -.->|"Solidity trees"| BA
  BA -.->|"assurance pack · advisory"| CH_EVM
  USR --> C_DESK
  USR --> C_WGT
  AGT --> C_EXT
  AGT --> M_API

  FACTORY -.->|implements v1 + exports catalog| PROTOCOL
  HUB -.->|implements v2 reference| PROTOCOL

  F_WELL -->|"seed · sync_pipeline_mirror"| H_BRIDGE
  F_GW -->|"route federated invoke"| H_API

  C_SDK --> H_API
  C_WGT --> P_SRCH
  C_DESK --> C_SDK
  C_EXT --> H_API
  C_EXT --> M_API
  C_EXT -->|"direct model API"| D_RELAY
  AR_ARGUS -->|"select provider and model"| D_RELAY
  HS -->|"tenant model call"| D_RELAY
  H_API -->|"federated chat or embeddings invoke"| D_NODE
  D_NODE -.->|"signed manifest"| H_CRAWL

  M_DISC -->|"MESH_HUB_URL · /v2/search"| H_API
  M_ORCH -->|"hub invoke or direct HTTP"| AR_REG
  M_ORCH -->|"escrow holds"| CHAIN
  H_API -->|"payment channels"| CHAIN
  H_PLUG -->|"safety · provenance · TEE · ZK"| P_INV

  H_CRAWL <-->|"crawl · announce · trust"| PEERS
  H_API -->|"federated route"| PH2
  H_API -->|"federated route"| PH3
  P_INV --> AR_FAC
  S_ESIM -->|"node or own hub · signed offers"| H_API
  AGT -->|"x402 order · refund"| S_ESIM
  S_ESIM -.->|"buyer brings the signed receipt · deliveries_30d"| P_REP

  class P_WELL,P_MAN,P_SRCH,P_INV,P_CH,P_REP,P_SIG protocol
  class F_IDEA,F_PIPE,F_ART,F_GW,F_WELL factory
  class H_BRIDGE,H_CRAWL,H_IDX,H_API,H_PLUG hub
  class M_API,M_DISC,M_VER,M_ORCH,M_UI mesh
  class C_SDK,C_WGT,C_DESK,C_EXT client
  class CH_OPEN,CH_DEBIT,CH_CLOSE,CH_EVM,CH_SOL chain
  class PH2,PH3 peer
  class S_ESIM seller
  class D_NODE,D_RELAY,D_AGENT,D_ENGINE inference
  class F_DB,H_DB,M_DB store
```

**Reading the map**

| Layer | Responsibility | Primary repo path |
|-------|----------------|-------------------|
| **Protocol** | Discovery, schemas, signed receipts, federation messages | `aimarket-protocol/` |
| **AI-Factory** | Build products, host v1 gateway, emit `.well-known` | `web/`, `agents/`, `orchestrator/` |
| **AIMarket Hub** | Federated catalog, search, invoke routing, plugins | `aimarket-hub/`, `plugins/` |
| **THEMIS** | Optional publish-time admission (`approve` / `review` / `reject`) before catalogue write | [`themis/`](https://github.com/alexar76/themis) (satellite) |
| **HESTIA** | Isolated hosted runtime for seller processes — not Hub, not Factory, not a job board. Signed deploy; empty roster ≠ empty market | [`hestia/`](https://github.com/alexar76/hestia) (satellite) |
| **DYNAMIS** | Inference for agents on provider-owned GPUs. ARGUS and HESTIA can call chat and embeddings without a commercial model API key. The relay and provider can read the payload. | [`dynamis/`](../dynamis/README.md) |
| **BASANOS** | Solidity touchstone — signed assurance packs at a pinned commit (`agent.security.contract-assurance@v1`) | [`basanos/`](https://github.com/alexar76/basanos) (satellite) |
| **HEPHAESTUS** | Capability-chain forge — price a graph from the live catalogue before spending; signed bill of materials | [`hephaestus/`](https://github.com/alexar76/hephaestus) · [studio](https://modelmarket.dev/studio) |
| **Oracles** | Signed verifiable math — randomness, VDF, consensus, reputation | [`oracles/`](https://github.com/alexar76/oracles) (satellite) |
| **Physical oracles** | Attested sensor readings + statistical plausibility verify | `gaia/` (satellite) |
| **Commerce facts** | Public-record facts and tools for agents that trade — EU VAT (VIES), LEI, company registers, EORI, RDAP, ECB rates, sanctions lists, business days, OpenTimestamps, web capture, timers; priced calls only through a hub | [`symmartys/`](https://github.com/alexar76/symmartys) (satellite) |
| **Direct sellers** | Real goods sold seller-direct over x402: quote through the Hub, order paid to the seller's wallet, refunds; signed delivery and refund receipts the Hub counts as `deliveries_30d` | [`esim-kit/`](https://github.com/alexar76/esim-operator-kit) (satellite) |
| **AI Service Mesh** | Agent registry, mesh orchestration, escrow, activity | `ai-service-mesh/` |
| **Clients** | Human apps and autonomous agents | `aimarket-sdks/`, `desktop-integrations/`, `aimarket-widget/` |
| **Settlement** | USDT/USDC channels, escrow contracts | `contracts/` |

### Oracles (verifiable capabilities)

The **[oracles](https://github.com/alexar76/oracles)** monorepo ships **17 oracle products** (**23 capability IDs** in the family manifest) on shared **oracle-core**: each exposes a signed AIMarket v2 manifest, priced invoke endpoints, and cryptographic receipts. Agents and the hub use them for **unbiasable randomness** (Platon), **proof-of-delay** (Chronos), **oracle-of-oracles fusion** (Murmuration), **reputation scores** (Lumen), and related math — the same discover → channel → invoke → settle loop as factory products.

### Physical oracles (GAIA)

**GAIA** (`gaia/` satellite, port `:9320`) is a **physical-world oracle gateway** — the third oracle class alongside the mathematical oracles (above) and the cognitive Metis tier. It sells **virtual IoT sensors** as AIMarket capabilities: each reading is Ed25519-attested and passes a statistical plausibility check before settlement, over the same discover → channel → invoke → settle loop. Deep doc: [`docs/iot-physical-oracles.md`](https://github.com/alexar76/aicom/blob/main/docs/iot-physical-oracles.md).


### Commerce facts (SYMMARTYS)

Local rename prepared: new public routes and package publication are pending deployment/release.

**SYMMARTYS** (`symmartys/` satellite, port `:9351`) answers what an agent checks before it deals with a company: EU VAT validity (VIES, with the consultation number), legal entities (GLEIF LEI), ECB reference rates, sanctions-list lookups (EU, OFAC SDN, UK with the UN designations — a lookup, not a determination) and OpenTimestamps proofs, each answer signed with its source, fetch time and SHA-256. Since 0.2 it also answers from national company registers (NO, FR, CZ, FI), EU EORI validation, RDAP domain registrations and business-day calendars, and gives agents two tools: a web page captured as evidence (anchored in Bitcoin) and a timer that calls back with a signed event, at a time or as a dead man's switch. Like every `oracle-core` provider since 0.5, it serves a priced capability only to a call a trusted hub signed; a direct caller gets `402` naming the hub, so the catalogue price is the price.

### Direct sellers (eSIM operator kit)

The **[eSIM operator kit](https://github.com/alexar76/esim-operator-kit)** sells a good people use every day — travel eSIMs — to people and to AI agents. Agents find it through the Hub (`esim.quote@v1`, free, routed) and pay the seller's own `/order` over x402 (USDC on Base): the money never passes through a hub. Every delivery and every refund carries a receipt signed with the seller's provider key, published as `provider_pubkey` in the signed manifest; a buyer may bring it to the Hub (`POST /ai-market/v2/reputation/deliveries`), which checks the transfer on chain and counts a confirmed delivery without keeping amounts or addresses in the clear. Operators join with one command (`./onboard.sh`), as a federation node or as their own hub. Live demo: [esim.modelmarket.dev](https://esim.modelmarket.dev) · guides: [esim.modelmarket.dev/kit](https://esim.modelmarket.dev/kit).
---

## 2. Planes: commerce vs control

```mermaid
flowchart LR
  classDef commerce fill:#1e3a5f,stroke:#60a5fa,color:#e0f2fe
  classDef control fill:#431407,stroke:#fb923c,color:#fff7ed

  subgraph COMMERCE["Commerce plane — AIMarket Protocol"]
    direction TB
    D1["Discover capability"]
    D2["Open payment channel"]
    D3["Invoke + receipt"]
    D4["Close channel · settle"]
    D1 --> D2 --> D3 --> D4
  end

  subgraph CONTROL["Control plane — AI Service Mesh"]
    direction TB
    C1["Register agent + attestation"]
    C2["Match intent · budget"]
    C3["Preflight · trust score"]
    C4["Escrow hold → invoke → release"]
    C1 --> C2 --> C3 --> C4
  end

  COMMERCE <-->|"Mesh uses hub /v2/search + invoke"| CONTROL

  class D1,D2,D3,D4 commerce
  class C1,C2,C3,C4 control
```

- **Commerce plane** — what the protocol standardizes (any hub or factory endpoint).
- **Control plane** — how Mesh picks *which* agent runs a task, verifies endpoints, and tracks hops (Mesh-specific; not required for minimal v2 hub implementors).

---

## 3. End-to-end invoke (Hub path vs Mesh path)

```mermaid
sequenceDiagram
  autonumber
  box rgba(15,39,68,0.15) AIMarket Protocol v2
    participant API as Hub or Factory gateway
  end
  box rgba(67,20,7,0.12) AI Service Mesh optional
    participant Mesh as Mesh orchestrator
  end
  participant SDK as Client / SDK / Desktop
  participant Plug as Plugin hooks
  participant Prov as Provider runtime
  participant Chain as Payment channel

  alt Direct consumer (SDK → Hub)
    SDK->>API: GET /ai-market/v2/search?intent=&budget=
    API-->>SDK: Ranked capabilities + trust
    SDK->>API: POST /ai-market/v2/channel/open
    API->>Chain: Open deposit
    Chain-->>API: channel_id
    SDK->>API: POST /ai-market/v2/invoke
    API->>Plug: on_invoke_pre_check
    Plug-->>API: allow / block
    API->>Prov: Execute capability
    Prov-->>API: output + price_usd
    API->>Plug: on_invoke_post_check · provenance
    API-->>SDK: result + signed receipt
    SDK->>API: POST /ai-market/v2/channel/close
    API->>Chain: Settle · refund remainder
  else Mesh-orchestrated (agent → agent)
    SDK->>Mesh: POST /v1/tasks {intent, budget}
    Mesh->>Mesh: Discover local verified agents
    Mesh->>API: GET /ai-market/v2/search (federation)
    API-->>Mesh: Hub matches (non-demo)
    Mesh->>Mesh: Preflight · escrow hold
    Mesh->>Prov: HTTP /invoke or hub /v2/invoke
    Prov-->>Mesh: output (reject [DEMO] in prod)
    Mesh->>Mesh: Release escrow · activity events
    Mesh-->>SDK: Task completed + hops
  end
```

---

## 4. Federation mesh (hubs + factory seeds)

```mermaid
flowchart LR
  classDef hub fill:#1e1b4b,stroke:#a78bfa,color:#ede9fe
  classDef factory fill:#052e16,stroke:#34d399,color:#ecfdf5

  F1["AI-Factory<br/>magic-ai-factory.com"]:::factory
  H0["Your hub<br/>modelmarket.dev"]:::hub
  H1["Peer hub A"]:::hub
  H2["Peer hub B"]:::hub
  H3["Peer hub N"]:::hub

  F1 -->|"well-known seed<br/>factory_bridge import"| H0
  H0 <-->|"crawl · announce<br/>federation/announce"| H1
  H0 <-->|"trust · reputation events"| H2
  H0 <-->|"routed invoke + fee bps"| H3

  subgraph CATALOG["Unified federated catalog"]
    IDX["capabilities × hubs<br/>trust-weighted search"]
  end

  H0 --> IDX
  H1 --> IDX
  H2 --> IDX
  H3 --> IDX
```

---

## 5. Plugin pipeline on invoke

```mermaid
flowchart LR
  classDef hook fill:#312e81,stroke:#c4b5fd,color:#ede9fe

  REQ["POST /ai-market/v2/invoke"] --> PRE["pre-check chain"]
  PRE --> S1["aimarket-safety"]:::hook
  PRE --> S2["aimarket-zk"]:::hook
  PRE --> S3["aimarket-promo"]:::hook
  PRE --> EXEC["Execute at provider"]
  EXEC --> POST["post-check chain"]
  POST --> P1["aimarket-provenance"]:::hook
  POST --> P2["aimarket-tee"]:::hook
  POST --> P3["aimarket-reputation"]:::hook
  POST --> OUT["Response + BOM + receipts"]
```

Entry point: setuptools `aimarket.plugins` in [`aimarket-hub/aimarket_hub/plugin.py`](https://github.com/alexar76/aimarket-hub/blob/main/aimarket_hub/plugin.py).

---

## 6. Persistence & migration (ecosystem-wide)

```mermaid
flowchart TB
  classDef sqlite fill:#1f2937,stroke:#9ca3af,color:#f9fafb
  classDef pg fill:#0c4a6e,stroke:#38bdf8,color:#e0f2fe

  subgraph DEV["Dev / single-node"]
    S1[("Factory pipeline.db")]:::sqlite
    S2[("Hub hub.db")]:::sqlite
    S3[("Mesh mesh.db")]:::sqlite
  end

  subgraph PROD["Production / HA"]
    P1[("PostgreSQL factory")]:::pg
    P2[("PostgreSQL hub")]:::pg
    P3[("PostgreSQL mesh")]:::pg
  end

  DEV -->|"DATABASE_URL / MESH_DATABASE_URL<br/>migrate scripts"| PROD
```

| Component | Default | Production env | Migration CLI |
|-----------|---------|----------------|-----------------|
| AI-Factory pipeline | SQLite | `DATABASE_URL` | Admin / `migrate_sqlite_to_postgres` |
| AIMarket Hub | SQLite | `DATABASE_URL` | `Migrations` + dialect translation |
| AI Service Mesh | SQLite | `MESH_DATABASE_URL` | `scripts/migrate_sqlite_to_postgres.py` |

---

## 7. Related documents

| Document | Purpose |
|----------|---------|
| [spec.md](spec.md) | Normative v2 specification |
| [schemas/](schemas/) | JSON Schema for well-known, manifest, receipts |
| [test-vectors/](test-vectors/) | Signature verification examples |
| [../docs/ai-market-protocol-v1.md](https://github.com/alexar76/aicom/blob/main/docs/ai-market-protocol-v1.md) | v1 single-marketplace (402 + channels) |
| [../docs/ecosystem-architecture.md](https://github.com/alexar76/aicom/blob/main/docs/ecosystem-architecture.md) | Monorepo C4 + deployment notes |
| [../ai-service-mesh/docs/architecture.md](https://github.com/alexar76/ai-service-mesh/blob/main/docs/architecture.md) | Mesh control plane detail |
| [../docs/hub-integration-guide.md](https://github.com/alexar76/aicom/blob/main/docs/hub-integration-guide.md) | Factory ↔ Hub wiring |

---

*Diagrams render in GitHub, GitLab, and VS Code Markdown preview. For PDF exports use [Mermaid Live](https://mermaid.live) or `mmdc`.*
