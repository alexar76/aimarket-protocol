#!/usr/bin/env python3
"""Minimal hub: a federation hub made of four static JSON files (profiles/minimal-hub.md).

    python3 minimal_hub.py keygen --key hub.key
    python3 minimal_hub.py pin https://peer.example
    python3 minimal_hub.py build --config hub.json --key hub.key --out site/
    python3 minimal_hub.py announce --config hub.json --key hub.key --to https://modelmarket.dev

`build` reads every peer the operator listed, verifies its signed catalogue under the key the
operator pinned, and writes the two discovery documents, the signed catalogue and the peers list
into --out. Upload that directory to any static host that serves it as application/json (the
generated _headers file does that on Netlify and Cloudflare Pages; README.md has nginx and Caddy).
Run `build` again at least daily: crawlers refuse a catalogue older than seven days.

`pin` prints the key a peer advertises, for the operator to check out of band before pasting it
into the config. `announce` prints a signed §2.3 announce; it sends it only with --send.

`build --agents-out FILE [--warden]` also writes, for the operator's own agents and never into
--out, the tools of the verified peers — with --warden, minus the definitions WARDEN blocks.
A peer marked `"own": true` is published as the operator's own service only when its discovery
document names this hub back as its `operator_registry`.

Python 3.9+ and `cryptography`. The private key stays in --key; nothing here prints it.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
PROFILE = "minimal-hub/1"
VERSION = "0.1.0"
SIGNATURE_PROFILE = "ed25519-pipe-2"
MAX_CATALOGUE_AGE_S = 7 * 24 * 3600      # the reference crawler's AIMARKET_MANIFEST_MAX_AGE_S
MAX_FUTURE_SKEW_S = 600
MAX_DOCUMENT_BYTES = 4 * 1024 * 1024

# Where each file lives under --out, i.e. under the hub's base URL.
LEGACY_DISCOVERY = ".well-known/ai-market.json"
DRAFT_DISCOVERY = ".well-known/agent-marketplace"
CATALOGUE = "ai-market/v2/manifest"
PEERS = "ai-market/v2/federation/peers"
PAGE = "index.html"        # the same data for a person; not a protocol resource


def _load_runner():
    """The conformance runner owns the canonicals; signing here must match it byte for byte."""
    spec = importlib.util.spec_from_file_location(
        "aimarket_conformance_run", HERE.parent / "conformance" / "run.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


run = _load_runner()


# ── keys ────────────────────────────────────────────────────────────

def _key_bytes(value: str) -> bytes:
    """A base64 key in either alphabet, padded or not — the same key however it was spelled."""
    text = str(value or "").strip()
    text += "=" * (-len(text) % 4)
    return base64.b64decode(text.replace("-", "+").replace("_", "/"))


def same_key(a: str, b: str) -> bool:
    try:
        return _key_bytes(a) == _key_bytes(b) and len(_key_bytes(a)) == 32
    except Exception:
        return False


def keygen(path: pathlib.Path) -> str:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization

    key = Ed25519PrivateKey.generate()
    seed = key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                             serialization.NoEncryption())
    # O_EXCL: a second keygen must never replace the key peers have already pinned.
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(base64.b64encode(seed).decode() + "\n")
    return public_key_b64(key)


def load_key(path: pathlib.Path):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    seed = base64.b64decode(path.read_text().strip())
    if len(seed) != 32:
        raise ValueError(f"{path}: expected a base64 32-byte Ed25519 seed")
    return Ed25519PrivateKey.from_private_bytes(seed)


def public_key_b64(key) -> str:
    from cryptography.hazmat.primitives import serialization

    return base64.b64encode(key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()


def sign(key, canonical: str) -> dict:
    return {"algorithm": "ed25519", "public_key": public_key_b64(key),
            "value": base64.b64encode(key.sign(canonical.encode("utf-8"))).decode()}


# ── fetching ────────────────────────────────────────────────────────

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    # A peer the operator named must answer at the URL it gave. Following a redirect would let it
    # point this machine at any other address, the operator's own network included.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, f"redirect to {newurl} refused", headers, fp)


_opener = urllib.request.build_opener(_NoRedirect)


def _check_url(url: str, allow_http_localhost: bool) -> None:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme == "https" and parts.hostname:
        return
    if allow_http_localhost and parts.scheme == "http" and parts.hostname in ("127.0.0.1", "localhost"):
        return
    raise ValueError(f"not an https URL: {url}")


def fetch_json(url: str, *, crawler: str = "", allow_http_localhost: bool = False,
               timeout: float = 20.0):
    _check_url(url, allow_http_localhost)
    headers = {"Accept": "application/json", "User-Agent": f"AIMarketMinimalHub/{VERSION}"}
    if crawler:
        # §2.5: a crawler names the hub it acts for, under both spellings.
        headers["X-AIMarket-Crawler"] = crawler
        headers["Agent-Marketplace-Crawler"] = crawler
    req = urllib.request.Request(url, headers=headers)
    with _opener.open(req, timeout=timeout) as resp:
        body = resp.read(MAX_DOCUMENT_BYTES + 1)
    if len(body) > MAX_DOCUMENT_BYTES:
        raise ValueError(f"{url}: larger than {MAX_DOCUMENT_BYTES} bytes")
    return json.loads(body.decode("utf-8"))


# ── peers ───────────────────────────────────────────────────────────

def _utc(text: str) -> dt.datetime:
    parsed = dt.datetime.fromisoformat(str(text).strip().replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt.timezone.utc)


def _stamp(moment: dt.datetime) -> str:
    return moment.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _base(url: str) -> str:
    text = str(url or "").strip().rstrip("/")
    return text.rsplit("/.well-known/", 1)[0] if "/.well-known/" in text else text


def _originates(tool: dict, peer_base: str) -> bool:
    origin = str(tool.get("source_hub") or "").strip().rstrip("/").lower()
    return origin in ("", "local", peer_base.lower())


def discover(peer_url: str, *, crawler: str = "", allow_http_localhost: bool = False) -> tuple[str, dict]:
    """The peer's discovery document, legacy path first (the wire contract), then the draft's."""
    base = _base(peer_url)
    errors = []
    for path in ("/" + LEGACY_DISCOVERY, "/" + DRAFT_DISCOVERY):
        try:
            doc = fetch_json(base + path, crawler=crawler, allow_http_localhost=allow_http_localhost)
        except Exception as exc:
            errors.append(f"{path}: {exc}"[:160])
            continue
        if isinstance(doc, dict):
            return base + path, doc
        errors.append(f"{path}: not a JSON object")
    raise ValueError("; ".join(errors))


def verify_peer(peer: dict, *, now: dt.datetime, crawler: str = "",
                allow_http_localhost: bool = False) -> dict:
    """Check one operator-named peer against profiles/minimal-hub.md §3. Never raises."""
    base = _base(peer.get("url", ""))
    row = {"url": base, "ok": False, "reason": ""}
    pinned = str(peer.get("public_key") or "").strip()
    if not base:
        row["reason"] = "peer has no url"
        return row
    if not pinned:
        row["reason"] = "no pinned public_key in the config (run `pin` and check it out of band)"
        return row
    try:
        pinned = base64.b64encode(_key_bytes(pinned)).decode()   # one spelling for the verifier
    except Exception:
        row["reason"] = "pinned public_key is not base64"
        return row
    if len(_key_bytes(pinned)) != 32:
        row["reason"] = "pinned public_key is not a 32-byte Ed25519 key"
        return row
    try:
        discovery_url, wk = discover(base, crawler=crawler, allow_http_localhost=allow_http_localhost)
    except Exception as exc:
        row["reason"] = f"discovery document unreadable: {exc}"[:240]
        return row

    advertised = str(wk.get("signer_public_key") or "").strip()
    if advertised and not same_key(advertised, pinned):
        row["reason"] = f"advertises key {advertised[:16]}…, not the pinned one (§2.2 takeover signal)"
        return row

    murl = str(wk.get("manifest_url") or wk.get("catalogue_url") or "").strip()
    if not murl:
        row["reason"] = "discovery document names no catalogue"
        return row
    if urllib.parse.urlsplit(murl).hostname != urllib.parse.urlsplit(base).hostname:
        row["reason"] = f"catalogue is on another host: {murl}"[:240]
        return row
    try:
        manifest = fetch_json(murl, crawler=crawler, allow_http_localhost=allow_http_localhost)
    except Exception as exc:
        row["reason"] = f"catalogue unreadable: {exc}"[:240]
        return row
    if not isinstance(manifest, dict) or not isinstance(manifest.get("tools"), list):
        row["reason"] = "catalogue is not a manifest with a tools array"
        return row

    verify = run._verifier()
    sig = manifest.get("signature")
    if isinstance(sig, str) and sig.strip():
        # §7.3.2.1, the compact form: a bare base64 string over the WHOLE manifest without its
        # `signature`, under the pinned key. Machina (mach402.dev) signs this way; the reference hub
        # accepts it since 3.22.8, and this builder refused it at every build until 1 January 2027
        # ("signature is a string, not an object"). A bare string over the five-field §7.3.2
        # canonical stays refused: it does not verify over the whole document. The spec's
        # post-quantum exception does not arise here, since a minimal hub pins Ed25519 keys only.
        if not verify(pinned, run.compact_manifest_canonical(manifest), sig.strip()):
            row["reason"] = ("compact catalogue signature does not verify over the whole manifest "
                             "under the pinned key (§7.3.2.1)")
            return row
        row["signature_form"] = "compact"
    else:
        shape = run.signature_shape_problem(sig)
        if shape:
            row["reason"] = shape
            return row
        if not verify(pinned, run.manifest_canonical(manifest), sig["value"]):
            row["reason"] = "catalogue signature does not verify under the pinned key (§7.3.2)"
            return row

    try:
        age = (now - _utc(manifest.get("generated_at", ""))).total_seconds()
    except Exception:
        row["reason"] = f"catalogue generated_at is not a timestamp: {manifest.get('generated_at')!r}"[:240]
        return row
    if age > MAX_CATALOGUE_AGE_S:
        row["reason"] = f"catalogue is {int(age // 86400)} days old (limit 7)"
        return row
    if age < -MAX_FUTURE_SKEW_S:
        row["reason"] = "catalogue generated_at is in the future"
        return row

    own_tools = [t for t in manifest["tools"] if isinstance(t, dict) and _originates(t, base)]
    row.update({
        "ok": True,
        "name": str(peer.get("name") or wk.get("name") or base)[:120],
        "discovery_url": discovery_url,
        "public_key": pinned,
        "capabilities_count": len(own_tools),
        "catalogue_generated_at": str(manifest.get("generated_at")),
        "tools_hash": run.digest(manifest["tools"]),
        "tools": own_tools,       # for the agents' allowlist only; never published
    })
    if peer.get("own"):
        # profiles/minimal-hub.md §6: "ours" is said only when the service says it back.
        back = _base(str(wk.get("operator_registry") or "")).lower()
        if back and back == _base(crawler).lower():
            row["operator"] = "self"
        else:
            row["own_unconfirmed"] = (
                f"listed as an ordinary peer: its discovery document names "
                f"{'no operator_registry' if not back else 'operator_registry ' + back}, not this hub")
    return row


# ── own tools ───────────────────────────────────────────────────────

def check_own_tools(tools, base_url: str) -> list[dict]:
    """profiles/minimal-hub.md §2 (1). The operator's own data: a mistake stops the build."""
    if tools is None:
        return []
    if not isinstance(tools, list):
        raise ValueError("tools must be an array")
    origin = urllib.parse.urlsplit(base_url)
    out = []
    for i, tool in enumerate(tools):
        where = f"tools[{i}]"
        if not isinstance(tool, dict):
            raise ValueError(f"{where} is not an object")
        for field in ("name", "description"):
            if not isinstance(tool.get(field), str) or not tool[field].strip():
                raise ValueError(f"{where}.{field} is required")
        if not isinstance(tool.get("input_schema"), dict):
            raise ValueError(f"{where}.input_schema must be an object")
        if "capability_id" in tool:
            raise ValueError(f"{where} has a capability_id: a minimal hub has no invoke route, "
                             "list the tool at its own endpoint instead")
        price = tool.get("price_per_call_usd")
        if isinstance(price, bool) or not isinstance(price, (int, float)) or price < 0:
            raise ValueError(f"{where}.price_per_call_usd must be a number >= 0")
        endpoint = urllib.parse.urlsplit(str(tool.get("endpoint") or ""))
        if (endpoint.scheme, endpoint.netloc) != (origin.scheme, origin.netloc):
            raise ValueError(f"{where}.endpoint must be on the hub's own origin "
                             f"{origin.scheme}://{origin.netloc}")
        if str(tool.get("method", "POST")).upper() != "POST":
            raise ValueError(f"{where}.method must be POST")
        clean = {k: v for k, v in tool.items() if k != "source_hub"}
        clean["method"] = "POST"
        out.append(clean)
    return out


