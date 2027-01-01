#!/usr/bin/env node
// Vets each peer's tool definitions with WARDEN's library for `minimal_hub.py build --warden`.
// WARDEN's vet() does no network I/O: this reads definitions the build already fetched.
//
//   stdin:  {"peers": [{"url": "...", "tools": [{"name", "description", "inputSchema"}]}]}
//   stdout: {"ruleset": {"version", "digest"},
//            "peers": [{"url", "allowed": [names], "blocked": [names],
//                       "findings": [{"tool", "code", "severity"}]}]}
//
// Resolves @aimarket/warden from node_modules next to this file (`npm install @aimarket/warden`),
// or from WARDEN_MODULE, a path to a WARDEN build's dist/index.js.
import { pathToFileURL } from "node:url";

const spec = process.env.WARDEN_MODULE
  ? pathToFileURL(process.env.WARDEN_MODULE).href
  : "@aimarket/warden";
const { Warden, ThreatFeed, silentLogger } = await import(spec);

let raw = "";
for await (const chunk of process.stdin) raw += chunk;
const input = JSON.parse(raw);

const out = { ruleset: null, peers: [] };
for (const peer of input.peers ?? []) {
  // One Warden per peer: no pins carry over, and a block on one peer says nothing of another.
  const warden = Warden.create({
    policy: {
      blockAtSeverity: "high",
      sensitiveToolPatterns: [],
      allowUnknownServers: true,
      pinToolDefs: false,
    },
    threatFeed: new ThreatFeed(), // the built-in floor only; nothing is loaded
    store: { getPin: async () => undefined, putPin: async () => {} },
    log: silentLogger(),
  });
  const server = { id: peer.url, name: peer.url, transport: "http", url: peer.url };
  const verdict = await warden.vet(server, peer.tools ?? []);
  out.ruleset = verdict.rulesets?.staticScan ?? out.ruleset;
  out.peers.push({
    url: peer.url,
    allowed: verdict.allowedTools,
    blocked: verdict.blockedTools,
    findings: verdict.findings
      .filter((f) => !f.advisory)
      .map((f) => ({ tool: f.tool ?? null, code: f.code, severity: f.severity })),
  });
}
process.stdout.write(JSON.stringify(out));
