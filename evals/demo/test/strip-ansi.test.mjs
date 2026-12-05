import assert from "node:assert/strict";
import test from "node:test";
import { stripAnsi } from "../src/eval-demos.mjs";

test("stripAnsi removes the color codes vally compare prints", () => {
  assert.equal(stripAnsi("\x1b[1m2026\x1b[0m vs \x1b[2m(baseline)\x1b[0m"), "2026 vs (baseline)");
});
