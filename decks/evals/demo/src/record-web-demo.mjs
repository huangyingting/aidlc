#!/usr/bin/env node
// Records every demo step from real `vally` runs (real Copilot sessions, real
// judges) into presentation/assets/demo-recordings.json for static replay.
// Usage: npm run demo:record            (all demos)
//        npm run demo:record -- safety  (one demo, merged into the existing file)
import { existsSync, readFileSync } from "node:fs";
import { mkdir, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { DEMOS, demoRoot, runStep } from "./eval-demos.mjs";

const repoRoot = path.resolve(demoRoot, "..");
const outPath = path.join(repoRoot, "presentation", "assets", "demo-recordings.json");
const require = createRequire(import.meta.url);

function escapeRegExp(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

const replacements = [
  [new RegExp(escapeRegExp(demoRoot), "g"), "demo"],
  [new RegExp(escapeRegExp(os.homedir()), "g"), "~"],
  [/\/tmp\/vally-eval-[A-Za-z0-9]+/g, "<trial-workspace>"],
];
if (os.userInfo().username.length > 2) {
  replacements.push([new RegExp(`\\b${escapeRegExp(os.userInfo().username)}\\b`, "g"), "presenter"]);
}

function sanitize(input) {
  if (typeof input === "string") return replacements.reduce((out, [re, to]) => out.replace(re, to), input);
  if (Array.isArray(input)) return input.map(sanitize);
  if (input && typeof input === "object") return Object.fromEntries(Object.entries(input).map(([k, v]) => [k, sanitize(v)]));
  return input;
}

// Keep playback watchable: long model waits are compressed, bursts stay quick.
function playbackDelay(ms, event) {
  if (event.kind === "step-start") return 10;
  if (event.kind === "step-done" || event.kind === "score") return 90;
  return Math.max(120, Math.min(1400, Math.round(ms / 12)));
}

const only = process.argv[2];
const selected = only ? [only] : Object.keys(DEMOS);
const previous = existsSync(outPath) ? JSON.parse(readFileSync(outPath, "utf8")) : null;
const steps = only && previous ? { ...previous.steps } : {};
const timings = only && previous ? { ...(previous.timings ?? {}) } : {};

for (const demo of selected) {
  steps[demo] = {};
  timings[demo] = {};
  for (let step = 1; step <= DEMOS[demo].steps.length; step++) {
    const captured = [];
    let last = Date.now();
    const started = last;
    process.stdout.write(`recording ${demo} step ${step}… `);
    const code = await runStep(demo, step, (event) => {
      const now = Date.now();
      captured.push({ delayMs: playbackDelay(now - last, event), event: sanitize(event) });
      last = now;
    });
    const seconds = ((Date.now() - started) / 1000).toFixed(1);
    timings[demo][String(step)] = Number(seconds);
    steps[demo][String(step)] = captured;
    console.log(`exit ${code} in ${seconds}s`);
  }
}

const vallyVersion = JSON.parse(readFileSync(require.resolve("@microsoft/vally-cli/package.json"), "utf8")).version;
const payload = {
  schemaVersion: 1,
  runner: `@microsoft/vally-cli@${vallyVersion}`,
  platform: `${process.platform}/${process.arch} · node ${process.version}`,
  recordedAt: new Date().toISOString(),
  timings,
  steps,
};
await mkdir(path.dirname(outPath), { recursive: true });
await writeFile(outPath, `${JSON.stringify(payload, null, 2)}\n`, "utf8");
console.log(`Saved ${path.relative(repoRoot, outPath)}`);
