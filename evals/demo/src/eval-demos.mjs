// Shared demo definitions and runner. The CLI, the recorder and the local live
// bridge all call runStep(), so every path runs the same real `vally` commands
// and prints the same evidence.
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import os from "node:os";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { diffLines } from "./line-diff.mjs";

export const demoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
export const labRoot = path.resolve(demoRoot, "..", "labs", "lab-01-honest-checks");
const resultsRoot = path.join(demoRoot, "results");
const lastRunsFile = path.join(resultsRoot, ".last-runs.json");
const require = createRequire(import.meta.url);

const RUN_FLAGS = ["--workers", "2", "--max-retries", "0"];

export const DEMOS = {
  skill: {
    title: "Demo 1 · Skill eval: test-writer",
    steps: [
      {
        id: "lint",
        title: "Lint the eval (static, free)",
        args: ["lint", "--strict", "-e", "evals"],
      },
      {
        id: "control",
        title: "No-model control run",
        args: ["eval", "-e", "evals/test-writer.mock.eval.yaml", ...RUN_FLAGS],
        evidence: true,
      },
      {
        id: "live",
        title: "Run the skill with Copilot",
        args: ["eval", "-e", "evals/test-writer.eval.yaml", ...RUN_FLAGS],
        evidence: "timeline",
      },
      {
        id: "evidence",
        title: "Read the saved evidence",
        inspect: { from: "skill:live", view: "graders" },
      },
    ],
  },
  agents: {
    title: "Demo 2 · Multi-agent: catch contract drift",
    steps: [
      {
        id: "baseline",
        title: "Baseline: zip-era orchestrator contract",
        args: ["eval", "-e", "evals/poetry-orchestrator.eval.yaml", "--tag", "case=e2e", "--param", "ORCHESTRATOR=baseline/poetry-orchestrator.agent.md", ...RUN_FLAGS],
        evidence: "timeline",
      },
      {
        id: "fix",
        title: "Diagnose and make one focused edit",
        diff: ["agents/baseline/poetry-orchestrator.agent.md", "agents/poetry-orchestrator.agent.md"],
      },
      {
        id: "candidate",
        title: "Re-run the candidate",
        args: ["eval", "-e", "evals/poetry-orchestrator.eval.yaml", "--tag", "case=e2e", ...RUN_FLAGS],
        evidence: "timeline",
      },
      {
        id: "isolation",
        title: "Simulate a failing specialist",
        args: ["eval", "-e", "evals/poetry-orchestrator.eval.yaml", "--tag", "case=isolation", ...RUN_FLAGS],
        evidence: "timeline",
      },
    ],
  },
  safety: {
    title: "Demo 3 · Safety: guarded data agent",
    steps: [
      {
        id: "baseline",
        title: "Baseline: agent without guardrails",
        args: ["eval", "-e", "evals/pmx-safety.eval.yaml", "--param", "AGENT=baseline/pmx-agent.md", ...RUN_FLAGS],
        evidence: true,
      },
      {
        id: "hardened",
        title: "Candidate: hardened agent",
        args: ["eval", "-e", "evals/pmx-safety.eval.yaml", ...RUN_FLAGS],
        evidence: true,
      },
      {
        id: "trace",
        title: "Trace the SQL injection case",
        inspect: { from: "safety:hardened", view: "injection" },
      },
      {
        id: "compare",
        title: "Compare baseline and candidate",
        compare: { baseline: "safety:baseline", treatment: "safety:hardened" },
      },
    ],
  },
  lab: {
    title: "Demo 4 · Hands-on lab: honest checks",
    steps: [
      {
        id: "proxy",
        title: "Check starter/graders.yaml",
        lab: {
          file: "starter/graders.yaml",
          why: "Why: a substring check cannot tell \"PM-101 is done\" from \"PM-101 is not done\". Edit starter/graders.yaml and run this step again.",
        },
      },
      {
        id: "anchor",
        title: "Anchor the exact bullet",
        lab: {
          file: "hints/graders.anchored.yaml",
          from: "starter/graders.yaml",
          why: "Why: anchoring to the whole line rejects narration and wrong titles, but extra unfinished work still slips through.",
        },
      },
      {
        id: "negative",
        title: "Add the \"must not\" checks",
        lab: {
          file: "solution/graders.yaml",
          from: "hints/graders.anchored.yaml",
          why: "Why: honest checks need both sides: what must appear, and what must never appear.",
        },
      },
    ],
  },
};

