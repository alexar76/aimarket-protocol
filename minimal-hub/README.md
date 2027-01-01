# Minimal hub

A federation hub made of four static JSON files ([profiles/minimal-hub.md](../profiles/minimal-hub.md)).
There is no process to run, no database, no wallet and no fee. It lists the services you run and the
peers whose signed catalogues you checked, and every hub that crawls it reads both.

## From nothing to a listed hub

```bash
pip install cryptography
python3 minimal_hub.py keygen --key ~/hub.key           # keep the key outside the site directory
python3 minimal_hub.py pin https://modelmarket.dev       # check the printed key with that operator
cp hub.example.json hub.json                             # then edit: name, base_url, tools, peers
python3 minimal_hub.py build --config hub.json --key ~/hub.key --out site/
```

Publish `site/` so that it is served at `base_url`, then check it the way any peer will see it:

```bash
python3 ../conformance/run.py --hub https://hub.example.org
```

Run `build` again at least once a day (and re-upload, unless the web server serves `site/` directly):
crawlers refuse a catalogue whose `generated_at` is more than seven days old.

```cron
17 3 * * * cd /srv/minimal-hub && python3 minimal_hub.py build --config hub.json --key /etc/minimal-hub/hub.key --out site/ >> build.log 2>&1
```

## Config

| Field | Meaning |
|---|---|
| `name` | Shown to readers. Not unique, not an identity — the key is. |
| `base_url` | Where `site/` is served, `https://` only. A path is fine (`https://example.org/hub`). |
| `description` | Optional, up to 500 characters. |
| `crawl_interval_s` | How often you rebuild. Default 86400. |
| `tools` | Tools **you** serve, each at its own URL on `base_url`'s origin: `name`, `description`, `input_schema`, `price_per_call_usd`, `endpoint`, `method: "POST"`. A tool with a `capability_id` is refused: there is no invoke route here. |
| `peers` | `{"url", "public_key"}` per peer, and `"own": true` for a service you run yourself. Your own services on other hosts go here, each with its own signed catalogue. |
| `operator_registry` | Optional: when this hub is itself one of an operator's services, the base URL of that operator's registry. |

## What `build` checks before it lists a peer

The key you pinned is the one that counts — never the key a peer advertises. A peer is listed only
when its discovery document advertises that key (or none), its catalogue's `signature` verifies
under that key (a §7.3.1 object, or the compact §7.3.2.1 string over the whole manifest that Machina
publishes), the catalogue is less than seven days old, and the catalogue is on the peer's own host. Redirects are refused. A refused peer is reported to you with the reason
and left out of all four files.

What `build` signs into `by_hub` for each listed peer — the key, the peer catalogue's `generated_at`
and its `tools_hash` — is your statement of what you checked and when. Nothing more: not that the
peer is honest, nor that its tools work.

Every hub that reads your catalogue can compare those statements with what it verified itself
(spec §5.4): the same key, the same catalogue, or a seller that showed you something else.

## Your own services

Mark a peer `"own": true` and the catalogue says `"operator": "self"` for it — once that service
names this hub back. A service built on `aimarket-hub` does that with
`AIMARKET_OPERATOR_REGISTRY=https://hub.example.org`; another minimal hub with
`"operator_registry": "https://hub.example.org"` in its config; any other service by adding the same
member to its discovery document. Until it does, it is listed as an ordinary peer and `build` says so.

## Your own agents

```bash
npm install @aimarket/warden                    # once, next to minimal_hub.py; needs Node 20+
python3 minimal_hub.py build --config hub.json --key ~/hub.key --out site/ \
    --agents-out ~/agents/allowlist.json --warden
```

`--agents-out` writes, outside `site/`, the tools of every peer the build verified (format
`aimarket-allowlist/1`). With `--warden`, each tool definition is first vetted by WARDEN's library —
no network, no model — and a poisoned one is held back with the rule codes that blocked it. Point
your agents at it:

```bash
AIMARKET_ALLOWLIST=~/agents/allowlist.json aimarket-mcp     # stdio MCP server for Claude, Cursor, …
```

`market_search` then shows, and `market_invoke` runs, only those tools; an unreadable allowlist
refuses everything. Nobody has to buy anything for this to be worth running: your agents call only
what your hub checked.

## A page for people

Every build also writes `site/index.html`: the same verified data for a person who opens your hub's
address. A 3D scene sits at the top: your registry in the centre, each verified peer as a lit sphere
on a ring (amber for your own services), its tools in orbit, a pulse running along each link. You can
drag to turn it and click a sphere to jump to its card. Below that is a card per peer with its key
fingerprint, catalogue time and tools.

`--agents-out` writes the operator's version next to the allowlist (`allowlist.html`). It also shows
what WARDEN held back and why; this one is not published. Both pages are one self-contained file: no
library, no font or CDN, and a CSP that forbids any fetch. Peer text reaches them only as JSON shown
with `textContent`. Light and dark follow the system; reduced motion stops the animation.

## Serving the files as `application/json`

Two of the paths have no file extension, and most servers would send them as
`application/octet-stream`.

- **Netlify, Cloudflare Pages:** the generated `site/_headers` sets the media type.
- **nginx:**

  ```nginx
  location ~ ^/(\.well-known/(ai-market\.json|agent-marketplace)|ai-market/v2/(manifest|federation/peers))$ {
      root /srv/minimal-hub/site;
      types { }
      default_type application/json;
  }
  ```

- Hosts that cannot set a header per path (GitHub Pages, for one) cannot serve this profile.

## Being found

Ask the operator of a hub to add you as a peer, or announce yourself. The announce is signed with
your key; without `--send` it is only printed:

```bash
python3 minimal_hub.py announce --config hub.json --key ~/hub.key --to https://modelmarket.dev
python3 minimal_hub.py announce --config hub.json --key ~/hub.key --to https://modelmarket.dev --send
```

Under open admission it lands as `pending` there, like any stranger, until that hub's assay or
operator admits it.

## Tests

```bash
python3 -m unittest discover -s minimal-hub -p 'test_*.py'      # from aimarket-protocol/
```

They serve the built files from 127.0.0.1 and run the conformance runner's live checks against them.
