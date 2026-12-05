#!/usr/bin/env node
// Lab verifier: npm --prefix demo run lab:check -- labs/lab-01-honest-checks/starter/graders.yaml
// Runs the graders against four fixed answers with Vally's no-model mock executor.
import path from "node:path";
import { checkGraders, labRoot } from "./eval-demos.mjs";

const target = process.argv[2] ?? path.join(labRoot, "starter", "graders.yaml");
const file = path.resolve(process.env.INIT_CWD ?? process.cwd(), target);
const tally = await checkGraders(file, (event) => process.stdout.write(event.text ?? ""));
const wrong = tally.cases - tally.judgedRight;
console.log(tally.valid && !wrong ? "All checks are honest." : `${wrong} answer(s) judged wrongly. Tighten the graders.`);
process.exitCode = tally.valid && !wrong ? 0 : 1;