# ── build ───────────────────────────────────────────────────────────

def build(config: dict, key, *, now: dt.datetime | None = None,
          allow_http_localhost: bool = False) -> tuple[dict, list[dict]]:
    """Return ({relative path: document}, peer rows). Writes nothing."""
    now = now or dt.datetime.now(dt.timezone.utc)
    name = str(config.get("name") or "").strip()
    if not name:
        raise ValueError("config needs a name")
    base = str(config.get("base_url") or "").strip().rstrip("/")
    _check_url(base, allow_http_localhost)
    tools = check_own_tools(config.get("tools"), base)
    peers_cfg = config.get("peers") or []
    if not isinstance(peers_cfg, list):
        raise ValueError("peers must be an array")

    rows = []
    for peer in peers_cfg:
        if not isinstance(peer, dict):
            rows.append({"url": str(peer), "ok": False, "reason": "peer entry is not an object"})
            continue
        if _base(peer.get("url", "")).lower() == base.lower():
            rows.append({"url": base, "ok": False, "reason": "a hub cannot list itself"})
            continue
        rows.append(verify_peer(peer, now=now, crawler=base, allow_http_localhost=allow_http_localhost))
    listed = [r for r in rows if r["ok"]]

    stamp = _stamp(now)
    pub = public_key_b64(key)
    manifest_url = f"{base}/{CATALOGUE}"
    manifest = {
        "protocol_version": "v2",
        "generated_at": stamp,
        "base_url": base,
        "capabilities_count": len(tools),
        "total_capabilities": len(tools),
        "local_capabilities": len(tools),
        "federated_capabilities": 0,
        "hubs_indexed": len(listed),
        "tools": tools,
        "by_hub": {r["url"]: {
            "capabilities_count": r["capabilities_count"],
            "last_crawl": stamp,
            "verified": {"signer_public_key": r["public_key"],
                         "generated_at": r["catalogue_generated_at"],
                         "tools_hash": r["tools_hash"],
                         "checked_at": stamp},
            **({"operator": "self"} if r.get("operator") == "self" else {}),
        } for r in listed},
    }
    manifest["signature"] = sign(key, run.manifest_canonical(manifest))

    peer_objects = [{"url": r["url"], "name": r["name"], "capabilities_count": r["capabilities_count"],
                     "last_crawl": stamp, "well_known_url": r["discovery_url"], "status": "active"}
                    for r in listed]
    common = {
        "name": name,
        "protocol_versions": ["v2"],
        "hub_version": VERSION,
        "profiles": [PROFILE],
        "capabilities_count": len(tools),
        "signer_public_key": pub,
        "generated_at": stamp,
    }
    if config.get("description"):
        common["description"] = str(config["description"])[:500]
    if config.get("operator_registry"):
        # This hub is itself one of an operator's services, listed by that operator's registry.
        registry = _base(str(config["operator_registry"]))
        _check_url(registry, allow_http_localhost)
        common["operator_registry"] = registry
    legacy = dict(common, manifest_url=manifest_url, federated_capabilities_count=0,
                  federation={"crawl_interval_s": int(config.get("crawl_interval_s") or 86400),
                              "routing_fee_bps": 0,
                              "seed_list": [r["discovery_url"] for r in listed]},
                  peers=peer_objects)
    draft = dict(common, catalogue_url=manifest_url, manifest_url=manifest_url,
                 signature_profile=SIGNATURE_PROFILE,
                 legacy_discovery_url=f"{base}/{LEGACY_DISCOVERY}",
                 peers=[r["discovery_url"] for r in listed])
    peers_doc = {"peers": [dict(p, public_key=r["public_key"], trusted=True)
                           for p, r in zip(peer_objects, listed)],
                 "pending": [], "total": len(listed)}
    files = {LEGACY_DISCOVERY: legacy, DRAFT_DISCOVERY: draft, CATALOGUE: manifest, PEERS: peers_doc}
    files[PAGE] = render_page(page_data(files, rows))
    return files, rows


