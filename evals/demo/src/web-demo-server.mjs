#!/usr/bin/env node
// Local live bridge: serves the built deck and runs real `vally` steps on this
// machine, streaming events to the Studio over SSE. Binds to 127.0.0.1 only.
import { execFileSync } from "node:child_process";
import { readFile } from "node:fs/promises";
import { readFileSync } from "node:fs";
import http from "node:http";
import { createRequire } from "node:module";
import path from "node:path";
import { DEMOS, demoRoot, runStep } from "./eval-demos.mjs";

const repoRoot = path.resolve(demoRoot, "..");
const htmlPath = path.join(repoRoot, "dist", "html", "index.html");
const htmlZhPath = path.join(repoRoot, "dist", "html", "index.zh.html");
const port = Number.parseInt(process.env.EVALS_DEMO_PORT ?? "8787", 10);
const require = createRequire(import.meta.url);
const clients = new Set();
let active = null;

function copilotVersion() {
  try {
    return execFileSync("copilot", ["--version"], { encoding: "utf8", shell: process.platform === "win32" }).split("\n")[0].trim();
  } catch {
    return null;
  }
}

const meta = {
  runner: `@microsoft/vally-cli@${JSON.parse(readFileSync(require.resolve("@microsoft/vally-cli/package.json"), "utf8")).version}`,
  copilot: copilotVersion(),
  node: process.version,
};

function send(event) {
  const payload = `data: ${JSON.stringify(event)}\n\n`;
  for (const client of clients) client.write(payload);
}

function guard(req, res) {
  if (req.headers["x-evals-demo"] !== "1") {
    res.writeHead(403, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ error: "Missing X-Evals-Demo header" }));
    return false;
  }
  return true;
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", `http://127.0.0.1:${port}`);

  if (req.method === "GET" && (url.pathname === "/" || url.pathname === "/index.html")) {
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    res.end(await readFile(htmlPath, "utf8"));
    return;
  }
  if (req.method === "GET" && ["/index.zh.html", "/zh", "/zh/"].includes(url.pathname)) {
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    res.end(await readFile(htmlZhPath, "utf8"));
    return;
  }
  if (req.method === "GET" && url.pathname === "/api/meta") {
    res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
    res.end(JSON.stringify(meta));
    return;
  }
  if (req.method === "GET" && url.pathname === "/api/events") {
    res.writeHead(200, {
      "Content-Type": "text/event-stream; charset=utf-8",
      "Cache-Control": "no-cache, no-transform",
      Connection: "keep-alive",
    });
    res.write(": connected\n\n");
    clients.add(res);
    req.on("close", () => clients.delete(res));
    return;
  }
  if (req.method === "POST" && url.pathname === "/api/run-step") {
    if (!guard(req, res)) return;
    const demo = url.searchParams.get("demo") ?? "";
    const step = Number.parseInt(url.searchParams.get("step") ?? "1", 10);
    if (!DEMOS[demo] || !(step >= 1 && step <= DEMOS[demo].steps.length)) {
      res.writeHead(400, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ error: "Unknown demo or step" }));
      return;
    }
    if (active) {
      res.writeHead(409, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ error: "Another step is still running." }));
      return;
    }
    const controller = new AbortController();
    active = controller;
    res.writeHead(202, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ ok: true }));
    console.log(`[DEMO] ${demo} step ${step}: ${DEMOS[demo].steps[step - 1].title}`);
    runStep(demo, step, send, { signal: controller.signal })
      .catch((error) => send({ kind: "step-error", demo, step, error: error.message }))
      .finally(() => {
        if (active === controller) active = null;
      });
    return;
  }
  if (req.method === "POST" && url.pathname === "/api/cancel") {
    if (!guard(req, res)) return;
    active?.abort();
    active = null;
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ ok: true }));
    return;
  }
  res.writeHead(404, { "Content-Type": "text/plain" });
  res.end("Not Found");
});

server.listen(port, "127.0.0.1", () => {
  console.log(`Evals Studio live bridge at http://127.0.0.1:${port}/#24`);
  console.log(`Runner ${meta.runner} · Copilot CLI ${meta.copilot ?? "not found (live runs will fail)"}`);
  console.log("Each eval step runs real Copilot sessions and LLM judges and uses premium requests.");
});