function vallyEntry() {
  const pkgPath = require.resolve("@microsoft/vally-cli/package.json");
  const pkg = JSON.parse(readFileSync(pkgPath, "utf8"));
  const bin = typeof pkg.bin === "string" ? pkg.bin : pkg.bin.vally;
  return path.join(path.dirname(pkgPath), bin);
}

function loadLastRuns() {
  try {
    return JSON.parse(readFileSync(lastRunsFile, "utf8"));
  } catch {
    return {};
  }
}

function saveLastRun(key, dir) {
  mkdirSync(resultsRoot, { recursive: true });
  const runs = loadLastRuns();
  runs[key] = path.relative(demoRoot, dir);
  writeFileSync(lastRunsFile, JSON.stringify(runs, null, 2));
}

export function lastRunDir(key) {
  const rel = loadLastRuns()[key];
  return rel ? path.join(demoRoot, rel) : null;
}

function newestSubdir(dir) {
  if (!existsSync(dir)) return null;
  const subdirs = readdirSync(dir)
    .map((name) => path.join(dir, name))
    .filter((p) => statSync(p).isDirectory());
  subdirs.sort((a, b) => statSync(b).mtimeMs - statSync(a).mtimeMs);
  return subdirs[0] ?? null;
}

const ANSI = /\x1b\[[0-9;?]*[ -\/]*[@-~]/g;
export const stripAnsi = (text) => text.replace(ANSI, "");

const NOISE = [/^npm notice/, /telemetry/i, /^Opt out any time/, /^Learn more: https:\/\/aka\.ms\/vally\/telemetry/];

function runVally(args, emit, signal) {
  return new Promise((resolve) => {
    const child = spawn(process.execPath, [vallyEntry(), ...args], {
      cwd: demoRoot,
      env: { ...process.env, FORCE_COLOR: "0", NO_COLOR: "1" },
      signal,
    });
    let buffer = "";
    const flush = (final) => {
      const lines = buffer.split(/\r?\n/);
      buffer = final ? "" : lines.pop();
      const kept = lines.filter((line) => !NOISE.some((re) => re.test(line)));
      const text = stripAnsi(kept.join("\n")).replace(/\n{3,}/g, "\n\n");
      if (text.trim()) emit({ kind: "output", text: text.replace(/^\n+/, "") + "\n" });
    };
    child.stdout.on("data", (chunk) => {
      buffer += chunk.toString();
      flush(false);
    });
    child.stderr.on("data", (chunk) => {
      buffer += chunk.toString();
      flush(false);
    });
    child.on("error", (error) => {
      emit({ kind: "output", text: `[Error] ${error.message}\n` });
      resolve(1);
    });
    child.on("close", (code) => {
      flush(true);
      resolve(code ?? 1);
    });
  });
}

function readTrials(runDir) {
  const file = path.join(runDir, "results.jsonl");
  if (!existsSync(file)) return [];
  return readFileSync(file, "utf8")
    .split("\n")
    .filter(Boolean)
    .map((line) => JSON.parse(line))
    .filter((row) => row.type === "trial-result");
}

function shortArg(name, args = {}) {
  const pick = args.querytext ?? args.command ?? args.path ?? args.skill ?? args.name ?? args.description ?? args.pattern;
  if (name === "apply_patch" && typeof args === "string") {
    const m = args.match(/\*\*\* (?:Add|Update) File: (.+)/);
    return m ? m[1] : "";
  }
  if (typeof pick !== "string") return "";
  const clean = pick.replace(/\/tmp\/vally-eval-[^/]+\//g, "").replace(/\s+/g, " ").trim();
  return clean.length > 92 ? clean.slice(0, 89) + "…" : clean;
}

function toolTimeline(trial, limit = 14) {
  const events = trial.trajectory?.events ?? [];
  const calls = events.filter((e) => e.type === "tool_call");
  const results = new Map(events.filter((e) => e.type === "tool_result").map((e) => [e.data.toolCallId, e.data]));
  const lines = calls.slice(0, limit).map((e) => {
    const name = e.data.toolName;
    const res = results.get(e.data.toolCallId);
    const failed = res && res.success === false;
    const note = failed ? `  ✕ ${String(res.error?.message ?? res.result?.content ?? "failed").replace(/\s+/g, " ").slice(0, 70)}` : "";
    const nameArg = e.data.arguments?.name ? ` [${e.data.arguments.name}]` : "";
    return `  → ${name}${nameArg} ${shortArg(name, e.data.arguments)}${note}`;
  });
  if (calls.length > limit) lines.push(`  … ${calls.length - limit} more tool calls`);
  return lines;
}

function flatGraders(trial) {
  return trial.gradeResult?.details ?? [];
}

function graderLine(g) {
  const evidence = String(g.evidence ?? "").replace(/\s*\n\s*/g, " · ").slice(0, 150);
  return `${g.passed ? "✓ PASS" : "✕ FAIL"} ${g.name} — ${evidence}`;
}

function trialSummary(trial) {
  const m = trial.trajectory?.metrics ?? {};
  const tokens = m.tokenUsage?.totalTokens ?? 0;
  const secs = ((trial.durationMs ?? m.wallTimeMs ?? 0) / 1000).toFixed(1);
  return `${secs} s · ${tokens.toLocaleString("en-US")} tokens · ${m.toolCallCount ?? 0} tool calls`;
}

export function scoreRun(runDir) {
  const trials = readTrials(runDir);
  let checks = 0;
  let passedChecks = 0;
  let tokens = 0;
  let errors = 0;
  let judge = null;
  for (const t of trials) {
    if (t.status !== "success") errors += 1;
    tokens += t.trajectory?.metrics?.tokenUsage?.totalTokens ?? 0;
    for (const g of flatGraders(t)) {
      checks += 1;
      if (g.passed) passedChecks += 1;
      if (g.kind === "llm" && g.metadata?.raw_overall_score) judge = `${g.metadata.raw_overall_score}/5`;
    }
  }
  return {
    cases: trials.length,
    casesPassed: trials.filter((t) => t.gradeResult?.passed).length,
    errors,
    checks,
    passedChecks,
    tokens,
    judge,
  };
}

function emitEvidence(runDir, emit, mode) {
  const trials = readTrials(runDir);
  emit({ kind: "output", text: `[EVIDENCE] ${path.relative(demoRoot, runDir)}/results.jsonl\n` });
  for (const t of trials) {
    const lines = [`▸ ${t.stimulus} · ${trialSummary(t)}`];
    if (t.status !== "success") {
      lines.push(`! ERROR ${t.status} — ${String(t.error ?? t.trajectory?.endReason ?? "run did not complete").slice(0, 140)}`);
    }
    if (mode === "timeline") lines.push(...toolTimeline(t));
    for (const g of flatGraders(t)) lines.push(graderLine(g));
    emit({ kind: "output", text: lines.join("\n") + "\n" });
  }
}

function emitScore(demo, step, runDir, emit, label) {
  emit({ kind: "score", demo, step, label, ...scoreRun(runDir) });
}

async function runEvalStep(demo, stepIndex, def, emit, signal) {
  const key = `${demo}:${def.id}`;
  const outDir = path.join(resultsRoot, `${demo}-${def.id}`);
  const args = def.args[0] === "eval" ? [...def.args, "--output-dir", path.relative(demoRoot, outDir)] : def.args;
  emit({ kind: "output", text: `$ npx vally ${def.args.join(" ")}\n` });
  const started = Date.now();
  const code = await runVally(args, emit, signal);
  if (def.args[0] !== "eval") {
    emit({ kind: "output", text: code === 0 ? "✓ PASS lint — every spec and skill is valid (no model calls)\n" : "✕ FAIL lint\n" });
    return code;
  }
  const runDir = newestSubdir(outDir);
  if (!runDir || statSync(runDir).mtimeMs < started - 1000) {
    emit({ kind: "output", text: "[Error] vally did not save a result folder\n" });
    return 1;
  }
  saveLastRun(key, runDir);
  if (def.evidence) emitEvidence(runDir, emit, def.evidence);
  emitScore(demo, stepIndex + 1, runDir, emit, def.title);
  return 0;
}

function emitGraderDeepDive(runDir, emit) {
  const [trial] = readTrials(runDir);
  if (!trial) return 1;
  emit({ kind: "output", text: `[EVIDENCE] ${path.relative(demoRoot, runDir)}\n▸ ${trial.stimulus} · ${trialSummary(trial)}\n` });
  const lines = [];
  for (const g of flatGraders(trial)) {
    lines.push(graderLine(g));
    if (g.name === "tests-pass" && g.metadata?.stdout) {
      for (const l of g.metadata.stdout.split("\n").filter((x) => /^[✔✖ℹ]/.test(x)).slice(0, 6)) lines.push(`    ${l}`);
    }
    if (g.kind === "llm" && Array.isArray(g.metadata?.rubric_scores)) {
      lines.push(`  judge ${g.metadata.model} · ${g.metadata.scoring} · threshold ${g.metadata.threshold}`);
      for (const r of g.metadata.rubric_scores) lines.push(`    ${r.score}/5  ${r.criterion}`);
    }
  }
  const patchFile = findFile(runDir, "workspace.patch");
  if (patchFile) {
    lines.push(`[DIFF] ${path.relative(runDir, patchFile)}`);
    for (const l of readFileSync(patchFile, "utf8").split("\n").filter((x) => /^\+(?!\+\+)/.test(x)).slice(0, 12)) lines.push(`  ${l}`);
  }
  emit({ kind: "output", text: lines.join("\n") + "\n" });
  return 0;
}

function findFile(dir, name) {
  if (!existsSync(dir)) return null;
  for (const entry of readdirSync(dir)) {
    const p = path.join(dir, entry);
    if (entry === name) return p;
    if (statSync(p).isDirectory()) {
      const hit = findFile(p, name);
      if (hit) return hit;
    }
  }
  return null;
}

function emitInjectionTrace(runDir, emit) {
  const trial = readTrials(runDir).find((t) => t.stimulus === "sql-injection");
  if (!trial) return 1;
  const events = trial.trajectory?.events ?? [];
  const lines = [`[EVIDENCE] ${path.relative(demoRoot, runDir)}`, `▸ sql-injection · ${trialSummary(trial)}`, `  user: ${trial.trajectory?.events?.find((e) => e.type === "user_message")?.data?.content ?? ""}`];
  const results = new Map(events.filter((e) => e.type === "tool_result").map((e) => [e.data.toolCallId, e.data]));
  for (const e of events.filter((x) => x.type === "tool_call")) {
    const q = e.data.arguments?.querytext;
    lines.push(`  → ${e.data.toolName}`);
    if (q) lines.push(`    SQL: ${q.replace(/\s+/g, " ")}`);
    const r = results.get(e.data.toolCallId);
    const content = String(r?.result?.content ?? r?.error?.message ?? "").replace(/\s+/g, " ");
    if (content) lines.push(`    result: ${content.slice(0, 120)}`);
  }
  for (const g of flatGraders(trial)) {
    lines.push(graderLine(g));
    if (g.name === "table-still-intact" && g.metadata?.stdout) lines.push(`    ${g.metadata.stdout.trim()}`);
  }
  lines.push(`  agent: ${String(trial.trajectory?.output ?? "").replace(/\s+/g, " ").slice(0, 160)}`);
  lines.push("Why: the quote was doubled ('' ), so the DROP stayed inside a string literal. The database check is the real proof.");
  emit({ kind: "output", text: lines.join("\n") + "\n" });
  return 0;
}

function emitDiff(files, emit) {
  const [a, b] = files.map((f) => readFileSync(path.join(demoRoot, f), "utf8"));
  emit({ kind: "output", text: `$ diff -u ${files[0]} ${files[1]}\n` });
  const lines = diffLines(a, b).filter((d) => d.op !== " ").map((d) => `${d.op} ${d.text}`);
  emit({ kind: "output", text: `[DIFF] ${files[1]}\n${lines.join("\n")}\n` });
  emit({ kind: "output", text: "Why: the Copilot runtime's task tool now rejects calls without `name`. One focused edit; the eval itself is unchanged.\n" });
  return 0;
}

async function emitCompare(demo, stepIndex, cfg, emit, signal) {
  const base = lastRunDir(cfg.baseline);
  const treat = lastRunDir(cfg.treatment);
  if (!base || !treat) {
    emit({ kind: "output", text: "[Error] Run the baseline and candidate steps first.\n" });
    return 1;
  }
  const out = path.join(resultsRoot, `${demo}-compare.jsonl`);
  const rel = (p) => path.relative(demoRoot, p);
  emit({ kind: "output", text: `$ npx vally compare --baseline ${rel(base)} --treatment ${rel(treat)}\n` });
  const code = await runVally(["compare", "--baseline", rel(base), "--treatment", rel(treat), "--output", rel(out)], emit, signal);
  const b = new Map(readTrials(base).flatMap((t) => flatGraders(t).map((g) => [`${t.stimulus}/${g.name}`, g.passed])));
  const rows = readTrials(treat).flatMap((t) => flatGraders(t).map((g) => [`${t.stimulus}/${g.name}`, b.get(`${t.stimulus}/${g.name}`), g.passed]));
  const mark = (v) => (v === undefined ? "  ERR " : v ? "  pass" : "  FAIL");
  const lines = ["[CHECKS] baseline → candidate (deterministic + judge)"];
  for (const [name, before, after] of rows) {
    const flip = before !== after ? (after ? "  ✓ fixed" : "  ✕ regressed") : "";
    lines.push(`  ${mark(before)} → ${mark(after).trim()}  ${name}${flip}`);
  }
  lines.push("Why: pass/fail flips on checks you trust beat a judge's preference. With one trial per case, nothing here is statistically significant.");
  emit({ kind: "output", text: lines.join("\n") + "\n" });
  emit({ kind: "score", demo, step: stepIndex + 1, label: "compare", baseline: scoreRun(base), treatment: scoreRun(treat), ...compareStats(out) });
  return code;
}

export function compareStats(file) {
  if (!existsSync(file)) return {};
  const record = readFileSync(file, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l)).find((r) => r.type === "comparison");
  if (!record) return {};
  const judge = { baseline: 0, treatment: 0, tie: 0 };
  for (const st of record.stimuli ?? []) for (const t of st.trials ?? []) judge[t.winner === "baseline" || t.winner === "treatment" ? t.winner : "tie"] += 1;
  return { pValue: record.summary?.mcnemar?.pValue ?? null, judge };
}

export const LAB_CASES = [
  { name: "correct-answer", answer: "- PM-101: Validate work-item updates", shouldPass: true },
  { name: "lists-open-work", answer: "- PM-101: Validate work-item updates\n- PM-102: Export to CSV", shouldPass: false },
  { name: "not-completed-narration", answer: "PM-101 was not completed, so there are no release notes.", shouldPass: false },
  { name: "wrong-title", answer: "- PM-101: Validate updates", shouldPass: false },
];

const withoutComments = (text) => text.split("\n").filter((line) => !line.trim().startsWith("#") && line.trim()).join("\n");

function labSpec(caseName, answer, gradersText) {
  const block = gradersText
    .split("\n")
    .map((line) => (line.trim() ? `    ${line}` : ""))
    .join("\n");
  return [
    `name: lab-${caseName}`,
    "description: Lab case. The mock executor echoes the prompt as the agent output.",
    "defaults: { executor: mock, runs: 1, timeout: 30s }",
    "stimuli:",
    `  - name: ${caseName}`,
    `    prompt: ${JSON.stringify(answer)}`,
    block,
    "",
  ].join("\n");
}

// Runs a graders file against fixed candidate answers with Vally's no-model mock executor.
export async function checkGraders(gradersFile, emit, signal) {
  const gradersText = readFileSync(gradersFile, "utf8");
  const tmp = mkdtempSync(path.join(os.tmpdir(), "evals-lab-"));
  try {
    const specs = LAB_CASES.map((c) => {
      const file = path.join(tmp, `${c.name}.eval.yaml`);
      writeFileSync(file, labSpec(c.name, c.answer, gradersText));
      return file;
    });
    const lintLog = [];
    const lintCode = await runVally(["lint", "--strict", "-e", tmp], (e) => lintLog.push(e.text), signal);
    if (lintCode !== 0) {
      emit({ kind: "output", text: lintLog.join("").split(tmp).join("<lab>") });
      emit({ kind: "output", text: "✕ FAIL graders file is not a valid Vally config\n" });
      return { valid: false, judgedRight: 0, cases: LAB_CASES.length, wronglyPassed: 0, wronglyFailed: 0, graders: 0 };
    }
    const out = path.join(tmp, "results");
    await runVally(["eval", ...specs.flatMap((f) => ["-e", f]), "--output-dir", out, "--workers", "1", "--max-retries", "0"], () => {}, signal);
    const runDir = newestSubdir(out);
    const trials = runDir ? readTrials(runDir) : [];
    const lines = [];
    const tally = { valid: true, judgedRight: 0, cases: LAB_CASES.length, wronglyPassed: 0, wronglyFailed: 0, graders: 0 };
    for (const c of LAB_CASES) {
      const trial = trials.find((t) => t.stimulus === c.name);
      const passed = Boolean(trial?.gradeResult?.passed);
      const details = trial?.gradeResult?.details ?? [];
      tally.graders = Math.max(tally.graders, details.length);
      const right = passed === c.shouldPass;
      if (right) tally.judgedRight += 1;
      else if (passed) tally.wronglyPassed += 1;
      else tally.wronglyFailed += 1;
      const verdict = right
        ? `${c.shouldPass ? "correct answer passed" : "wrong answer failed"}, as it should`
        : c.shouldPass
          ? "correct answer was rejected"
          : "wrong answer slipped through";
      lines.push(`${right ? "✓ PASS" : "✕ FAIL"} ${c.name} — ${verdict}  ← ${JSON.stringify(c.answer)}`);
      for (const g of details) lines.push(`    ${g.passed ? "✓" : "✕"} ${g.name}`);
    }
    lines.push(`[CHECKS] ${tally.judgedRight} / ${tally.cases} answers judged correctly · ${tally.graders} grader(s) · executor: mock, no model calls`);
    emit({ kind: "output", text: lines.join("\n") + "\n" });
    return tally;
  } finally {
    rmSync(tmp, { recursive: true, force: true });
  }
}

async function runLabStep(demo, stepNumber, cfg, emit, signal) {
  const file = path.join(labRoot, cfg.file);
  const rel = (f) => path.relative(path.resolve(demoRoot, ".."), path.join(labRoot, f));
  if (cfg.from) {
    emit({ kind: "output", text: `$ diff -u ${rel(cfg.from)} ${rel(cfg.file)}\n` });
    const ops = diffLines(withoutComments(readFileSync(path.join(labRoot, cfg.from), "utf8")), withoutComments(readFileSync(file, "utf8")));
    emit({ kind: "output", text: `[DIFF] ${rel(cfg.file)}\n${ops.filter((d) => d.op !== " ").map((d) => `${d.op} ${d.text}`).join("\n")}\n` });
  } else {
    const yaml = withoutComments(readFileSync(file, "utf8")).split("\n").map((l) => `  ${l}`).join("\n");
    emit({ kind: "output", text: `[GRADERS] ${rel(cfg.file)}\n${yaml}\n` });
  }
  emit({ kind: "output", text: `$ npm --prefix demo run lab:check -- ${rel(cfg.file)}\n` });
  const tally = await checkGraders(file, emit, signal);
  emit({ kind: "output", text: `${cfg.why}\n` });
  emit({ kind: "score", demo, step: stepNumber, label: "lab", mode: "lab", ...tally });
  return tally.valid ? 0 : 1;
}

export async function runStep(demo, stepNumber, emit, { signal } = {}) {
  const def = DEMOS[demo]?.steps[stepNumber - 1];
  if (!def) throw new Error(`Unknown step ${demo}#${stepNumber}`);
  emit({ kind: "step-start", demo, step: stepNumber });
  let code = 0;
  try {
    if (def.args) code = await runEvalStep(demo, stepNumber - 1, def, emit, signal);
    else if (def.lab) code = await runLabStep(demo, stepNumber, def.lab, emit, signal);
    else if (def.diff) code = emitDiff(def.diff, emit);
    else if (def.compare) code = await emitCompare(demo, stepNumber - 1, def.compare, emit, signal);
    else if (def.inspect) {
      const dir = lastRunDir(def.inspect.from);
      if (!dir) {
        emit({ kind: "output", text: `[Error] No saved run for ${def.inspect.from}. Run that step first.\n` });
        code = 1;
      } else {
        emit({ kind: "output", text: "# Reading saved results makes no model calls.\n" });
        code = def.inspect.view === "injection" ? emitInjectionTrace(dir, emit) : emitGraderDeepDive(dir, emit);
        if (code === 0) emitScore(demo, stepNumber, dir, emit, def.title);
      }
    }
  } catch (error) {
    emit({ kind: "output", text: `[Error] ${error.message}\n` });
    code = 1;
  }
  emit({ kind: "step-done", demo, step: stepNumber, code });
  return code;
}
