#!/usr/bin/env node
// Runs one demo end to end in the terminal: npm run demo:skill | demo:agents | demo:safety
// Optional step filter: node src/demo-cli.mjs safety 2
import { DEMOS, runStep } from "./eval-demos.mjs";

const [demo, only] = process.argv.slice(2);
if (!DEMOS[demo]) {
  console.error(`Usage: node src/demo-cli.mjs <${Object.keys(DEMOS).join("|")}> [step]`);
  process.exit(2);
}

const write = (event) => {
  if (event.kind === "step-start") {
    const def = DEMOS[event.demo].steps[event.step - 1];
    process.stdout.write(`\n──▶ [Step ${event.step}] ${def.title}\n`);
  } else if (event.kind === "output") {
    process.stdout.write(event.text);
  } else if (event.kind === "score" && event.mode === "lab") {
    process.stdout.write(`   score: ${event.judgedRight}/${event.cases} answers judged correctly\n`);
  } else if (event.kind === "score") {
    const s = event.treatment ?? event;
    process.stdout.write(`   score: ${s.passedChecks}/${s.checks} checks · ${s.casesPassed}/${s.cases} cases${s.judge ? ` · judge ${s.judge}` : ""}\n`);
  }
};

console.log(DEMOS[demo].title);
let failed = 0;
const steps = only ? [Number(only)] : DEMOS[demo].steps.map((_, i) => i + 1);
for (const step of steps) {
  const code = await runStep(demo, step, write);
  if (code !== 0) failed += 1;
}
process.exitCode = failed ? 1 : 0;