HEADERS_FILE = "".join(f"/{path}\n  Content-Type: application/json\n"
                       for path in (LEGACY_DISCOVERY, DRAFT_DISCOVERY, CATALOGUE, PEERS))


def write_site(files: dict, out: pathlib.Path) -> list[pathlib.Path]:
    written = []
    for rel, doc in list(files.items()) + [("_headers", None)]:
        path = out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        text = (HEADERS_FILE if doc is None else doc if isinstance(doc, str)
                else json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)          # a crawler mid-read never sees half a catalogue
        written.append(path)
    return written


# ── the operator's own agents ───────────────────────────────────────
#
# Not part of the protocol and never published: a local file the operator gives their own
# agents (aimarket-mcp reads it as AIMARKET_ALLOWLIST), so they call only tools of peers this
# build verified under pinned keys — and, with --warden, only definitions WARDEN let through.

ALLOWLIST_FORMAT = "aimarket-allowlist/1"
_AGENT_TOOL_FIELDS = ("name", "capability_id", "product_id", "description", "input_schema",
                      "output_schema", "price_per_call_usd", "price_usd", "endpoint", "method")


def _tool_name(tool: dict) -> str:
    return str(tool.get("name") or tool.get("capability_id") or "")


def run_warden(rows: list[dict], *, node: str = "node") -> dict:
    """WARDEN's verdict on every listed peer's tools, via warden_vet.mjs. Fails loudly."""
    payload = {"peers": [{"url": r["url"], "tools": [
        {"name": _tool_name(t), "description": str(t.get("description") or ""),
         "inputSchema": t["input_schema"] if isinstance(t.get("input_schema"), dict) else {}}
        for t in r["tools"]]} for r in rows if r["ok"]]}
    proc = subprocess.run([node, str(HERE / "warden_vet.mjs")], input=json.dumps(payload),
                          capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        raise RuntimeError("WARDEN did not run: " + (proc.stderr or proc.stdout).strip()[:400])
    return json.loads(proc.stdout)


def agents_allowlist(rows: list[dict], *, registry: str, registry_public_key: str,
                     generated_at: str, warden: dict | None = None) -> dict:
    verdicts = {p["url"]: p for p in (warden or {}).get("peers", [])}
    peers = []
    for r in rows:
        if not r["ok"]:
            continue
        verdict = verdicts.get(r["url"]) or {}
        blocked = set(verdict.get("blocked") or [])
        codes: dict[str, set] = {}
        for f in verdict.get("findings") or []:
            if f.get("tool"):
                codes.setdefault(f["tool"], set()).add(f["code"])
        tools, refused = [], []
        for t in r["tools"]:
            if _tool_name(t) in blocked:
                refused.append({"name": _tool_name(t), "codes": sorted(codes.get(_tool_name(t), ()))})
            else:
                tools.append({k: t[k] for k in _AGENT_TOOL_FIELDS if k in t})
        peers.append({"url": r["url"], "name": r["name"], "public_key": r["public_key"],
                      "catalogue_generated_at": r["catalogue_generated_at"],
                      "tools_hash": r["tools_hash"], "own": r.get("operator") == "self",
                      "tools": tools, "blocked": refused})
    return {"format": ALLOWLIST_FORMAT, "generated_at": generated_at, "registry": registry,
            "registry_public_key": registry_public_key,
            "warden": {"ruleset": warden.get("ruleset")} if warden else None,
            "peers": peers}


# ── pages for people ────────────────────────────────────────────────
#
# The same verified data, for a person: site/index.html (published) and, next to the agents'
# allowlist, the operator's view with what WARDEN held back (never published). One template,
# page.html: a 3D scene drawn on a canvas, no library, no network (its CSP forbids any fetch).
# Peer-supplied text reaches the page only as JSON data rendered with textContent.

PAGE_TEMPLATE = HERE / "page.html"


def _page_tool(tool: dict) -> dict:
    p = tool.get("price_per_call_usd", tool.get("price_usd"))
    return {"name": str(tool.get("name") or tool.get("capability_id") or "")[:80],
            "price": p if isinstance(p, (int, float)) and not isinstance(p, bool) else None,
            "description": str(tool.get("description") or "")[:240]}


def page_data(files: dict, rows: list[dict], *, kind: str = "public",
              allowlist: dict | None = None, allowlist_href: str = "") -> dict:
    legacy, manifest = files[LEGACY_DISCOVERY], files[CATALOGUE]
    if kind == "operator":
        peers = [{"url": p["url"], "name": p["name"], "own": bool(p["own"]),
                  "fingerprint": _fingerprint(p["public_key"]),
                  "generated_at": p["catalogue_generated_at"], "tools_hash": p["tools_hash"],
                  "tools": [_page_tool(t) for t in p["tools"]],
                  "blocked": [{"name": str(b["name"])[:80], "codes": [str(c)[:40] for c in b["codes"]][:6]}
                              for b in p["blocked"]]}
                 for p in (allowlist or {}).get("peers", [])]
        links = [{"label": "allowlist (JSON)", "href": allowlist_href or "#"},
                 {"label": "public page", "href": manifest["base_url"] + "/"}]
    else:
        peers = [{"url": r["url"], "name": r["name"], "own": r.get("operator") == "self",
                  "fingerprint": _fingerprint(r["public_key"]),
                  "generated_at": r["catalogue_generated_at"], "tools_hash": r["tools_hash"],
                  "tools": [_page_tool(t) for t in r["tools"]], "blocked": []}
                 for r in rows if r["ok"]]
        links = [{"label": "signed catalogue", "href": CATALOGUE},
                 {"label": "discovery", "href": LEGACY_DISCOVERY},
                 {"label": "peers", "href": PEERS}]
    return {"kind": kind, "generated_at": manifest["generated_at"],
            "hub": {"name": legacy["name"], "description": legacy.get("description", ""),
                    "fingerprint": _fingerprint(legacy["signer_public_key"])},
            "peers": peers, "own_tools": [_page_tool(t) for t in manifest["tools"]],
            "warden": (allowlist or {}).get("warden") if kind == "operator" else None,
            "links": links}


def render_page(data: dict) -> str:
    import html as _html

    # JSON inside <script>: escape what could end the element or start markup.
    blob = (json.dumps(data, ensure_ascii=False)
            .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"))
    title = data["hub"]["name"] + (" — allowlist for your agents" if data["kind"] == "operator"
                                   else " — verified catalogue")
    desc = (f"{len(data['peers'])} peers whose signed catalogues verified under pinned keys, "
            f"{sum(len(p['tools']) for p in data['peers'])} tools.")
    values = {"TITLE": _html.escape(title), "DESCRIPTION": _html.escape(desc), "DATA": blob}
    # One pass: a hub named "{{DATA}}" stays a name.
    return re.sub(r"\{\{(TITLE|DESCRIPTION|DATA)\}\}", lambda m: values[m.group(1)],
                  PAGE_TEMPLATE.read_text(encoding="utf-8"))


# ── announce ────────────────────────────────────────────────────────

def announce_document(config: dict, key) -> dict:
    base = str(config.get("base_url") or "").strip().rstrip("/")
    doc = {"hub_url": base, "well_known_url": f"{base}/{LEGACY_DISCOVERY}",
           "capabilities_count": len(config.get("tools") or []),
           "signer_public_key": public_key_b64(key)}
    doc["signature"] = sign(key, run.announce_canonical(doc))
    return doc


# ── CLI ─────────────────────────────────────────────────────────────

def _fingerprint(key_b64: str) -> str:
    return "SHA256:" + hashlib.sha256(_key_bytes(key_b64)).hexdigest()[:32]


def cmd_pin(args) -> int:
    try:
        url, wk = discover(args.url, allow_http_localhost=args.allow_http_localhost)
    except Exception as exc:
        print(f"cannot read a discovery document at {args.url}: {exc}", file=sys.stderr)
        return 1
    key = str(wk.get("signer_public_key") or "").strip()
    if not key:
        print(f"{url} advertises no signer_public_key; it cannot be listed.", file=sys.stderr)
        return 1
    print(f"{url}\n  name: {wk.get('name')}\n  key:  {key}\n  fingerprint: {_fingerprint(key)}")
    print("Check this key with the peer's operator out of band, then add to the config:")
    print(json.dumps({"url": _base(url), "public_key": key}))
    return 0


def cmd_build(args) -> int:
    config = json.loads(pathlib.Path(args.config).read_text(encoding="utf-8"))
    key = load_key(pathlib.Path(args.key))
    out = pathlib.Path(args.out)
    if out.resolve() in pathlib.Path(args.key).resolve().parents:
        print("refusing: --out contains the key file, and everything in --out gets published",
              file=sys.stderr)
        return 1
    if args.warden and not args.agents_out:
        print("--warden vets the agents' allowlist; add --agents-out FILE", file=sys.stderr)
        return 1
    if args.agents_out and out.resolve() in pathlib.Path(args.agents_out).resolve().parents:
        print("refusing: the agents' allowlist is not for publishing; write it outside --out",
              file=sys.stderr)
        return 1
    files, rows = build(config, key, allow_http_localhost=args.allow_http_localhost)
    warden = run_warden(rows, node=args.node) if args.warden else None
    for path in write_site(files, out):
        print(f"wrote {path}")
    for r in rows:
        status = "REFUSED" if not r["ok"] else ("own    " if r.get("operator") == "self" else "listed ")
        print(f"  {status}  {r['url']}" + ("" if r["ok"] else f"  — {r['reason']}")
              + (f"  — {r['own_unconfirmed']}" if r.get("own_unconfirmed") else ""))
    refused = [r for r in rows if not r["ok"]]
    print(f"{len(rows) - len(refused)} peer(s) listed, {len(refused)} refused, "
          f"{len(files[CATALOGUE]['tools'])} own tool(s). Signer {public_key_b64(key)}")
    if args.agents_out:
        allow = agents_allowlist(rows, registry=files[CATALOGUE]["base_url"],
                                 registry_public_key=public_key_b64(key),
                                 generated_at=files[CATALOGUE]["generated_at"], warden=warden)
        path = pathlib.Path(args.agents_out)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(allow, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)
        page = path.with_suffix(".html") if path.suffix == ".json" else path.with_name(path.name + ".html")
        page.write_text(render_page(page_data(files, rows, kind="operator", allowlist=allow,
                                              allowlist_href=path.name)), encoding="utf-8")
        print(f"wrote {page} (the same, for you to look at)")
        n_ok = sum(len(p["tools"]) for p in allow["peers"])
        n_blocked = sum(len(p["blocked"]) for p in allow["peers"])
        print(f"wrote {path}: {n_ok} tool(s) for your agents"
              + (f", {n_blocked} held back by WARDEN" if warden else " (not vetted: add --warden)"))
    print("Publish --out at base_url, then: python3 conformance/run.py --hub " + config["base_url"])
    return 1 if (refused and args.strict) else 0


def cmd_announce(args) -> int:
    config = json.loads(pathlib.Path(args.config).read_text(encoding="utf-8"))
    doc = announce_document(config, load_key(pathlib.Path(args.key)))
    target = args.to.rstrip("/") + "/ai-market/v2/federation/announce"
    if not args.send:
        print(json.dumps(doc, indent=2))
        print(f"(dry run — add --send to POST this to {target})", file=sys.stderr)
        return 0
    _check_url(target, args.allow_http_localhost)
    req = urllib.request.Request(target, data=json.dumps(doc).encode(), method="POST",
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": f"AIMarketMinimalHub/{VERSION}"})
    try:
        with _opener.open(req, timeout=20) as resp:
            print(f"HTTP {resp.status}: {resp.read(2000).decode('utf-8', 'replace')}")
            return 0
    except urllib.error.HTTPError as exc:
        print(f"HTTP {exc.code}: {exc.read(2000).decode('utf-8', 'replace')}", file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("keygen", help="create an Ed25519 key file (0600); never overwrites")
    p.add_argument("--key", required=True)
    p = sub.add_parser("pin", help="print the key a peer advertises, to check and pin")
    p.add_argument("url")
    p = sub.add_parser("build", help="verify peers and write the four files into --out")
    p.add_argument("--config", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--strict", action="store_true", help="exit 1 when any peer is refused")
    p.add_argument("--agents-out", help="also write an allowlist for your own agents (not published)")
    p.add_argument("--warden", action="store_true",
                   help="vet the allowlist's tool definitions with WARDEN (needs node + @aimarket/warden)")
    p.add_argument("--node", default="node", help="node executable for --warden")
    p = sub.add_parser("announce", help="print (or --send) a signed §2.3 announce")
    p.add_argument("--config", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--to", required=True, help="base URL of the hub to announce to")
    p.add_argument("--send", action="store_true")
    for p in sub.choices.values():
        p.add_argument("--allow-http-localhost", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)

    if args.cmd == "keygen":
        try:
            pub = keygen(pathlib.Path(args.key))
        except FileExistsError:
            print(f"{args.key} exists; refusing to replace a key peers may have pinned", file=sys.stderr)
            return 1
        print(f"wrote {args.key} (0600). Public key: {pub}")
        return 0
    return {"pin": cmd_pin, "build": cmd_build, "announce": cmd_announce}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
